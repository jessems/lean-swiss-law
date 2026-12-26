#!/usr/bin/env python3
"""Titles, short titles and dates of every federal act in the Fedlex index (in force or not).

    python3 -I tools/fedlex_meta.py     -> .cache/index/abstracts_meta.csv (cached; never refetched)

The federal index (.cache/index/abstracts.csv, tools/fetch.py) has the act, its SR number, status
and entry into force, but no titles and no repeal date. The cantonal reference checks need both,
also for acts no longer in force: to recognise "Art. 5 KUVG" or "Bundesgesetz vom 13. Juni 1911
über die Kranken- und Unfallversicherung" as a federal act that is repealed, and since when.
Same SPARQL endpoint and request rules as tools/fetch.py (GET, 1 request per second); the
existing index files are not touched, so the federal results do not change.

Two bulk queries (titles; dates), each split into 11 requests by the last character of the act
URI, each answer kept in .cache/index/meta_pages/ so an interrupted run resumes. One title per act and language (the one
with a short title, else the first in order).
A third query reads the acts that have no SR number on the act itself (`abstracts_nosr.csv`; e.g. the
Data Protection Act of 2020, eli/cc/2022/491): their language versions often carry it.
Columns: abs, sr, lang (de/fr/it), title, short, date_document, date_no_longer_in_force.
"""
import csv
import io
import sys
import time
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from corpus import swisslaw  # noqa: E402  (git submodule vendor/swiss-law-corpus)

ROOT = Path(__file__).resolve().parent.parent
IDX = ROOT / ".cache" / "index"
OUT = IDX / "abstracts_meta.csv"
EP = "https://fedlex.data.admin.ch/sparqlendpoint"
UA = "lean-swiss-law research client (max 1 req/s)"
LANG = {"DEU": "de", "FRA": "fr", "ITA": "it"}


def sparql(q):
    """One SELECT through the corpus's polite client (swiss-law-corpus: swisslaw.net)."""
    body = swisslaw.net.get(EP + "?" + urllib.parse.urlencode({"query": q}), accept="text/csv", tries=5, timeout=180)
    if body is None:
        raise SystemExit("sparql failed")
    return list(csv.DictReader(io.StringIO(body.decode("utf-8"))))


PARTS = "0123456789a"  # last character of the act URI (digits, or the "a" of "_fga")


def part_query(name, body):
    """All rows of a SELECT, one request per partition (last character of ?abs; Virtuoso refuses large
    sorted offsets), each answer cached in .cache/index/meta_pages/."""
    rows = []
    for ch in PARTS:
        part = IDX / "meta_pages" / f"{name}_{ch}.csv"
        if part.exists():
            got = list(csv.DictReader(open(part, newline="")))
        else:
            q = f"PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>\n{body.replace('#FILTER', f'FILTER(STRENDS(STR(?abs), \"{ch}\"))')}"
            got = sparql(q)
            part.parent.mkdir(parents=True, exist_ok=True)
            cols = list(got[0].keys()) if got else ["abs"]
            with open(part, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
                w.writeheader()
                w.writerows(got)
            time.sleep(1.05)
        rows += got
        print(f"{name} {ch}: {len(got)} rows", flush=True)
    return rows


def main():
    if OUT.exists():
        print("cached:", OUT)
        return
    sr_of = {r["abs"]: r["sr"] for r in csv.DictReader(open(IDX / "abstracts.csv"))}
    titles = part_query("titles", """SELECT DISTINCT ?abs ?lang ?title ?short WHERE {
  ?abs a jolux:ConsolidationAbstract ; jolux:historicalLegalId ?sr ; jolux:isRealizedBy ?e .
  ?e jolux:language ?lang ; jolux:title ?title . OPTIONAL { ?e jolux:titleShort ?short } #FILTER }""")
    dates = part_query("dates", """SELECT DISTINCT ?abs ?dd ?dn WHERE {
  ?abs a jolux:ConsolidationAbstract ; jolux:historicalLegalId ?sr .
  OPTIONAL { ?abs jolux:dateDocument ?dd } OPTIONAL { ?abs jolux:dateNoLongerInForce ?dn } #FILTER }""")
    nosr = part_query("nosr", """SELECT DISTINCT ?abs ?lang ?title ?short ?esr ?dd ?dn WHERE {
  ?abs a jolux:ConsolidationAbstract ; jolux:isRealizedBy ?e . FILTER NOT EXISTS { ?abs jolux:historicalLegalId ?x }
  ?e jolux:language ?lang ; jolux:title ?title . OPTIONAL { ?e jolux:titleShort ?short } OPTIONAL { ?e jolux:historicalLegalId ?esr }
  OPTIONAL { ?abs jolux:dateDocument ?dd } OPTIONAL { ?abs jolux:dateNoLongerInForce ?dn } #FILTER }""")
    nosr_ids = {r["abs"] for r in csv.DictReader(open(IDX / "abstracts_nosr.csv"))}
    for r in nosr:  # acts without an SR number on the act: the number given on the language version, if any
        if r["abs"] in nosr_ids and r["abs"] not in sr_of and r.get("esr"):
            sr_of[r["abs"]] = r["esr"]
    for r in nosr:
        if r["abs"] in sr_of and r["abs"] in nosr_ids:
            titles.append(r)
            dates.append({"abs": r["abs"], "dd": r.get("dd", ""), "dn": r.get("dn", "")})
    dd, dn = {}, {}
    for r in dates:
        if r.get("dd"):
            dd[r["abs"]] = min(dd.get(r["abs"], r["dd"]), r["dd"])
        if r.get("dn"):
            dn[r["abs"]] = max(dn.get(r["abs"], r["dn"]), r["dn"])
    rows = {}
    for r in titles:
        lg = LANG.get((r.get("lang") or "")[-3:])
        if lg is None or r["abs"] not in sr_of:
            continue
        key = (r["abs"], lg)
        t = " ".join((r.get("title") or "").split())
        sh = " ".join((r.get("short") or "").split())
        prev = rows.get(key)
        if prev is None or (sh and not prev[1]) or (bool(sh) == bool(prev[1]) and (t, sh) < prev):
            rows[key] = (t, sh)
    out = sorted((a, sr_of[a], lg, t, sh, dd.get(a, ""), dn.get(a, "")) for (a, lg), (t, sh) in rows.items())
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["abs", "sr", "lang", "title", "short", "date_document", "date_no_longer_in_force"])
    w.writerows(out)
    tmp = OUT.with_suffix(".part")
    tmp.write_text(buf.getvalue())
    tmp.replace(OUT)
    print("wrote", OUT, len(out))


if __name__ == "__main__":
    main()
