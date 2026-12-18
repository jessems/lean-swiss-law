#!/usr/bin/env python3
"""Guard: the text-check results agree with the claims the kernel checked (no network, no cache).

    python3 -I tools/check_textchecks.py

Checks:
  1. ChLaw/Dates/C/*.lean: theorem counts match results/cantons/dates/summary.json (the text-only
     layer, T_*.lean, matches results/cantons/textonly/dates_{summary.json, findings.csv}),
     results/dates_federal/summary.json, and results/cantons/textchecks.json; every claimed
     impossible date matches results/cantons/dates/findings.csv and results/dates_federal/findings.csv.
  2. ChLaw/Refs/C/[A-Z][A-Z]_*.lean: theorem counts match results/cantons/textchecks.json;
     every refReport claim (bad tuples + ok count) matches deduplicated resolved rows of
     results/cantons/fedrefs/refs.csv.gz (status != 6 vs status == 6). The text-only layer,
     ChLaw/Refs/C/T_*.lean, matches results/cantons/textonly/fedrefs_{refs.csv.gz, summary.json}.
  3. ChLaw/Refs/C/CR_*.lean and ChLaw/Refs/Cantons/*.lean: theorem counts match
     results/cantons/textchecks.json; every linkReport claim (bad tuples + ok count) matches
     deduplicated resolved rows of results/cantons/canrefs/refs.csv.gz (status != 3 vs status == 3). The
     text-only layer, ChLaw/Refs/C/CRT_*.lean, matches results/cantons/textonly/canrefs_{refs.csv.gz, summary.json}.
  4. Precision rule: no class in fedrefs or canrefs is marked published_as == "findings" below
     90.0% precision or with population < 10.
"""
import csv
import gzip
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from leanlit import lex, parse_value  # noqa: E402

DATE_TH = re.compile(r"^theorem (\S+)_ok : invalid D\.(\S+)\.\1 = (\[.*\]) := by decide \+kernel$")
FED_TH = re.compile(r"^theorem (\S+)_ok : refReport Index\.ix D\.(\S+)\.\1 = (\(\[.*\], \d+\)) := by decide \+kernel$")
CAN_TH = re.compile(r"^theorem (\S+)_ok : linkReport Cantons\.IX_(\w+)\.ix D\.(\S+)\.\1 = (\(\[.*\], \d+\)) := by decide \+kernel$")


def parse_rhs(expr):
    toks = list(lex(expr))
    val, end = parse_value(toks)
    if end != len(toks):
        raise ValueError(f"trailing tokens in {expr[:80]!r}")
    return val


def tup(v, n):
    if not (isinstance(v, tuple) and v[0] == "tuple" and len(v[1]) == n):
        raise ValueError(f"expected {n}-tuple, got {v!r:.80}")
    return v[1]


def check_dates(tc, bad):
    cant_th, fed_th, text_th = 0, 0, 0
    cant_claims, fed_claims, text_claims = Counter(), Counter(), Counter()
    for p in sorted((ROOT / "ChLaw" / "Dates" / "C").glob("*.lean")):
        stem = p.stem
        is_fed = stem.startswith("Fed_")
        is_text = stem.startswith("T_")
        if is_fed:
            lang = stem.split("_")[1]
        else:
            ct, lang = stem.removeprefix("T_").split("_", 1)
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.startswith("theorem "):
                continue
            m = DATE_TH.match(line)
            if not m:
                bad.append(f"{p.name}: unexpected theorem line: {line[:100]}")
                continue
            if m.group(2) != stem:
                bad.append(f"{p.name}: theorem references D.{m.group(2)} instead of D.{stem}")
            items = parse_rhs(m.group(3))
            if is_fed:
                fed_th += 1
            elif is_text:
                text_th += 1
            else:
                cant_th += 1
            for item in items:
                where, _ctx, d, mo, y = tup(item, 5)
                if is_fed:
                    fed_claims[(lang, where, int(d), int(mo), int(y))] += 1
                elif is_text:
                    text_claims[(ct, lang, where, int(d), int(mo), int(y))] += 1
                else:
                    cant_claims[(ct, lang, where, int(d), int(mo), int(y))] += 1

    ds = json.loads((ROOT / "results" / "cantons" / "dates" / "summary.json").read_text(encoding="utf-8"))
    fds = json.loads((ROOT / "results" / "dates_federal" / "summary.json").read_text(encoding="utf-8"))
    if cant_th != ds["theorems"]:
        bad.append(f"dates cantonal theorems {cant_th} != summary {ds['theorems']}")
    if fed_th != fds["theorems"]:
        bad.append(f"dates federal theorems {fed_th} != summary {fds['theorems']}")
    if cant_th + fed_th != tc["lean"]["dates"]:
        bad.append(f"dates total theorems {cant_th + fed_th} != textchecks.json {tc['lean']['dates']}")

    cant_csv = Counter()
    for r in csv.DictReader(open(ROOT / "results" / "cantons" / "dates" / "findings.csv", encoding="utf-8")):
        cant_csv[(r["canton"], r["lang"], r["where"], int(r["day"]), int(r["month"]), int(r["year"]))] += 1
    if cant_claims != cant_csv:
        bad.append(f"dates cantonal claims {cant_claims} != findings.csv {cant_csv}")

    # text-only layer (PDF text, modules T_<CT>_<lang>): its own summary and findings
    tdir = ROOT / "results" / "cantons" / "textonly"
    if text_th or (tdir / "dates_summary.json").exists():
        tds = json.loads((tdir / "dates_summary.json").read_text(encoding="utf-8"))
        if text_th != tds["theorems"]:
            bad.append(f"dates text-only theorems {text_th} != summary {tds['theorems']}")
        text_csv = Counter()
        for r in csv.DictReader(open(tdir / "dates_findings.csv", encoding="utf-8")):
            text_csv[(r["canton"], r["lang"], r["where"], int(r["day"]), int(r["month"]), int(r["year"]))] += 1
        if text_claims != text_csv:
            bad.append(f"dates text-only claims {text_claims} != dates_findings.csv {text_csv}")

    fed_csv = Counter()
    for r in csv.DictReader(open(ROOT / "results" / "dates_federal" / "findings.csv", encoding="utf-8")):
        fed_csv[(r["lang"], r["where"], int(r["day"]), int(r["month"]), int(r["year"]))] += 1
    if fed_claims != fed_csv:
        bad.append(f"dates federal claims {fed_claims} != findings.csv {fed_csv}")
    return cant_th + fed_th, sum(cant_claims.values()), sum(fed_claims.values())


