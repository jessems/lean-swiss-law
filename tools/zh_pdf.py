#!/usr/bin/env python3
"""Official Zurich PDFs for the acts whose benjamin-arfa/swiss-law file is the ZHLex page only.

    python3 -I tools/zh_pdf.py fetch     GET each act's current PDF (cached), convert it with pdftotext
    python3 -I tools/zh_pdf.py list      print the acts and their PDF links without fetching

For 146 Zurich acts in force the rendering holds the ZHLex metadata page (title, dates, "Download ...
PDF" links) instead of the text. The first PDF link on that page is the current version ("aktuell").
It is fetched from www.notes.zh.ch (no robots.txt there; www.zh.ch's robots.txt allows the pages; the attachment link answers
with a page that redirects to the PDF by script, which is followed: two requests per act),
GET only, generic User-Agent, at most 1 request per second, and converted with `pdftotext -bbox-layout`
and `bbox_text` (side headings dropped) to .cache/official/raw/zh/de/<number>.txt, which tools/cantonal_text.py reads as source `zh-pdf`.
Zurich acts listed in the coverage catalogue (data/coverage/coverage_catalogues.csv.gz) that have
no arfa file, or whose arfa file is marked `is_active: false`, are decided by the official ZHLex page
itself: it is fetched once (cached in .cache/official/raw/zh/pages/), and the act is read only when
its "Aufhebungsdatum" is "-" (not repealed); a repealed act is recorded with status `repealed <date>`.
The PDF itself is not kept; its URL, size and SHA-256 are recorded in
results/cantons/textonly/zh_pdf.csv so that the text can be traced to the exact file.
"""
import collections
import csv
import gzip
import html
import hashlib
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARFA = ROOT / ".cache" / "swiss-law-arfa" / "ch" / "zh" / "de"
OUT = ROOT / ".cache" / "official" / "raw" / "zh" / "de"
LOG = ROOT / "results" / "cantons" / "textonly" / "zh_pdf.csv"
UA = "lean-swiss-law research client (max 1 req/s)"
LINK = re.compile(r"\[ *Download ([^\]]*?) PDF *\]\(<(https://www\.notes\.zh\.ch/[^>]+)>\)")
REPEAL = re.compile(r"Aufhebungsdatum\s*\n\s*(\S+)")
PAGES = ROOT / ".cache" / "official" / "raw" / "zh" / "pages"
CATALOGUE = ROOT / "data" / "coverage" / "coverage_catalogues.csv.gz"
PAGE_PDF = re.compile(r'href="(https://www\.notes\.zh\.ch/appl/zhlex_r\.nsf/OpenAttachment[^"]+?\.pdf)"')
PAGE_REPEAL = re.compile(r"Aufhebungsdatum\s+(\S+)")


WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>')
def bbox_text(doc):
    """Text of `pdftotext -bbox-layout` output without the side headings. ZHLex pages print the
    body in one column of constant width and short headings in the outer margin (right on odd
    pages, left on even pages), so pdftotext -layout mixes them into the body lines. Per page, the
    body column runs from the most common line start to the most common end of full lines; words
    outside it are dropped, except a footnote number hanging just left of it. Words on the same
    baseline form one row; a vertical gap starts a new paragraph."""
    out = []
    for page in re.findall(r"<page [^>]*>(.*?)</page>", doc, re.S):
        lines = []
        for ln in re.findall(r"<line [^>]*>(.*?)</line>", page, re.S):
            ws = [(float(a), float(b), float(c), float(d), html.unescape(t)) for a, b, c, d, t in WORD.findall(ln)]
            if ws:
                lines.append(ws)
        if not lines:
            continue
        starts = collections.Counter(round(l[0][0]) for l in lines)
        ends = collections.Counter(round(l[-1][2]) for l in lines if l[-1][2] - l[0][0] > 150)
        L = starts.most_common(1)[0][0]
        R = ends.most_common(1)[0][0] if ends else max(round(l[-1][2]) for l in lines)
        kept = []
        for ws in lines:
            kept += [w for i, w in enumerate(ws) if (w[0] >= L - 4 and w[2] <= R + 4)
                     or (i == 0 and w[4].isdigit() and len(w[4]) <= 3 and L - 25 <= w[0] and w[2] <= L + 2)]
        kept.sort(key=lambda w: (w[1], w[0]))
        rows = []  # words on the same baseline (within 2 pt) form one row
        for w in kept:
            if rows and abs(rows[-1][0] - w[1]) <= 2:
                rows[-1][2].append(w)
                rows[-1][1] = max(rows[-1][1], w[3])
            else:
                rows.append([w[1], w[3], [w]])
        for r in rows:
            r[2].sort(key=lambda w: w[0])
        prev = None
        for y0, y1, ws in rows:
            if prev is not None and y0 - prev > 1.6 * (y1 - y0):
                out.append("")
            indent = max(0, int((ws[0][0] - L) / 5))
            out.append(" " * indent + " ".join(w[4] for w in ws))
            prev = y1
        out.append("")
    return "\n".join(out) + "\n"

