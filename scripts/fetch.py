"""Download pages listed in labels.csv into pages/ so evaluation doesn't depend on live sites.
Usage: python scripts/fetch.py data/labels.csv
If a page is blocked (403) or gone (404/410), falls back to the Internet Archive's raw copy.
Pages that still fail can be saved from your browser and added with add_manual.py.
"""
import csv, hashlib, os, sys, time
import requests
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # repo folder
PAGES = os.path.join(ROOT, "pages")

HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
           "Accept-Language": "en-US,en;q=0.9"}

def local_name(url):
    return hashlib.md5(url.encode()).hexdigest()[:12] + ".html"

def get(url):
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    return r.text

if __name__ == "__main__":
    os.makedirs(PAGES, exist_ok=True)
    failed = []
    for row in csv.DictReader(open(sys.argv[1])):
        url = row["url"]
        path = os.path.join(PAGES, local_name(url))
        if os.path.exists(path) or url.startswith("samples/"):
            continue
        text, how = None, "live"
        try:
            text = get(url)
        except Exception as e:
            try:  # Internet Archive raw snapshot ("id_" = original HTML, links not rewritten)
                text, how = get("https://web.archive.org/web/2id_/" + url), "archive"
            except Exception as e2:
                print("FAILED", url, "|", e2)
                failed.append(url)
        if text:
            open(path, "w", encoding="utf-8").write(text)
            print(f"saved ({how})", url)
        time.sleep(1)
    print(f"\n{len(failed)} page(s) still missing. Save each in your browser (Ctrl+S, 'Webpage, HTML only')"
          " and run: python add_manual.py <url> <saved_file.html>")
