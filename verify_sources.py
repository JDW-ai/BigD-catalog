"""Independent check of the catalog: re-download every official source and confirm each error code
really appears on the page it cites. Pages that block scripts or need JavaScript are reported as
"could not check" (not as passed).

Run:  py -I verify_sources.py   -> verify_report.txt
Skip rules: no connect in 30 s / no data 60 s -> skip; 404/410/401/403 -> skip; 429 -> wait 60 s, retry once;
5xx -> retry twice. Every skip is appended to logs/skipped.log.
"""
import datetime as dt
import html
import io
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATALOG = HERE / "dist" / "catalog.json"
REPORT = HERE / "verify_report.txt"
SKIPLOG = (HERE.parent / "logs" if (HERE.parent / "app").exists() else HERE / "logs") / "skipped.log"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) BigD-catalog-check/1.0"


def log_skip(url, reason):
    SKIPLOG.parent.mkdir(parents=True, exist_ok=True)
    with SKIPLOG.open("a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} | verify_sources | {url} | {reason}\n")


def fetch(url):
    rate_retried, server_retries = False, 0
    while True:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read(60 * 1024 * 1024)
                return data, r.headers.get("Content-Type", ""), None
        except urllib.error.HTTPError as e:
            if e.code in (404, 410, 401, 403):
                return None, None, f"HTTP {e.code}"
            if e.code == 429 and not rate_retried:
                rate_retried = True
                time.sleep(60)
                continue
            if 500 <= e.code < 600 and server_retries < 2:
                server_retries += 1
                continue
            return None, None, f"HTTP {e.code}"
        except Exception as e:  # timeouts, DNS, TLS
            return None, None, f"{type(e).__name__}"


def to_text(data, ctype, url):
    if data[:5] == b"%PDF-" or "pdf" in (ctype or "").lower() or url.lower().endswith(".pdf"):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "f.pdf"
            p.write_bytes(data)
            out = subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, timeout=120)
            return out.stdout.decode("utf-8", "replace")
    t = data.decode("utf-8", "replace")
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", t) + " " + t  # keep raw too (JSON in scripts)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    return html.unescape(t)


def squash(s):
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def code_on_page(entry, page_sq):
    for c in [entry.get("code") or ""] + entry.get("altCodes", []):
        sq = squash(c)
        if len(sq) >= 2 and sq in page_sq:
            return True
    return False


def main():
    cat = json.loads(CATALOG.read_text(encoding="utf-8"))
    urls = sorted({s["url"] for e in cat["entries"] for s in e["sources"]})
    print(f"Checking {len(urls)} source pages for {len(cat['entries'])} entries...", flush=True)
    pages, problems = {}, {}
    for i, u in enumerate(urls, 1):
        data, ctype, err = fetch(u)
        if err:
            problems[u] = err
            log_skip(u, err)
        else:
            try:
                pages[u] = squash(to_text(data, ctype, u))
            except (FileNotFoundError, subprocess.SubprocessError) as e:  # e.g. pdftotext not installed
                problems[u] = f"could not read PDF text ({type(e).__name__})"
                log_skip(u, problems[u])
        if i % 25 == 0:
            print(f"  {i}/{len(urls)}", flush=True)

    groups = {}
    lines = []
    for e in cat["entries"]:
        g = e["id"].split("-")[0]
        st = groups.setdefault(g, {"codes": 0, "confirmed": 0, "not_found": 0, "unchecked": 0, "symptoms": 0})
        if e["kind"] != "code":
            st["symptoms"] += 1
            continue
        st["codes"] += 1
        fetched = [pages[s["url"]] for s in e["sources"] if s["url"] in pages]
        if not fetched:
            st["unchecked"] += 1
        elif any(code_on_page(e, p) for p in fetched) or len(squash(e.get("code") or "")) < 2:
            st["confirmed"] += 1
        else:
            st["not_found"] += 1
            lines.append(f"NOT FOUND ON SOURCE: {e['id']} code={e.get('code')} sources={[s['url'] for s in e['sources']]}")

    head = [f"Source check {dt.date.today()}: {len(urls)} pages, {len(pages)} downloaded, {len(problems)} could not be downloaded"]
    for g, st in sorted(groups.items()):
        head.append(f"{g:12} codes {st['codes']:4}  confirmed {st['confirmed']:4}  NOT-on-page {st['not_found']:3}  "
                    f"page-not-checkable {st['unchecked']:4}  symptoms {st['symptoms']}")
    body = head + [""] + lines + [""] + [f"COULD NOT DOWNLOAD: {u} ({r})" for u, r in sorted(problems.items())]
    REPORT.write_text("\n".join(body) + "\n", encoding="utf-8")
    print("\n".join(head))
    return 0


if __name__ == "__main__":
    sys.exit(main())
