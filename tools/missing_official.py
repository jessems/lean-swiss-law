#!/usr/bin/env python3
"""Official texts of acts the arfa snapshot lacks (text-only layer).

    python3 -I tools/missing_official.py fetch    GET each act's official page or file (cached)
    python3 -I tools/missing_official.py list     print the acts without fetching

Catalogue-only acts in Jura, Neuchâtel, Geneva and Vaud are listed in the coverage catalogue (data/coverage/coverage_catalogues.csv.gz, from the
second reader's index) but have no benjamin-arfa/swiss-law file, or one marked `is_active: false`,
and are not in the numbering check. The official site decides whether each is read:

  JU  rsju.jura.ch page (robots.txt allows): read only when it says "Texte en vigueur actuellement";
      its PDF (the page's own download link) is converted with `pdftotext -layout` to
      .cache/official/raw/ju/fr/<number>.txt (source `ju-pdf`, Jura's side-heading layout).
  NE  rsn.ne.ch/DATA/... page (robots.txt allows /DATA/): .cache/official/raw/ne/fr/<number>.htm
      (source `ne-html`, the same publication software as Geneva's).
  GE  silgeneve.ch page, 5 s apart (robots.txt crawl delay): .cache/official/raw/ge/fr/<number>.htm
      (source `ge-html`).
  VD  BLV API: the current version, read only when its status is in force (EN_VIGUEUR), as in
      tools/official_reader.py: .cache/official/raw/vd/fr/<number>.html (source `vd-akn`).

Acts that a LexWork canton's official index lists in force while the snapshot has no file for them
(results/cantons/status/<CT>.csv: official_status in_force, rendering_flag not_in_rendering) and
that are not in the numbering check are read through the portal's API (/api/<lang>/texts_of_law/
<number>; robots.txt only excludes quick_search): .cache/official/raw/<ct>/<lang>/<number>.json
(source `lexwork`, the reader of the numbering check); an act published there as PDF only is read
from that PDF (`pdftotext -layout`, .cache/official/raw/<ct>/<lang>/<number>.txt, source `lexwork-pdf`).

GET only, generic User-Agent, at most 1 request per second per host. The URL, size and SHA-256 of
each file read are recorded in results/cantons/textonly/missing_official.csv; PDFs are not kept.
"""
import csv
import gzip
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARFA = ROOT / ".cache" / "swiss-law-arfa" / "ch"
OFF = ROOT / ".cache" / "official" / "raw"
CATALOGUE = ROOT / "data" / "coverage" / "coverage_catalogues.csv.gz"
NUMBERING = ROOT / "results" / "cantons" / "consistency" / "acts.csv"
LOG = ROOT / "results" / "cantons" / "textonly" / "missing_official.csv"
UA = "lean-swiss-law research client (max 1 req/s)"
VD_BASE = "https://prestations.vd.ch/pub/blv-publication/"
STATUS = ROOT / "results" / "cantons" / "status"
SOURCE = {"JU": "ju-pdf", "NE": "ne-html", "GE": "ge-html", "VD": "vd-akn"}
SUFFIX = {"JU": ".txt", "NE": ".htm", "GE": ".htm", "VD": ".html"}
DELAY = {"GE": 5.1}
COLS = ["canton", "lang", "number", "source", "url", "bytes", "sha256", "status"]
_last = {}


def safe(number):
    return re.sub(r"[^A-Za-z0-9._-]", "_", number)


def raw_path(ct, lang, number, source):
    return OFF / ct.lower() / lang / (safe(number) + {"lexwork": ".json", "lexwork-pdf": ".txt"}.get(source, SUFFIX.get(ct, "")))


def acts():
    """[(canton, lang, number, source, official page)] for the acts described above."""
    with open(NUMBERING, newline="") as f:
        numbering = {(r["canton"], r["lang"], r["number"]) for r in csv.DictReader(f)}
    out = []
    with gzip.open(CATALOGUE, "rt", newline="", encoding="utf8") as f:
        for r in csv.DictReader(f):
            ct = r["canton"]
            if ct not in SOURCE or (ct, r["language"], r["number"]) in numbering:
                continue
            p = ARFA / ct.lower() / r["language"] / f"{r['number']}.md"
            if p.exists() and not re.search(r"^is_active:\s*false", p.read_text(encoding="utf-8", errors="replace"), re.M):
                continue
            out.append((ct, r["language"], r["number"], SOURCE[ct], r["page"]))
    for f in sorted(STATUS.glob("*.csv")):
        with open(f, newline="") as fh:
            for r in csv.DictReader(fh):
                m = re.match(r"(https://[^/]+)/app/(de|fr|it)/texts_of_law/", r["page"])
                if (r["source"] != "lexwork" or r["official_status"] != "in_force"
                        or r["rendering_flag"] != "not_in_rendering" or not m):
                    continue
                if any((f.stem, lang, r["number"]) in numbering for lang in ("de", "fr", "it")):
                    continue
                out.append((f.stem, m.group(2), r["number"], "lexwork", r["page"]))
    return sorted(out)


