#!/usr/bin/env python3
"""Cantonal citations of federal acts whose written date is not the date of the act the reader resolved.

    python3 -I tools/cited_dates.py candidates      results/cantons/cited_dates/candidates.csv
    python3 -I tools/cited_dates.py verify [date]   results/cantons/cited_dates/verify.csv (LexFind, 1 request/s)
    python3 -I tools/cited_dates.py build [--check] site/data/cited_dates.json, site/data/downloads/cited_dates.csv

Candidates (`candidates`): every reference of the federal reference check (results/cantons/fedrefs/refs.csv.gz)
in an act in force that was resolved to a federal act whose title carries a date ("vom 18. April 1999",
"du 18 avril 1999", "del 18 aprile 1999"), where the citation writes a date in the cited name or right after
it (allowing one bracket, "(KVG) vom 18. Dezember 1994"), and none of the written dates is the act's date.
For each, the federal acts of any status that carry the written date and share at least two title words
(5 letters or more) are listed as possible predecessors. One rule, no ranking by hand. The excerpt the
reference check keeps is cut at a fixed length, so a date beyond it is not seen: the list is not complete.

Check (`verify`): for every citing act, LexFind's record of the act today (tools/lexfind.py): whether a version
is in force, since when the current version applies, and whether the cited text through the written date is
still in LexFind's copy of the current official PDF (compared without spaces and punctuation; a footnote mark
inside hides it, so a miss is looked at by hand). Kept under .cache/lexfind/cited_dates/<date>/.

Review (results/cantons/cited_dates/verdicts.csv, by hand, every citation read in context):
  wrong_date     the right federal act, cited with a date that is not its date (a slip in the cantonal text)
  predecessor    the date is that of an earlier federal act, since repealed: a stale reference (the reader took the current act)
  cantonal_act   the cited act is a cantonal (or other non-federal) act of the same name; the reader took a federal act
  successor      the date is that of a later federal act; the reader took the earlier act
  not_an_error   the date is right for what is meant (a second date, a historical description)
  unclear        the date fits no federal act of that name and the act meant cannot be told
A candidate without a verdict stops `build`. successor, cantonal_act and unclear are misreadings of the reference reader,
listed so that a fix to the reader can be checked; not_an_error is a false alarm of this check. None of the four is a
finding about the cantonal text.
"""
import collections
import csv
import datetime
import gzip
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "cantons" / "cited_dates"
REFS = ROOT / "results" / "cantons" / "fedrefs" / "refs.csv.gz"
SITE = ROOT / "site" / "data"
VERDICTS = ("wrong_date", "predecessor", "successor", "cantonal_act", "not_an_error", "unclear")
MONTHS = {}
for _i, _names in enumerate([("januar", "janvier", "gennaio"), ("februar", "février", "febbraio"), ("märz", "mars", "marzo"),
                             ("april", "avril", "aprile"), ("mai", "mai", "maggio"), ("juni", "juin", "giugno"),
                             ("juli", "juillet", "luglio"), ("august", "août", "agosto"), ("september", "septembre", "settembre"),
                             ("oktober", "octobre", "ottobre"), ("november", "novembre", "novembre"),
                             ("dezember", "décembre", "dicembre")], 1):
    for _n in _names:
        MONTHS[_n] = _i
DATE = r"(?:vom|du|del|dell')\s*(\d{1,2})\.?\s*(?:°|er|º)?\s*([A-Za-zäöüéèû]+)\s+(\d{4})"
AFTER = re.compile(r"\s*(?:\([^()]{0,40}\)\s*)?,?\s*" + DATE)
CAND_COLS = ["canton", "lang", "number", "where", "class", "target_sr", "target_id", "target_title", "act_date", "cited_date",
             "cited_text", "predecessors", "span", "excerpt"]


def dates(s):
    return [(int(d), MONTHS[m.lower()], int(y)) for d, m, y in re.findall(DATE, s) if m.lower() in MONTHS]


