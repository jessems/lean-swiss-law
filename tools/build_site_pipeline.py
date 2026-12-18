"""The data pipeline in numbers, for the "Method & data" page: site/data/pipeline.json.

    python3 -I tools/build_site_pipeline.py            write it
    python3 -I tools/build_site_pipeline.py --check    exit 1 if the committed file is out of date

Run it after build_site_atlas.py and build_site_coverage.py, whose output it reads.

Reads committed results only (no cache, no network) and checks the stages against each
other, so a number on the page is always the one in the result files:

  federal   data/plan.json, data/manifest.json, results/skipped.csv, results/counts.json,
            results/fedcons/counts.json, results/dates_federal/summary.json, site/data/summary.json
  cantonal  results/cantons/{consistency,dates,canrefs,fedrefs}/summary.json, results/cantons/textchecks.json,
            results/cantons/textonly/*.csv, results/cantons/status/summary.json,
            results/cantons/ti_history/summary.json, results/counts_cantons.json,
            results/cantons/pdf_layout/calibration.json, results/cantons/lexfind/agreement.json,
            site/data/atlas/index.json, site/data/coverage.json, site/data/cantons/summary.json
"""

import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
CT = RES / "cantons"
SITE = ROOT / "site" / "data"
OUT = SITE / "pipeline.json"

# The finding classes counted as findings (the rest are kept apart, unresolved or ok); as tools/counts_textchecks.py.
FED_MAIN = ["act_repealed", "act_no_longer_in_sr", "act_status_unknown", "article_repealed", "article_absent",
            "act_outside_corpus", "recent_lt_1y"]
CAN_MAIN = ["target_repealed", "target_not_found", "target_not_in_force", "recent_lt_1y"]
LEXWORK_TEXT = "lexwork"
PORTAL_READERS = {"lexwork", "ne-html"}  # supplement acts read from the portal's structured text


def load(p):
    return json.loads(Path(p).read_text())


def rows(p):
    p = Path(p)
    with (gzip.open(p, "rt", newline="") if p.suffix == ".gz" else p.open(newline="")) as f:
        return list(csv.DictReader(f))


def federal():
    plan = load(ROOT / "data/plan.json")
    manifest = load(ROOT / "data/manifest.json")
    counts = load(RES / "counts.json")
    fedcons = load(RES / "fedcons/counts.json")
    dates = load(RES / "dates_federal/summary.json")
    summary = load(SITE / "summary.json")
    skipped = Counter(r["reason"].split(":")[0] for r in rows(RES / "skipped.csv"))
    planned = len(plan["planned"])
    langs = ("de", "fr", "it")
    files = sum(len(a["files"]) for a in plan["planned"])
    nodes = {lang: sum(a["nodes"][lang] for a in manifest["acts"]) for lang in langs}
    acts = counts["acts"]
    assert plan["acts_in_force_non_treaty"] == acts["corpus"] == planned + len(plan["skipped"])
    assert files == 3 * planned and acts["checked"] == len(manifest["acts"])
    assert acts["skipped"] == skipped["empty_tree_de"] + skipped["plan"] and planned - skipped["empty_tree_de"] == acts["checked"]
    assert sum(nodes.values()) == summary["lean"]["nodes_total"]
    cls = counts["classes"]
    hl = summary["headline"]
    links = summary["links"]
    return {
        "snapshot": plan["snapshot"],
        "in_force": acts["corpus"],
        "no_xml": len(plan["skipped"]),
        "planned": planned,
        "xml_files": files,
        "empty": skipped["empty_tree_de"],
        "parsed": acts["checked"],
        "quarantined": acts["quarantined"],
        "nodes": nodes,
        "nodes_total": sum(nodes.values()),
        "index_entries": summary["lean"]["index_entries"],
        "theorems": {
            "structure": summary["lean"]["cross_theorems"],
            "links": summary["lean"]["link_theorems"],
            "numbering": fedcons["theorems"],
            "dates": dates["theorems"],
        },
        "structure": {
            "missing": cls["missing"]["total"],
            "missing_body": cls["missing"]["body"],
            "repealed_live": cls["repealed_live"]["total"],
            "repealed_live_body": cls["repealed_live"]["body"],
            "kept_apart": summary["kept_apart"]["total_kept_apart"],
            "headline_pairs": hl["total_pairs"],
            "headline_provisions": hl["unique_provisions"],
            "headline_acts": summary["funnel"]["with_headline_finding"],
        },
        "links": {"total": links["total"], "repealed": links["1"], "outside": links["2"], "in_corpus": links["3"]},
        "numbering": {
            "articles": fedcons["kept_apart"]["articles_checked"],
            "lists": fedcons["kept_apart"]["lists_checked"],
            "findings": fedcons["findings_total"],
        },
        "dates": {
            "dates": sum(v["dates"] for v in dates["langs"].values()),
            "impossible": sum(v["invalid_body"] for v in dates["langs"].values()),
        },
        "tierb": {
            "figure_provisions": summary["tierb"]["figures"]["provisions_compared"],
            "figure_differences": summary["tierb"]["figures"]["with_differences"],
        },
    }


