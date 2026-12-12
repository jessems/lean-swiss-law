#!/usr/bin/env python3
"""Build static site data for the Federal findings overview page (#/federal).

Usage (isolated, Python 3 standard library only):
    python3 -I tools/build_site_federal.py   (also called by tools/build_site.py)

Outputs under site/data/federal/:
  - overview.json         All federal classes grouped into 3 disjoint bands (published,
                          unverified, counts), 8 worked examples (1 per published class),
                          and all acts with >= 1 published finding (per-class counts,
                          never summed across classes).
  - impossible_date.json  All 3 federal impossible calendar date occurrences.
  - links_repealed.json   All 1,349 footnote links to federal acts no longer in force.
  - links_outside.json    Top 500 footnote links to acts outside the corpus (full list in CSV).
  - tierb_figures.json    Top 500 body Tier B figure-difference candidates (full list in CSV).
  - tierb_refs_de.json    All 332 body German plain-text reference candidates (missing/repealed).
  - tierb_refs_fr.json    All 442 body French plain-text reference candidates (missing/repealed).
  - tierb_refs_it.json    All 462 body Italian plain-text reference candidates (missing/repealed).

Every number is computed or cross-checked from results/ and council/; any mismatch exits
non-zero. Output is deterministic and sorted. No cantonal numbers are included.
"""

import collections
import csv
import gzip
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
SITE_DATA = ROOT / "site" / "data"
OUT_DIR = SITE_DATA / "federal"
DL_DIR = SITE_DATA / "downloads"

LANGS = ("de", "fr", "it")
THRESHOLD = 90.0
TOP_LIMIT = 500

FEDCONS_KEPT_APART = {"dup_eid_generated", "dup_eid_restart"}
FEDCONS_PUBLISHED_ORDER = ("article_gap", "paragraph_gap", "label_order", "dup_label", "dup_eid")
FEDCONS_UNVERIFIED_ORDER = (
    "article_suffix_gap",
    "article_suffix_start",
    "paragraph_start",
    "paragraph_order",
    "paragraph_suffix_start",
    "label_gap",
    "label_start",
    "dup_paragraph",
)
FEDCONS_OTHER_CTX_ONLY_ORDER = ("article_start", "label_suffix_start")
FEDCONS_KEPT_APART_ORDER = ("dup_eid_generated", "dup_eid_restart")


def fail(msg: str) -> None:
    print(f"ERROR (build_site_federal): {msg}", file=sys.stderr)
    sys.exit(1)


def check_eq(label: str, actual, expected) -> None:
    if actual != expected:
        fail(f"Consistency mismatch for {label}: computed {actual!r} != expected {expected!r}")


def sr_sort_key(sr: str, actid: str = "") -> tuple:
    parts = tuple(sr.split("."))
    return (parts, actid)


def sr_num_sort_key(sr: str, actid: str = "") -> tuple:
    parts = tuple((0, int(p)) if p.isdigit() else (1, p) for p in sr.split("."))
    return (parts, actid)


def eli_from_consolidation(cons_url: str) -> str:
    path = cons_url.split("fedlex.data.admin.ch/")[-1].strip("/")
    parts = path.split("/")
    if len(parts) >= 5 and re.fullmatch(r"\d{8}", parts[-1]):
        return "/".join(parts[:-1])
    return path


def fedlex_anchor_url(eli: str, lang: str, eid: str = "") -> str:
    base = f"https://www.fedlex.admin.ch/{eli}/{lang}"
    if not eid:
        return base
    return f"{base}#{eid.replace('/', '_')}"


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    path.write_text(text + "\n", encoding="utf-8")


