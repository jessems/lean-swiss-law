#!/usr/bin/env python3
"""Rung 2 of the cantonal scale ladder: 60 html acts per canton (fixed seed), primary-parser keys
and live flags against the second reader's (swisslaw-git) for the same act, language and version.

    python3 -I tools/rung2_cantons.py   -> results/cantons/rung2_agreement.json
"""
import collections
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = 20261211
N = 60
LANGS = {"BE": ["de", "fr"], "FR": ["de", "fr"], "VS": ["de", "fr"], "GR": ["de", "it"]}


def load(base, ct, num, lang):
    p = ROOT / ".cache" / "cantons" / base / ct.lower() / num / f"{lang}.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text())
    return d, {n["eid"]: n for n in d["nodes"] if not n["eid"].startswith("hd_")}


def pattern(eid):
    return re.sub(r"\d+", "N", re.sub(r"(let_)[a-z]+\b", r"\1L", eid))


def main():
    plan = json.loads((ROOT / "data" / "cantons" / "primary_plan.json").read_text())["acts"]
    acts = plan if isinstance(plan, list) else list(plan.values())
    rng = random.Random(SEED)
    report = {"seed": SEED, "n_per_canton": N, "cantons": {}}
    for ct in ("BE", "FR", "VS", "GR"):
        cands = sorted(a["actid"] for a in acts if a["canton"] == ct and a["class"] == "html")
        sample = sorted(rng.sample(cands, min(N, len(cands))))
        agg = collections.Counter()
        pats = collections.Counter()
        examples = {}
        for actid in sample:
            num = actid.split("/", 1)[1]
            for lang in LANGS[ct]:
                a = load("primary", ct, num, lang)
                b = load("parsed", ct, num, lang)
                if not a or not b:
                    agg["no_second"] += 1
                    continue
                if b[0].get("text_source") != "html":
                    agg["second_is_pdf"] += 1
                    continue
                if a[0].get("version") != b[0].get("version"):
                    agg["version_differs"] += 1
                    continue
                ka, kb = set(a[1]), set(b[1])
                agg["files"] += 1
                agg["primary_keys"] += len(ka)
                agg["second_keys"] += len(kb)
                agg["common"] += len(ka & kb)
                agg["identical_files"] += ka == kb
                for k in ka & kb:
                    if a[1][k]["live"] != b[1][k]["live"]:
                        agg["live_disagree"] += 1
                        pats["live:" + pattern(k)] += 1
                        examples.setdefault("live:" + pattern(k), f"{actid} {lang} {k}")
                for k in ka - kb:
                    pats["only_primary:" + pattern(k)] += 1
                    examples.setdefault("only_primary:" + pattern(k), f"{actid} {lang} {k}")
                for k in kb - ka:
                    pats["only_second:" + pattern(k)] += 1
                    examples.setdefault("only_second:" + pattern(k), f"{actid} {lang} {k}")
        report["cantons"][ct] = {"sample": sample, "counts": dict(sorted(agg.items())),
                                 "top_patterns": [[p, c, examples[p]] for p, c in pats.most_common(12)]}
    out = ROOT / "results" / "cantons" / "rung2_agreement.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    for ct, r in report["cantons"].items():
        c = r["counts"]
        print(ct, c, f"common/primary={c['common']/max(1,c['primary_keys']):.4f} common/second={c['common']/max(1,c['second_keys']):.4f}")
        for p in r["top_patterns"][:8]:
            print("   ", p)


if __name__ == "__main__":
    main()
