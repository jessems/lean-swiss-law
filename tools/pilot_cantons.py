#!/usr/bin/env python3
"""Pilot gate for the cantonal layer: primary-parser keys versus the official portal structure.

    python3 -I tools/pilot_cantons.py            -> results/cantons/pilot_portal_agreement.json

For 3 acts per canton (the 3 BE acts with findings, plus a fixed-seed draw of html acts with
20-400 nodes for the other cantons), fetch the official record of each language
(tools/portal_fetch.py) and compare key sets and live flags with the primary parser output.
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portal_check as pc  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SEED = 20261211
FORCED = {"BE": ["be/661.11", "be/661.521.1", "be/945.1-1"]}
LANGS = {"BE": ["de", "fr"], "FR": ["de", "fr"], "VS": ["de", "fr"], "GR": ["de", "it"]}


def primary(actid, lang):
    ct, num = actid.split("/", 1)
    p = ROOT / ".cache" / "cantons" / "primary" / ct / num / f"{lang}.json"
    if not p.exists():  # slug may differ
        return None
    d = json.loads(p.read_text())
    return {n["eid"]: n["live"] for n in d["nodes"] if not n["eid"].startswith("hd_")}


def main():
    plan = json.loads((ROOT / "data" / "cantons" / "primary_plan.json").read_text())["acts"]
    acts = plan if isinstance(plan, list) else list(plan.values())
    rng = random.Random(SEED)
    out = []
    for ct in ("BE", "FR", "VS", "GR"):
        chosen = list(FORCED.get(ct, []))
        if not chosen:
            cands = []
            for a in sorted(acts, key=lambda a: a["actid"]):
                if a["canton"] != ct or a["class"] != "html":
                    continue
                k = primary(a["actid"], "de")
                if k and 20 <= len(k) <= 400:
                    cands.append(a["actid"])
            chosen = rng.sample(cands, 3)
        for actid in chosen:
            num = actid.split("/", 1)[1]
            row = {"actid": actid, "canton": ct, "langs": {}}
            for lang in LANGS[ct]:
                o = pc.official(ct, lang, num)
                mine = primary(actid, lang)
                if o is None or mine is None:
                    row["langs"][lang] = {"status": "unavailable"}
                    continue
                ok = o["keys"]
                both = set(ok) & set(mine)
                row["langs"][lang] = {
                    "official_keys": len(ok), "primary_keys": len(mine), "common": len(both),
                    "only_official": sorted(set(ok) - set(mine))[:15],
                    "only_primary": sorted(set(mine) - set(ok))[:15],
                    "live_disagree": sorted(k for k in both if ok[k] != mine[k])[:15],
                    "portal_version": o["version"]}
            out.append(row)
    p = ROOT / "results" / "cantons" / "pilot_portal_agreement.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"seed": SEED, "acts": out}, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    for r in out:
        for lang, v in r["langs"].items():
            if "common" in v:
                print(r["actid"], lang, f"off={v['official_keys']} prim={v['primary_keys']} common={v['common']}",
                      "onlyOff", v["only_official"][:4], "onlyPrim", v["only_primary"][:4], "live≠", v["live_disagree"][:4])
            else:
                print(r["actid"], lang, v)
    print("requests used:", pc.pf.used())


if __name__ == "__main__":
    main()
