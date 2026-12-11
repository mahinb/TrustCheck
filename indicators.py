"""TrustCheck indicators: authorship, evidence, commercial intent (v2).

Each detector returns {"label": "High|Medium|Low", "reasons": [str, ...]}.
Rule-based on purpose so every result is explainable. Uses only bs4 + stdlib.

v2 changes (from error analysis on the dev set):
  * evidence/commercial read only the main article text (nav, footer, ads, sidebars removed)
  * links to a page's own site no longer count as evidence (except journal/PubMed links)
  * institutional publication counts as organizational authorship
  * stricter affiliate-link and hype-word rules
"""
import copy
import json
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

# ---- domain knowledge: which publishers count as accountable health institutions ----
# v3: the domain list was extended AFTER error analysis showed reputable hospitals and nonprofits on .org/.com
# domains (Hopkins, MSK, AHA, ...) were under-rated. Evaluation scores computed with this list are therefore
# no longer a clean held-out test; see README.
INSTITUTION_SUFFIXES = (".gov", ".edu", ".mil", ".gov.uk", ".nhs.uk", ".nhs.scot", ".ac.uk", ".int",
                        ".gov.au", ".gc.ca", ".europa.eu")
INSTITUTION_DOMAINS = (
    # public health agencies and evidence reviewers
    "nih.gov", "cdc.gov", "who.int", "nhs.uk", "cochrane.org", "fda.gov", "medlineplus.gov", "nice.org.uk",
    "canada.ca",
    # hospitals and academic medical centers
    "mayoclinic.org", "clevelandclinic.org", "hopkinsmedicine.org", "mskcc.org", "mdanderson.org",
    "dana-farber.org", "massgeneral.org", "massgeneralbrigham.org", "brighamandwomens.org", "upmc.com",
    "yalemedicine.org", "michiganmedicine.org", "stanfordhealthcare.org", "ucsfhealth.org", "uclahealth.org",
    "mountsinai.org", "nyulangone.org", "cedars-sinai.org", "nm.org", "uchealth.org", "kp.org",
    "intermountainhealthcare.org", "providence.org", "atriumhealth.org", "childrenshospital.org",
    "chop.edu", "stjude.org",
    # professional societies and major health nonprofits
    "heart.org", "cancer.org", "cancer.net", "asco.org", "diabetes.org", "lung.org", "alz.org", "arthritis.org",
    "stroke.org", "kidney.org", "aap.org", "healthychildren.org", "acog.org", "aafp.org", "familydoctor.org",
    "acponline.org", "aad.org", "aao.org", "psychiatry.org", "apa.org", "nami.org", "cancerresearchuk.org",
    "bhf.org.uk", "diabetes.org.uk", "arthritis-uk.org",
)
LITERATURE_HOSTS = ("pubmed.ncbi.nlm.nih.gov", "ncbi.nlm.nih.gov", "pmc.ncbi.nlm.nih.gov", "doi.org",
                    "nejm.org", "thelancet.com", "jamanetwork.com", "bmj.com", "cochrane.org")
TWO_PART_SUFFIXES = {"co.uk", "org.uk", "ac.uk", "gov.uk", "com.au"}

# strong = about buying; hype = exaggerated claims (weaker: may be quoted or debunked in credible pages)
PURCHASE_PHRASES = ["buy now", "add to cart", "order now", "shop now", "limited time", "special offer",
                    "free shipping", "money-back", "money back", "satisfaction guaranteed", "% off",
                    "promo code", "coupon code", "subscribe and save", "best seller", "bestseller",
                    "act now", "click here to order", "official website"]
HYPE_PHRASES = ["miracle", "breakthrough", "secret", "doctors hate", "cure-all", "detox", "all-natural",
                "clinically proven", "guaranteed results", "melts away", "reverse diabetes"]
AFFILIATE = re.compile(r"(amazon\.[a-z.]+/.*[?&]tag=|amzn\.to|/aff/|[?&](aff|aff_id|affiliate|affid)=|"
                       r"shareasale\.com|awin1\.com|go\.redirectingat|shop-links\.co|clickbank\.net|hop\.clickbank)", re.I)
GENERIC_AUTHORS = re.compile(r"^(admin|administrator|staff|editor|editors|editorial( team| staff)?|wire service|"
                             r"newsroom|guest|contributor|team|webmaster|unknown)$", re.I)
