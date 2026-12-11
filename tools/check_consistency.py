#!/usr/bin/env python3
"""Guard: results/cantons/consistency/findings.csv.gz and summary.json agree with the claims of the
theorems in ChLaw/Consistency/C (every finding row is in exactly one theorem's claim and vice versa).

    python3 -I tools/check_consistency.py
"""
import csv
import gzip
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TH = re.compile(r"^theorem (\S+)_ok : check D\.(\w+)\.\S+ = \[(.*)\] := by decide \+kernel$")
TUP = re.compile(r'\("((?:[^"\\]|\\.)*)", (\d+), (\d+)\)')


def main():
    claims = Counter()
    n = 0
    for f in sorted((ROOT / "ChLaw" / "Consistency" / "C").glob("*.lean")):
        for line in f.read_text().splitlines():
            m = TH.match(line)
            if m:
                n += 1
                ct, lang = m.group(2).split("_", 1)
                for e, a, b in TUP.findall(m.group(3)):
                    claims[(ct, lang, e.replace("#n", ""), int(a), int(b))] += 1
    rows = Counter()
    for r in csv.DictReader(gzip.open(ROOT / "results" / "cantons" / "consistency" / "findings.csv.gz", "rt")):
        rows[(r["canton"], r["lang"], r["where"], int(r["from"]), int(r["to"]))] += 1
    summ = json.loads((ROOT / "results" / "cantons" / "consistency" / "summary.json").read_text())
    bad = []
    if claims != rows:
        bad.append(f"claims {sum(claims.values())} != csv rows {sum(rows.values())}")
    if summ["theorems"] != n:
        bad.append(f"summary theorems {summ['theorems']} != {n}")
    if summ["total_findings"] != sum(claims.values()):
        bad.append(f"summary findings {summ['total_findings']} != {sum(claims.values())}")
    if bad:
        sys.exit("check_consistency: " + "; ".join(bad))
    print(f"ok: {n:,} consistency theorems; {sum(claims.values()):,} findings agree with findings.csv.gz and summary.json")


if __name__ == "__main__":
    main()
