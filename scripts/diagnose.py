"""Explain every misclassified page: indicator labels, reasons, and how much text was extracted.
Usage: python scripts/diagnose.py data/labels.csv      (run evaluate.py first)
Writes diagnosis.txt so you can paste or attach it.
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # repo folder
sys.path.insert(0, ROOT)  # so scripts/ can import indicators.py
import pandas as pd
from evaluate_helpers import load_html, predict_overall
from indicators import analyze, parse

labels = pd.read_csv(sys.argv[1])
res = pd.read_csv(os.path.join(ROOT, "results.csv"))
lines = []
for _, r in res[res["true"] != res["pred"]].iterrows():
    html = load_html(r["url"])
    url = r["url"] if r["url"].startswith("http") else ""
    a = analyze(html, url)
    words = len(parse(html).get_text(" ", strip=True).split())
    lines.append(f"\n{r['url']}\n  TRUE={r['true']}  PRED={r['pred']}  words_extracted={words}  html_chars={len(html)}")
    for k in ("authorship", "evidence", "commercial_intent"):
        lines.append(f"  {k}: {a[k]['label']}  <- " + "; ".join(a[k]["reasons"]))
text = "\n".join(lines)
open(os.path.join(ROOT, "diagnosis.txt"), "w", encoding="utf-8").write(text)
print(text)
