#!/usr/bin/env python3
"""Counts of the cantonal text checks -> results/cantons/textchecks.json (the only source of their numbers).

    python3 -I tools/counts_textchecks.py

Reads results/cantons/{status,dates,fedrefs,canrefs}/, results/dates_federal/, council/textrefs/precision.json
and the generated Lean claim modules (theorem counts). Deterministic. Rendered into README.md / CANTONS.md
by tools/render_cantons.py and into the site by tools/build_site_textchecks.py.
"""
import csv
import gzip
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "results" / "cantons"
OUT = R / "textchecks.json"
ALL = ["ZH", "BE", "LU", "UR", "SZ", "OW", "NW", "GL", "ZG", "FR", "SO", "BS", "BL", "SH", "AR", "AI",
       "SG", "GR", "AG", "TG", "TI", "VD", "VS", "NE", "GE", "JU"]
THRESHOLD = 90.0
FED_MAIN = ["act_repealed", "act_no_longer_in_sr", "act_status_unknown", "article_repealed", "article_absent",
            "act_outside_corpus", "recent_lt_1y"]
FED_APART = ["in_repeal_amend_or_transition_clause", "in_preamble", "citing_not_in_force", "citing_status_unknown"]
CAN_MAIN = ["target_repealed", "target_not_found", "target_not_in_force", "recent_lt_1y"]
CAN_APART = ["in_repeal_amend_or_transition_clause", "in_preamble", "citing_not_in_force"]


def j(p):
    p = ROOT / p
    return json.loads(p.read_text()) if p.exists() else {}


def csv_rows(p):
    p = ROOT / p
    if not p.exists():
        return []
    op = gzip.open if p.suffix == ".gz" else open
    with op(p, "rt", newline="") as f:
        return list(csv.DictReader(f))


def theorems(glob):
    n = 0
    for p in sorted(ROOT.glob(glob)):
        n += sum(1 for line in p.read_text().splitlines() if line.startswith("theorem "))
    return n


def wilson(k, n, z=1.96):
    import math
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, round(100 * (c - h) / d, 1)), min(100.0, round(100 * (c + h) / d, 1))


