"""Add a page you saved from your browser.
Usage: python scripts/add_manual.py "<exact url from labels.csv>" saved_page.html
"""
import os, shutil, sys
from fetch import local_name, PAGES

url, src = sys.argv[1], sys.argv[2]
os.makedirs(PAGES, exist_ok=True)
dest = os.path.join(PAGES, local_name(url))
shutil.copyfile(src, dest)
print("added", url, "->", dest)