CREDENTIALS = re.compile(r"\b(M\.?D\.?|Ph\.?D\.?|R\.?N\.?|D\.?O\.?|Pharm\.?D\.?|PharmD|MPH|RD|NP|PA-C|BSN)\b")
BYLINE = re.compile(r"\b(written by|reviewed by|medically reviewed by|fact[- ]checked by|by|author\s*[|:])\s+"
                    r"([A-Z][a-z]+(?:\s+[A-Z]\.)?\s+[A-Z][a-z'-]+)")
REVIEW_DATE = re.compile(r"\b(last (reviewed|updated|modified)|reviewed on|updated on|medically reviewed)\b", re.I)
CITATION = re.compile(r"\(([A-Z][A-Za-z-]+)( et al\.?)?,? (19|20)\d{2}\)|\[\d+(?:[,–-]\d+)*\]")
NOISE_CLASS = re.compile(r"(^|[\s_-])(nav|navbar|navigation|menu|footer|sidebar|cookie|cookies|banner|newsletter|"
                         r"subscribe|modal|popup|promo|advert|advertisement|ads?|breadcrumbs?|related|share|"
                         r"social|comments?|widget)([\s_-]|$)", re.I)


def _host(url):
    host = (urlparse(url).netloc or "").lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def _registered(host):
    parts = host.split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in TWO_PART_SUFFIXES:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def _is_institution(host):
    return host.endswith(INSTITUTION_SUFFIXES) or any(host == d or host.endswith("." + d) for d in INSTITUTION_DOMAINS)


def _is_literature(host):
    return any(host == d or host.endswith("." + d) for d in LITERATURE_HOSTS)


def parse(html):
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        if tag.attrs is None:  # already removed along with a decomposed parent
            continue
        if tag.name == "script" and tag.get("type") == "application/ld+json":
            continue  # keep structured data: it often holds the author
        tag.decompose()
    return soup


def main_content(soup):
    """Copy of the page with navigation, footers, ads, sidebars and forms removed; prefers <article>/<main>."""
    c = copy.copy(soup)
    for t in c(["nav", "header", "footer", "aside", "form", "script"]):
        if t.attrs is not None:
            t.decompose()
    for t in c.find_all(True):
        if t.attrs is None:
            continue
        ident = " ".join(t.get("class", []) if isinstance(t.get("class"), list) else [str(t.get("class") or "")])
        ident += " " + str(t.get("id") or "")
        if t.get("role") in ("navigation", "banner", "contentinfo", "complementary") or NOISE_CLASS.search(ident):
            t.decompose()
    for cand in (c.find("article"), c.find("main"), c.find(attrs={"role": "main"})):
        if cand is not None and len(cand.get_text(" ", strip=True).split()) >= 150:
            return cand
    return c


def evidence(main, page_url=""):
    reasons, score = [], 0
    own = _registered(_host(page_url)) if page_url else ""
    lit, other = set(), set()
    for a in main.find_all("a", href=True):
        if not a["href"].startswith("http"):
            continue
        h = _host(a["href"])
        if _is_literature(h):
            lit.add(h)
        elif _is_institution(h) and _registered(h) != own:  # a site linking to itself is not evidence
            other.add(h)
    if lit:
        score += min(len(lit), 2) + 1
        reasons.append(f"Links to research/journal sources: {', '.join(sorted(lit)[:3])}")
    if other:  # weak evidence: institutions often link their own affiliates, so cap at 1 point
        score += 1
        reasons.append(f"{len(other)} link(s) to other reputable institutions: {', '.join(sorted(other)[:3])}")
    heads = [h.get_text(" ", strip=True).lower() for h in main.find_all(re.compile("^h[1-6]$"))]
    if any(re.search(r"\b(references|sources|citations|bibliography|works cited)\b", h) for h in heads):
        score += 2
        reasons.append("Has a References/Sources section")
    cites = CITATION.findall(main.get_text(" ", strip=True))
    if cites:
        score += 1
        reasons.append(f"{len(cites)} in-text citation pattern(s) found")
    if not reasons:
        reasons.append("No references section, citations, or external reputable links found in the article")
    return {"label": "High" if score >= 4 else "Medium" if score >= 2 else "Low", "reasons": reasons}


