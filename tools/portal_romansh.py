#!/usr/bin/env python3
"""Romansh on the official portal: for the Graubünden acts of the portal recall sample
(results/cantons/portal_recall.json), fetch the Romansh record and compare its official structure
with the official German and Italian structures (already cached). Python only, not in Lean.

    python3 -I tools/portal_romansh.py   -> results/cantons/portal_romansh.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portal_check as pc  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def main():
    rec = json.loads((ROOT / "results" / "cantons" / "portal_recall.json").read_text())
    out = {"acts": []}
    for a in rec["acts"]:
        if a["canton"] != "GR" or a.get("status") != "ok":
            continue
        num = a["actid"].split("/", 1)[1]
        o = {l: pc.official("GR", l, num) for l in ("de", "rm", "it")}
        row = {"actid": a["actid"]}
        if any(v is None or not v["keys"] for v in o.values()):
            row["status"] = "no_structured_text"
        else:
            diffs = []
            for x, y in (("de", "rm"), ("rm", "de"), ("rm", "it"), ("it", "rm")):
                for k, live in sorted(o[x]["keys"].items()):
                    if k not in o[y]["keys"]:
                        diffs.append([x, y, "missing", k])
                    elif live is False and o[y]["keys"][k] is True:
                        diffs.append([x, y, "repealed_live", k])
            row.update({"status": "ok", "keys": {l: len(o[l]["keys"]) for l in o},
                        "versions": {l: o[l]["version"] for l in o}, "official_diffs": diffs})
        out["acts"].append(row)
    ok = [r for r in out["acts"] if r["status"] == "ok"]
    out["summary"] = {"acts": len(out["acts"]), "with_structured_text": len(ok),
                      "acts_with_official_rm_diffs": sum(1 for r in ok if r["official_diffs"]),
                      "official_rm_diffs": sum(len(r["official_diffs"]) for r in ok),
                      "requests_used_total": pc.pf.used()}
    (ROOT / "results" / "cantons" / "portal_romansh.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(json.dumps(out["summary"]))
    for r in ok:
        if r["official_diffs"]:
            print(r["actid"], r["official_diffs"][:5])


if __name__ == "__main__":
    main()
