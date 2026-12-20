#!/usr/bin/env python3
"""Cantonal acts in force that still cite long-repealed federal law: the shared cases, checked and reviewed.

    python3 -I tools/stale_refs.py clusters        results/cantons/stale/candidates.csv
    python3 -I tools/stale_refs.py verify          results/cantons/stale/verify.csv (LexFind, 1 request/s)
    python3 -I tools/stale_refs.py build [--check] site/data/stale.json, site/data/downloads/stale_references.csv

Candidates (`clusters`): references of the federal reference check (results/cantons/fedrefs/findings.csv)
of class act_repealed, in an act whose official status is in force, to a federal act repealed at least ten
years before the snapshot; grouped by the federal act; a group is kept when citing acts of at least three
cantons share it (MIN_CANTONS). One rule, no ranking by hand.

Check (`verify`): for every citing act, LexFind's record of the act today (tools/lexfind.py; the cantons'
collections, all 26): whether a version is in force, since when the current version applies, and whether
the reference is still in LexFind's copy of the current official PDF (the cited span, compared without
spaces and punctuation; a footnote mark inside the span hides it, so a miss is looked at by hand). The
answers are kept under .cache/lexfind/stale/<date>/ and never fetched again for that date.

Review (results/cantons/stale/verdicts.csv, by hand, every reference read in context in the current
text, 2026-12-20): `confirmed` (the canton's own provision in force applies or points to the repealed
act), `shared_agreement` (the same text in an intercantonal agreement or treaty that only all parties
can change), `not_an_error` (preamble or historical description) and `our_misreading` (the reference
reader took another act for the repealed one; fixed in tools/cantonal_fedrefs.py, see CORRECTIONS.md).
A candidate without a verdict stops `build`.
"""
import csv
import collections
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "cantons" / "stale"
FINDINGS = ROOT / "results" / "cantons" / "fedrefs" / "findings.csv"
SITE = ROOT / "site" / "data"
MIN_AGE_DAYS = 3650
MIN_CANTONS = 3
VERDICTS = ("confirmed", "shared_agreement", "not_an_error", "our_misreading")
CAND_COLS = ["target_sr", "target_id", "target_title", "repeal_date", "canton", "lang", "number", "where", "span", "excerpt"]


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(path, rows, cols):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def cmd_clusters():
    rows = [r for r in read(FINDINGS) if r["class"] == "act_repealed" and r["citing_status"] == "in_force"
            and r["age_days"] and int(r["age_days"]) >= MIN_AGE_DAYS]
    by = collections.defaultdict(list)
    for r in rows:
        by[r["target_id"]].append(r)
    keep = [r for t, v in by.items() if len({x["canton"] for x in v}) >= MIN_CANTONS for r in v]
    keep.sort(key=lambda r: (r["target_sr"], r["target_id"], r["canton"], r["number"], r["lang"], r["where"], r["span"]))
    write(OUT / "candidates.csv", keep, CAND_COLS)
    acts = {(r["canton"], r["number"]) for r in keep}
    print(f"{len(keep)} references, {len(acts)} acts, {len({r['target_id'] for r in keep})} federal acts")


def norm(s):
    return re.sub(r"[\W_]+", "", s).lower()


def cmd_verify(day=None):
    import lexfind
    day = day or datetime.date.today().isoformat()
    lexfind.CACHE = ROOT / ".cache" / "lexfind" / "stale" / day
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
        found = "no_pdf" if body is None else ("no_text" if not body else ("yes" if norm(r["span"]) in body else "no"))
        out.append(dict(r, lexfind_id=lid, checked=day, in_force_today=in_force, current_since=since,
                        in_current_pdf=found, lexfind_pdf=pdf_url, official_pdf=original))
    write(OUT / "verify.csv", out, CAND_COLS + ["lexfind_id", "checked", "in_force_today", "current_since", "in_current_pdf",
                                                "lexfind_pdf", "official_pdf"])
    print(collections.Counter(r["in_current_pdf"] for r in out))


def titles():
    cov = json.loads((SITE / "coverage.json").read_text())
    out = {}
    for code, c in cov["collections"].items():
        for row in c["rows"]:
            out[(code, row[0])] = row[1]
    return out


