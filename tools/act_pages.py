#!/usr/bin/env python3
"""Official status and current PDF of each act, read from the canton's own page for the act.

    python3 -I tools/act_pages.py fetch [CT ...]     GET each act's page and current PDF (cached, polite)
    python3 -I tools/act_pages.py table [CT ...]     -> results/cantons/status/<CT>.csv

For cantons whose collection is published as PDF only there is no index of acts in force to read,
but every act has an official page that states its status. One adapter per publication system:

  ZH  ZHLex page on www.zh.ch (robots.txt allows): "Aufhebungsdatum" is "-" for an act in force,
      else the repeal date; the version list marks the current version "(aktuell)". The current
      version's PDF link (www.notes.zh.ch, no robots.txt; the attachment link answers with a page
      that redirects to the PDF by script, which is followed) is fetched too.
  JU  RSJU page on rsju.jura.ch (robots.txt allows): the version selector's selected entry is
      "Texte en vigueur actuellement" for an act in force; otherwise it names the window
      ("Version en vigueur du … au …") and the end of that window is the repeal date. The page's
      own download link is the current PDF.

The act list is the coverage catalogue (data/coverage/coverage_catalogues.csv.gz): every act the
canton's register lists, with its page. Pages are cached in .cache/official/raw/<ct>/pages/, PDFs in
.cache/official/pdf/<ct>/<lang>/<number>.pdf (kept, so the layout reader tools/pdf_layout.py can
re-read them; URL, size and SHA-256 in results/cantons/pdf/<CT>.csv).

Requests: GET only, generic User-Agent, robots.txt read first and obeyed, at most 1 request per
second per host (cantons in parallel), every request logged in .cache/official/reqlog.txt.
Outputs are deterministic and use the columns of tools/cantonal_status.py.
"""
import argparse
import csv
import gzip
import hashlib
import html
import re
import threading
import time
import urllib.parse
import urllib.request
import urllib.robotparser
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OFF = ROOT / ".cache" / "official"
PDF = OFF / "pdf"
CATALOGUE = ROOT / "data" / "coverage" / "coverage_catalogues.csv.gz"
STATUS = ROOT / "results" / "cantons" / "status"
PDFLOG = ROOT / "results" / "cantons" / "pdf"
UA = "lean-swiss-law research client (max 1 req/s)"
STATUS_COLS = ["number", "official_status", "abrogation_date", "source", "page", "rendering_flag",
               "rendering_repealed_date", "title", "note"]
PDF_COLS = ["number", "lang", "page", "url", "bytes", "sha256"]
LANG = {"ZH": "de", "JU": "fr"}
_lock = threading.Lock()
_last = {}
_robots = {}


def log(line):
    with _lock, open(OFF / "reqlog.txt", "a") as f:
        f.write(line + "\n")


def raw_get(url, accept):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read()


def robots_ok(url):
    host = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(url))
    if host not in _robots:
        p = OFF / "robots" / (urllib.parse.urlsplit(url).netloc + ".txt")
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            try:
                p.write_bytes(raw_get(host + "/robots.txt", "text/plain"))
                log(f"{int(time.time())} GET {host}/robots.txt ok")
            except Exception as e:  # noqa: BLE001 - no robots.txt: everything allowed
                p.write_text("")
                log(f"{int(time.time())} GET {host}/robots.txt error {e}")
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(p.read_text(errors="replace").splitlines())
        _robots[host] = rp
    return _robots[host].can_fetch(UA, url)


def get(url, accept="*/*"):
    """GET with robots.txt, 1 request per second per host and the request log; None on error."""
    if not robots_ok(url):
        log(f"{int(time.time())} SKIP {url} robots.txt")
        return None
    host = urllib.parse.urlsplit(url).netloc
    with _lock:
        wait = 1.05 - (time.time() - _last.get(host, 0.0))
    if wait > 0:
        time.sleep(wait)
    with _lock:
        _last[host] = time.time()
    try:
        data, status = raw_get(url, accept), "ok"
    except Exception as e:  # noqa: BLE001 - logged; the caller records the failure
        data, status = None, f"error {e}"
    log(f"{int(time.time())} GET {url} {status}")
    return data


def safe(number):
    return re.sub(r"[^A-Za-z0-9._-]", "_", number)


