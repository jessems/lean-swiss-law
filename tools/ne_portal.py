#!/usr/bin/env python3
"""How far the benjamin-arfa/swiss-law rendering of Neuchâtel agrees with the official text (rsn.ne.ch).

    python3 -I tools/official_reader.py fetch --canton ne   # official pages, cached, 1 request/s
    python3 -I tools/ne_portal.py                           # -> results/cantons/consistency/ne_portal.json

The numbering check first read Neuchâtel from the rendering (source `ne-rendering`), because rsn.ne.ch
did not answer when it was built. The portal answers now (robots.txt allows /DATA/), and the check
reads the official pages (source `ne-html`). This record keeps the comparison: every act of the check
is read from both, through the same sequence and jump functions (official_reader.sequences_from_keys,
consistency_build.typed_findings). Each finding of the rendering is then

  confirmed   the official text has the same jump at the same place
  artefact    the official text does not have it (a numbering lost or added by the rendering)
  unclear     no official page, or no article read from it

and the official text's own jumps that the rendering misses are listed too. All findings are
judged, not a sample. The official side must equal the NE rows of
results/cantons/consistency/findings.csv.gz, otherwise the run stops.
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
import consistency_build as CB  # noqa: E402
import official_reader as O  # noqa: E402
from consistency_precision import wilson  # noqa: E402

RES = ROOT / "results" / "cantons" / "consistency"
RAW = ROOT / ".cache" / "official" / "raw" / "ne" / "fr"
ARFA = ROOT / ".cache" / "swiss-law-arfa" / "ch" / "ne" / "fr"
PAGE = "https://rsn.ne.ch/DATA/program/books/rsne/htm/{}.htm"


def jumps(arts, paras, lets):
    """{(kind, where, from, to)} named exactly as consistency_build names its findings."""
    return {(f"{kind}_{'gap' if b > a + 1 else 'order'}", eid.replace("#n", ""), a, b)
            for kind, eid, a, b in CB.typed_findings(arts, paras, lets)}


def main():
    with open(RES / "acts.csv", newline="") as f:
        acts = sorted(r["number"] for r in csv.DictReader(f) if r["canton"] == "NE" and r["lang"] == "fr")
    with gzip.open(RES / "findings.csv.gz", "rt", newline="") as f:
        recorded = {(r["number"], r["kind"], r["where"], int(r["from"]), int(r["to"]))
                    for r in csv.DictReader(f) if r["canton"] == "NE" and r["lang"] == "fr"
                    and not r["kind"].startswith("skipped")}
    items, extra, c, official = [], [], Counter(), set()
    for nr in acts:
        if not (ARFA / f"{nr}.md").exists():
            c["acts_not_in_rendering"] += 1
            continue
        ren = jumps(*O.sequences_from_keys(O.ne_keys((ARFA / f"{nr}.md").read_text(encoding="utf-8", errors="replace"))))
        p = RAW / (re.sub(r"[^A-Za-z0-9._-]", "_", nr) + ".htm")
        keys = O.ne_html_keys(p.read_bytes().decode("cp1252", errors="replace")) if p.exists() else []
        off_seq = O.sequences_from_keys(keys) if keys else None
        off = jumps(*off_seq) if off_seq else None
        c["acts"] += 1
        official |= {(nr, *j) for j in off or ()}
        if off is None:
            c["acts_unclear"] += 1
        elif off == ren:
            c["acts_same_findings"] += 1
        for kind, where, a, b in sorted(ren, key=lambda x: (x[0], x[1], x[2], x[3])):
            verdict = "unclear" if off is None else ("confirmed" if (kind, where, a, b) in off else "artefact")
            items.append({"number": nr, "kind": kind, "where": where, "from": a, "to": b, "verdict": verdict,
                          "page": PAGE.format(nr)})
            c[verdict] += 1
        for kind, where, a, b in sorted(off - ren if off else [], key=lambda x: (x[0], x[1], x[2], x[3])):
            extra.append({"number": nr, "kind": kind, "where": where, "from": a, "to": b, "page": PAGE.format(nr)})
    recorded = {r for r in recorded if (ARFA / f"{r[0]}.md").exists()}
    if official != recorded:
        raise SystemExit(f"ne_portal: official findings differ from findings.csv.gz "
                         f"({len(official - recorded)} extra, {len(recorded - official)} missing)")
    judged = c["confirmed"] + c["artefact"]
    lo, hi = wilson(c["confirmed"], judged)
    kinds = {}
    for k in sorted({i["kind"] for i in items} | {e["kind"] for e in extra}):
        kc = Counter(i["verdict"] for i in items if i["kind"] == k)
        kinds[k] = {"rendering": sum(kc.values()), "confirmed": kc["confirmed"], "artefact": kc["artefact"],
                    "unclear": kc["unclear"], "official_only": sum(e["kind"] == k for e in extra)}
    out = {"source": "rsn.ne.ch (official HTML), read with tools/official_reader.py ne_html_keys",
           "acts": c["acts"], "acts_not_in_rendering": c["acts_not_in_rendering"], "acts_unclear": c["acts_unclear"], "acts_same_findings": c["acts_same_findings"],
           "findings": len(items), "confirmed": c["confirmed"], "artefact": c["artefact"], "unclear": c["unclear"],
           "official_only": len(extra), "precision": round(100 * c["confirmed"] / judged, 1) if judged else None,
           "wilson_low": lo, "wilson_high": hi, "kinds": kinds, "items": items, "official_only_items": extra}
    (RES / "ne_portal.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: v for k, v in out.items() if not k.endswith("items")}, indent=1))


if __name__ == "__main__":
    main()
