# TrustCheck: credibility indicators for health webpages

TrustCheck helps people judge health information they find online. Paste a webpage's URL (or its HTML) and it shows three
explainable indicators, each with a label and the reasons behind it:

| Indicator | Question it answers | Good result |
|---|---|---|
| **Authorship** | Can you tell who wrote or reviewed this page, or which institution stands behind it? | High |
| **Evidence** | Does the article back up its claims with references, citations, or links to research? | High |
| **Commercial intent** | Is the page trying to sell something (purchase language, prices, affiliate links, a store around it)? | Low |

**It does not judge whether health claims are true and it is not medical advice.** It describes *how a page presents itself*,
so a reader can decide how much to trust it and what to double-check with a clinician.

## Quick start

Requires Python 3.9+.

```
pip install -r requirements.txt
python -m streamlit run app.py
```

(`python -m streamlit` works even when the `streamlit` command is not on your PATH.) The app opens at http://localhost:8501.

### Using the app
1. Paste a health webpage URL and click **Check page**. Three cards appear, each with a color, a label and bullet-point reasons.
2. If a site blocks automated downloads (you will see "Could not fetch page"), open the page in your browser and press Ctrl+U (view source). Click in that tab, press Ctrl+A then Ctrl+C, then paste into the HTML box in the app. Keep the page's URL filled in the top box too, because the domain checks use it. Copy from the view-source tab, not from the normal page, which only copies the visible text. (Alternatively, save the page with Ctrl+S, "Webpage, HTML only", and paste the file's contents.)
3. Colors: green is a good sign, yellow is mixed, red is a warning. For **Commercial intent** the colors are reversed
   (Low = green, High = red).

Try a trusted page (e.g., a CDC or NIDDK diabetes page) and a promotional page (a supplement advertorial or a retail
product page) to see the contrast. Three tiny test pages are also included in `samples/`.

## How it works

```
URL -> fetch.py / app.py (download HTML)
    -> indicators.parse()          # BeautifulSoup + lxml; keeps JSON-LD structured data
    -> indicators.main_content()   # strips nav/header/footer/ads/sidebars; prefers <article>/<main>
    -> authorship(), evidence(), commercial_intent()   # rule-based, each returns label + reasons
    -> app.py shows three cards
```

All logic is in `indicators.py` (about 250 lines, only `beautifulsoup4` + standard library). The rules are deliberately
simple heuristics so every label can be explained.

### Authorship
Points are added for: an author in page metadata or JSON-LD structured data (a named person counts more than an
organization; generic names like "Wire Service" or "Staff" are ignored); a byline pattern ("By ...", "Reviewed by ...");
a mention of medical review or fact-checking; a professional credential (MD, PhD, RN, PharmD...); a "last reviewed/updated"
date; and publication by an accountable institution (.gov/.edu and similar domains, or a list of about 60 well-known hospitals, professional societies and health nonprofits such as Johns Hopkins, MSK, and the American Heart Association).
Score 4 or more = High, 2-3 = Medium, otherwise Low.

### Evidence
Computed on the article text only. Points for: links to research sources such as PubMed, PMC, DOI, NEJM, BMJ, JAMA, Lancet,
Cochrane (strongest); a link to another reputable institution (weak, capped at 1 point, links to the page's own site do not
count); a References/Sources/Citations heading; in-text citations like "(Smith et al., 2020)" or "[3]".
Score 4 or more = High, 2-3 = Medium, otherwise Low.

### Commercial intent
Computed on the article text, plus a site-level shopping check. Points for: purchase phrases ("buy now", "order now",
"% off", "free shipping", "money-back", "official website"...); two or more hype phrases ("miracle", "breakthrough",
"secret", "clinically proven"...; one alone is ignored because it may be quoted or debunked); price mentions; affiliate-style
links (Amazon `tag=`, `amzn.to`, ShareASale, ClickBank...); purchase buttons; and a shopping cart/checkout or product-catalog
link anywhere on the site. Score 5 or more = High, 2-4 = Medium, otherwise Low.

### Combining the indicators (evaluation only)
The app shows the three indicators and deliberately gives **no single overall score**. For evaluation, `evaluate_helpers.py`
combines them: High commercial intent -> *not credible*; Medium commercial intent caps a page at *mixed*; otherwise
authorship + evidence points decide *credible* (2 or more), *mixed* (1) or *not credible* (0).

## Evaluation

### Data
- `data/labels.csv`: 48 development pages (ibuprofen, melatonin, diabetes). Used to build and tune the rules.
- `data/test_labels.csv`: 15 held-out pages on the same topics, collected after tuning and run once; 13 could be downloaded
  (two retail/advertorial pages had been taken down).