def page_path(ct, number, suffix=""):
    return OFF / "raw" / ct.lower() / "pages" / f"{safe(number)}{suffix}.html"


def cached_page(ct, number, url, suffix=""):
    p = page_path(ct, number, suffix)
    if p.exists():
        return p.read_text(encoding="utf-8", errors="replace")
    data = get(url, "text/html")
    if data is None:
        return None
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return data.decode("utf-8", errors="replace")


def catalogue(ct):
    with gzip.open(CATALOGUE, "rt", newline="", encoding="utf8") as f:
        return sorted((r["number"], r["page"], r["title"]) for r in csv.DictReader(f) if r["canton"] == ct)


def plain(s):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s))).strip()


def iso(dmy):
    m = re.fullmatch(r"(\d\d)\.(\d\d)\.(\d{4})", dmy or "")
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else ""


# ---------------------------------------------------------------------------------------------- ZH

ZH_REPEAL = re.compile(r"Aufhebungsdatum\s+(\S+)")
ZH_PDF = re.compile(r'href="(https://www\.notes\.zh\.ch/appl/zhlex_r\.nsf/OpenAttachment[^"]+?\.pdf)"')
ZH_VERSION = re.compile(r'(?s)<a[^>]+href="([^"]*/zhlex-ls/erlass-[^"]*\.html)"[^>]*>(.*?)</a>')


def zh_read(page_html):
    """{status, date, current: url of the current version's page or None, pdf: link or None}."""
    rep = ZH_REPEAL.search(plain(page_html))
    current = None
    for href, label in ZH_VERSION.findall(page_html):
        if "(aktuell)" in plain(label):
            current = urllib.parse.urljoin("https://www.zh.ch/", html.unescape(href))
            break
    pdf = ZH_PDF.search(page_html)
    return {"repeal": rep.group(1) if rep else None, "current": current,
            "pdf": html.unescape(pdf.group(1)) if pdf else None}


def zh_pdf(url):
    data = get(url, "application/pdf")
    if data and not data.startswith(b"%PDF"):
        # notes.zh.ch answers the attachment link with a page that redirects by script
        m = re.search(rb'window\.location="([^"]+\.pdf)"', data[:4000])
        data = get(urllib.parse.urljoin(url, m.group(1).decode()), "application/pdf") if m else None
    return data if data and data.startswith(b"%PDF") else None


def zh_act(number, page, title):
    text = cached_page("ZH", number, page)
    if text is None:
        return {"status": "error", "note": "page not fetched"}, None
    info = zh_read(text)
    if info["repeal"] is None:
        return {"status": "unknown", "note": "no Aufhebungsdatum on the page"}, None
    if info["repeal"] != "-":
        return {"status": "abrogated", "date": iso(info["repeal"]), "note": f"Aufhebungsdatum {info['repeal']}"}, None
    cur_page = page
    if info["current"] and info["current"].rstrip("/") != page.rstrip("/"):
        cur = cached_page("ZH", number, info["current"], ".current")
        if cur is not None:
            info = zh_read(cur) | {"repeal": info["repeal"]}
            cur_page = info.get("current") or cur_page
    return {"status": "in_force", "note": "Aufhebungsdatum -"}, (info["pdf"], cur_page)


# ---------------------------------------------------------------------------------------------- JU

JU_SELECTED = re.compile(r'<option selected="selected" value="(\d+)">([^<]*)</option>')
JU_WINDOW = re.compile(r"du (\d\d\.\d\d\.\d{4}) au (\d\d\.\d\d\.\d{4})")


def ju_act(number, page, title):
    text = cached_page("JU", number, page)
    if text is None:
        return {"status": "error", "note": "page not fetched"}, None
    versions = re.search(r'(?s)<select name="lstVersions".*?</select>', text)
    sel = JU_SELECTED.search(versions.group(0)) if versions else None
    label = html.unescape(sel.group(2)).strip() if sel else ""
    doc = urllib.parse.parse_qs(urllib.parse.urlsplit(page).query).get("id", [""])[0]
    link = re.search(r'href="(/fr/viewdocument\.html\?idn=\d+&(?:amp;)?id=' + re.escape(doc) + r'&(?:amp;)?v=\d+&(?:amp;)?Download=1)"', text)
    if label == "Texte en vigueur actuellement":
        url = urllib.parse.urljoin(page, html.unescape(link.group(1))) if link else None
        return {"status": "in_force", "note": f"version selector: {label}"}, (url, page)
    w = JU_WINDOW.search(label)
    if w:
        return {"status": "abrogated", "date": iso(w.group(2)), "note": f"version selector: {label}"}, None
    return {"status": "unknown", "note": f"version selector: {label or 'absent'}"}, None


