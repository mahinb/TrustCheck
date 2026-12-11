"""TrustCheck Streamlit interface. Run: streamlit run app.py"""
import requests
import streamlit as st
from indicators import analyze, parse

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}
MIN_WORDS = 100  # below this the page is probably blocked, empty, or rendered by JavaScript

st.set_page_config(page_title="TrustCheck", page_icon="🩺")
st.title("TrustCheck: health page credibility indicators")
st.caption("Shows indicators about HOW a page presents information. It does not judge whether health claims are true and is not medical advice.")

st.info(
    "**How to read the cards**  \n"
    "🟢 good sign · 🟡 mixed · 🔴 warning sign.  \n"
    "For **Commercial intent** the scale is reversed: **Low** (🟢) means the page is not selling anything, "
    "**High** (🔴) means it is. Each card lists the reasons behind its label."
)

url = st.text_input("Paste a health webpage URL")
html = st.text_area("...or paste the page's HTML (for sites that block fetching; keep the URL above filled in too)", height=100)

COLORS = {"High": "🟢", "Medium": "🟡", "Low": "🔴"}
INVERT = {"High": "🔴", "Medium": "🟡", "Low": "🟢"}  # commercial intent: high is bad

if st.button("Check page"):
    if url and not html:
        try:
            resp = requests.get(url, headers=BROWSER_HEADERS, timeout=15)
            resp.raise_for_status()  # a 403/404 must not be silently analyzed as if it were the page
            html = resp.text
        except Exception as e:
            st.error(f"Could not fetch page ({e}). Open the page in your browser, save or copy its HTML, "
                     "and paste it into the box above (keep the URL filled in too).")
            html = ""
    if html:
        words = len(parse(html).get_text(" ", strip=True).split())
        if words < MIN_WORDS:
            st.warning(f"Only {words} words of readable text were found, so the page may be blocked, empty, or "
                       "loaded by JavaScript. The results below are unreliable. Try pasting the page's HTML instead.")
        res = analyze(html, url)
        names = {"authorship": "Authorship", "evidence": "Evidence", "commercial_intent": "Commercial intent"}
        questions = {
            "authorship": "Can you tell who wrote or reviewed this page, or which institution stands behind it?",
            "evidence": "Does the article back up its claims with references, citations, or research links?",
            "commercial_intent": "Is the page trying to sell something?",
        }
        for key, title in names.items():
            icon = (INVERT if key == "commercial_intent" else COLORS)[res[key]["label"]]
            with st.container(border=True):
                st.subheader(f"{icon} {title}: {res[key]['label']}")
                st.caption(questions[key])
                for reason in res[key]["reasons"]:
                    st.write("•", reason)
    elif not url:
        st.warning("Paste a webpage URL or its HTML first.")
