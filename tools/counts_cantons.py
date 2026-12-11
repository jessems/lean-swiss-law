#!/usr/bin/env python3
"""Cantonal counts: results/cantons/*.csv(.gz) -> results/counts_cantons.json

  python3 -I tools/counts_cantons.py [--root DIR]

Per canton (BE, FR, VS, GR), never a federal number and never a sum of cantons and federal:
  acts          by class (html, pdf, version_mismatch, missing_language, ...: every planned act), compared (one
                kernel-checked cross_ok), quarantined, not_compared, dup_conflict, compared_by_class
  provisions    compared provisions = nodes present in ALL compared languages, ctx body, id_kind designation, in html
                acts without dup_conflict (`compared`); the same for html acts with dup_conflict and for pdf acts
  findings      per class (missing, repealed_live) x group x ordered language pair, and per class x ctx
  corroboration (only if results/cantons/corroboration.csv exists; status column `second_status`, or `arfa_status`) the candidate findings split into corroborated /
                contradicted / not_comparable (+ reasons); headline = candidate AND corroborated, by class and pair,
                and per 1,000 compared provisions
  precision     entries copied from council/cantons/*.json (list, or dict with `precision`/`examples`), grouped under
                the canton when an entry has a `canton` field; `portal_confirmation` copied from
                results/cantons/portal_confirmation.json
tools/check_counts_cantons.py recomputes the numbers from the proved claims and the findings file.
"""
import argparse
import collections
import csv
import glob
import gzip
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CANTONS = ("BE", "FR", "VS", "GR")
CLASSES = ("missing", "repealed_live")
GENERATOR = "tools/counts_cantons.py v1"


def read_csv(path, gz=False):
    if not os.path.exists(path):
        return None
    opener = gzip.open if gz else open
    with opener(path, "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def pair_key(r):
    return "%s-%s" % (r["src"], r["dst"])


def nested():
    return collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(int)))


