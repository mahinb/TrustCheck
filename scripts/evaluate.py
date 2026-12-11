"""Compare indicator output to your hand labels.
labels.csv columns: url, topic, source_type, label, [expected_authorship, expected_evidence, expected_commercial]
 label = credible | mixed | not_credible  (your overall judgment)
Usage: python scripts/evaluate.py data/labels.csv
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # repo folder
sys.path.insert(0, ROOT)  # so scripts/ can import indicators.py
import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix
from fetch import local_name
from indicators import analyze

from evaluate_helpers import load_html, predict_overall

df = pd.read_csv(sys.argv[1])
rows = []
for _, r in df.iterrows():
    html = load_html(r["url"])
    if html is None:
        print("missing page, skipping:", r["url"]); continue
    res = analyze(html, r["url"] if r["url"].startswith("http") else "")
    rows.append({"url": r["url"], "true": r["label"], "pred": predict_overall(res),
                 "authorship": res["authorship"]["label"], "evidence": res["evidence"]["label"],
                 "commercial": res["commercial_intent"]["label"]})
out = pd.DataFrame(rows)
if out.empty:
    sys.exit("No pages found in pages/. Run fetch.py first (the pages are stored in the repo's pages/ folder).")
print(f"Evaluated {len(out)} of {len(df)} pages. Per class (true labels):")
print(out["true"].value_counts().to_string(), "\n")
labels = ["credible", "mixed", "not_credible"]
print(classification_report(out["true"], out["pred"], labels=labels, zero_division=0))
print("Confusion matrix (rows=true, cols=pred):", labels)
print(confusion_matrix(out["true"], out["pred"], labels=labels))
# Per-indicator view: how each indicator's label is distributed across the TRUE classes
for col in ("authorship", "evidence", "commercial"):
    print(f"\n{col} label by true class:")
    print(pd.crosstab(out["true"], out[col]).reindex(labels).to_string())
# Practical question: can the tool flag the pages a reader should NOT trust?
bt = out["true"].map(lambda x: "not_credible" if x == "not_credible" else "credible_or_mixed")
bp = out["pred"].map(lambda x: "not_credible" if x == "not_credible" else "credible_or_mixed")
print("\nBinary view: flagging not_credible pages")
print(classification_report(bt, bp, zero_division=0))
out.to_csv(os.path.join(ROOT, "results.csv"), index=False)
print("\nMisclassified pages:")
print(out[out["true"] != out["pred"]][["url", "true", "pred"]].to_string(index=False))
