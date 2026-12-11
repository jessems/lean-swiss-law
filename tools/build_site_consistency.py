#!/usr/bin/env python3
"""Site data for the numbering-consistency layer -> site/data/cantons/consistency.json

    python3 -I tools/build_site_consistency.py   (also called by tools/build_site.py)

One entry per canton (all 26): checked or not checkable (with the reason), per language the acts
checked and findings per kind, the acts with an article-numbering gap and their rate per 100 acts
(the map value), and the article-gap findings themselves with their portal verdict where sampled.
Numbers come only from results/cantons/consistency/{summary.json,findings.csv.gz,precision.json}.
Classes are published as findings only at >= 90 % measured precision; the others are
"unverified candidates". Deterministic.
"""
import csv
import gzip
import json
from collections import defaultdict
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portal_fetch as pf  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results" / "cantons" / "consistency"
OUT = ROOT / "site" / "data" / "cantons" / "consistency.json"
ALL = ["ZH", "BE", "LU", "UR", "SZ", "OW", "NW", "GL", "ZG", "FR", "SO", "BS", "BL", "SH", "AR", "AI",
       "SG", "GR", "AG", "TG", "TI", "VD", "VS", "NE", "GE", "JU"]
THRESHOLD = 90.0


def main():
    summ = json.loads((RES / "summary.json").read_text())
    prec = json.loads((RES / "precision.json").read_text())
    verdict = {(i["canton"], i["lang"], i["number"], i["kind"], i["where"], i["from"], i["to"]): i["verdict"]
               for i in prec["items"]}
    kinds = {}
    for k, v in prec["kinds"].items():
        kinds[k] = dict(v, published_as="findings" if (v["precision"] or 0) >= THRESHOLD and v["population"] >= 10
                        else "unverified candidates")
    gaps = defaultdict(list)
    acts_gap = defaultdict(set)
    for r in csv.DictReader(gzip.open(RES / "findings.csv.gz", "rt")):
        if r["kind"] == "article_gap":
            key = (r["canton"], r["lang"], r["number"], r["kind"], r["where"], r["from"], r["to"])
            src = r.get("source", "arfa")
            if src == "arfa":
                v = verdict.get(key, "not_sampled")
                page = pf.page_url(r["canton"], r["lang"], r["number"]) if r["canton"] in pf.HOSTS else ""
            elif src == "ne-rendering":
                v, page = "portal_unreachable", ""
            else:
                v, page = "read_from_official", r.get("page", "")
            gaps[r["canton"]].append({"lang": r["lang"], "number": r["number"], "from": int(r["from"]),
                                      "to": int(r["to"]), "portal": v, "portal_page": page})
            acts_gap[r["canton"]].add(r["number"])
    out = {"threshold": THRESHOLD, "kinds": kinds, "cantons": {}}
    for ct in ALL:
        langs = {k.split("/")[1]: v for k, v in summ["cantons"].items() if k.split("/")[0] == ct}
        if not langs:
            out["cantons"][ct] = {"status": "not_checkable", "reason": summ["not_checkable"].get(ct, "not in the source")}
            continue
        acts = max(v.get("acts", 0) for v in langs.values())
        n_gap = len(acts_gap[ct])
        srcs = sorted({summ.get("sources", {}).get(f"{ct}/{l}", "arfa") for l in langs})
        out["cantons"][ct] = {
            "status": "checked", "source": srcs[0] if len(srcs) == 1 else "mixed", "languages": sorted(langs), "acts_checked": acts,
            "acts_with_article_gap": n_gap,
            "article_gap_per_100_acts": round(100 * n_gap / acts, 2) if acts else None,
            "by_language": {l: {k: v.get(k, 0) for k in ("acts", "articles", "acts_with_findings", "article_gap",
                                                         "article_order", "paragraph_gap", "label_gap")}
                            for l, v in sorted(langs.items())},
            "article_gaps": sorted(gaps[ct], key=lambda g: (g["number"], g["lang"], g["from"])),
        }
    OUT.write_text(json.dumps(out, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}: {sum(1 for v in out['cantons'].values() if v['status'] == 'checked')} cantons checked")


if __name__ == "__main__":
    main()