def plain(d):
    if isinstance(d, dict):
        return {k: plain(v) for k, v in sorted(d.items())}
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=ROOT, help="repository root (default: this checkout)")
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    res = os.path.join(root, "results", "cantons")
    acts = read_csv(os.path.join(res, "acts.csv"))
    findings = read_csv(os.path.join(res, "findings.csv.gz"), gz=True)
    prov = read_csv(os.path.join(res, "provisions.csv"))
    theorems = read_csv(os.path.join(res, "theorems.csv.gz"), gz=True)
    if acts is None or findings is None or prov is None or theorems is None:
        sys.exit("missing results/cantons/{acts.csv,findings.csv.gz,provisions.csv,theorems.csv.gz}; run tools/generate_cantons.py")
    corr = read_csv(os.path.join(res, "corroboration.csv"))
    corr_map = None
    if corr is not None:
        # the status column is `second_status` (second reader = swisslaw-git, CANTONS_SPEC "Sources") or, in the
        # older wording of the spec, `arfa_status`
        sk = "second_status" if corr and "second_status" in corr[0] else "arfa_status"
        rk = sk.replace("status", "reason")
        corr_map = {(r["actid"], r["src"], r["dst"], r["class"], r["eid"]): (r[sk], r.get(rk, "")) for r in corr}

    out = {"generator": GENERATOR, "cantons": {}}
    cts = sorted({r["canton"] for r in acts} | set(CANTONS), key=lambda c: (c not in CANTONS, c))
    for ct in cts:
        A = [r for r in acts if r["canton"] == ct]
        by_class = collections.Counter(r["class"] for r in A)
        compared = [r for r in A if r["status"] == "checked"]
        c = {"acts": {"by_class": dict(sorted(by_class.items())), "total": len(A), "compared": len(compared),
                      "compared_by_class": dict(sorted(collections.Counter(r["class"] for r in compared).items())),
                      "quarantined": sum(1 for r in A if r["status"] == "quarantined"),
                      "not_compared": sum(1 for r in A if r["status"] == "not_compared"),
                      "dup_conflict": sum(1 for r in compared if r["dup_conflict"] == "1")},
             "languages": sorted({l for r in compared for l in r["langs"].split("+")})}
        P = [r for r in prov if r["canton"] == ct]
        n = lambda sel: sum(int(r["common_body_designation"]) for r in sel)  # noqa: E731
        c["provisions"] = {
            "compared": n([r for r in P if r["act_class"] == "html" and r["dup_conflict"] == "0"]),
            "html_dup_conflict": n([r for r in P if r["act_class"] == "html" and r["dup_conflict"] == "1"]),
            "pdf": n([r for r in P if r["act_class"] == "pdf"]),
            "definition": "nodes present in all compared languages, ctx body, id_kind designation in all; "
                          "`compared` = html acts without dup_conflict"}
        F = [r for r in findings if r["canton"] == ct]
        cgp, cg, cc = nested(), collections.defaultdict(lambda: collections.defaultdict(int)), \
            collections.defaultdict(lambda: collections.defaultdict(int))
        for r in F:
            cgp[r["class"]][r["group"]][pair_key(r)] += 1
            cg[r["class"]][r["group"]] += 1
            cc[r["class"]][r["ctx"]] += 1
        c["findings"] = {"total": len(F), "by_class_group_pair": plain(cgp), "by_class_group": plain(cg),
                         "by_class_ctx": plain(cc)}
        if corr_map is None:
            c["corroboration"] = {"available": False}
        else:
            split, reasons = collections.Counter(), collections.Counter()
            hcp, hc = nested(), collections.defaultdict(int)
            for r in F:
                if r["group"] != "candidate":
                    continue
                st, why = corr_map.get((r["actid"], r["src"], r["dst"], r["class"], r["eid"]), ("no_row", ""))
                split[st] += 1
                reasons[(st, why)] += 1
                if st == "corroborated":
                    hcp[r["class"]][pair_key(r)] += 1
                    hc[r["class"]] += 1
            tot = sum(hc.values())
            comp = c["provisions"]["compared"]
            c["corroboration"] = {
                "available": True, "candidates": sum(split.values()),
                "status": {k: split[k] for k in ("corroborated", "contradicted", "not_comparable", "no_row")},
                "reasons": {"%s:%s" % k: v for k, v in sorted(reasons.items())},
                "headline": {"total": tot, "by_class": dict(sorted(hc.items())), "by_class_pair": plain(hcp),
                             "per_1000_compared_provisions": round(1000.0 * tot / comp, 4) if comp else None,
                             "definition": "group candidate AND second-reader status corroborated"}}
        out["cantons"][ct] = c
    out["lean"] = {"theorems": len(theorems), "cross_theorems": sum(1 for r in theorems if r["kind"] == "cross")}

    prec, portal = [], None
    for p in sorted(glob.glob(os.path.join(root, "council", "cantons", "*.json"))):
        try:
            j = json.load(open(p, encoding="utf-8"))
        except ValueError:
            continue
        items = j if isinstance(j, list) else ([j] if "class" in j and "pct" in j else []) + j.get("precision", []) \
            if isinstance(j, dict) else []
        for it in items:
            prec.append(it)
            ct = str(it.get("canton", "")).upper() if isinstance(it, dict) else ""
            if ct in out["cantons"]:
                out["cantons"][ct].setdefault("precision", []).append(it)
    pc = os.path.join(res, "portal_confirmation.json")
    if os.path.exists(pc):
        portal = json.load(open(pc, encoding="utf-8"))
    out["precision"] = prec
    if portal is not None:
        out["portal_confirmation"] = portal
    text = json.dumps(out, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    dest = os.path.join(root, "results", "counts_cantons.json")
    if not (os.path.exists(dest) and open(dest, encoding="utf-8").read() == text):
        with open(dest, "w", encoding="utf-8") as f:
            f.write(text)
    for ct in cts:
        c = out["cantons"][ct]
        print("%s: %d acts (%d compared, %d quarantined), %d compared provisions, %d findings%s" % (
            ct, c["acts"]["total"], c["acts"]["compared"], c["acts"]["quarantined"], c["provisions"]["compared"],
            c["findings"]["total"], "" if not c["corroboration"]["available"] else
            ", headline %d" % c["corroboration"]["headline"]["total"]))


if __name__ == "__main__":
    main()