def commercial_intent(main, page_url="", full=None):
    """Label is the level of commercial intent (Low is good, High is a warning). Reads article text only."""
    reasons, score = [], 0
    text = main.get_text(" ", strip=True).lower()
    buy = sorted({p for p in PURCHASE_PHRASES if p in text})
    if buy:
        score += min(len(buy), 4)
        reasons.append(f"Purchase/promotion phrases: {', '.join(buy[:5])}")
    hype = sorted({p for p in HYPE_PHRASES if p in text})
    if len(hype) >= 2:  # one hype word can be a quotation or a debunking
        score += 1
        reasons.append(f"Hype wording: {', '.join(hype[:4])}")
    prices = re.findall(r"[$€£]\s?\d+(?:[.,]\d{2})?", text)
    if len(prices) >= 5:
        score += 3
        reasons.append(f"{len(prices)} price mentions")
    elif len(prices) >= 2:
        score += 1
        reasons.append(f"{len(prices)} price mentions")
    aff = [a["href"] for a in main.find_all("a", href=True) if AFFILIATE.search(a["href"])]
    if len(aff) >= 3:
        score += 2
        reasons.append(f"{len(aff)} affiliate-style links")
    elif aff:
        score += 1
        reasons.append(f"{len(aff)} affiliate-style link(s)")
    buttons = [b.get_text(" ", strip=True).lower() for b in main.find_all(["button", "a", "input"])]
    if any(re.search(r"add to (cart|bag)|buy now|checkout", b) for b in buttons):
        score += 2
        reasons.append("Purchase button/link present")
    # Site-level signal: the article may be clean while the site around it is a store (header cart, product links).
    if full is not None:
        hrefs = [a["href"].lower() for a in full.find_all("a", href=True)]
        paths = [urlparse(h).path for h in hrefs]
        cart = any(re.search(r"/(cart|checkout|basket)(/|$)", p) for p in paths)
        catalog = sum(1 for p in paths if re.search(r"/(collections|products?|shop)/[^/]+", p))
        if cart or catalog >= 3:
            score += 2
            reasons.append("Site has shopping features (cart/checkout or product-catalog links)")
    if not reasons:
        reasons.append("No promotional language, prices, or affiliate links found in the article")
    return {"label": "High" if score >= 5 else "Medium" if score >= 2 else "Low", "reasons": reasons}


def _clean_author(name):
    name = (name or "").strip()
    if not name or GENERIC_AUTHORS.match(name):
        return None, "generic"
    if name.lower().startswith("http"):
        return name, "organization"  # e.g. a profile URL: an organization, not a named person
    return name, "person"


def authorship(soup, page_url=""):
    reasons, score = [], 0
    host = _host(page_url)
    found = set()

    def add_author(raw, source):
        nonlocal score
        name, kind = _clean_author(raw)
        if name is None or name in found:
            return
        found.add(name)
        if kind == "person":
            score += 2
            reasons.append(f"Named author in {source}: {name[:60]}")
        else:
            score += 1
            reasons.append(f"Organizational author in {source}")

    meta = soup.find("meta", attrs={"name": re.compile("^(author|article:author|dc.creator)$", re.I)}) \
        or soup.find("meta", attrs={"property": "article:author"})
    if meta and meta.get("content"):
        add_author(meta["content"], "page metadata")
    for s in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(s.string or "")
        except (ValueError, TypeError):
            continue
        for item in (data if isinstance(data, list) else [data]):
            if isinstance(item, dict) and item.get("author"):
                a = item["author"]
                a = a[0] if isinstance(a, list) and a else a
                add_author(a.get("name") if isinstance(a, dict) else a, "structured data")
                break
    text = soup.get_text(" ", strip=True)[:8000]
    m = BYLINE.search(text)
    if m:
        score += 1
        reasons.append(f"Byline text: \"{m.group(1)} {m.group(2)}\"")
    if re.search(r"medically reviewed|reviewed by|fact[- ]checked|medical review", text, re.I):
        score += 1
        reasons.append("Mentions medical review / fact-checking")
    if CREDENTIALS.search(text):
        score += 1
        reasons.append("Professional credential mentioned (e.g., MD, PhD, RN)")
    if REVIEW_DATE.search(text):
        score += 1
        reasons.append("Shows a reviewed/updated date")
    if _is_institution(host):
        score += 2
        reasons.append("Published by an accountable institution (government, university, or major health system)")
    if not reasons:
        reasons.append("No author, byline, reviewer, or institutional publisher found")
    return {"label": "High" if score >= 4 else "Medium" if score >= 2 else "Low", "reasons": reasons}


def analyze(html, url=""):
    soup = parse(html)
    main = main_content(soup)
    return {
        "authorship": authorship(soup, url),
        "evidence": evidence(main, url),
        "commercial_intent": commercial_intent(main, url, soup),
    }