- Labels are `credible`, `mixed` or `not_credible`, judged from the publisher type and how the page is written; see
  `LABELING_GUIDE.md`. Labels are one person's judgment, assigned mostly from titles and search snippets, so they are
  subjective.

### Reproduce
```
python scripts/fetch.py data/labels.csv        # saves each page's HTML in pages/ (falls back to the Internet Archive)
python scripts/evaluate.py data/labels.csv     # precision/recall, confusion matrix, per-indicator tables, results.csv
python scripts/diagnose.py data/labels.csv     # why each misclassified page was misclassified -> diagnosis.txt
python scripts/fetch.py data/test_labels.csv && python scripts/evaluate.py data/test_labels.csv
```
If a site blocks `scripts/fetch.py`, save the page from your browser and run `python scripts/add_manual.py "<exact url>" saved_page.html`.

### Results

The evaluation had two rounds. First, the rules were tuned on the development set and then run once on the held-out test
set (**original rules**). Error analysis then showed that reputable hospitals and nonprofits on .org/.com domains (MSK, Yale
Medicine, Michigan Medicine, Johns Hopkins, Arthritis UK) were being rated as untrustworthy, so the institution list was
extended to about 60 organizations and both sets were re-run (**extended list**). Because the list was extended after
seeing these specific mistakes, **the extended-list numbers are optimistic and are no longer a clean held-out test.**

| | Dev, original | Dev, extended | Test, original | Test, extended |
|---|---|---|---|---|
| Pages evaluated | 48 | 48 | 13 | 13 |
| Three-class accuracy | 48% | 48% | 62% (8/13) | 62% (8/13) |
| Credible: precision / recall | 0.48 / 0.56 | 0.48 / 0.56 | 0.50 / 0.80 | 0.50 / 0.80 |
| Mixed: precision / recall | 0.30 / 0.18 | 0.21 / 0.18 | 1.00 / 0.20 | 0.50 / 0.20 |
| Not credible: precision / recall | 0.59 / 0.77 | 0.77 / 0.77 | 0.75 / 1.00 | 1.00 / 1.00 |
| Credible pages rated "not credible" | 4 | 0 | 1 | 0 |
| Two-class accuracy (not credible vs. other) | 79% | 88% | 92% (12/13) | 100% (13/13) |

### What the results show
- The tool is good at flagging promotional and unattributed pages (advertorials, retail listings, supplement stores):
  10 of 13 on the development set and 3 of 3 on the test set.
- Extending the institution list removed false alarms (reputable sources rated "not credible") but did not change
  three-class accuracy: those pages moved from "not credible" to "mixed", which is still wrong.
- **It cannot separate "mixed" from "credible"** (1 of 5 on the test set, 3 of 17 on the development set). Sites such as
  Healthline, GoodRx, WebMD and telehealth companies have named authors, medical reviewers and citations; what makes them
  "mixed" is a business model that is not visible in the page text.
- **Many trusted pages still score only "mixed"**: drug-information and patient-education pages from MedlinePlus, MSK, NIH
  and Yale often have no individual byline and no reference list, so the tool sees little to credit.
- **A page can look well-sourced while selling.** A supplement store with an MD author and study citations scored well on
  authorship and evidence.
- The evidence indicator rewards the *presence* of references, not their relevance or quality.

## Limitations
- Small, single-labeler, three-topic dataset; the numbers show the approach's behavior, not a precise accuracy.
- English-only phrase lists; pages that load their content with JavaScript may look nearly empty to the tool.
- Rules were tuned on the development set over several rounds, and the test set was run once after tuning. The institution list was then extended after error analysis on both sets, so the extended-list scores are optimistic.
- Reputable organizations that are not on the institution list are still under-rated.
- Not medical advice. The indicators say nothing about whether a page's health claims are correct.

## Changes from the original plan
The proposal and progress report planned to use spaCy for author and organization detection and a scikit-learn classifier for
promotional language. In the final version, authorship and commercial intent use rule-based pattern matching
(regular expressions, page metadata, phrase lists) so that every result can be explained, and a trained classifier was not
needed to meet the project goals. scikit-learn is used only for evaluation metrics. 

## Project structure
```
app.py                       Streamlit interface
indicators.py                the three indicator detectors 
requirements.txt
data/
  labels.csv                 48 development pages and labels
  test_labels.csv            15 held-out test pages and labels
  LABELING_GUIDE.md          definitions of credible / mixed / not_credible
scripts/
  fetch.py                   downloads pages listed in a labels CSV into pages/
  add_manual.py              adds a page saved from a browser
  evaluate.py                evaluation against hand labels (writes results.csv)
  evaluate_helpers.py        page loading and the rule that combines the indicators
  diagnose.py                explains each misclassified page (writes diagnosis.txt)
```
`pages/`, `results.csv` and `diagnosis.txt` are generated when you run the evaluation and are not part of the repo.