def cantonal():
    cons = load(CT / "consistency/summary.json")
    dates = load(CT / "dates/summary.json")
    tdates = load(CT / "textonly/dates_summary.json")
    assert load(RES / "dates_federal/summary.json")["theorems"] + load(CT / "dates/summary.json")["theorems"] == load(
        CT / "textchecks.json")["lean"]["dates"]
    tchecks = load(CT / "textchecks.json")
    status = load(CT / "status/summary.json")
    ti = load(CT / "ti_history/summary.json")
    bil = load(RES / "counts_cantons.json")
    atlas = load(SITE / "atlas/index.json")["cantons"]
    cov = load(SITE / "coverage.json")
    sources = load(SITE / "cantons/summary.json")["sources"]
    textonly = rows(CT / "textonly/acts.csv")
    zh = rows(CT / "textonly/zh_pdf.csv")
    missing = rows(CT / "textonly/missing_official.csv")
    calib = load(CT / "pdf_layout/calibration.json")
    # the items reader read blind by a three-model council (tools/council_items.py): agreement per stratum
    council = load(ROOT / "council" / "items" / "precision.json")["strata"]
    lexfind_agree = load(CT / "lexfind/agreement.json")

    # 1. ingest: where the text of each canton and language comes from
    text_source = cons["sources"]
    by_source = Counter()
    versions = Counter()
    for key, src in text_source.items():
        n = cons["cantons"][key]["acts"]
        by_source[src] += n
        versions[key.split("/")[0]] += n
    assert sum(by_source.values()) == cons["theorems"] == dates["total"]["acts"] == tchecks["act_versions"]
    read_pdf = [r for r in textonly if r["status"] == "read"]
    pdf_by = Counter(r["source"] for r in read_pdf)
    assert len(read_pdf) == tdates["total"]["acts"]

    # 2. status: the official index of each canton
    st = status["cantons"]
    lexwork_status = sorted(c for c, v in st.items() if v.get("source", "lexwork") == "lexwork")
    status_rows = sum(v["acts"] for v in st.values()) + sum(v["acts"] for v in status["page_cantons"].values())
    in_force = sum(v["official_in_force"] for v in st.values()) + sum(
        v["official_in_force"] for v in status["page_cantons"].values())
    repealed = sum(v.get("official_abrogated", 0) for v in st.values())
    compared = sum(v["compared"] for v in st.values()) + sum(v["compared"] for v in status["page_cantons"].values())
    disagree = sum(v.get("disagree_rendering_repealed_official_in_force", 0) + v.get(
        "disagree_rendering_in_force_official_repealed", 0) for v in list(st.values()) + list(status["page_cantons"].values()))

    # 3. checks
    def refs(name, tot=None):
        tot = tot or tchecks[name]["total"]
        cls = {k[len("class_"):]: v for k, v in tot.items() if k.startswith("class_")}
        main = CAN_MAIN if name == "canrefs" else FED_MAIN
        found = sum(cls.values())
        resolved = found - cls["unresolved"]
        flagged = sum(cls.get(c, 0) for c in main)
        notes = sum(v for c, v in cls.items() if c.startswith("note_"))
        return {
            "acts": tot["acts"],
            "found": found,
            "resolved": resolved,
            "ok": cls["ok"],
            "flagged": flagged,
            "kept_apart": resolved - cls["ok"] - flagged - notes,
            "in_notes": notes,
            "theorems": tchecks["lean"][name] if tot is tchecks[name]["total"] else None,
        }

    can = refs("canrefs")
    fed = refs("fedrefs")
    fed["pdf"] = refs("fedrefs", load(CT / "textonly/fedrefs_summary.json")["total"])
    impossible = tchecks["dates"]["impossible"]
    bilingual = {
        c: {
            "languages": v["languages"],
            "acts": v["acts"]["compared"],
            "provisions": v["provisions"]["compared"],
            "candidates": v["corroboration"]["candidates"],
            "corroborated": v["corroboration"]["headline"]["total"],
        }
        for c, v in bil["cantons"].items()
    }

    # 4. coverage
    text_kinds = Counter(r[3] for code, c in cov["collections"].items() if code != "CH" for r in c["rows"])
    pairs = sum(text_kinds.values())
    assert pairs + len(cov["collections"]["CH"]["rows"]) == len({(c, r[0]) for c, v in cov["collections"].items() for r in v["rows"]})
    cantons = []
    for code, a in sorted(atlas.items()):
        rows_ = cov["collections"].get(code, {"rows": []})["rows"]
        kinds = Counter(r[3] for r in rows_)
        langs = sorted(k.split("/")[1] for k in text_source if k.startswith(code + "/"))
        cantons.append({
            "code": code,
            "text": sorted({text_source[f"{code}/{lang}"] for lang in langs}) or (
                ["blocked"] if a["scope"] == "blocked" else ["pdf"]),
            "languages": langs,
            "scope": a["scope"],
            "status": st.get(code, {}).get("source", "lexwork") if code in st else (
                "page" if code in status["page_cantons"] else ""),
            "listed": a.get("listed"),
            "read": kinds["read"],
            "versions": versions.get(code, 0),
            "pdf": kinds["pdfText"],
            "other": sum(v for k, v in kinds.items() if k not in ("read", "pdfText")),
            "acts": len(rows_),
        })
    assert sum(c["read"] for c in cantons) == text_kinds["read"]
    return {
        "snapshot": sources["primary"]["snapshot_date"],
        "rendering": {k: sources["primary"][k] for k in ("repo", "commit_short", "commit_date", "licence")},
        "second_reader": {k: sources["second_reader"][k] for k in ("repo", "commit_short", "version_date", "licence")},
        "ingest": {
            "cantons": len(atlas),
            "structured_versions": cons["theorems"],
            "by_source": dict(by_source),
            "cantons_by_source": {s: sorted({k.split("/")[0] for k, v in text_source.items() if v == s})
                                  for s in sorted(set(text_source.values()))},
            "pdf_versions": len(read_pdf),
            "pdf_by_source": dict(pdf_by),
            "zh_pdfs": sum(r["status"] == "ok" for r in zh),
            "zh_pdf_bytes": sum(int(r["bytes"] or 0) for r in zh if r["status"] == "ok"),
            "official_missing": sum(r["status"] == "ok" for r in missing),
            "not_read": status["not_readable"],
            # structure read from the layout of PDFs (tools/pdf_layout.py), calibrated on acts that
            # also have an official structured text
            "layout": {key: cons["cantons"][key]["acts"] for key, src in sorted(text_source.items())
                       if src in ("pdf-layout", "lexfind-pdf")},
            "layout_calibration": {k: calib["total"][k] for k in ("acts", "findings_equal")},
            "items_council": {k: {f: v[f] for f in ("judged", "agree", "wilson_low", "wilson_high")}
                              for k, v in council.items()},
            # PDF-only acts of the other cantons added to their canton's module (tools/pdf_layout.py supplement)
            # (read from PDFs, of which by numbered items; read from the portal's structured record)
            "layout_supplement": {"acts": sum(n for v in cons.get("supplements", {}).values()
                                              for r, n in v.get("by_reader", {}).items() if r not in PORTAL_READERS),
                                  "cantons": len({k.split("/")[0] for k, v in cons.get("supplements", {}).items()
                                                  if set(v.get("by_reader", {})) - PORTAL_READERS}),
                                  "items": sum(v.get("items", 0) for v in cons.get("supplements", {}).values()),
                                  "portal": sum(n for v in cons.get("supplements", {}).values()
                                                for r, n in v.get("by_reader", {}).items() if r in PORTAL_READERS)},
        },
        "status": {
            "cantons": len(st) + len(status["page_cantons"]),
            "lexwork": lexwork_status,
            "rows": status_rows,
            "in_force": in_force,
            "repealed": repealed,
            "compared": compared,
            "disagree": disagree,
            "ti": {k: ti[k] for k in ("copies", "first_copy", "last_copy", "left_the_collection")} | {
                "old_states": len(ti["per_old_state"]), "old_numbers": ti["old_numbering"]["aliases"]},
            "none": sorted(status["not_readable"]),
            "lexfind": sorted(c for c, v in st.items() if v.get("source") == "lexfind"),
            "pages": sorted(c for c, v in st.items() if v.get("source") in ("zh-page", "ju-page")),
            "lexfind_agreement": {"acts": lexfind_agree["total"]["agree"] + lexfind_agree["total"]["disagree"],
                                  "agree": lexfind_agree["total"]["agree"]},
        },
        "checks": {
            "numbering": {"versions": cons["theorems"], "theorems": cons["theorems"],
                          "articles": sum(v.get("articles", 0) for v in cons["cantons"].values()),
                          "findings": cons["total_findings"]},
            "dates": {"versions": dates["total"]["acts"] + tdates["total"]["acts"],
                      "theorems": dates["theorems"] + tdates["theorems"],
                      "dates": dates["total"]["dates"] + tdates["total"]["dates"],
                      "impossible": impossible},
            "fedrefs": fed,
            "canrefs": can,
            "bilingual": {"theorems": bil["lean"]["cross_theorems"], "cantons": bilingual,
                          "acts": sum(v["acts"] for v in bilingual.values()),
                          "provisions": sum(v["provisions"] for v in bilingual.values()),
                          "corroborated": sum(v["corroborated"] for v in bilingual.values())},
        },
        "coverage": {"pairs": pairs, "text": dict(text_kinds),
                     # cells of the cantonal rows per test: not run (-1), nothing to check (-3)
                     "missing": {t: sum(r[7][i] == -1 for code, c in cov["collections"].items() if code != "CH" for r in c["rows"])
                                 for i, t in enumerate(cov["tests"]) if t in ("dates", "numbering", "references", "local")},
                     "nothing": {t: sum(r[7][i] == -3 for code, c in cov["collections"].items() if code != "CH" for r in c["rows"])
                                 for i, t in enumerate(cov["tests"]) if t in ("dates", "numbering")}},
        "per_canton": cantons,
    }


def main():
    fed = federal()
    can = cantonal()
    text = json.dumps({"federal": fed, "cantonal": can}, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    if "--check" in sys.argv[1:]:
        if not OUT.exists() or OUT.read_text() != text:
            sys.exit(f"{OUT.relative_to(ROOT)} is out of date: run python3 -I tools/build_site_pipeline.py")
        print(f"{OUT.relative_to(ROOT)} current")
        return
    OUT.write_text(text)
    print(f"wrote {OUT.relative_to(ROOT)}: federal {fed['in_force']} acts, {fed['xml_files']} XML files; "
          f"cantonal {can['ingest']['structured_versions']} structured + {can['ingest']['pdf_versions']} PDF versions")


if __name__ == "__main__":
    main()
