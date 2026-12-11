#!/usr/bin/env python3
"""Precision of the numbering-consistency findings against the cantons' official structured text.

    python3 -I tools/consistency_precision.py [--per-kind 30]
        -> results/cantons/consistency/precision.json

Fixed-seed sample of results/cantons/consistency/findings.csv.gz: every finding of a kind when the
kind has at most `per-kind` members, else a random `per-kind`. For each sampled finding the
official record of the act (tools/portal_fetch.py: LexWork JSON, `xhtml_tol`, 1 request/s) is read
into keys (tools/portal_check.py) and the finding is judged:

  official    the official text shows the same jump: it has the numbers on both sides of the jump
              and lacks the missing ones (gap), or has them in the same broken order (order)
  rendering   the official text has a "missing" number, or lacks a number the rendering has: the
              jump comes from the Markdown rendering or the parser
  unclear     no official structured text, or the provision cannot be located there

Precision = official / (official + rendering), with a Wilson 95 % interval; `unclear` is reported.
"""
import csv
import gzip
import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portal_check as pc  # noqa: E402
import portal_fetch as pf  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results" / "cantons" / "consistency"
SEED = 20261211
POS = "abcdefghiklmnopqrstuvwxyz"


def wilson(k, n, z=1.96):
    if not n:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    a = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round(100 * (c - a) / d, 1), round(100 * (c + a) / d, 1)


def judge(r, keys):
    kind, where, a, b = r["kind"], r["where"], int(r["from"]), int(r["to"])
    if kind.startswith("article"):
        need = [f"art_{x}" for x in (a, b)]
        miss = [f"art_{x}" for x in range(a + 1, b)]
    elif kind.startswith("paragraph"):
        if where not in keys:
            return "unclear", {}
        need = [f"{where}/para_{x}" for x in (a, b) if x > 0]
        miss = [f"{where}/para_{x}" for x in range(a + 1, b)]
    else:
        if where not in keys:
            return "unclear", {}
        kids = [k[len(where) + 1:] for k in keys if k.startswith(where + "/let_") and k.count("/") == where.count("/") + 1]
        letters = any(k[4:].isalpha() for k in kids)
        lab = (lambda x: POS[x - 1]) if letters else str
        need = [f"{where}/let_{lab(x)}" for x in (a, b) if x > 0]
        miss = [f"{where}/let_{lab(x)}" for x in range(a + 1, b)]
    lacking = [k for k in need if k not in keys]
    found = [k for k in miss if k in keys]
    detail = {"official_lacks": lacking, "official_has_missing": found}
    return ("rendering" if (lacking or found) else "official"), detail


def main():
    per = int(sys.argv[sys.argv.index("--per-kind") + 1]) if "--per-kind" in sys.argv else 30
    rows = list(csv.DictReader(gzip.open(RES / "findings.csv.gz", "rt")))
    by = defaultdict(list)
    for r in rows:
        if r["canton"] in pf.HOSTS and r.get("source", "arfa") == "arfa":
            by[r["kind"]].append(r)
    rng = random.Random(SEED)
    items = []
    for kind in sorted(by):
        pool = by[kind]
        pick = pool if len(pool) <= per else rng.sample(pool, per)
        for r in sorted(pick, key=lambda r: (r["canton"], r["lang"], r["number"], r["where"], int(r["from"]))):
            o = pc.official(r["canton"], r["lang"], r["number"])
            it = dict(r)
            if not o or not o["keys"]:
                it["verdict"] = "unclear"
            else:
                it["verdict"], d = judge(r, o["keys"])
                it.update(d)
            it["portal_page"] = pf.page_url(r["canton"], r["lang"], r["number"])
            items.append(it)
    out = {"seed": SEED, "per_kind": per, "kinds": {}, "items": items, "requests_used_total": pf.used()}
    for kind in sorted(by):
        c = Counter(i["verdict"] for i in items if i["kind"] == kind)
        n = c["official"] + c["rendering"]
        lo, hi = wilson(c["official"], n)
        out["kinds"][kind] = {"population": len(by[kind]), "sampled": sum(c.values()), "official": c["official"],
                              "rendering": c["rendering"], "unclear": c["unclear"],
                              "precision": round(100 * c["official"] / n, 1) if n else None,
                              "wilson_low": lo, "wilson_high": hi}
    (RES / "precision.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(json.dumps(out["kinds"], indent=1), "requests used:", pf.used())


if __name__ == "__main__":
    main()