def get(url, accept="*/*"):
    host = urllib.parse.urlsplit(url).netloc
    wait = DELAY.get(host_canton(host), 1.05) - (time.time() - _last.get(host, 0.0))
    if wait > 0:
        time.sleep(wait)
    _last[host] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def host_canton(host):
    return "GE" if host.endswith("silgeneve.ch") else ""


def fetch_ju(number, page):
    html = get(page, "text/html").decode("utf-8", errors="replace")
    if "Texte en vigueur actuellement" not in html:
        return None, page, "not marked in force"
    doc = urllib.parse.parse_qs(urllib.parse.urlsplit(page).query).get("id", [""])[0]
    link = re.search(r'href="(/fr/viewdocument\.html\?idn=\d+&(?:amp;)?id=' + re.escape(doc) + r'&(?:amp;)?download=1)"', html)
    if not link:
        return None, page, "no PDF link"
    url = urllib.parse.urljoin(page, link.group(1).replace("&amp;", "&"))
    data = get(url, "application/pdf")
    if not data.startswith(b"%PDF"):
        return None, url, "not a PDF"
    return (data, pdf_text(data)), url, "ok"


def pdf_text(data):
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / "a.pdf"
        pdf.write_bytes(data)
        subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), str(pdf.with_suffix(".txt"))], check=True)
        return pdf.with_suffix(".txt").read_bytes()


def fetch_vd(number, page):
    m = re.search(r"/actes/consolide/([^?]+)\?id=([0-9a-f-]+)", page)
    if not m:
        return None, page, "no act id"
    versions = json.loads(get(f"{VD_BASE}api/actes/CONSOLIDE?id={m.group(2)}&cote={urllib.parse.quote(m.group(1))}", "application/json") or b"[]")
    cur = next((x for x in versions if x.get("versionType") == "ACTUELLE"), versions[-1] if versions else None)
    if not cur or cur.get("statut") not in (None, "EN_VIGUEUR"):
        return None, page, f"status {cur.get('statut') if cur else 'none'}"
    url = f"{VD_BASE}api/actes/{cur['htmlId']}/html"
    data = get(url, "text/html")
    return (data, data), url, "ok"


def fetch_lexwork(number, page):
    m = re.match(r"(https://[^/]+)/app/(de|fr|it)/texts_of_law/", page)
    url = f"{m.group(1)}/api/{m.group(2)}/texts_of_law/{urllib.parse.quote(number)}"
    data = get(url, "application/json")
    tol = json.loads(data).get("text_of_law") or {}
    if tol.get("abrogated"):
        return None, url, "abrogated"
    sv = tol.get("selected_version") or {}
    if sv.get("xhtml_tol"):
        return (data, data), url, "ok"
    pdf = sv.get("pdf_link_tol")
    if not pdf or pdf == "None":  # published without text or PDF
        return None, url, "no text"
    raw = get(pdf, "application/pdf")
    if not raw.startswith(b"%PDF"):
        return None, pdf, "not a PDF"
    return (raw, pdf_text(raw)), pdf, "pdf"


def fetch_page(number, page):
    data = get(page, "text/html")
    return (data, data), page, "ok"


def fetch():
    done = {}
    if LOG.exists():
        with open(LOG, newline="") as f:
            done = {(r["canton"], r.get("lang") or "fr", r["number"]): {"lang": "fr", **r} for r in csv.DictReader(f)}
    for ct, lang, number, source, page in acts():
        p = raw_path(ct, lang, number, source)
        prev = done.get((ct, lang, number), {})
        if prev.get("status") == "ok" and raw_path(ct, lang, number, prev["source"]).exists():
            continue
        if prev.get("status") and prev["status"] != "ok" and not prev["status"].startswith("error"):
            continue  # the official site already said repealed, not in force or no text
        fetcher = fetch_lexwork if source == "lexwork" else {"JU": fetch_ju, "VD": fetch_vd}.get(ct, fetch_page)
        try:
            res, url, status = fetcher(number, page)
        except Exception as e:  # noqa: BLE001 - recorded, not retried
            res, url, status = None, page, f"error: {e}"
        if status == "pdf":  # a LexWork act published as PDF only
            source, status = "lexwork-pdf", "ok"
            p = raw_path(ct, lang, number, source)
        row = {"canton": ct, "lang": lang, "number": number, "source": source, "url": url, "bytes": "", "sha256": "", "status": status}
        if res:
            original, text = res
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(text)
            row.update(bytes=len(original), sha256=hashlib.sha256(original).hexdigest())
        done[ct, lang, number] = row
        print(status, ct, lang, number, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "w", newline="") as f:
        w = csv.DictWriter(f, COLS, lineterminator="\n")
        w.writeheader()
        for k in sorted(done):
            w.writerow(done[k])


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        for a in acts():
            print(*a)
        print(len(acts()), "acts")
    elif cmd == "fetch":
        fetch()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