def iso(d):
    return f"{d[2]:04d}-{d[1]:02d}-{d[0]:02d}"


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(path, rows, cols):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def words(t):
    return {w.lower() for w in re.findall(r"[^\W\d_]{5,}", re.sub(DATE, " ", t))}


def cmd_candidates():
    import cantonal_fedrefs as CF
    by_date = {}
    for lang in ("de", "fr", "it"):
        d = collections.defaultdict(list)
        for a in CF.load_federal(lang).values():
            if a.date and str(a.date[1]).lower() in MONTHS:
                d[(a.date[0], MONTHS[str(a.date[1]).lower()], a.date[2])].append(a)
        by_date[lang] = d
    out, seen = [], set()
    with gzip.open(REFS, "rt", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if not r["target_id"] or r["citing_status"] != "in_force":
                continue
            td = dates(r["target_title"])
            ex, sp = r["excerpt"], r["span"].rstrip(").,;")
            i = ex.find(sp) if sp else -1
            if not td or i < 0:
                continue
            m = AFTER.match(ex, i + len(sp))
            written = dates(sp) + ([(int(m.group(1)), MONTHS[m.group(2).lower()], int(m.group(3)))]
                                   if m and m.group(2).lower() in MONTHS else [])
            if not written or td[0] in written:
                continue
            k = (r["canton"], r["lang"], r["number"], r["where"], r["target_id"], ex)
            if k in seen:  # the same citation of several articles is one candidate
                continue
            seen.add(k)
            c = written[-1]
            tw = words(r["target_title"])
            pred = [a for a in by_date[r["lang"]].get(c, []) if len(words(a.title) & tw) >= 2]
            out.append(dict(r, act_date=iso(td[0]), cited_date=iso(c), cited_text=ex[i:m.end()] if m else sp,
                            predecessors="; ".join(f"{a.sr} {a.title} ({'in force' if a.in_force else 'no longer in force ' + a.no_longer})"
                                                   for a in pred)))
    out.sort(key=lambda r: (r["canton"], r["number"], r["lang"], r["target_sr"], r["where"]))
    write(OUT / "candidates.csv", out, CAND_COLS)
    print(f"{len(out)} citations, {len({(r['canton'], r['number']) for r in out})} acts, "
          f"{sum(1 for r in out if r['predecessors'])} with a federal act of the written date")


def norm(s):
    return re.sub(r"[\W_]+", "", s).lower()


def cmd_verify(day=None):
    import lexfind
    day = day or datetime.date.today().isoformat()
    lexfind.CACHE = ROOT / ".cache" / "lexfind" / "cited_dates" / day
    cands = read(OUT / "candidates.csv")
    ids = {}
    for ct in sorted({r["canton"] for r in cands}):
        for r in read(ROOT / "results" / "cantons" / "lexfind" / f"{ct}.csv"):
            ids.setdefault((ct, r["number"]), r["lexfind_id"])
    texts, out = {}, []
    for r in cands:
        key = (r["canton"], r["number"], r["lang"])
        if key not in texts:
            lid = ids.get(key[:2])
            rec = lexfind.versions(lid) if lid else None
            s = lexfind.summary(rec) if rec else {}
            body, pdf_url, original = None, "", ""
            if rec:
                got = lexfind.fetch_pdf(r["canton"], {"lexfind_id": lid, "number": r["number"]}, [r["lang"]])
                if got:
                    txt = subprocess.run(["pdftotext", "-layout", str(got[0][1]), "-"], capture_output=True, text=True).stdout
                    body, pdf_url, original = norm(txt), f"{lexfind.HOST}/tol/{lid}/{r['lang']}", got[0][2]
            texts[key] = (lid or "", s.get("in_force", ""), s.get("current_since", ""), body, pdf_url, original)
        lid, in_force, since, body, pdf_url, original = texts[key]
        found = "no_pdf" if body is None else ("no_text" if not body else ("yes" if norm(r["cited_text"]) in body else "no"))
        out.append(dict(r, lexfind_id=lid, checked=day, in_force_today=in_force, current_since=since,
                        in_current_pdf=found, lexfind_pdf=pdf_url, official_pdf=original))
    write(OUT / "verify.csv", out, CAND_COLS + ["lexfind_id", "checked", "in_force_today", "current_since", "in_current_pdf",
                                                "lexfind_pdf", "official_pdf"])
    print(collections.Counter(r["in_current_pdf"] for r in out))


def key(r):
    return (r["canton"], r["number"], r["lang"], r["target_sr"], r["cited_date"])


def titles():
    cov = json.loads((SITE / "coverage.json").read_text())
    return {(code, row[0]): row[1] for code, c in cov["collections"].items() for row in c["rows"]}


def build():
    rows = read(OUT / "verify.csv")
    verdicts = {key(v): v for v in read(OUT / "verdicts.csv")}
    missing = sorted({key(r) for r in rows} - set(verdicts))
    if missing:
        raise SystemExit(f"no verdict for {len(missing)} candidates, e.g. {missing[:5]}")
    bad = [k for k, v in verdicts.items() if v["verdict"] not in VERDICTS]
    if bad:
        raise SystemExit(f"unknown verdicts: {bad[:5]}")
    names = titles()
    items = []
    for r in rows:
        v = verdicts[key(r)]
        items.append({"canton": r["canton"], "number": r["number"], "lang": r["lang"], "where": r["where"],
                      "title": names.get((r["canton"], r["number"]), {}), "sr": r["target_sr"], "cited_title": r["target_title"],
                      "act_date": r["act_date"], "cited_date": r["cited_date"], "cited_text": r["cited_text"], "excerpt": r["excerpt"],
                      "verdict": v["verdict"], "note": v["note"], "in_force_today": r["in_force_today"] == "True",
                      "current_since": r["current_since"], "in_current_pdf": r["in_current_pdf"], "checked": r["checked"],
                      "official_pdf": r["official_pdf"] or r["lexfind_pdf"]})
    order = {v: i for i, v in enumerate(VERDICTS)}
    items.sort(key=lambda a: (order[a["verdict"]], a["canton"], a["number"], a["where"]))
    distinct = lambda sel: len({(a["canton"], a["number"]) for a in sel})
    wrong = [a for a in items if a["verdict"] == "wrong_date"]
    total = {"citations": len(items), "acts": distinct(items), **{v: sum(1 for a in items if a["verdict"] == v) for v in VERDICTS},
             "wrong_date_acts": distinct(wrong), "wrong_date_cantons": len({a["canton"] for a in wrong}),
             "checked": max(r["checked"] for r in rows)}
    csv_rows = [{k: a[k] for k in CSV_COLS if k in a} | {"title": next(iter(a["title"].values()), "")} for a in items]
    return {"total": total, "items": items}, csv_rows


CSV_COLS = ["verdict", "canton", "number", "title", "where", "sr", "cited_title", "act_date", "cited_date", "cited_text",
            "in_force_today", "current_since", "in_current_pdf", "note", "official_pdf"]


def cmd_build(check=False):
    data, csv_rows = build()
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
    target = SITE / "cited_dates.json"
    if check:
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            raise SystemExit("site/data/cited_dates.json is out of date: run tools/cited_dates.py build")
        print("cited_dates.json up to date")
        return
    target.write_text(text, encoding="utf-8")
    write(SITE / "downloads" / "cited_dates.csv", csv_rows, CSV_COLS)
    print(json.dumps(data["total"]))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "candidates":
        cmd_candidates()
    elif cmd == "verify":
        cmd_verify(sys.argv[2] if len(sys.argv) > 2 else None)
    elif cmd == "build":
        cmd_build("--check" in sys.argv)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
