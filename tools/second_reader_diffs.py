#!/usr/bin/env python3
"""Reverse view of the two renderings: structural differences between language versions that the
SECOND READER (swisslaw-git) shows, classified by whether the primary rendering of the same act
(same version) shows them too. Python only, evidence about conversion artefacts, not in Lean.

    python3 -I tools/second_reader_diffs.py   -> results/cantons/second_reader_diffs.json
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGS = {"BE": ["de", "fr"], "FR": ["de", "fr"], "VS": ["de", "fr"], "GR": ["de", "it"]}


def load(base, ct, num, lang):
    p = ROOT / ".cache" / "cantons" / base / ct.lower() / num / f"{lang}.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text())
    return d, {n["eid"]: n for n in d["nodes"]}


def diffs(a, b, la, lb):
    out = set()
    for (s, d, x, y) in ((la, lb, a, b), (lb, la, b, a)):
        for k, n in x.items():
            if k not in y:
                out.add((s, d, "missing", k))
            elif n["live"] is False and y[k]["live"] is True:
                out.add((s, d, "repealed_live", k))
    return out


def main():
    plan = json.loads((ROOT / "data" / "cantons" / "second_plan.json").read_text())
    acts = plan["acts"] if isinstance(plan, dict) else plan
    acts = acts if isinstance(acts, list) else list(acts.values())
    res = defaultdict(Counter)
    examples = defaultdict(list)
    for a in sorted(acts, key=lambda a: a["actid"]):
        ct = a["canton"]
        if a.get("class") not in ("html", "pdf"):
            continue
        num = a["number"]
        l1, l2 = LANGS[ct]
        s1, s2 = load("parsed", ct, num, l1), load("parsed", ct, num, l2)
        if not s1 or not s2:
            continue
        sd = diffs(s1[1], s2[1], l1, l2)
        cls = a["class"]
        res[ct][f"second_{cls}_acts"] += 1
        res[ct][f"second_{cls}_diffs"] += len(sd)
        if not sd:
            continue
        p1, p2 = load("primary", ct, num, l1), load("primary", ct, num, l2)
        same = p1 and p2 and p1[0].get("version") == s1[0].get("version") and p2[0].get("version") == s2[0].get("version")
        if not same:
            res[ct][f"second_{cls}_diffs_primary_not_comparable"] += len(sd)
            continue
        pd = diffs(p1[1], p2[1], l1, l2)
        res[ct][f"second_{cls}_diffs_also_in_primary"] += len(sd & pd)
        res[ct][f"second_{cls}_diffs_absent_in_primary"] += len(sd - pd)
        if sd - pd and len(examples[ct]) < 5:
            examples[ct].append([a["actid"], *sorted(sd - pd)[0]])
    out = {"cantons": {ct: dict(sorted(c.items())) for ct, c in sorted(res.items())},
           "examples": {k: v for k, v in sorted(examples.items())}}
    (ROOT / "results" / "cantons" / "second_reader_diffs.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