def fedrefs_claims(pattern, refs_csv, label, bad):
    """(theorems, claims, ok) of the modules matching `pattern`, compared with `refs_csv`."""
    n_th = 0
    ok_total = 0
    claims = Counter()
    for p in sorted((ROOT / "ChLaw" / "Refs" / "C").glob(pattern)):
        ct, lang = p.stem.removeprefix("T_").split("_", 1)
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.startswith("theorem "):
                continue
            n_th += 1
            if "_keys :" in line:
                continue
            m = FED_TH.match(line)
            if not m:
                bad.append(f"{p.name}: unexpected theorem line: {line[:100]}")
                continue
            items, ok_n = tup(parse_rhs(m.group(3)), 2)
            ok_total += int(ok_n)
            for item in items:
                st, site, tid, eid = tup(item, 4)
                claims[(ct, lang, int(st), site, tid, eid)] += 1

    csv_claims = Counter()
    csv_ok = 0
    seen = set()
    with gzip.open(refs_csv, "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["status"] == "":
                continue
            k = (r["canton"], r["lang"], r["number"], r["where"], r["target_id"], r["target_eid"])
            if k in seen:
                continue
            seen.add(k)
            st = int(r["status"])
            if st == 6:
                csv_ok += 1
            else:
                csv_claims[(r["canton"], r["lang"], st, r["where"], r["target_id"], r["target_eid"])] += 1

    if ok_total != csv_ok:
        bad.append(f"{label} ok count {ok_total} != dedup CSV {csv_ok}")
    if claims != csv_claims:
        bad.append(f"{label} bad claims {sum(claims.values())} != dedup CSV {sum(csv_claims.values())}; "
                   f"only_lean={list((claims - csv_claims).items())[:2]}, only_csv={list((csv_claims - claims).items())[:2]}")
    return n_th, claims, ok_total


def check_fedrefs(tc, bad):
    n_th, claims, ok_total = fedrefs_claims("[A-Z][A-Z]_[a-z][a-z].lean", ROOT / "results" / "cantons" / "fedrefs" / "refs.csv.gz",
                                            "fedrefs", bad)
    if n_th != tc["lean"]["fedrefs"]:
        bad.append(f"fedrefs theorems {n_th} != textchecks.json {tc['lean']['fedrefs']}")
    # text-only layer (modules T_<CT>_<lang>): its own refs and summary; two theorems per act
    tdir = ROOT / "results" / "cantons" / "textonly"
    t_th, t_claims, t_ok = fedrefs_claims("T_[A-Z][A-Z]_[a-z][a-z].lean", tdir / "fedrefs_refs.csv.gz", "fedrefs text-only", bad) \
        if (tdir / "fedrefs_summary.json").exists() else (0, Counter(), 0)
    if t_th or (tdir / "fedrefs_summary.json").exists():
        acts = json.loads((tdir / "fedrefs_summary.json").read_text(encoding="utf-8"))["total"].get("acts", 0)
        if t_th != 2 * acts:
            bad.append(f"fedrefs text-only theorems {t_th} != 2 x summary acts {acts}")
    return n_th, sum(claims.values()), ok_total


def canrefs_claims(pattern, refs_csv, label, bad):
    """(theorems, claims, ok) of the modules matching `pattern`, compared with `refs_csv`."""
    n_th = 0
    ok_total = 0
    claims = Counter()
    for p in sorted((ROOT / "ChLaw" / "Refs" / "C").glob(pattern)):
        _, ct, lang = p.stem.split("_", 2)
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.startswith("theorem "):
                continue
            n_th += 1
            if "_keys :" in line:
                continue
            m = CAN_TH.match(line)
            if not m:
                bad.append(f"{p.name}: unexpected theorem line: {line[:100]}")
                continue
            if m.group(2) != ct or m.group(3) != p.stem:
                bad.append(f"{p.name}: theorem mismatch IX_{m.group(2)} / D.{m.group(3)}")
            items, ok_n = tup(parse_rhs(m.group(4)), 2)
            ok_total += int(ok_n)
            for item in items:
                st, site, tgt = tup(item, 3)
                claims[(ct, lang, int(st), site, tgt)] += 1

    csv_claims = Counter()
    csv_ok = 0
    seen = set()
    with gzip.open(refs_csv, "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["status"] == "":
                continue
            k = (r["canton"], r["lang"], r["number"], r["where"], r["target"])
            if k in seen:
                continue
            seen.add(k)
            st = int(r["status"])
            if st == 3:
                csv_ok += 1
            else:
                csv_claims[(r["canton"], r["lang"], st, r["where"], r["target"])] += 1

    if ok_total != csv_ok:
        bad.append(f"{label} ok count {ok_total} != dedup CSV {csv_ok}")
    if claims != csv_claims:
        bad.append(f"{label} bad claims {sum(claims.values())} != dedup CSV {sum(csv_claims.values())}; "
                   f"only_lean={list((claims - csv_claims).items())[:2]}, only_csv={list((csv_claims - claims).items())[:2]}")
    return n_th, claims, ok_total


def check_canrefs(tc, bad):
    n_ix = 0
    for p in sorted((ROOT / "ChLaw" / "Refs" / "Cantons").glob("*.lean")):
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.startswith("theorem "):
                n_ix += 1
    n_th, claims, ok_total = canrefs_claims("CR_*.lean", ROOT / "results" / "cantons" / "canrefs" / "refs.csv.gz", "canrefs", bad)
    n_th += n_ix
    if n_th != tc["lean"]["canrefs"]:
        bad.append(f"canrefs theorems {n_th} != textchecks.json {tc['lean']['canrefs']}")
    # text-only layer (modules CRT_<CT>_<lang>): its own refs and summary; two theorems per act
    tdir = ROOT / "results" / "cantons" / "textonly"
    if (tdir / "canrefs_summary.json").exists() or list((ROOT / "ChLaw" / "Refs" / "C").glob("CRT_*.lean")):
        t_th, _, _ = canrefs_claims("CRT_*.lean", tdir / "canrefs_refs.csv.gz", "canrefs text-only", bad)
        acts = json.loads((tdir / "canrefs_summary.json").read_text(encoding="utf-8"))["total"].get("acts", 0)
        if t_th != 2 * acts:
            bad.append(f"canrefs text-only theorems {t_th} != 2 x summary acts {acts}")
    return n_th, sum(claims.values()), ok_total


def check_precision(tc, bad):
    thresh = tc.get("threshold", 90.0)
    for chk in ("fedrefs", "canrefs"):
        for c in tc[chk]["classes"]:
            if c["published_as"] == "findings":
                if c["precision"] is None or c["precision"] < thresh or c["population"] < 10:
                    bad.append(f"{chk} {c['class']}/{c['lang']} published as findings at precision={c['precision']}, n={c['population']}")


def main():
    tc = json.loads((ROOT / "results" / "cantons" / "textchecks.json").read_text(encoding="utf-8"))
    bad = []
    d_th, d_cant, d_fed = check_dates(tc, bad)
    f_th, f_bad, f_ok = check_fedrefs(tc, bad)
    c_th, c_bad, c_ok = check_canrefs(tc, bad)
    check_precision(tc, bad)
    if bad:
        print("\n".join(bad[:30]))
        sys.exit(f"check_textchecks: {len(bad)} problem(s)")
    print(f"ok: dates {d_th:,} theorems ({d_cant} cantonal, {d_fed} federal impossible); "
          f"fedrefs {f_th:,} theorems ({f_bad:,} non-ok, {f_ok:,} ok); "
          f"canrefs {c_th:,} theorems ({c_bad:,} non-ok, {c_ok:,} ok); "
          f"all claims agree with CSVs and textchecks.json")


if __name__ == "__main__":
    main()
