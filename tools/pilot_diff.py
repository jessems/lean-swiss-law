#!/usr/bin/env python3
"""Cross-language preview for the pilot acts (SR 101, 172.021, 220).

Reads .cache/parsed/<actid>/<lang>.json (run tools/parse_akn.py first) and prints, for each of the
six ordered language pairs (src, dst), the two Tier A lists of docs/SPEC.md section 1 `cross`:

  missing   eIds of src that are absent from dst
  repealed  eIds that are a repealed stub (live=false) in src and live in dst

each with designation and ctx. Standard library only:  python3 -I tools/pilot_diff.py [--sr 101] [--max 40]
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARSED = ROOT / ".cache" / "parsed"
PILOTS = [("101", "eli_cc_1999_404"), ("172.021", "eli_cc_1969_737_757_755"), ("220", "eli_cc_27_317_321_377")]
PAIRS = [("de", "fr"), ("de", "it"), ("fr", "de"), ("fr", "it"), ("it", "de"), ("it", "fr")]


def load(actid):
    out = {}
    for lang in ("de", "fr", "it"):
        with open(PARSED / actid / (lang + ".json"), encoding="utf-8") as f:
            doc = json.load(f)
        out[lang] = {n["eid"]: n for n in doc["nodes"]}
    return out


def cross(a, b):
    """(missing, repealed) of the ordered pair: node lists in document order of `a`."""
    missing = [n for e, n in sorted(a.items(), key=lambda kv: kv[1]["order"]) if e not in b]
    repealed = [n for e, n in sorted(a.items(), key=lambda kv: kv[1]["order"])
                if e in b and not n["live"] and b[e]["live"]]
    return missing, repealed


def show(label, nodes, other, limit):
    print("  %s: %d" % (label, len(nodes)))
    for n in nodes[:limit]:
        extra = ""
        if label == "repealed" and n["eid"] in other:
            extra = "  (dst des=%r)" % other[n["eid"]]["des"]
        print("    %-52s %-8s des=%r ctx=%s%s" % (n["eid"], n["kind"], n["des"], n["ctx"], extra))
    if len(nodes) > limit:
        print("    ... %d more" % (len(nodes) - limit))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sr", action="append", default=[])
    ap.add_argument("--max", type=int, default=40, help="rows per list")
    args = ap.parse_args()
    for sr, actid in PILOTS:
        if args.sr and sr not in args.sr:
            continue
        try:
            nodes = load(actid)
        except OSError as exc:
            print("SR %s: %s (run tools/parse_akn.py --sr %s first)" % (sr, exc, sr), file=sys.stderr)
            continue
        print("== SR %s (%s): nodes de=%d fr=%d it=%d" % (sr, actid, len(nodes["de"]), len(nodes["fr"]), len(nodes["it"])))
        for src, dst in PAIRS:
            missing, repealed = cross(nodes[src], nodes[dst])
            print(" %s -> %s" % (src, dst))
            show("missing", missing, nodes[dst], args.max)
            show("repealed", repealed, nodes[dst], args.max)


if __name__ == "__main__":
    main()