def build():
    rows = read(OUT / "verify.csv")
    verdicts = {(v["target_sr"], v["canton"], v["number"]): v for v in read(OUT / "verdicts.csv")}
    missing = sorted({(r["target_sr"], r["canton"], r["number"]) for r in rows} - set(verdicts))
    if missing:
        raise SystemExit(f"no verdict for {len(missing)} candidates, e.g. {missing[:5]}")
    bad = [k for k, v in verdicts.items() if v["verdict"] not in VERDICTS]
    if bad:
        raise SystemExit(f"unknown verdicts: {bad[:5]}")
    names = titles()
    acts = {}
    for r in rows:
        k = (r["target_id"], r["canton"], r["number"])
        a = acts.get(k)
        if a is None:
            v = verdicts[(r["target_sr"], r["canton"], r["number"])]
            a = acts[k] = {"sr": r["target_sr"], "target": r["target_id"], "canton": r["canton"], "number": r["number"], "lang": r["lang"],
                           "title": names.get((r["canton"], r["number"]), {}),
                           "verdict": v["verdict"], "note": v["note"], "in_force_today": r["in_force_today"] == "True",
                           "current_since": r["current_since"], "checked": r["checked"],
                           "amended_after_repeal": r["current_since"] > r["repeal_date"],
                           "lexfind_pdf": r["lexfind_pdf"], "official_pdf": r["official_pdf"], "refs": []}
        a["refs"].append({"where": r["where"], "span": r["span"], "excerpt": r["excerpt"], "in_current_pdf": r["in_current_pdf"]})
    groups = collections.defaultdict(list)
    meta = {}
    for r in rows:  # one title per federal act: German if cited in German
        t = r["target_id"]
        meta[t] = (r["target_title"], r["repeal_date"], r["target_sr"]) if t not in meta or r["lang"] == "de" else meta[t]
    for (target, ct, number), a in sorted(acts.items()):
        groups[target].append(a)
    federal = []
    for target, members in groups.items():
        title, repeal, sr = meta[target]
        n = collections.Counter(a["verdict"] for a in members)
        federal.append({"sr": sr, "id": target, "title": title, "repealed": repeal, "counts": dict(n), "acts": members,
                        "cantons": sorted({a["canton"] for a in members if a["verdict"] == "confirmed"})})
    federal.sort(key=lambda g: (-len(g["cantons"]), -g["counts"].get("confirmed", 0), g["repealed"], g["sr"]))
    conf = [a for a in acts.values() if a["verdict"] == "confirmed"]
    # Counts of distinct citing acts (an act citing two repealed federal acts is one act); `pairs` per federal act.
    distinct = lambda sel: len({(a["canton"], a["number"]) for a in sel})
    total = {"pairs": len(acts), "acts": distinct(acts.values()), "references": len(rows),
             **{v: distinct([a for a in acts.values() if a["verdict"] == v]) for v in VERDICTS},
             "confirmed_cantons": len({a["canton"] for a in conf}),
             "confirmed_references": sum(len(a["refs"]) for a in conf),
             "confirmed_amended_after_repeal": distinct([a for a in conf if a["amended_after_repeal"]]),
             "checked": max(r["checked"] for r in rows), "min_age_years": MIN_AGE_DAYS // 365, "min_cantons": MIN_CANTONS}
    data = {"total": total, "federal": federal}
    csv_rows = [{"verdict": a["verdict"], "canton": a["canton"], "number": a["number"],
                 "title": next(iter(a["title"].values()), ""), "cited_sr": a["sr"], "cited_title": meta[a["target"]][0],
                 "repealed": meta[a["target"]][1], "current_version_since": a["current_since"],
                 "amended_after_repeal": a["amended_after_repeal"], "references": len(a["refs"]),
                 "example": a["refs"][0]["excerpt"], "note": a["note"], "official_pdf": a["official_pdf"] or a["lexfind_pdf"]}
                for g in federal for a in g["acts"]]
    return data, csv_rows


CSV_COLS = ["verdict", "canton", "number", "title", "cited_sr", "cited_title", "repealed", "current_version_since",
            "amended_after_repeal", "references", "example", "note", "official_pdf"]


def cmd_build(check=False):
    data, csv_rows = build()
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
    target = SITE / "stale.json"
    if check:
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            raise SystemExit("site/data/stale.json is out of date: run tools/stale_refs.py build")
        print("stale.json up to date")
        return
    target.write_text(text, encoding="utf-8")
    write(SITE / "downloads" / "stale_references.csv", csv_rows, CSV_COLS)
    print(json.dumps(data["total"]))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "clusters":
        cmd_clusters()
    elif cmd == "verify":
        cmd_verify(sys.argv[2] if len(sys.argv) > 2 else None)
    elif cmd == "build":
        cmd_build("--check" in sys.argv)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
