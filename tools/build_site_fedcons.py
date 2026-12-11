#!/usr/bin/env python3
"""Site data for the federal numbering and duplicate-designation layer -> site/data/fedcons.json

    python3 -I tools/build_site_fedcons.py   (also called by tools/build_site.py)

Numbers come only from results/fedcons/{counts.json,findings.csv.gz} and council/fedcons/precision.json:
per class the totals (all contexts, body, per language, cross-language mark) and the measured
precision; the body findings themselves (except the generated-eId class, which is kept apart),
each with its Fedlex link. A class is published as findings only at >= 90 % measured precision;
the others are "unverified candidates". Deterministic.
"""
import csv
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results" / "fedcons"
OUT = ROOT / "site" / "data" / "fedcons.json"
THRESHOLD = 90.0
KEPT_APART = {"dup_eid_generated", "dup_eid_restart"}


def main():
    c = json.loads((RES / "counts.json").read_text(encoding="utf-8"))
    pp = ROOT / "council" / "fedcons" / "precision.json"
    prec = json.loads(pp.read_text(encoding="utf-8"))["classes"] if pp.exists() else {}
    titles = {r["actid"]: r["title"] for r in csv.DictReader(open(ROOT / "results" / "acts.csv", encoding="utf-8"))}
    classes = {}
    for k, v in c["classes"].items():
        p = prec.get(k)
        classes[k] = {"total": v["total"], "body": v["body"], "body_by_lang": v["body_by_lang"],
                      "cross": v["cross"], "by_ctx": v["by_ctx"],
                      "kept_apart": k in KEPT_APART,
                      "precision": p["precision"] if p else None,
                      "wilson": [p["wilson_low"], p["wilson_high"]] if p else None,
                      "judged": p["judged"] if p else 0,
                      "published_as": ("kept apart" if k in KEPT_APART else
                                       "other contexts only" if not v["body"] else
                                       "findings" if p and p["precision"] is not None and p["precision"] >= THRESHOLD
                                       else "unverified candidates")}
    rows = []
    for r in csv.DictReader(gzip.open(RES / "findings.csv.gz", "rt", encoding="utf-8")):
        if r["ctx"] != "body" or r["class"] in KEPT_APART:
            continue
        rows.append({"sr": r["sr"], "actid": r["actid"], "title": titles.get(r["actid"], ""), "lang": r["lang"],
                     "cls": r["class"], "key": r["key"], "a": r["from_or_value"], "b": r["to"], "eid": r["eid"],
                     "langs": r["langs_with_same_finding"], "missing_ref": r["missing_ref"], "link": r["fedlex_link"]})
    rows.sort(key=lambda x: (x["cls"], [int(p) if p.isdigit() else p for p in x["sr"].split(".")], x["lang"], x["key"], x["a"]))
    out = {"threshold": THRESHOLD, "acts": c["acts"], "theorems": c["theorems"], "snapshot": c["snapshot"],
           "kept_apart_counts": c["kept_apart"], "classes": classes, "findings": rows}
    OUT.write_text(json.dumps(out, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(rows)} body findings in {sum(1 for v in classes.values() if v['body'])} classes")


if __name__ == "__main__":
    main()