def safe(number):
    return re.sub(r"[^A-Za-z0-9._-]", "_", number)


def acts():
    """[(number, url)] for metadata-only files of acts in force (no repeal date, not marked inactive)."""
    out = []
    for p in sorted(ARFA.glob("*.md")):
        text = p.read_text(encoding="utf-8", errors="replace")
        rep = REPEAL.search(text)
        links = LINK.findall(text)
        if not rep or not links:
            continue
        if rep.group(1) != "-" or re.search(r"^is_active:\s*false", text, re.M):
            continue
        out.append((p.stem, links[0][1]))
    return out


def catalogue():
    """[(number, page)] for catalogue acts with no arfa file or an arfa file marked inactive."""
    out = []
    with gzip.open(CATALOGUE, "rt", newline="", encoding="utf8") as f:
        for r in csv.DictReader(f):
            if r["canton"] != "ZH" or "zhlex-ls" not in r["page"]:
                continue
            p = ARFA / f"{r['number']}.md"
            if p.exists() and not re.search(r"^is_active:\s*false", p.read_text(encoding="utf-8", errors="replace"), re.M):
                continue
            out.append((r["number"], r["page"]))
    return sorted(out)


def page_info(number):
    """(repeal date or "-", PDF link or None) from the cached official page."""
    text = (PAGES / f"{safe(number)}.html").read_text(encoding="utf-8", errors="replace")
    plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))
    rep = PAGE_REPEAL.search(plain)
    link = PAGE_PDF.search(text)
    return (rep.group(1) if rep else None), (html.unescape(link.group(1)) if link else None)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/pdf"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def fetch():
    OUT.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    done = {}
    if LOG.exists():
        with open(LOG, newline="") as f:
            done = {r["number"]: r for r in csv.DictReader(f)}
    last = 0.0
    PAGES.mkdir(parents=True, exist_ok=True)
    todo = acts()
    for number, page in catalogue():
        cached = PAGES / f"{safe(number)}.html"
        if not cached.exists():
            time.sleep(max(0.0, 1.0 - (time.time() - last)))
            last = time.time()
            try:
                cached.write_bytes(get(page))
            except Exception as e:  # noqa: BLE001
                print("FAIL page", number, e, flush=True)
                done[number] = {"number": number, "url": page, "bytes": "", "sha256": "", "status": f"error: {e}"}
                continue
        rep, link = page_info(number)
        if rep != "-" or not link:
            done[number] = {"number": number, "url": page, "bytes": "", "sha256": "",
                            "status": f"repealed {rep}" if rep and rep != "-" else "no PDF on the page"}
            print(done[number]["status"], number, flush=True)
            continue
        todo.append((number, link))
    for number, url in todo:
        txt = OUT / f"{safe(number)}.txt"
        if number in done and done[number]["url"] == url and done[number]["status"] == "ok" and txt.exists():
            continue
        wait = 1.0 - (time.time() - last)
        if wait > 0:
            time.sleep(wait)
        last = time.time()
        try:
            data = get(url)
            # notes.zh.ch answers the attachment link with a page that redirects by script
            m = re.search(rb'window\.location="([^"]+\.pdf)"', data[:2000]) if not data.startswith(b"%PDF") else None
            if m:
                time.sleep(max(0.0, 1.0 - (time.time() - last)))
                last = time.time()
                data = get(urllib.parse.urljoin(url, m.group(1).decode()))
        except Exception as e:  # noqa: BLE001
            print("FAIL", number, e, flush=True)
            done[number] = {"number": number, "url": url, "bytes": "", "sha256": "", "status": f"error: {e}"}
            continue
        if not data.startswith(b"%PDF"):
            done[number] = {"number": number, "url": url, "bytes": len(data), "sha256": "", "status": "not a PDF"}
            print("NOT PDF", number, flush=True)
            continue
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "a.pdf"
            pdf.write_bytes(data)
            subprocess.run(["pdftotext", "-bbox-layout", "-enc", "UTF-8", str(pdf), str(pdf.with_suffix(".html"))], check=True)
            txt.write_text(bbox_text(pdf.with_suffix(".html").read_text(encoding="utf-8")), encoding="utf-8")
        done[number] = {"number": number, "url": url, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "status": "ok"}
        print("ok", number, len(data), flush=True)
    with open(LOG, "w", newline="") as f:
        w = csv.DictWriter(f, ["number", "url", "bytes", "sha256", "status"], lineterminator="\n")
        w.writeheader()
        for k in sorted(done):
            w.writerow(done[k])


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        for number, url in acts():
            print(number, url)
        print(len(acts()), "acts;", len(catalogue()), "catalogue acts decided by their official page")
    elif cmd == "fetch":
        fetch()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
