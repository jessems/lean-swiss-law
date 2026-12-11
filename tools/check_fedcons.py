#!/usr/bin/env python3
"""Guard: the federal numbering and duplicate results agree with the claims the kernel checked.

    python3 -I tools/check_fedcons.py

Reads every theorem of ChLaw/FedConsistency/C/*.lean (the statements; the kernel has confirmed them
when the build passed) and checks that
  * there is exactly one theorem per act of the federal corpus (results/acts.csv, status checked) and
    language (de, fr, it), each about its own data definition;
  * every claimed jump, repeated designation and repeated eId is exactly one row of
    results/fedcons/findings.csv.gz and vice versa (same act, language, key and values);
  * the class of each numbering row is the one its values give (gap, start, order by kind);
  * results/fedcons/counts.json states the same totals per class, language and context as the CSV,
    the same number of theorems, and the snapshot of SNAPSHOT.
Exit 1 on any disagreement.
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
from fedcons_build import CLASSES, LANGS, num_class  # noqa: E402

TH = re.compile(r"^theorem (a_(\w+)_(de|fr|it))_ok : (report D\.(F\d+)\.(\S+) = .*) := by decide \+kernel$")


def tup(v, n):
    if not (isinstance(v, tuple) and v[0] == "tuple" and len(v[1]) == n):
        raise ValueError(f"expected a {n}-tuple, got {v!r:.80}")
    return v[1]


def main():
    bad = []
    claims, per_act = Counter(), Counter()
    n = 0
    for f in sorted((ROOT / "ChLaw" / "FedConsistency" / "C").glob("F*.lean")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.startswith("theorem "):
                continue
            m = TH.match(line)
            if not m:
                bad.append(f"{f.name}: unexpected theorem line {line[:100]}")
                continue
            name, actid, lang, stmt, mod, ref = m.groups()
            if mod != f.stem or ref != name:
                bad.append(f"{f.name}: {name} refers to D.{mod}.{ref}")
            toks = list(lex(stmt))
            eq = [i for i, t in enumerate(toks) if t[0] == "sym" and t[1] == "="]
            value, end = parse_value(toks[eq[0] + 1:])
            if end != len(toks) - eq[0] - 1:
                bad.append(f"{name}: trailing tokens")
            nums, des, eids = tup(value, 3)
            for x in nums:
                k, a, b = tup(x, 3)
                claims[("num", actid, lang, k, str(a), str(b))] += 1
            for x in des:
                k, v = tup(x, 2)
                claims[("des", actid, lang, k, v, "")] += 1
            for x in eids:
                k, v = tup(x, 2)
                claims[("eid", actid, lang, k, v, "")] += 1
            per_act[(actid, lang)] += 1
            n += 1
    acts = [r["actid"] for r in csv.DictReader(open(ROOT / "results" / "acts.csv", encoding="utf-8")) if r["status"] == "checked"]
    want = Counter((a, l) for a in acts for l in LANGS)
    if per_act != want:
        bad.append(f"theorems per act and language: {sum(per_act.values())} for {len(per_act)} versions, "
                   f"expected one for each of {len(want)}")
    rows = Counter()
    by_class = Counter()
    by_class_lang = Counter()
    by_class_ctx = Counter()
    nrows = 0
    for r in csv.DictReader(gzip.open(ROOT / "results" / "fedcons" / "findings.csv.gz", "rt", encoding="utf-8")):
        nrows += 1
        rows[(r["family"], r["actid"], r["lang"], r["key"], r["from_or_value"], r["to"])] += 1
        if r["family"] == "num" and num_class(r["key"], int(r["from_or_value"]), int(r["to"])) != r["class"]:
            bad.append(f"class of {r['actid']} {r['lang']} {r['key']} {r['from_or_value']}->{r['to']} is {r['class']}")
        by_class[r["class"]] += 1
        by_class_lang[(r["class"], r["lang"])] += 1
        by_class_ctx[(r["class"], r["ctx"])] += 1
    if rows != claims:
        only_c = claims - rows
        only_r = rows - claims
        bad.append(f"claims {sum(claims.values())} != CSV rows {sum(rows.values())}; "
                   f"only in claims e.g. {list(only_c)[:2]}, only in CSV e.g. {list(only_r)[:2]}")
    c = json.loads((ROOT / "results" / "fedcons" / "counts.json").read_text(encoding="utf-8"))
    if c["theorems"] != n:
        bad.append(f"counts.json theorems {c['theorems']} != {n}")
    if c["findings_total"] != nrows:
        bad.append(f"counts.json findings_total {c['findings_total']} != {nrows}")
    if c["snapshot"] != (ROOT / "SNAPSHOT").read_text().strip():
        bad.append("counts.json snapshot differs from SNAPSHOT")
    for k in CLASSES:
        cc = c["classes"][k]
        if cc["total"] != by_class[k]:
            bad.append(f"{k}: total {cc['total']} != {by_class[k]}")
        if cc["body"] != by_class_ctx[(k, "body")]:
            bad.append(f"{k}: body {cc['body']} != {by_class_ctx[(k, 'body')]}")
        for l in LANGS:
            if cc["by_lang"][l] != by_class_lang[(k, l)]:
                bad.append(f"{k}: {l} {cc['by_lang'][l]} != {by_class_lang[(k, l)]}")
        for ctx, v in cc["by_ctx"].items():
            if v != by_class_ctx[(k, ctx)]:
                bad.append(f"{k}: ctx {ctx} {v} != {by_class_ctx[(k, ctx)]}")
    if bad:
        print("\n".join(bad[:30]))
        sys.exit(f"check_fedcons: {len(bad)} problem(s)")
    print(f"ok: {n:,} federal numbering theorems ({len(acts):,} acts x 3 languages); {nrows:,} findings agree with "
          f"findings.csv.gz and counts.json")


if __name__ == "__main__":
    main()
