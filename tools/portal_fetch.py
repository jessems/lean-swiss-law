#!/usr/bin/env python3
"""Fetch the official portal record of a cantonal act (for portal confirmation only).

    python3 -I tools/portal_fetch.py <canton> <lang> <number> [...]   (triples)

GET only, generic User-Agent, at most 1 request per second, at most 200 requests in total over
the whole project (counted in .cache/portal/reqlog.txt, which also logs every robots.txt request).
Allowed hosts: the four official LexWork portals named in the source files' `url` fields. Their
robots.txt (read first, kept in .cache/portal/) disallows search endpoints only; this tool reads
`/api/<lang>/texts_of_law/<number>`, the JSON behind the public page
`/app/<lang>/texts_of_law/<number>`, whose `xhtml_tol` field is the official structured text.
Responses are cached in .cache/portal/<ct>_<number>_<lang>.json; a cached act is never refetched.
"""
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "portal"
LOG = CACHE / "reqlog.txt"
UA = "lean-swiss-law research client (max 1 req/s)"
MAX_REQUESTS = 320  # 200 for the cantonal run; +120 for the consistency precision sample (owner OK, 2026-12-11)
HOSTS = {"BE": "https://www.belex.sites.be.ch", "FR": "https://bdlf.fr.ch",
         "VS": "https://lex.vs.ch", "GR": "https://www.gr-lex.gr.ch",
         # LexWork portals of single-language cantons (consistency pilot)
         "SG": "https://www.gesetzessammlung.sg.ch", "AG": "https://gesetzessammlungen.ag.ch",
         "LU": "https://srl.lu.ch", "BS": "https://www.gesetzessammlung.bs.ch", "BL": "https://bl.clex.ch",
         "ZG": "https://bgs.zg.ch", "TG": "https://www.rechtsbuch.tg.ch", "SO": "https://bgs.so.ch",
         "GL": "https://gesetze.gl.ch", "AR": "https://ar.clex.ch"}


def used():
    return sum(1 for line in LOG.read_text().splitlines() if " GET " in line) if LOG.exists() else 0


def path(ct, number, lang):
    return CACHE / f"{ct.lower()}_{number}_{lang}.json"


def api_url(ct, lang, number):
    return f"{HOSTS[ct.upper()]}/api/{lang}/texts_of_law/{number}"


def page_url(ct, lang, number):
    return f"{HOSTS[ct.upper()]}/app/{lang}/texts_of_law/{number}"


_last = [0.0]


def fetch(ct, lang, number):
    """Return the cached or freshly fetched JSON bytes, or None when the budget is exhausted."""
    CACHE.mkdir(parents=True, exist_ok=True)
    p = path(ct, number, lang)
    if p.exists():
        return p.read_bytes()
    if used() >= MAX_REQUESTS:
        print(f"request budget of {MAX_REQUESTS} exhausted; not fetching {ct} {number} {lang}")
        return None
    wait = 1.1 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    url = api_url(ct, lang, number)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    _last[0] = time.time()
    with LOG.open("a") as f:
        f.write(f"{int(_last[0])} GET {url}\n")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
    except Exception as e:  # recorded, not retried
        with LOG.open("a") as f:
            f.write(f"{int(time.time())} ERROR {url} {e}\n")
        return None
    tmp = p.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(p)
    return data


if __name__ == "__main__":
    a = sys.argv[1:]
    for i in range(0, len(a), 3):
        d = fetch(a[i], a[i + 1], a[i + 2])
        print(a[i], a[i + 1], a[i + 2], "ok" if d else "none", len(d or b""))
    print("requests used:", used())