ADAPTERS = {"ZH": zh_act, "JU": ju_act}
SOURCE = {"ZH": "zh-page", "JU": "ju-page"}


def pdf_file(ct, number):
    return PDF / ct.lower() / LANG[ct] / f"{safe(number)}.pdf"


def results_path(ct):
    return OFF / "raw" / ct.lower() / "pages" / "_results.csv"


def run_canton(ct):
    rows = {}
    rp = results_path(ct)
    if rp.exists():
        with open(rp, newline="", encoding="utf-8") as f:
            rows = {r["number"]: r for r in csv.DictReader(f)}
    todo = catalogue(ct)
    print(ct, len(todo), "acts in the catalogue", flush=True)
    for i, (number, page, title) in enumerate(todo, 1):
        st, pdf = ADAPTERS[ct](number, page, title)
        row = {"number": number, "page": page, "title": title, "status": st["status"],
               "date": st.get("date", ""), "note": st.get("note", ""), "pdf_url": "", "pdf_page": "",
               "bytes": "", "sha256": ""}
        if pdf and pdf[0]:
            path = pdf_file(ct, number)
            data = path.read_bytes() if path.exists() else (zh_pdf(pdf[0]) if ct == "ZH" else get(pdf[0], "application/pdf"))
            if data and data.startswith(b"%PDF"):
                if not path.exists():
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                row.update(pdf_url=pdf[0], pdf_page=pdf[1], bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        rows[number] = row
        if i % 50 == 0:
            print(ct, i, "/", len(todo), dict(Counter(r["status"] for r in rows.values())), flush=True)
            write_results(ct, rows)
    write_results(ct, rows)
    print(ct, "done", dict(Counter(r["status"] for r in rows.values())), flush=True)


def write_results(ct, rows):
    rp = results_path(ct)
    rp.parent.mkdir(parents=True, exist_ok=True)
    with open(rp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["number", "page", "title", "status", "date", "note", "pdf_url", "pdf_page", "bytes", "sha256"],
                           lineterminator="\n")
        w.writeheader()
        w.writerows(rows[k] for k in sorted(rows))


def cmd_fetch(args):
    threads = [threading.Thread(target=run_canton, args=(ct.upper(),)) for ct in (args.canton or sorted(ADAPTERS))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


def cmd_table(args):
    STATUS.mkdir(parents=True, exist_ok=True)
    PDFLOG.mkdir(parents=True, exist_ok=True)
    for ct in [c.upper() for c in (args.canton or sorted(ADAPTERS))]:
        with open(results_path(ct), newline="", encoding="utf-8") as f:
            rows = sorted(csv.DictReader(f), key=lambda r: r["number"])
        with open(STATUS / f"{ct}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, STATUS_COLS, lineterminator="\n")
            w.writeheader()
            for r in rows:
                w.writerow({"number": r["number"], "official_status": r["status"], "abrogation_date": r["date"],
                            "source": SOURCE[ct], "page": r["page"], "rendering_flag": "", "rendering_repealed_date": "",
                            "title": r["title"], "note": r["note"]})
        with open(PDFLOG / f"{ct}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, PDF_COLS, lineterminator="\n")
            w.writeheader()
            for r in rows:
                if r["sha256"]:
                    w.writerow({"number": r["number"], "lang": LANG[ct], "page": r["pdf_page"], "url": r["pdf_url"],
                                "bytes": r["bytes"], "sha256": r["sha256"]})
        print(ct, dict(Counter(r["status"] for r in rows)), sum(1 for r in rows if r["sha256"]), "PDFs")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("fetch", "table"):
        s = sub.add_parser(c)
        s.add_argument("canton", nargs="*")
    args = ap.parse_args()
    {"fetch": cmd_fetch, "table": cmd_table}[args.cmd](args)


if __name__ == "__main__":
    main()
