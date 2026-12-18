#!/usr/bin/env python3
"""Site data for the numbering-consistency layer -> site/data/cantons/consistency.json

    python3 -I tools/build_site_consistency.py   (also called by tools/build_site.py)

One entry per canton (all 26): checked or not checkable (with the reason), per language the acts
checked and findings per kind, the acts with an article-numbering gap and their rate per 100 acts
(the map value), and the article-gap findings themselves with their portal verdict where sampled.
Numbers come only from results/cantons/consistency/{summary.json,findings.csv.gz,precision.json,
ne_portal.json} (the last: Neuchâtel's findings checked on the official portal, tools/ne_portal.py).
Classes are published as findings only at >= 90 % measured precision; the others are
"unverified candidates". Deterministic.
"""
import csv
import gzip
import json
from collections import Counter, defaultdict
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


def _first_theorem(path):
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("theorem "):
            return line
    raise SystemExit(f"no theorem in {path}")


def lean_showcase():
    """Real generated theorems, copied verbatim from the Lean sources (deterministic choice):
    the shortest federal comparison with a finding, the cantonal comparison of BE 945.1-1 (the
    difference confirmed on the official portal), and the shortest numbering theorem with a finding
    read from an official portal (Ticino)."""
    empty = '= some [⟨"de", "fr", [], []⟩, ⟨"fr", "de", [], []⟩, ⟨"de", "it", [], []⟩, ⟨"it", "de", [], []⟩, ⟨"fr", "it", [], []⟩, ⟨"it", "fr", [], []⟩]'
    fed = []
    for f in sorted((ROOT / "ChLaw" / "C").glob("*.lean")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.startswith("theorem cross_ok") and empty not in line:
                fed.append((len(line), f.name, line))
    _, fname, fline = min(fed)
    actid = fname[2:-5]
    sr = ""
    for r in csv.reader(open(ROOT / "results" / "acts.csv")):
        if r and r[0] == actid:
            sr = r[1]
    cpath = ROOT / "ChLaw" / "Cantons" / "C" / "A_be_945_1_1.lean"
    num = []
    for line in (ROOT / "ChLaw" / "Consistency" / "C" / "TI_it.lean").read_text(encoding="utf-8").splitlines():
        if line.startswith("theorem ") and "= [] :=" not in line:
            num.append((len(line), line))
    nline = min(num)[1]
    m = __import__("re").match(r"theorem x_(\S+)_ok", nline)
    return [
        {"kind": "federal", "where": f"SR {sr}", "file": f"ChLaw/C/{fname}", "line": fline},
        {"kind": "cantonal", "where": "BE 945.1-1", "file": "ChLaw/Cantons/C/A_be_945_1_1.lean", "line": _first_theorem(cpath)},
        {"kind": "numbering", "where": "TI " + m.group(1).replace("_", "."), "file": "ChLaw/Consistency/C/TI_it.lean", "line": nline},
    ]


def main():
    summ = json.loads((RES / "summary.json").read_text())
    prec = json.loads((RES / "precision.json").read_text())
    verdict = {(i["canton"], i["lang"], i["number"], i["kind"], i["where"], i["from"], i["to"]): i["verdict"]
               for i in prec["items"]}
    nep = RES / "ne_portal.json"  # Neuchâtel: every finding of the rendering checked on rsn.ne.ch
    ne_verdict = {}
    if nep.exists():
        ne_verdict = {(i["number"], i["kind"], i["where"], str(i["from"]), str(i["to"])): (i["verdict"], i["page"])
                      for i in json.loads(nep.read_text())["items"]}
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
                nv, page = ne_verdict.get((r["number"], r["kind"], r["where"], r["from"], r["to"]), ("unclear", ""))
                v = {"confirmed": "official", "artefact": "rendering"}.get(nv, "portal_unreachable")
            elif src == "lexfind-pdf":  # a third-party copy of the official PDF: not confirmed
                v, page = "read_from_copy", r.get("page", "")
            else:
                v, page = "read_from_official", r.get("page", "")
            gaps[r["canton"]].append({"lang": r["lang"], "number": r["number"], "from": int(r["from"]),
                                      "to": int(r["to"]), "portal": v, "portal_page": page})
            acts_gap[r["canton"]].add(r["number"])
    not_numbered = []
    if (RES / "not_numbered.csv").exists():
        with open(RES / "not_numbered.csv", newline="", encoding="utf8") as f:
            not_numbered = list(csv.DictReader(f))
    numbers = defaultdict(set)
    for r in csv.DictReader(open(RES / "acts.csv", encoding="utf8")):
        numbers[r["canton"]].add(r["number"])
    out = {"threshold": THRESHOLD, "kinds": kinds, "cantons": {}}
    for ct in ALL:
        langs = {k.split("/")[1]: v for k, v in summ["cantons"].items() if k.split("/")[0] == ct}
        if not langs:
            out["cantons"][ct] = {"status": "not_checkable", "reason": summ["not_checkable"].get(ct, "not in the source")}
            continue
        # an act counts once even when only one language was read (VS: 13 French acts from LexWork)
        acts = len(numbers[ct])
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
        sup = [v for k, v in summ.get("supplements", {}).items() if k.split("/")[0] == ct]
        left = Counter(r["reason"] for r in not_numbered if r["canton"] == ct)
        if sup or left:
            # act versions the main source lacks, read from a PDF or the portal's structured record
            # (tools/pdf_layout.py supplement), and the PDF-only versions with nothing to number
            by = Counter()
            for v in sup:
                by.update(v.get("by_reader", {}))
            out["cantons"][ct]["supplement"] = {
                "versions": sum(by.values()), "portal": by["lexwork"] + by["ne-html"],
                "pdf": sum(by.values()) - by["lexwork"] - by["ne-html"], "items": sum(v.get("items", 0) for v in sup),
                "nothing": left["no_articles"], "unreadable": left["ziffern_unreadable"]}
    # Lean: theorem totals (from the results files) and a few generated theorems shown verbatim
    fed = json.loads((ROOT / "results" / "counts.json").read_text())["lean"]["theorems"]
    cant = json.loads((ROOT / "results" / "counts_cantons.json").read_text())["lean"]["theorems"]
    fcp = ROOT / "results" / "fedcons" / "counts.json"
    fedn = json.loads(fcp.read_text())["theorems"] if fcp.exists() else 0
    out["lean"] = {"federal": fed, "cantonal_comparison": cant, "numbering": summ["theorems"],
                   "federal_numbering": fedn, "total": fed + cant + summ["theorems"] + fedn}
    out["lean"]["showcase"] = lean_showcase()
    OUT.write_text(json.dumps(out, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}: {sum(1 for v in out['cantons'].values() if v['status'] == 'checked')} cantons checked")


if __name__ == "__main__":
    main()
