#!/usr/bin/env python3
"""Independent check on the official portals: do the official structured texts of a random sample
of compared acts show structural differences between their language versions, and does the
kernel-checked list (results/cantons/findings.csv.gz, any group) contain them?

    python3 -I tools/portal_recall.py [--per-canton 12]   -> results/cantons/portal_recall.json

Fixed seed; html acts of the primary plan (compared, not dup_conflict excluded); official keys from
`xhtml_tol` (tools/portal_check.py). An official difference is a key present in one language and
absent in the other, or a stub in one language and live in the other. Official annex articles
(`art_a<n>-<m>`) are reported separately because the primary parser does not read annexes.
"""
import csv
import gzip
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portal_check as pc  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SEED = 20261212
LANGS = {"BE": ["de", "fr"], "FR": ["de", "fr"], "VS": ["de", "fr"], "GR": ["de", "it"]}


def main():
    per = int(sys.argv[sys.argv.index("--per-canton") + 1]) if "--per-canton" in sys.argv else 12
    acts = [r for r in csv.DictReader(open(ROOT / "results" / "cantons" / "acts.csv")) if r["class"] == "html"]
    found = {}
    for r in csv.DictReader(gzip.open(ROOT / "results" / "cantons" / "findings.csv.gz", "rt")):
        found.setdefault(r["actid"], set()).add((r["src"], r["dst"], r["class"], r["eid"]))
    pilot = {a["actid"] for a in json.loads((ROOT / "results" / "cantons" / "pilot_portal_agreement.json").read_text())["acts"]}
    rng = random.Random(SEED)
    out = {"seed": SEED, "per_canton": per, "acts": []}
    for ct in ("BE", "FR", "VS", "GR"):
        cands = sorted(a["actid"] for a in acts if a["canton"] == ct and a["actid"] not in pilot)
        for actid in sorted(rng.sample(cands, per)):
            num = actid.split("/", 1)[1]
            l1, l2 = LANGS[ct]
            o1, o2 = pc.official(ct, l1, num), pc.official(ct, l2, num)
            row = {"actid": actid, "canton": ct}
            if not o1 or not o2 or not o1["keys"] or not o2["keys"]:
                row["status"] = "no_structured_text"
                out["acts"].append(row)
                continue
            diffs = []
            for (s, d, a, b) in ((l1, l2, o1["keys"], o2["keys"]), (l2, l1, o2["keys"], o1["keys"])):
                for k in sorted(a):
                    if k not in b:
                        diffs.append((s, d, "missing", k))
                    elif a[k] is False and b[k] is True:
                        diffs.append((s, d, "repealed_live", k))
            ours = found.get(actid, set())
            row.update({"status": "ok", "official_keys": [len(o1["keys"]), len(o2["keys"])],
                        "official_versions": [o1["version"], o2["version"]],
                        "official_diffs": [list(x) for x in diffs],
                        "official_diffs_in_kernel_list": [list(x) for x in diffs if x in ours],
                        "kernel_list_for_act": sorted([list(x) for x in ours])})
            out["acts"].append(row)
    ok = [a for a in out["acts"] if a["status"] == "ok"]
    out["summary"] = {
        "acts_sampled": len(out["acts"]), "acts_with_structured_text": len(ok),
        "acts_with_official_diffs": sum(1 for a in ok if a["official_diffs"]),
        "official_diffs": sum(len(a["official_diffs"]) for a in ok),
        "official_diffs_in_kernel_list": sum(len(a["official_diffs_in_kernel_list"]) for a in ok),
        "kernel_entries_for_sampled_acts": sum(len(a["kernel_list_for_act"]) for a in ok),
        "requests_used_total": pc.pf.used()}
    (ROOT / "results" / "cantons" / "portal_recall.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(json.dumps(out["summary"]))
    for a in ok:
        if a["official_diffs"] or a["kernel_list_for_act"]:
            print(a["actid"], a["official_diffs"][:6], "ours:", a["kernel_list_for_act"][:6])


if __name__ == "__main__":
    main()