def main() -> None:
    counts = json.loads((RES / "counts.json").read_text(encoding="utf-8"))
    fc_counts = json.loads((RES / "fedcons" / "counts.json").read_text(encoding="utf-8"))
    fd_summary = json.loads((RES / "dates_federal" / "summary.json").read_text(encoding="utf-8"))
    tb_fig_summary = json.loads((RES / "tierb_figures_summary.json").read_text(encoding="utf-8"))
    tb_refs_summary = json.loads((RES / "tierb_refs_summary.json").read_text(encoding="utf-8"))
    snapshot = (ROOT / "SNAPSHOT").read_text(encoding="utf-8").strip()

    check_eq("snapshot.counts", snapshot, counts["snapshot"])
    check_eq("snapshot.fedcons", snapshot, fc_counts["snapshot"])

    # Cross-check federal dates against results/cantons/textchecks.json if present (federal field only)
    tc_path = RES / "cantons" / "textchecks.json"
    if tc_path.exists():
        tc_fed = json.loads(tc_path.read_text(encoding="utf-8"))["dates"]["federal"]
        fd_dates_total = sum(fd_summary["langs"][l]["dates"] for l in LANGS)
        fd_invalid_total = sum(fd_summary["langs"][l]["invalid_body"] for l in LANGS)
        check_eq("dates_federal.dates", fd_dates_total, tc_fed["dates"])
        check_eq("dates_federal.impossible", fd_invalid_total, tc_fed["impossible"])
        check_eq("dates_federal.theorems", fd_summary["theorems"], tc_fed["theorems"])

    # Copy additional federal CSV downloads so every class in the table has a direct download
    DL_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(RES / "fedcons" / "findings.csv.gz", DL_DIR / "fedcons_findings.csv.gz")
    shutil.copyfile(RES / "dates_federal" / "findings.csv", DL_DIR / "dates_federal_findings.csv")

    # Load acts metadata (acts.csv + multilingual titles/shorts from site/data/search_index.json)
    acts_csv = {}
    with (RES / "acts.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            acts_csv[r["actid"]] = {
                "actid": r["actid"],
                "sr": r["sr"],
                "eli": eli_from_consolidation(r["consolidation"]),
                "title_default": r["title"],
                "dup_conflict": r["dup_conflict"] == "1",
            }
    check_eq("acts.checked", len(acts_csv), counts["acts"]["checked"])

    act_titles = {}
    act_shorts = {}
    search_idx_path = SITE_DATA / "search_index.json"
    if search_idx_path.exists():
        sidx = json.loads(search_idx_path.read_text(encoding="utf-8"))
        for row in sidx.get("rows", []):
            # [actid, sr, sr1, s_de, s_fr, s_it, t_de, t_fr, t_it, nodes, hl_m, hl_r, ka, dup]
            aid = row[0]
            act_shorts[aid] = {"de": row[3], "fr": row[4], "it": row[5]}
            act_titles[aid] = {"de": row[6], "fr": row[7], "it": row[8]}
    for aid, info in acts_csv.items():
        if aid not in act_titles:
            t = info["title_default"]
            act_titles[aid] = {"de": t, "fr": t, "it": t}
            act_shorts[aid] = {"de": "", "fr": "", "it": ""}

    # -----------------------------------------------------------------------
    # 1. Cross-language structural differences (results/faults_structure.csv.gz)
    # -----------------------------------------------------------------------
    hl_m_pairs = 0
    hl_r_pairs = 0
    hl_m_provs: set[tuple[str, str]] = set()
    hl_r_provs: set[tuple[str, str]] = set()
    hl_m_acts: set[str] = set()
    hl_r_acts: set[str] = set()
    hl_m_by_act = collections.Counter()
    hl_r_by_act = collections.Counter()
    hl_m_provs_by_act: dict[str, set[str]] = collections.defaultdict(set)
    hl_r_provs_by_act: dict[str, set[str]] = collections.defaultdict(set)

    ka_nonbody_n = 0
    ka_nonbody_acts: set[str] = set()
    ka_nonbody_by_ctx = collections.Counter()
    ka_gen_n = 0
    ka_gen_acts: set[str] = set()
    ka_dup_n = 0
    ka_dup_acts: set[str] = set()

    with gzip.open(RES / "faults_structure.csv.gz", "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            aid = r["actid"]
            cls = r["class"]
            ctx = r["ctx"]
            is_dup = r["dup_conflict"] == "1"
            is_gen = r["generated_id"] == "1"
            if ctx == "body" and not is_dup and not is_gen:
                if cls == "missing":
                    hl_m_pairs += 1
                    hl_m_provs.add((aid, r["eid"]))
                    hl_m_acts.add(aid)
                    hl_m_by_act[aid] += 1
                    hl_m_provs_by_act[aid].add(r["eid"])
                elif cls == "repealed_live":
                    hl_r_pairs += 1
                    hl_r_provs.add((aid, r["eid"]))
                    hl_r_acts.add(aid)
                    hl_r_by_act[aid] += 1
                    hl_r_provs_by_act[aid].add(r["eid"])
                else:
                    fail(f"Unexpected fault class {cls!r}")
            else:
                if ctx != "body":
                    ka_nonbody_n += 1
                    ka_nonbody_acts.add(aid)
                    ka_nonbody_by_ctx[ctx] += 1
                elif is_dup:
                    ka_dup_n += 1
                    ka_dup_acts.add(aid)
                else:
                    ka_gen_n += 1
                    ka_gen_acts.add(aid)

    check_eq("headline.missing.body", hl_m_pairs, counts["headline"]["missing"]["body"])
    check_eq("headline.repealed_live.body", hl_r_pairs, counts["headline"]["repealed_live"]["body"])
    check_eq(
        "ka.generated_id.body",
        ka_gen_n,
        counts["generated_id"]["missing_body"] + counts["generated_id"]["repealed_live_body"],
    )
    check_eq(
        "ka.dup_conflict.body",
        ka_dup_n,
        counts["dup_conflict"]["missing_body"] + counts["dup_conflict"]["repealed_live_body"],
    )

    prec_by_cls: dict[str, list[dict]] = collections.defaultdict(list)
    for p in counts["precision"]:
        prec_by_cls[p["class"]].append(p)
    # Use the latest round (round 2 for missing)
    prec_missing = sorted(prec_by_cls["missing"], key=lambda x: x.get("round", 0))[-1]
    prec_repealed = prec_by_cls["repealed_live"][-1]
    prec_tb_fig = prec_by_cls["tierb_figures"][-1]
    prec_tb_refs_de = prec_by_cls["tierb_refs_de"][-1]

    # -----------------------------------------------------------------------
    # 2. Federal numbering & duplicates (results/fedcons/findings.csv.gz)
    # -----------------------------------------------------------------------
    fc_body_cnt = collections.Counter()
    fc_total_cnt = collections.Counter()
    fc_body_acts: dict[str, set[str]] = collections.defaultdict(set)
    fc_all_acts: dict[str, set[str]] = collections.defaultdict(set)
    fc_pub_by_act: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    fc_other_ctx_non_ka_cnt = 0
    fc_other_ctx_non_ka_acts: set[str] = set()
    fc_rows_by_key: dict[tuple[str, str, str, str], dict] = {}

    with gzip.open(RES / "fedcons" / "findings.csv.gz", "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            c = r["class"]
            aid = r["actid"]
            fc_total_cnt[c] += 1
            fc_all_acts[c].add(aid)
            if r["ctx"] == "body":
                fc_body_cnt[c] += 1
                fc_body_acts[c].add(aid)
                if c in FEDCONS_PUBLISHED_ORDER:
                    fc_pub_by_act[aid][c] += 1
                key = (c, r["sr"], r["lang"], r["eid"])
                if key not in fc_rows_by_key:
                    fc_rows_by_key[key] = r
            elif c not in FEDCONS_KEPT_APART and c not in FEDCONS_OTHER_CTX_ONLY_ORDER:
                fc_other_ctx_non_ka_cnt += 1
                fc_other_ctx_non_ka_acts.add(aid)

    for k, v in fc_counts["classes"].items():
        check_eq(f"fedcons.{k}.body", fc_body_cnt[k], v["body"])
        check_eq(f"fedcons.{k}.total", fc_total_cnt[k], v["total"])

    # Verify our partition of fedcons non-zero classes is exhaustive
    accounted_fc = (
        set(FEDCONS_PUBLISHED_ORDER)
        | set(FEDCONS_UNVERIFIED_ORDER)
        | set(FEDCONS_OTHER_CTX_ONLY_ORDER)
        | set(FEDCONS_KEPT_APART_ORDER)
    )
    nonzero_fc = {k for k, v in fc_counts["classes"].items() if v["total"] > 0}
    check_eq("fedcons.nonzero_classes_partition", accounted_fc, nonzero_fc)
    zero_fc = sorted(k for k, v in fc_counts["classes"].items() if v["total"] == 0)

    # -----------------------------------------------------------------------
    # 3. Federal impossible dates (results/dates_federal/findings.csv)
    # -----------------------------------------------------------------------
    fd_rows = []
    fd_acts: set[str] = set()
    fd_by_act = collections.Counter()
    with (RES / "dates_federal" / "findings.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            aid = r["actid"]
            fd_acts.add(aid)
            fd_by_act[aid] += 1
            fd_rows.append(
                {
                    "actid": aid,
                    "sr": r["sr"],
                    "lang": r["lang"],
                    "where": r["where"],
                    "cls": r["class"],
                    "written": r["written"],
                    "day": int(r["day"]),
                    "month": int(r["month"]),
                    "year": int(r["year"]),
                    "link": r["page"],
                    "excerpt": r["excerpt"],
                    "titles": act_titles[aid],
                    "shorts": act_shorts[aid],
                }
            )
    fd_rows.sort(key=lambda x: (sr_num_sort_key(x["sr"], x["actid"]), x["lang"], x["where"]))
    fd_expected = sum(fd_summary["langs"][l]["invalid_body"] for l in LANGS)
    check_eq("dates_federal.rows", len(fd_rows), fd_expected)

    # -----------------------------------------------------------------------
    # 4. Footnote links (results/links.csv.gz)
    # -----------------------------------------------------------------------
    link_status_cnt = collections.Counter()
    link_status_acts: dict[str, set[str]] = collections.defaultdict(set)
    links_repealed_rows = []
    links_outside_rows = []

    with gzip.open(RES / "links.csv.gz", "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            st = r["status"]
            aid = r["actid"]
            link_status_cnt[st] += 1
            link_status_acts[st].add(aid)
            if st == "1":
                eli = acts_csv[aid]["eli"]
                links_repealed_rows.append([aid, r["sr"], r["lang"], r["site"], r["target"], eli])
            elif st == "2":
                eli = acts_csv[aid]["eli"]
                links_outside_rows.append([aid, r["sr"], r["lang"], r["site"], r["target"], eli])

    for st in ("0", "1", "2", "3"):
        check_eq(f"links.{st}", link_status_cnt[st], counts["links"][st])

    links_repealed_rows.sort(key=lambda x: (sr_num_sort_key(x[1], x[0]), x[2], x[3], x[4]))
    links_outside_rows.sort(key=lambda x: (sr_num_sort_key(x[1], x[0]), x[2], x[3], x[4]))

    # -----------------------------------------------------------------------
    # 5. Tier B figures (results/tierb_figures.csv.gz)
    # -----------------------------------------------------------------------
    tb_fig_all_cnt = 0
    tb_fig_body_cnt = 0
    tb_fig_all_acts: set[str] = set()
    tb_fig_body_acts: set[str] = set()
    tb_fig_body_rows = []

    with gzip.open(RES / "tierb_figures.csv.gz", "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            aid = r["actid"]
            tb_fig_all_cnt += 1
            tb_fig_all_acts.add(aid)
            if r["ctx"] == "body":
                tb_fig_body_cnt += 1
                tb_fig_body_acts.add(aid)
                eli = acts_csv[aid]["eli"]
                tb_fig_body_rows.append(
                    [
                        aid,
                        r["sr"],
                        r["eid"],
                        r["diff_class"],
                        r["odd_lang"],
                        r["diff_types"],
                        r["figures_de"],
                        r["figures_fr"],
                        r["figures_it"],
                        eli,
                    ]
                )

    check_eq("tierb.figures.all", tb_fig_all_cnt, counts["tierb"]["figures"]["with_differences"])
    check_eq("tierb.figures.body", tb_fig_body_cnt, counts["tierb"]["figures"]["body"])
    check_eq("tierb.figures.all_vs_summary", tb_fig_all_cnt, tb_fig_summary["provisions_with_differences"])
    tb_fig_body_rows.sort(key=lambda x: (sr_num_sort_key(x[1], x[0]), x[2]))

    # -----------------------------------------------------------------------
    # 6. Tier B plain-text references (results/tierb_refs_{de,fr,it}.csv.gz)
    # -----------------------------------------------------------------------
    tb_refs_stats = {}
    tb_refs_rows_by_lang = {}
    for lang in LANGS:
        total_r = 0
        body_missing = 0
        body_repealed = 0
        all_flagged = 0
        body_acts: set[str] = set()
        rows_out = []
        with gzip.open(RES / f"tierb_refs_{lang}.csv.gz", "rt", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                total_r += 1
                c = r["class"]
                if c in ("target_missing", "target_repealed"):
                    all_flagged += 1
                    if r["ctx"] == "body":
                        aid = r["actid"]
                        body_acts.add(aid)
                        if c == "target_missing":
                            body_missing += 1
                        else:
                            body_repealed += 1
                        eli = acts_csv[aid]["eli"]
                        t_sr = acts_csv[r["target_actid"]]["sr"] if r["target_actid"] in acts_csv else ""
                        rows_out.append(
                            [
                                aid,
                                r["sr"],
                                r["eid"],
                                c,
                                r["span"],
                                r["target"],
                                r["target_actid"],
                                t_sr,
                                eli,
                            ]
                        )
        check_eq(f"tierb.refs.{lang}.total", total_r, counts["tierb"]["refs"][lang]["refs"])
        check_eq(
            f"tierb.refs.{lang}.body.target_missing",
            body_missing,
            counts["tierb"]["refs"][lang]["body"]["target_missing"],
        )
        check_eq(
            f"tierb.refs.{lang}.body.target_repealed",
            body_repealed,
            counts["tierb"]["refs"][lang]["body"]["target_repealed"],
        )
        check_eq(
            f"tierb.refs.{lang}.summary_total",
            total_r,
            tb_refs_summary["languages"][lang]["refs"],
        )
        rows_out.sort(key=lambda x: (sr_num_sort_key(x[1], x[0]), x[2], x[3], x[4]))
        tb_refs_rows_by_lang[lang] = rows_out
        tb_refs_stats[lang] = {
            "refs_total": total_r,
            "body_missing": body_missing,
            "body_repealed": body_repealed,
            "body_flagged": body_missing + body_repealed,
            "all_flagged": all_flagged,
            "body_acts": len(body_acts),
        }

    # -----------------------------------------------------------------------
    # Build the 3 bands (never summed across)
    # -----------------------------------------------------------------------
    def fc_entry(k: str, band: str) -> dict:
        vc = fc_counts["classes"][k]
        p = fc_counts["precision"].get(k)
        is_ka = k in FEDCONS_KEPT_APART
        is_other_only = k in FEDCONS_OTHER_CTX_ONLY_ORDER
        count_val = vc["total"] if (is_ka or is_other_only) else vc["body"]
        acts_val = len(fc_all_acts[k]) if (is_ka or is_other_only) else len(fc_body_acts[k])
        pub_status = (
            "kept_apart"
            if is_ka
            else "other_contexts_only"
            if is_other_only
            else "findings"
            if (p and p["precision"] is not None and p["precision"] >= THRESHOLD)
            else "unverified_candidates"
        )
        list_href = "#/numbering" if (is_ka or is_other_only) else f"#/numbering?cls={k}"
        return {
            "id": k,
            "band": band,
            "layer": "numbering",
            "count": count_val,
            "unit": "occurrences",
            "by_lang": vc["body_by_lang"] if not (is_ka or is_other_only) else vc["by_lang"],
            "other_ctx": (vc["total"] - vc["body"]) if not (is_ka or is_other_only) else vc["total"],
            "body_count": vc["body"],
            "acts_affected": acts_val,
            "precision": p["precision"] if p else None,
            "ci95": [p["wilson_low"], p["wilson_high"]] if p else None,
            "judged": p["judged"] if p else 0,
            "precision_kind": "council" if p else "not_judged",
            "kernel_checked": True,
            "published_as": pub_status,
            "list_href": list_href,
            "inline_list": None,
            "csv_href": "./data/downloads/fedcons_findings.csv.gz",
        }

    band_published = [
        {
            "id": "missing",
            "band": "published",
            "layer": "cross_lang",
            "count": hl_m_pairs,
            "unit": "ordered_pairs",
            "distinct_provisions": len(hl_m_provs),
            "acts_affected": len(hl_m_acts),
            "precision": prec_missing["pct"],
            "ci95": prec_missing["ci95"],
            "judged": prec_missing["n"],
            "precision_round": prec_missing.get("round"),
            "precision_kind": "council",
            "kernel_checked": True,
            "published_as": "findings",
            "list_href": "#/findings?class=missing",
            "inline_list": None,
            "csv_href": "./data/downloads/faults_structure.csv.gz",
        },
        {
            "id": "repealed_live",
            "band": "published",
            "layer": "cross_lang",
            "count": hl_r_pairs,
            "unit": "ordered_pairs",
            "distinct_provisions": len(hl_r_provs),
            "acts_affected": len(hl_r_acts),
            "precision": prec_repealed["pct"],
            "ci95": prec_repealed["ci95"],
            "judged": prec_repealed["n"],
            "precision_kind": "council",
            "kernel_checked": True,
            "published_as": "findings",
            "list_href": "#/findings?class=repealed_live",
            "inline_list": None,
            "csv_href": "./data/downloads/faults_structure.csv.gz",
        },
        *[fc_entry(k, "published") for k in FEDCONS_PUBLISHED_ORDER],
        {
            "id": "impossible_date",
            "band": "published",
            "layer": "dates",
            "count": len(fd_rows),
            "unit": "occurrences",
            "distinct_provisions": 1,
            "by_lang": {l: fd_summary["langs"][l]["invalid_body"] for l in LANGS},
            "dates_read": sum(fd_summary["langs"][l]["dates"] for l in LANGS),
            "acts_checked": fd_summary["langs"]["de"]["acts"],
            "acts_affected": len(fd_acts),
            "precision": None,
            "ci95": None,
            "judged": len(fd_rows),
            "precision_kind": "official_xml",
            "kernel_checked": True,
            "published_as": "findings",
            "list_href": "#/federal?list=impossible_date",
            "inline_list": "impossible_date",
            "csv_href": "./data/downloads/dates_federal_findings.csv",
        },
    ]

    band_unverified = [
        *[fc_entry(k, "unverified") for k in FEDCONS_UNVERIFIED_ORDER],
        {
            "id": "tierb_figures",
            "band": "unverified",
            "layer": "tierb",
            "count": tb_fig_all_cnt,
            "body_count": tb_fig_body_cnt,
            "provisions_compared": counts["tierb"]["figures"]["provisions_compared"],
            "unit": "distinct_provisions",
            "acts_affected": len(tb_fig_all_acts),
            "acts_affected_body": len(tb_fig_body_acts),
            "precision": prec_tb_fig["pct"],
            "ci95": prec_tb_fig["ci95"],
            "judged": prec_tb_fig["n"],
            "precision_kind": "council",
            "kernel_checked": False,
            "published_as": "unverified_candidates",
            "list_href": "#/federal?list=tierb_figures",
            "inline_list": "tierb_figures",
            "csv_href": "./data/downloads/tierb_figures.csv.gz",
        },
        {
            "id": "tierb_refs_de",
            "band": "unverified",
            "layer": "tierb",
            "count": tb_refs_stats["de"]["body_flagged"],
            "body_missing": tb_refs_stats["de"]["body_missing"],
            "body_repealed": tb_refs_stats["de"]["body_repealed"],
            "all_flagged": tb_refs_stats["de"]["all_flagged"],
            "refs_total": tb_refs_stats["de"]["refs_total"],
            "unit": "occurrences",
            "acts_affected": tb_refs_stats["de"]["body_acts"],
            "precision": prec_tb_refs_de["pct"],
            "ci95": prec_tb_refs_de["ci95"],
            "judged": prec_tb_refs_de["n"],
            "precision_kind": "council",
            "kernel_checked": False,
            "published_as": "unverified_candidates",
            "list_href": "#/federal?list=tierb_refs_de",
            "inline_list": "tierb_refs_de",
            "csv_href": "./data/downloads/tierb_refs_de.csv.gz",
        },
        {
            "id": "tierb_refs_fr",
            "band": "unverified",
            "layer": "tierb",
            "count": tb_refs_stats["fr"]["body_flagged"],
            "body_missing": tb_refs_stats["fr"]["body_missing"],
            "body_repealed": tb_refs_stats["fr"]["body_repealed"],
            "all_flagged": tb_refs_stats["fr"]["all_flagged"],
            "refs_total": tb_refs_stats["fr"]["refs_total"],
            "unit": "occurrences",
            "acts_affected": tb_refs_stats["fr"]["body_acts"],
            "precision": None,
            "ci95": None,
            "judged": 0,
            "precision_kind": "not_measured",
            "kernel_checked": False,
            "published_as": "unverified_candidates",
            "list_href": "#/federal?list=tierb_refs_fr",
            "inline_list": "tierb_refs_fr",
            "csv_href": "./data/downloads/tierb_refs_fr.csv.gz",
        },
        {
            "id": "tierb_refs_it",
            "band": "unverified",
            "layer": "tierb",
            "count": tb_refs_stats["it"]["body_flagged"],
            "body_missing": tb_refs_stats["it"]["body_missing"],
            "body_repealed": tb_refs_stats["it"]["body_repealed"],
            "all_flagged": tb_refs_stats["it"]["all_flagged"],
            "refs_total": tb_refs_stats["it"]["refs_total"],
            "unit": "occurrences",
            "acts_affected": tb_refs_stats["it"]["body_acts"],
            "precision": None,
            "ci95": None,
            "judged": 0,
            "precision_kind": "not_measured",
            "kernel_checked": False,
            "published_as": "unverified_candidates",
            "list_href": "#/federal?list=tierb_refs_it",
            "inline_list": "tierb_refs_it",
            "csv_href": "./data/downloads/tierb_refs_it.csv.gz",
        },
    ]

    band_counts = [
        {
            "id": "links_repealed",
            "band": "counts",
            "layer": "links",
            "count": link_status_cnt["1"],
            "by_lang": {l: counts["links"]["by_lang"][l]["1"] for l in LANGS},
            "unit": "occurrences",
            "acts_affected": len(link_status_acts["1"]),
            "precision": None,
            "ci95": None,
            "judged": 0,
            "precision_kind": "not_judged",
            "kernel_checked": True,
            "published_as": "counts_not_errors",
            "list_href": "#/federal?list=links_repealed",
            "inline_list": "links_repealed",
            "csv_href": "./data/downloads/links.csv.gz",
        },
        {
            "id": "links_outside",
            "band": "counts",
            "layer": "links",
            "count": link_status_cnt["2"],
            "by_lang": {l: counts["links"]["by_lang"][l]["2"] for l in LANGS},
            "unit": "occurrences",
            "acts_affected": len(link_status_acts["2"]),
            "precision": None,
            "ci95": None,
            "judged": 0,
            "precision_kind": "not_judged",
            "kernel_checked": True,
            "published_as": "counts_not_errors",
            "list_href": "#/federal?list=links_outside",
            "inline_list": "links_outside",
            "csv_href": "./data/downloads/links.csv.gz",
        },
        {
            "id": "ka_non_body",
            "band": "counts",
            "layer": "cross_lang",
            "count": ka_nonbody_n,
            "by_ctx": {
                "annex": ka_nonbody_by_ctx["annex"],
                "transitional_final": ka_nonbody_by_ctx["transitional_final"],
                "amending": ka_nonbody_by_ctx["amending"],
                "preamble": ka_nonbody_by_ctx["preamble"],
            },
            "unit": "ordered_pairs",
            "acts_affected": len(ka_nonbody_acts),
            "precision": None,
            "ci95": None,
            "judged": 0,
            "precision_kind": "not_judged",
            "kernel_checked": True,
            "published_as": "kept_apart",
            "list_href": "#/findings?scope=kept_apart&sr1=1&ctx=non_body",
            "inline_list": None,
            "csv_href": "./data/downloads/faults_structure.csv.gz",
        },
        {
            "id": "ka_generated_id",
            "band": "counts",
            "layer": "cross_lang",
            "count": ka_gen_n,
            "missing_body": counts["generated_id"]["missing_body"],
            "repealed_live_body": counts["generated_id"]["repealed_live_body"],
            "unit": "ordered_pairs",
            "acts_affected": len(ka_gen_acts),
            "precision": None,
            "ci95": None,
            "judged": 0,
            "precision_kind": "not_judged",
            "kernel_checked": True,
            "published_as": "kept_apart",
            "list_href": "#/findings?scope=kept_apart&sr1=1&ctx=generated_id",
            "inline_list": None,
            "csv_href": "./data/downloads/faults_structure.csv.gz",
        },
        {
            "id": "ka_dup_conflict",
            "band": "counts",
            "layer": "cross_lang",
            "count": ka_dup_n,
            "missing_body": counts["dup_conflict"]["missing_body"],
            "repealed_live_body": counts["dup_conflict"]["repealed_live_body"],
            "acts_with_body_diffs": len(ka_dup_acts),
            "unit": "ordered_pairs",
            "acts_affected": counts["dup_conflict"]["acts"],
            "precision": None,
            "ci95": None,
            "judged": 0,
            "precision_kind": "not_judged",
            "kernel_checked": True,
            "published_as": "kept_apart",
            "list_href": "#/findings?scope=kept_apart&sr1=1&ctx=dup_conflict",
            "inline_list": None,
            "csv_href": "./data/downloads/faults_structure.csv.gz",
        },
        *[fc_entry(k, "counts") for k in FEDCONS_KEPT_APART_ORDER],
        *[fc_entry(k, "counts") for k in FEDCONS_OTHER_CTX_ONLY_ORDER],
    ]

    # -----------------------------------------------------------------------
    # Worked examples: 1 per published class, strictly from existing data
    # -----------------------------------------------------------------------
    site_examples = json.loads((SITE_DATA / "examples.json").read_text(encoding="utf-8"))["examples"]
    ex_by_key = {e["key"]: e for e in site_examples}
    fc_sample = json.loads((ROOT / "council" / "fedcons" / "sample.json").read_text(encoding="utf-8"))["items"]
    fc_sample_idx = {
        (it["class"], it["sr"], it["lang"], it["eid"]): it for it in fc_sample
    }

    def pick_fc_example(cls: str, sr: str, lang: str, eid: str) -> dict:
        row = fc_rows_by_key.get((cls, sr, lang, eid))
        if not row:
            fail(f"Worked example ({cls}, SR {sr}, {lang}, {eid}) not found in results/fedcons/findings.csv.gz")
        aid = row["actid"]
        samp = fc_sample_idx.get((cls, sr, lang, eid), {})
        return {
            "cls": cls,
            "actid": aid,
            "sr": sr,
            "shorts": act_shorts[aid],
            "titles": act_titles[aid],
            "lang": lang,
            "eid": eid,
            "key": row["key"],
            "from_val": row["from_or_value"],
            "to_val": row["to"],
            "langs_with_same": row["langs_with_same_finding"],
            "missing_ref": row["missing_ref"],
            "fedlex_link": row["fedlex_link"],
            "designations": samp.get("designations_per_language"),
            "list_href": f"#/numbering?cls={cls}",
        }

    ex_missing = ex_by_key["patgg_35"]
    ex_repealed = ex_by_key["vpga_25"]

    worked_examples = [
        {
            "cls": "missing",
            "key": ex_missing["key"],
            "fid": ex_missing["fid"],
            "actid": ex_missing["actid"],
            "sr": ex_missing["sr"],
            "shorts": ex_missing["shorts"],
            "titles": ex_missing["titles"],
            "where": ex_missing["where"],
            "eid": ex_missing["eid"],
            "fedlex_links": ex_missing["fedlex_links"],
            "list_href": "#/findings?class=missing",
        },
        {
            "cls": "repealed_live",
            "key": ex_repealed["key"],
            "fid": ex_repealed["fid"],
            "actid": ex_repealed["actid"],
            "sr": ex_repealed["sr"],
            "shorts": ex_repealed["shorts"],
            "titles": ex_repealed["titles"],
            "where": ex_repealed["where"],
            "eid": ex_repealed["eid"],
            "fedlex_links": ex_repealed["fedlex_links"],
            "list_href": "#/findings?class=repealed_live",
        },
        pick_fc_example("article_gap", "211.231", "it", "art_9"),
        pick_fc_example("paragraph_gap", "641.10", "it", "art_13"),
        pick_fc_example("label_order", "232.141", "fr", "art_45_a/para_2"),
        pick_fc_example("dup_label", "734.2", "it", "art_56/para_2"),
        pick_fc_example("dup_eid", "232.14", "fr", "art_86_k/para_1"),
        {
            "cls": "impossible_date",
            "actid": fd_rows[0]["actid"],
            "sr": fd_rows[0]["sr"],
            "shorts": fd_rows[0]["shorts"],
            "titles": fd_rows[0]["titles"],
            "items": [
                {
                    "lang": r["lang"],
                    "where": r["where"],
                    "written": r["written"],
                    "link": r["link"],
                    "excerpt": r["excerpt"],
                }
                for r in fd_rows
            ],
            "list_href": "#/federal?list=impossible_date",
        },
    ]

    # -----------------------------------------------------------------------
    # By act: every act with >= 1 published finding (per-class counts, no sum)
    # -----------------------------------------------------------------------
    pub_act_ids = sorted(
        set(hl_m_by_act) | set(hl_r_by_act) | set(fc_pub_by_act) | set(fd_by_act),
        key=lambda a: sr_num_sort_key(acts_csv[a]["sr"], a),
    )
    acts_published = []
    for aid in pub_act_ids:
        fc_c = fc_pub_by_act[aid]
        acts_published.append(
            {
                "actid": aid,
                "sr": acts_csv[aid]["sr"],
                "shorts": act_shorts[aid],
                "titles": act_titles[aid],
                "missing": hl_m_by_act[aid],
                "missing_provs": len(hl_m_provs_by_act[aid]),
                "repealed_live": hl_r_by_act[aid],
                "repealed_live_provs": len(hl_r_provs_by_act[aid]),
                "article_gap": fc_c["article_gap"],
                "paragraph_gap": fc_c["paragraph_gap"],
                "label_order": fc_c["label_order"],
                "dup_label": fc_c["dup_label"],
                "dup_eid": fc_c["dup_eid"],
                "impossible_date": fd_by_act[aid],
            }
        )

    # -----------------------------------------------------------------------
    # Write overview.json and lazy-loaded per-class list shards
    # -----------------------------------------------------------------------
    overview = {
        "snapshot": snapshot,
        "corpus": {
            "acts_in_force": counts["acts"]["corpus"],
            "acts_checked": counts["acts"]["checked"],
            "acts_dates_checked": fd_summary["langs"]["de"]["acts"],
            "dates_read": sum(fd_summary["langs"][l]["dates"] for l in LANGS),
            "theorems_cross_links": counts["lean"]["theorems"],
            "theorems_numbering": fc_counts["theorems"],
            "theorems_dates_federal": fd_summary["theorems"],
            "precision_threshold": THRESHOLD,
            "council_models": ["Claude Sonnet 5.5", "Gemini 4 Carbon", "Grok 4.7 Fast"],
            "links_total": counts["links"]["total"],
            "links_not_in_index": counts["links"]["0"],
            "links_in_corpus": counts["links"]["3"],
            "links_in_corpus_acts": len(link_status_acts["3"]),
            "fedcons_other_ctx_in_body_classes": fc_other_ctx_non_ka_cnt,
            "fedcons_other_ctx_in_body_classes_acts": len(fc_other_ctx_non_ka_acts),
            "fedcons_zero_classes": zero_fc,
            "acts_with_any_published": len(acts_published),
            "acts_with_cross_lang_headline": len(set(hl_m_by_act) | set(hl_r_by_act)),
            "acts_with_numbering_published": len(fc_pub_by_act),
        },
        "bands": {
            "published": band_published,
            "unverified": band_unverified,
            "counts": band_counts,
        },
        "examples": worked_examples,
        "acts_published": acts_published,
    }

    write_json(OUT_DIR / "overview.json", overview)

    # Lazy-loaded class shards
    write_json(
        OUT_DIR / "impossible_date.json",
        {
            "cls": "impossible_date",
            "total": len(fd_rows),
            "truncated": False,
            "csv_href": "./data/downloads/dates_federal_findings.csv",
            "rows": fd_rows,
        },
    )
    write_json(
        OUT_DIR / "links_repealed.json",
        {
            "cls": "links_repealed",
            "total": len(links_repealed_rows),
            "truncated": False,
            "csv_href": "./data/downloads/links.csv.gz",
            "cols": ["actid", "sr", "lang", "site", "target", "eli"],
            "rows": links_repealed_rows,
        },
    )
    write_json(
        OUT_DIR / "links_outside.json",
        {
            "cls": "links_outside",
            "total": len(links_outside_rows),
            "shown": min(TOP_LIMIT, len(links_outside_rows)),
            "truncated": len(links_outside_rows) > TOP_LIMIT,
            "csv_href": "./data/downloads/links.csv.gz",
            "cols": ["actid", "sr", "lang", "site", "target", "eli"],
            "rows": links_outside_rows[:TOP_LIMIT],
        },
    )
    write_json(
        OUT_DIR / "tierb_figures.json",
        {
            "cls": "tierb_figures",
            "total_all": tb_fig_all_cnt,
            "total_body": tb_fig_body_cnt,
            "shown": min(TOP_LIMIT, len(tb_fig_body_rows)),
            "truncated": len(tb_fig_body_rows) > TOP_LIMIT,
            "csv_href": "./data/downloads/tierb_figures.csv.gz",
            "cols": [
                "actid",
                "sr",
                "eid",
                "diff_class",
                "odd_lang",
                "diff_types",
                "figures_de",
                "figures_fr",
                "figures_it",
                "eli",
            ],
            "rows": tb_fig_body_rows[:TOP_LIMIT],
        },
    )
    for lang in LANGS:
        rows_l = tb_refs_rows_by_lang[lang]
        write_json(
            OUT_DIR / f"tierb_refs_{lang}.json",
            {
                "cls": f"tierb_refs_{lang}",
                "lang": lang,
                "total_body": len(rows_l),
                "total_all_flagged": tb_refs_stats[lang]["all_flagged"],
                "truncated": False,
                "csv_href": f"./data/downloads/tierb_refs_{lang}.csv.gz",
                "cols": ["actid", "sr", "eid", "class", "span", "target", "target_actid", "target_sr", "eli"],
                "rows": rows_l,
            },
        )

    print(
        f"wrote {OUT_DIR.relative_to(ROOT)}/: "
        f"{len(band_published)} published, {len(band_unverified)} unverified, "
        f"{len(band_counts)} counts/kept-apart classes; "
        f"{len(worked_examples)} worked examples; {len(acts_published)} acts with published findings."
    )


if __name__ == "__main__":
    main()