def main():
    acts = csv_rows("results/cantons/consistency/acts.csv")
    checked = defaultdict(set)
    for a in acts:
        checked[a["canton"]].add(a["number"])
    out = {"threshold": THRESHOLD, "cantons_checked": sorted(checked), "act_versions": len(acts)}

    # ---- official status of the citing acts
    st = j("results/cantons/status/summary.json")
    status_rows = {}
    for p in sorted((R / "status").glob("*.csv")):
        for r in csv_rows(p.relative_to(ROOT)):
            status_rows[(p.stem, r["number"])] = r
    stat = {}
    for ct in ALL:
        if ct in st.get("cantons", {}) or ct in st.get("page_cantons", {}):
            src = (st["cantons"][ct].get("source", "lexwork")) if ct in st.get("cantons", {}) else "page"
            whole = (st.get("cantons", {}) or {}).get(ct) or (st.get("page_cantons", {}) or {}).get(ct)
            c = Counter()
            for nr in sorted(checked.get(ct, ())):
                r = status_rows.get((ct, nr))
                off = r["official_status"] if r else "unknown"
                c[f"checked_{off}"] += 1
            stat[ct] = {"source": src, "table_acts": whole.get("acts", 0),
                        "official_in_force": whole.get("official_in_force", 0), "official_abrogated": whole.get("official_abrogated", 0),
                        "not_on_portal": whole.get("official_not_on_portal", 0),
                        "rendering_in_force_official_repealed": whole.get("disagree_rendering_in_force_official_repealed", 0),
                        "rendering_repealed_official_in_force": whole.get("disagree_rendering_repealed_official_in_force", 0),
                        "compared": whole.get("compared", 0),
                        "checked_acts": len(checked.get(ct, ())), "checked_in_force": c["checked_in_force"],
                        "checked_not_in_force": sum(v for k, v in c.items() if k != "checked_in_force")}
        else:
            stat[ct] = {"source": "none", "reason": st.get("not_readable", {}).get(ct, "no official status source read")}
    out["status"] = stat

    # ---- check 1: dates
    ds = j("results/cantons/dates/summary.json")
    pc = {(i["canton"], i["number"], i["where"], i["written"]): i["verdict"] for i in j("results/cantons/dates/portal_check.json").get("items", [])}
    finds = csv_rows("results/cantons/dates/findings.csv")
    dates = {}
    for ct in ALL:
        langs = {k.split("/")[1]: v for k, v in ds.get("cantons", {}).items() if k.split("/")[0] == ct}
        if not langs:
            continue
        f = [r for r in finds if r["canton"] == ct]
        dates[ct] = {"acts": sum(v.get("acts", 0) for v in langs.values()), "dates": sum(v.get("dates", 0) for v in langs.values()),
                     "impossible": len(f), "impossible_in_force": sum(1 for r in f if r["act_status"] == "in_force"),
                     "confirmed": sum(1 for r in f if pc.get((r["canton"], r["number"], r["where"], r["written"])) in ("official", "official_source")),
                     "items": [{"lang": r["lang"], "number": r["number"], "where": r["where"], "written": r["written"],
                                "class": r["class"], "act_status": r["act_status"],
                                "portal": pc.get((r["canton"], r["number"], r["where"], r["written"]), "not_checked"),
                                "page": r["page"]} for r in f]}
    tot = Counter()
    for v in ds.get("cantons", {}).values():
        tot.update(v)
    judged = sum(1 for v in pc.values() if v in ("official", "official_source", "rendering_only"))
    same = sum(1 for v in pc.values() if v in ("official", "official_source"))
    lo, hi = wilson(same, judged)
    prec = round(100 * same / judged, 1) if judged else None
    fedd = j("results/dates_federal/summary.json")
    fedf = csv_rows("results/dates_federal/findings.csv")
    out["dates"] = {"cantons": dates, "total": dict(sorted(tot.items())), "theorems_cantonal": ds.get("theorems"),
                    "impossible": len(finds), "portal_judged": judged, "portal_same": same, "precision": prec,
                    "wilson_low": lo, "wilson_high": hi,
                    # every finding was checked on the portal (a census, not a sample): each one confirmed is a finding
                    # about the official text; unconfirmed ones would stay unverified candidates
                    "published_as": ("findings (each checked on the official portal)" if judged == len(finds) and same == judged and judged
                                     else "findings" if prec is not None and prec >= THRESHOLD and judged >= 10 else "unverified candidates"),
                    "federal": {"acts": fedd.get("langs", {}).get("de", {}).get("acts"), "theorems": fedd.get("theorems"),
                                "dates": sum(v.get("dates", 0) for v in fedd.get("langs", {}).values()),
                                "impossible": len(fedf),
                                "items": [{"lang": r["lang"], "sr": r["sr"], "where": r["where"], "written": r["written"].replace("\n", " "),
                                           "class": r["class"], "page": r["page"]} for r in fedf]}}

    # ---- council precision (checks 2 and 3)
    prec = j("council/textrefs/precision.json")
    P = {(c["check"], c["lang"], c["class"]): c for c in prec.get("classes", [])}
    out["council_seats"] = prec.get("seats", {})

    def refs_block(check, main, apart):
        s = j(f"results/cantons/{check}/summary.json")
        rows = csv_rows(f"results/cantons/{check}/refs.csv.gz")
        per = {}
        for ct in ALL:
            langs = {k.split("/")[1]: v for k, v in s.get("cantons", {}).items() if k.split("/")[0] == ct}
            if not langs:
                continue
            c = Counter()
            for v in langs.values():
                c.update(v)
            per[ct] = {"acts": c["acts"], "references": sum(v for k, v in c.items() if k.startswith("class_")),
                       "resolved": sum(v for k, v in c.items() if k.startswith("class_") and k != "class_unresolved"),
                       "classes": {k[6:]: v for k, v in sorted(c.items()) if k.startswith("class_")}}
        by_lang = defaultdict(Counter)
        for r in rows:
            by_lang[r["lang"]][r["class"]] += 1
        classes = []
        for cls in main + apart + ["unresolved", "ok"]:
            for lang in ("de", "fr", "it"):
                n = by_lang[lang][cls]
                if not n:
                    continue
                p = P.get((check, lang, cls))
                classes.append({"class": cls, "lang": lang, "population": n, "sampled": cls in main,
                                "judged": p["judged"] if p else 0, "real": p["real"] if p else 0,
                                "artefact": p["artefact"] if p else 0, "legit": p["legit"] if p else 0,
                                "cannot": p["cannot"] if p else 0, "split": p["split"] if p else 0,
                                "precision": p["precision"] if p else None, "wilson_low": p["wilson_low"] if p else None,
                                "wilson_high": p["wilson_high"] if p else None,
                                "published_as": ("ok" if cls == "ok" else "unresolved" if cls == "unresolved" else
                                                 "kept apart" if cls not in main else
                                                 p["published_as"] if p else "unverified candidates")})
        note = Counter()
        for r in rows:
            if r["class"].startswith("note_"):
                note[r["class"]] += 1
        tot = Counter()
        for v in s.get("cantons", {}).values():
            tot.update(v)
        return {"cantons": per, "total": dict(sorted(tot.items())), "classes": classes, "notes": dict(sorted(note.items())),
                "age_days": s.get("age_days", {}), "not_checkable": s.get("not_checkable", {}), "snapshot": s.get("snapshot")}

    out["fedrefs"] = refs_block("fedrefs", FED_MAIN, FED_APART)
    out["canrefs"] = refs_block("canrefs", CAN_MAIN, CAN_APART)
    # the text-only layer (T_*) is counted on its own (results/cantons/textonly)
    out["lean"] = {"dates": theorems("ChLaw/Dates/C/[A-Z][A-Z]_*.lean") + theorems("ChLaw/Dates/C/Fed_*.lean"),
                   "fedrefs": theorems("ChLaw/Refs/C/[A-Z][A-Z]_[a-z][a-z].lean"),
                   "canrefs": theorems("ChLaw/Refs/C/CR_*.lean") + theorems("ChLaw/Refs/Cantons/*.lean")}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print("wrote", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
