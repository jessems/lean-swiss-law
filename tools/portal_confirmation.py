#!/usr/bin/env python3
"""Portal confirmation summary for the cantonal layer -> results/cantons/portal_confirmation.json

    python3 -I tools/portal_confirmation.py

Inputs (no new requests unless an act is not cached): results/cantons/corroboration.csv (all
kernel-checked findings with the second reader's status), the official records cached by
tools/portal_fetch.py, results/cantons/portal_recall.json (random acts per canton) and
results/cantons/pilot_portal_agreement.json.
Every finding of an html act is checked by code against the official structured text
(tools/portal_check.py judge). Findings of PDF-derived acts cannot be checked by code: their portal
record has no structured text (PDF only); they are marked `pdf_only`. Per canton the confirmation
rate is reported for the headline (empty when there is no headline finding), for all html findings,
and the recall check (official differences in the random sample, and how many the kernel lists hold).
"""
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portal_check as pc  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def wilson(k, n, z=1.96):
    if not n:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    a = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round(100 * (c - a) / d, 1), round(100 * (c + a) / d, 1)


def main():
    rows = list(csv.DictReader(open(ROOT / "results" / "cantons" / "corroboration.csv")))
    items = []
    for r in rows:
        it = {k: r[k] for k in ("actid", "canton", "number", "src", "dst", "class", "eid", "ctx", "group",
                                "act_class", "second_status")}
        it["headline"] = r["group"] == "candidate" and r["second_status"] == "corroborated"
        if r["act_class"] == "pdf":
            it["portal"] = "pdf_only"
        else:
            src = pc.official(r["canton"], r["src"], r["number"])
            dst = pc.official(r["canton"], r["dst"], r["number"])
            it["portal"] = pc.judge(r, src, dst)
        it["portal_page_src"] = pc.pf.page_url(r["canton"], r["src"], r["number"])
        it["portal_page_dst"] = pc.pf.page_url(r["canton"], r["dst"], r["number"])
        items.append(it)
    recall = json.loads((ROOT / "results" / "cantons" / "portal_recall.json").read_text())
    out = {"method": "official structured text (xhtml_tol) of the canton's LexWork portal, checked by code; "
                     "Wilson 95 % intervals", "cantons": {}, "items": items,
           "requests_used_total": pc.pf.used()}
    for ct in ("BE", "FR", "VS", "GR"):
        mine = [i for i in items if i["canton"] == ct]
        head = [i for i in mine if i["headline"]]
        html = [i for i in mine if i["act_class"] == "html"]
        def rate(xs):
            c = Counter(i["portal"] for i in xs)
            n = c.get("confirmed", 0) + c.get("not_confirmed", 0) + c.get("not_found", 0)
            lo, hi = wilson(c.get("confirmed", 0), n)
            return {"checked": n, "counts": dict(sorted(c.items())),
                    "rate": round(100 * c.get("confirmed", 0) / n, 1) if n else None,
                    "wilson_low": lo, "wilson_high": hi}
        rec = [a for a in recall["acts"] if a["canton"] == ct and a["status"] == "ok"]
        n_diff_acts = sum(1 for a in rec if a["official_diffs"])
        lo, hi = wilson(n_diff_acts, len(rec))
        out["cantons"][ct] = {
            "headline": rate(head), "all_html_findings": rate(html),
            "pdf_findings_not_checkable": sum(1 for i in mine if i["portal"] == "pdf_only"),
            "recall_sample": {"acts": len(rec), "acts_with_official_differences": n_diff_acts,
                              "share_wilson_low": lo, "share_wilson_high": hi,
                              "official_differences": sum(len(a["official_diffs"]) for a in rec),
                              "in_kernel_lists": sum(len(a["official_diffs_in_kernel_list"]) for a in rec)}}
    (ROOT / "results" / "cantons" / "portal_confirmation.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(json.dumps(out["cantons"], indent=1))


if __name__ == "__main__":
    main()
