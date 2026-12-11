#!/usr/bin/env python3
"""Check a fixed-seed sample of consistency-pilot hits against the official structured text.

    python3 -I tools/consistency_portal_sample.py [--per-check 8]
        -> results/cantons/consistency_portal_sample.json

Only hits in cantons whose portal is LexWork (tools/portal_fetch.py HOSTS). Verdict per hit:
  official   the official text shows the same gap: it has the provisions around the gap and lacks
             the missing numbers
  rendering  the official text has the "missing" provision, or lacks a provision the rendering
             has (a misread number): the gap is in the rendering/parser
  unclear    the official record could not be read or the keys do not line up
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portal_check as pc  # noqa: E402
import portal_fetch as pf  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SEED = 20261211


def main():
    per = int(sys.argv[sys.argv.index("--per-check") + 1]) if "--per-check" in sys.argv else 8
    hits = json.loads((ROOT / "results" / "cantons" / "consistency_pilot.json").read_text())["hits"]
    rng = random.Random(SEED)
    out = []
    for chk in ("article_gap", "paragraph_gap", "letter_gap"):
        pool = [h for h in hits if h["check"] == chk and h["canton"] in pf.HOSTS]
        for h in sorted(rng.sample(pool, min(per, len(pool))), key=lambda h: (h["canton"], h["number"], h["eid"])):
            o = pc.official(h["canton"], h["lang"], h["number"])
            r = dict(h)
            if not o or not o["keys"]:
                r["verdict"] = "unclear"
                out.append(r)
                continue
            keys = o["keys"]
            if chk == "article_gap":
                found = [m for m in h["missing"] if f"art_{m}" in keys]
            elif chk == "paragraph_gap":
                found = [m for m in h["missing"] if f"{h['eid']}/para_{m}" in keys]
                if f"{h['eid']}/para_1" not in keys and h["eid"] not in keys:
                    r["verdict"] = "unclear"
                    out.append(r)
                    continue
            else:
                found = [m for m in h["missing"] if f"{h['eid']}/let_{m}" in keys]
            # the official text must also contain what the rendering has around the gap
            if chk == "article_gap":
                anchors = [h["eid"], h["after"]]
            elif chk == "paragraph_gap":
                anchors = [f"{h['eid']}/para_{x}" for x in h["have"]]
            else:
                anchors = [f"{h['eid']}/let_{x}" for x in h["have"]]
            lacking = [a for a in anchors if a not in keys]
            r["official_has"] = found
            r["official_lacks_present"] = lacking
            r["verdict"] = "rendering" if (found or lacking) else "official"
            out.append(r)
    from collections import Counter
    summ = {c: dict(Counter(r["verdict"] for r in out if r["check"] == c)) for c in ("article_gap", "paragraph_gap", "letter_gap")}
    (ROOT / "results" / "cantons" / "consistency_portal_sample.json").write_text(
        json.dumps({"seed": SEED, "summary": summ, "items": out}, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(json.dumps(summ), "requests used:", pf.used())
    for r in out:
        print(r["check"], r["canton"], r["lang"], r["number"], r["eid"], r.get("missing"), "->", r["verdict"], r.get("official_has", ""))


if __name__ == "__main__":
    main()
