"""Shared helpers for evaluate.py and diagnose.py."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # repo folder
sys.path.insert(0, ROOT)  # so scripts/ can import indicators.py
from fetch import local_name

def load_html(url):
    path = os.path.join(ROOT, url) if url.startswith("samples/") else os.path.join(ROOT, "pages", local_name(url))
    return open(path, encoding="utf-8", errors="replace").read() if os.path.exists(path) else None

def predict_overall(res):
    """Explainable rule combining the three indicators.
    - High commercial intent -> not_credible
    - any commercial intent (Medium) caps the page at mixed: it cannot be credible
    - otherwise s = authorship + evidence points (0-2 each): credible if s >= 2, mixed if s >= 1, else not_credible
    """
    pts = {"High": 2, "Medium": 1, "Low": 0}
    c = res["commercial_intent"]["label"]
    if c == "High":
        return "not_credible"
    s = pts[res["authorship"]["label"]] + pts[res["evidence"]["label"]]
    if c == "Medium":
        return "mixed" if s >= 1 else "not_credible"
    return "credible" if s >= 2 else "mixed" if s >= 1 else "not_credible"
