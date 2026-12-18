#!/usr/bin/env python3
"""Render the cantonal documents from results files (the only source of their numbers).

    python3 -I tools/render_cantons.py

* tools/README_cantons.template.md -> the block between `<!-- cantons:start -->` and
  `<!-- cantons:end -->` in README.md (run after tools/render_readme.py, which leaves the markers
  of tools/README.template.md untouched);
* tools/CANTONS.template.md -> CANTONS.md.

Placeholders: `{{src.a.b}}` with src one of the sources below (integers get thousands separators,
floats one decimal, None prints "n/a"); partials `{{> canton_table}}`, `{{> council_table}}`,
`{{> drift_table}}`, `{{> portal_table}}`, `{{> agreement_table}}`. A missing key or a leftover
placeholder fails the run. No federal number is read here.
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "results" / "cantons"
CANTONS = ("BE", "FR", "VS", "GR")
NAMES = {"BE": "Bern", "FR": "Fribourg", "VS": "Valais", "GR": "Graubünden"}


def load():
    def j(p):
        p = ROOT / p
        return json.loads(p.read_text()) if p.exists() else {}
    src = {"counts": j("results/counts_cantons.json"), "recall": j("results/cantons/portal_recall.json"),
           "portal": j("results/cantons/portal_confirmation.json"), "reverse": j("results/cantons/second_reader_diffs.json"),
           "drift": j("results/cantons/version_drift_summary.json"), "romansh": j("results/cantons/romansh_summary.json"),
           "council": j("council/cantons/precision.json"), "rung2": j("results/cantons/rung2_agreement.json"),
           "pilot": j("results/cantons/pilot_portal_agreement.json"),
           "prm": j("results/cantons/portal_romansh.json"),
           "cons": j("results/cantons/consistency/summary.json"),
           "consprec": j("results/cantons/consistency/precision.json"),
           "tc": j("results/cantons/textchecks.json"),
           "textonly": j("results/cantons/textonly/dates_summary.json"),
           "tofed": j("results/cantons/textonly/fedrefs_summary.json"),
           "tocan": j("results/cantons/textonly/canrefs_summary.json"),
           "neportal": {k: v for k, v in j("results/cantons/consistency/ne_portal.json").items() if not k.endswith("items")},
           "layout": j("results/cantons/pdf_layout/calibration.json").get("total", {}),
           "items": j("council/items/precision.json").get("strata", {}),
           "lexfind": (lambda t: {"agree": f"{t.get('agree', 0):,}", "acts": f"{t.get('agree', 0) + t.get('disagree', 0):,}"})(
               j("results/cantons/lexfind/agreement.json").get("total", {}))}
    snap = (ROOT / "SNAPSHOT_CANTONS").read_text().splitlines()
    src["snapshot"] = {"primary_commit": re.search(r"benjamin-arfa/swiss-law main ([0-9a-f]{40})", "\n".join(snap)).group(1),
                       "primary_date": re.search(r"\(commit (\d{4}-\d\d-\d\d)", "\n".join(snap)).group(1),
                       "second_commit": re.search(r"swisslaw-git main ([0-9a-f]{40})", "\n".join(snap)).group(1),
                       "second_date": re.search(r"last version date (\d{4}-\d\d-\d\d)", "\n".join(snap)).group(1)}
    # derived scalars
    rec = [a for a in src["recall"].get("acts", []) if a.get("status") == "ok"]
    src["derived"] = {
        "recall_acts": len(rec), "recall_acts_with_diffs": sum(1 for a in rec if a["official_diffs"]),
        "pilot_acts": len(src["pilot"].get("acts", [])),
        "reverse_pdf_absent": sum(v.get("second_pdf_diffs_absent_in_primary", 0) for v in src["reverse"].get("cantons", {}).values()),
        "reverse_pdf_also": sum(v.get("second_pdf_diffs_also_in_primary", 0) for v in src["reverse"].get("cantons", {}).values()),
        "headline_total": sum(src["counts"]["cantons"][c]["corroboration"]["headline"]["total"] for c in CANTONS),
        "findings_total": sum(src["counts"]["cantons"][c]["findings"]["total"] for c in CANTONS),
        "compared_total_acts": sum(src["counts"]["cantons"][c]["acts"]["compared"] for c in CANTONS),
        "requests_used": src["portal"].get("requests_used_total"),
        "cons_cantons": len({k.split("/")[0] for k in src["cons"].get("cantons", {})}),
        "cons_versions": src["cons"].get("theorems"),
        "cons_not_checkable": len(src["cons"].get("not_checkable", {})),
        "cons_supplement": sum(v["acts"] for v in src["cons"].get("supplements", {}).values()),
        "cons_supplement_cantons": len({k.split("/")[0] for k in src["cons"].get("supplements", {})}),
        # acts without article headings read by their numbered items; acts with neither (nothing to check)
        "cons_items": sum(v.get("supplement_items", 0) for v in src["cons"].get("cantons", {}).values()),
        "cons_nothing": src["cons"].get("not_numbered", {}).get("no_articles", 0),
        "cons_unreadable": sum(v for k, v in src["cons"].get("not_numbered", {}).items() if k != "no_articles"),
    }
    to = src["textonly"]
    if to:  # date check on text read from PDFs (acts with no structured text)
        f = ROOT / "results" / "cantons" / "textonly" / "dates_findings.csv"
        src["derived"].update({
            "to_cantons": len({k.split("/")[0] for k in to["cantons"]}),
            "to_impossible": max(len(f.read_text(encoding="utf-8").splitlines()) - 1, 0) if f.exists() else 0,
        })
    tf = src["tofed"]
    if tf:  # Check 2 on the same text: alerts as in the atlas (tools/build_site_atlas.py `alerts`)
        with open(ROOT / "results" / "cantons" / "textonly" / "fedrefs_findings.csv", newline="", encoding="utf-8") as f:
            cls = [r["class"] for r in csv.DictReader(f)]
        t = tf["total"]
        src["derived"].update({
            "to_fr_refs": t.get("refs_act", 0) + t.get("refs_article", 0),
            "to_fr_ok": t.get("class_ok", 0), "to_fr_unresolved": t.get("class_unresolved", 0),
            "to_fr_alerts": sum(c in ("act_repealed", "article_repealed", "article_absent") for c in cls),
            "to_fr_theorems": 2 * t.get("acts", 0),
        })
    tcr = src["tocan"]
    if tcr:  # Check 3 on the same text
        t = tcr["total"]
        src["derived"].update({
            "to_cr_acts": t.get("acts", 0),
            "to_cr_refs": sum(v for k, v in t.items() if k.startswith("class_")),
            "to_cr_ok": t.get("class_ok", 0), "to_cr_unresolved": t.get("class_unresolved", 0),
            "to_cr_alerts": t.get("class_target_repealed", 0) + t.get("class_target_not_in_force", 0),
            "to_cr_theorems": 2 * t.get("acts", 0),
        })
    tc = src["tc"]
    if tc:
        st = tc["status"]
        fr_, cr_ = tc["fedrefs"], tc["canrefs"]
        src["derived"].update({
            "st_cantons": sum(1 for v in st.values() if v["source"] != "none"),
            "st_lexwork": sum(1 for v in st.values() if v["source"] == "lexwork"),
            "st_checked_not_in_force": sum(v.get("checked_not_in_force", 0) for v in st.values()),
            "st_disagree_inforce": sum(v.get("rendering_in_force_official_repealed", 0) for v in st.values()),
            "st_disagree_repealed": sum(v.get("rendering_repealed_official_in_force", 0) for v in st.values()),
            "st_compared": sum(v.get("compared", 0) for v in st.values()),
            "dt_cantons": len(tc["dates"]["cantons"]),
            "fr_refs": sum(v["references"] for v in fr_["cantons"].values()),
            "fr_resolved": sum(v["resolved"] for v in fr_["cantons"].values()),
            "fr_unresolved": fr_["total"].get("class_unresolved", 0), "fr_ok": fr_["total"].get("class_ok", 0),
            "cr_refs": sum(v["references"] for v in cr_["cantons"].values()),
            "cr_resolved": sum(v["resolved"] for v in cr_["cantons"].values()),
            "cr_unresolved": cr_["total"].get("class_unresolved", 0), "cr_ok": cr_["total"].get("class_ok", 0),
            "cr_cantons": len(cr_["cantons"]), "cr_not_checkable": len(cr_["not_checkable"]),
            "fr_findings_published": sum(1 for c in fr_["classes"] if c["published_as"] == "findings"),
            "cr_findings_published": sum(1 for c in cr_["classes"] if c["published_as"] == "findings"),
            "seats": ", ".join(f"{k} ({v})" for k, v in sorted(tc.get("council_seats", {}).items())) or "n/a",
        })
    return src


def fmt(v, path):
    if v is None:
        return "n/a"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, int):
        return f"{v:,}"
    if isinstance(v, float):
        return f"{v:.1f}"
    if isinstance(v, str):
        return v
    sys.exit(f"render_cantons: `{path}` is not a scalar")


def get(src, path):
    v = src
    for part in path.split("."):
        if not isinstance(v, dict) or part not in v:
            sys.exit(f"render_cantons: no `{path}`")
        v = v[part]
    return v


def g(d, *ks, default=0):
    for k in ks:
        if not isinstance(d, dict) or k not in d:
            return default
        d = d[k]
    return d


def canton_table(src):
    rows = ["| Canton | Languages compared | Acts in the primary | Not in force | Acts compared (structured / PDF-derived) | Compared provisions | Kernel-checked differences, all classes | Candidates (body, structured, designation keys) | Corroborated by the second reader | Headline | Headline per 1,000 provisions |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in CANTONS:
        k = src["counts"]["cantons"][c]
        cb = k["acts"]["compared_by_class"]
        rows.append(f"| {NAMES[c]} ({c}) | {'–'.join(k['languages'])} | {k['acts']['total']:,} | {g(k, 'acts', 'by_class', 'not_in_force'):,} | "
                    f"{cb.get('html', 0):,} / {cb.get('pdf', 0):,} | {k['provisions']['compared']:,} | {k['findings']['total']:,} | "
                    f"{k['corroboration']['candidates']:,} | {k['corroboration']['status']['corroborated']:,} | "
                    f"{k['corroboration']['headline']['total']:,} | {k['corroboration']['headline']['per_1000_compared_provisions']:.2f} |")
    return "\n".join(rows)


def portal_table(src):
    rows = ["| Canton | Random acts checked on the portal | Acts whose official structure differs between languages | 95 % interval (share of acts) | Structured findings checked on the portal | Confirmed | Not confirmed | Not found | PDF-derived findings (portal has only PDF) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in CANTONS:
        p = src["portal"]["cantons"][c]
        r = p["recall_sample"]
        a = p["all_html_findings"]
        rows.append(f"| {NAMES[c]} | {r['acts']} | {r['acts_with_official_differences']} | {r['share_wilson_low']}–{r['share_wilson_high']} % | "
                    f"{a['checked']} | {a['counts'].get('confirmed', 0)} | {a['counts'].get('not_confirmed', 0)} | {a['counts'].get('not_found', 0)} | {p['pdf_findings_not_checkable']} |")
    return "\n".join(rows)


def council_table(src):
    cl = src["council"].get("classes", {})
    if not cl:
        return "Council precision has not been measured."
    label = {"html_BE": "Bern, structured acts (all findings, all kept apart)", "pdf_FR": "Fribourg, PDF-derived acts (kept apart)",
             "pdf_GR": "Graubünden, PDF-derived acts (kept apart)"}
    rows = ["| Class | In class | Judged | Real | Artefact | Legitimate | Cannot tell | Split | Precision | 95 % interval | Published as |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for k, v in sorted(cl.items()):
        vt = v["votes"]
        rows.append(f"| {label.get(k, k)} | {v['population']} | {v['judged']} | {vt.get('real', 0)} | {vt.get('artefact', 0)} | {vt.get('legit', 0)} | "
                    f"{vt.get('cannot', 0)} | {vt.get('split', 0)} | {fmt(v['precision'], k)} % | {fmt(v['wilson_low'], k)}–{fmt(v['wilson_high'], k)} % | {v['published_as']} |")
    return "\n".join(rows)


def drift_table(src):
    d = src["drift"].get("cantons") or src["drift"]
    rows = ["| Canton | Acts compared in both sources | Primary newer than second reader | Second reader newer | Only in the primary | Only in the second reader |",
            "|---|---:|---:|---:|---:|---:|"]
    for c in CANTONS:
        v = d.get(c, {})
        rows.append(f"| {NAMES[c]} | {fmt(v['compared_in_both'], c)} | {fmt(v['primary_newer_than_second_compared'], c)} | "
                    f"{fmt(v['second_newer_than_primary_compared'], c)} | {fmt(v['primary_only_compared'], c)} | {fmt(v['second_only_compared'], c)} |")
    return "\n".join(rows)


def agreement_table(src):
    rows = ["| Canton | Pilot: official keys found by the primary parser | Rung 2: keys shared with the second reader (of the primary's) | Rung 2 files compared |",
            "|---|---:|---:|---:|"]
    pil = {}
    for a in src["pilot"].get("acts", []):
        for v in a["langs"].values():
            if "common" in v:
                p = pil.setdefault(a["canton"], [0, 0])
                p[0] += v["common"]
                p[1] += v["official_keys"]
    for c in CANTONS:
        r2 = src["rung2"]["cantons"][c]["counts"]
        p = pil.get(c, [0, 1])
        rows.append(f"| {NAMES[c]} | {100 * p[0] / p[1]:.1f} % | {100 * r2['common'] / max(1, r2['primary_keys']):.1f} % | {r2['files']} |")
    return "\n".join(rows)


def groups_table(src):
    labels = {"candidate": "candidate (body, structured, designation keys)", "act_pdf": "PDF-derived act",
              "dup_conflict": "act with conflicting duplicate identifiers", "ctx_transitional_final": "transitional/final provisions",
              "ctx_amending": "amending provisions", "ctx_annex": "annex", "ctx_preamble": "preamble",
              "range_or_positional": "ranges / positional identifiers"}
    rows = ["| Canton | Group | missing | repealed_live |", "|---|---|---:|---:|"]
    for c in CANTONS:
        k = src["counts"]["cantons"][c]
        bg = k["findings"]["by_class_group"]
        groups = sorted(set(bg.get("missing", {})) | set(bg.get("repealed_live", {})))
        st = k.get("corroboration", {}).get("status_all") or {}
        if not groups:
            rows.append(f"| {NAMES[c]} | (none) | 0 | 0 |")
        for gname in groups:
            rows.append(f"| {NAMES[c]} | {labels.get(gname, gname)} | {bg.get('missing', {}).get(gname, 0):,} | {bg.get('repealed_live', {}).get(gname, 0):,} |")
    return "\n".join(rows)


def second_table(src):
    import csv
    from collections import Counter
    c = Counter()
    for r in csv.DictReader(open(R / "corroboration.csv")):
        c[(r["canton"], r["second_status"])] += 1
    rows = ["| Canton | Corroborated | Contradicted (renderings disagree) | Not comparable |", "|---|---:|---:|---:|"]
    for k in CANTONS:
        rows.append(f"| {NAMES[k]} | {c[(k, 'corroborated')]} | {c[(k, 'contradicted')]} | {c[(k, 'not_comparable')]} |")
    return "\n".join(rows)


def consistency_sources(src):
    import json as _j
    site = _j.loads((ROOT / "site" / "data" / "cantons" / "consistency.json").read_text())
    label = {"arfa": "benjamin-arfa/swiss-law rendering (portal-checked sample)", "lexwork": "official portal (LexWork)",
             "ti-html": "official portal (Raccolta delle leggi)", "ge-html": "official portal (silgeneve.ch)",
             "vd-akn": "official portal (BLV)", "ne-html": "official portal (rsn.ne.ch)",
             "pdf-layout": "official portal's PDF (structure read from the layout)",
             "lexfind-pdf": "LexFind's copy of the official PDF (structure read from the layout)",
             "mixed": "mixed"}
    rows = ["| Canton | Read from | Acts checked | Acts with an article-numbering gap |", "|---|---|---:|---:|"]
    for ct, v in sorted(site["cantons"].items()):
        if v["status"] == "checked":
            rows.append(f"| {ct} | {label.get(v['source'], v['source'])} | {v['acts_checked']:,} | {v['acts_with_article_gap']:,} |")
        else:
            rows.append(f"| {ct} | not checkable: {v['reason']} | – | – |")
    return "\n".join(rows)


def consistency_table(src):
    k = src["consprec"].get("kinds", {})
    label = {"article_gap": "Article numbers skip (Art. 11 → Art. 14)", "paragraph_gap": "Paragraph numbers skip (1, 2, 4)",
             "label_gap": "List letters or numbers skip (a, b, d)", "article_order": "Article order breaks"}
    rows = ["| Check | Listed (kernel-checked) | Judged on the official portals | Same in the official text | Rendering only | Precision | 95 % interval | Published as |",
            "|---|---:|---:|---:|---:|---:|---:|---|"]
    for kind in ("article_gap", "paragraph_gap", "label_gap", "article_order"):
        v = k.get(kind)
        if not v:
            continue
        pub = "findings" if (v["precision"] or 0) >= 90 and v["population"] >= 10 else "unverified candidates"
        rows.append(f"| {label[kind]} | {v['population']} | {v['official'] + v['rendering']} | {v['official']} | {v['rendering']} | "
                    f"{fmt(v['precision'], kind)} % | {fmt(v['wilson_low'], kind)}–{fmt(v['wilson_high'], kind)} % | {pub} |")
    return "\n".join(rows)


FED_LABEL = {"act_repealed": "act no longer in force (Fedlex)", "act_no_longer_in_sr": "act no longer published in the SR (Fedlex)",
             "act_status_unknown": "act without a Fedlex status", "article_repealed": "provision is a repealed stub",
             "article_absent": "provision absent from the current text", "act_outside_corpus": "act in force, outside the corpus (treaty, no SR number, no XML)",
             "recent_lt_1y": "repealed less than a year before the snapshot (consolidation lag)",
             "in_repeal_amend_or_transition_clause": "kept apart: in a provision that repeals, amends or transitionally keeps the target",
             "citing_not_in_force": "kept apart: citing act officially not in force",
             "in_preamble": "kept apart: in the act's ingress (the law it was enacted under)", "citing_status_unknown": "kept apart: citing act's official status unknown",
             "target_repealed": "target act repealed (official index)", "target_not_found": "target number not in the official index",
             "target_not_in_force": "target act no longer in the official index of acts in force (Ticino, archived index states since 2013)",
             "unresolved": "unresolved (act not determined)", "ok": "ok (target in force)"}
NAMES_ALL = {"ZH": "Zurich", "BE": "Bern", "LU": "Lucerne", "UR": "Uri", "SZ": "Schwyz", "OW": "Obwalden", "NW": "Nidwalden",
             "GL": "Glarus", "ZG": "Zug", "FR": "Fribourg", "SO": "Solothurn", "BS": "Basel-Stadt", "BL": "Basel-Landschaft",
             "SH": "Schaffhausen", "AR": "Appenzell Ausserrhoden", "AI": "Appenzell Innerrhoden", "SG": "St. Gallen",
             "GR": "Graubünden", "AG": "Aargau", "TG": "Thurgau", "TI": "Ticino", "VD": "Vaud", "VS": "Valais", "NE": "Neuchâtel",
             "GE": "Geneva", "JU": "Jura"}


def status_table(src):
    st = src["tc"]["status"]
    rows = ["| Canton | Official status read from | Acts in the status table | In force | Repealed (with date) | Not in the official index | "
            "Rendering: in force, official: repealed | Rendering: repealed, official: in force | Checked act versions not officially in force |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for ct in sorted(st):
        v = st[ct]
        if v["source"] == "none":
            rows.append(f"| {ct} | not read: {v['reason']} | – | – | – | – | – | – | – |")
            continue
        label = {"lexwork": "LexWork portal index and records",
                 "ti-index": "official index of acts in force and its archived copies since 2013 (repeal window, no exact date)"}.get(
            v["source"], "official page (in force only, no dates)")
        rows.append(f"| {ct} | {label} | {v['table_acts']:,} | {v['official_in_force']:,} | {v['official_abrogated']:,} | {v['not_on_portal']:,} | "
                    f"{v['rendering_in_force_official_repealed']:,} | {v['rendering_repealed_official_in_force']:,} | {v['checked_not_in_force']:,} |")
    return "\n".join(rows)


def dates_table(src):
    d = src["tc"]["dates"]
    rows = ["| Canton | Act versions read | Dates read | Impossible dates (kernel-checked) | Same in the official text |", "|---|---:|---:|---:|---:|"]
    for ct in sorted(d["cantons"]):
        v = d["cantons"][ct]
        rows.append(f"| {ct} | {v['acts']:,} | {v['dates']:,} | {v['impossible']:,} | {v['confirmed']:,} |")
    return "\n".join(rows)


def dates_items(src):
    d = src["tc"]["dates"]
    out = []
    for ct in sorted(d["cantons"]):
        for i in d["cantons"][ct]["items"]:
            ver = {"official": "same in the official text (portal checked)", "official_source": "read from the official portal",
                   "rendering_only": "rendering only", "not_checked": "not checked on the portal"}.get(i["portal"], i["portal"])
            out.append(f"- **{ct} {i['number']}**, {i['where']} ({i['lang']}, {i['class']}): \"{i['written']}\" — {ver}.")
    for i in d["federal"]["items"]:
        out.append(f"- **Federal SR {i['sr']}**, `{i['where']}` ({i['lang']}, {i['class']}): \"{i['written']}\" — Fedlex XML (official publication).")
    return "\n".join(out) if out else "- none"


def refs_canton_table(src, check):
    b = src["tc"][check]
    main = ["act_repealed", "act_no_longer_in_sr", "article_repealed", "article_absent", "act_outside_corpus", "recent_lt_1y"] if check == "fedrefs" \
        else ["target_repealed", "target_not_found", "target_not_in_force", "recent_lt_1y"]
    head = ["Canton", "Act versions", "References", "Resolved", "Unresolved", "Target in force"] + [FED_LABEL[c] for c in main] + ["Kept apart (notes, ingress, repeal/amendment/transitional clauses, citing act not in force)"]
    rows = ["| " + " | ".join(head) + " |", "|---|" + "---:|" * (len(head) - 1)]
    for ct in sorted(b["cantons"]):
        v = b["cantons"][ct]
        c = v["classes"]
        apart = sum(n for k, n in c.items() if k.startswith(("note_", "in_repeal", "in_preamble", "citing_")))
        rows.append(f"| {ct} | {v['acts']:,} | {v['references']:,} | {v['resolved']:,} | {c.get('unresolved', 0):,} | {c.get('ok', 0):,} | "
                    + " | ".join(f"{c.get(m, 0):,}" for m in main) + f" | {apart:,} |")
    for ct, why in sorted(b.get("not_checkable", {}).items()):
        rows.append(f"| {ct} | not checkable: {why} |" + " – |" * (len(head) - 2))
    return "\n".join(rows)


def refs_precision_table(src, check):
    b = src["tc"][check]
    rows = ["| Class | Language | In class | Judged | Real | Artefact | Legitimate | Cannot tell | Split | Precision | 95 % interval | Published as |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for c in b["classes"]:
        if c["class"] in ("ok", "unresolved"):
            continue
        if not c["sampled"]:
            rows.append(f"| {FED_LABEL.get(c['class'], c['class'])} | {c['lang']} | {c['population']:,} | – | – | – | – | – | – | – | – | {c['published_as']} (not sampled) |")
            continue
        iv = "–" if c["wilson_low"] is None else f"{c['wilson_low']:.1f}–{c['wilson_high']:.1f} %"
        pr = "–" if c["precision"] is None else f"{c['precision']:.1f} %"
        rows.append(f"| {FED_LABEL.get(c['class'], c['class'])} | {c['lang']} | {c['population']:,} | {c['judged']} | {c['real']} | {c['artefact']} | "
                    f"{c['legit']} | {c['cannot']} | {c['split']} | {pr} | {iv} | {c['published_as']} |")
    return "\n".join(rows)


def age_line(src, check):
    a = src["tc"][check].get("age_days") or {}
    if not a:
        return "no repealed target with a known repeal date"
    return (f"{a['n']:,} references (all classes, kept-apart ones included) whose target was repealed on a known date: median age {a['median']:,} days "
            f"(10th–90th percentile {a['p10']:,}–{a['p90']:,} days); under 1 year {a['lt_1y']:,}, 1–5 years {a['1_5y']:,}, "
            f"5–10 years {a['5_10y']:,}, 10 years or more {a['ge_10y']:,}")


PARTIALS = {"status_table": status_table, "dates_table": dates_table, "dates_items": dates_items,
            "fedrefs_table": lambda s: refs_canton_table(s, "fedrefs"), "canrefs_table": lambda s: refs_canton_table(s, "canrefs"),
            "fedrefs_precision": lambda s: refs_precision_table(s, "fedrefs"), "canrefs_precision": lambda s: refs_precision_table(s, "canrefs"),
            "fedrefs_age": lambda s: age_line(s, "fedrefs"), "canrefs_age": lambda s: age_line(s, "canrefs"),"consistency_sources": consistency_sources, "consistency_table": consistency_table, "second_table": second_table, "groups_table": groups_table, "canton_table": canton_table, "council_table": council_table, "drift_table": drift_table,
            "portal_table": portal_table, "agreement_table": agreement_table}


def render(tpl, src):
    tpl = re.sub(r"\{\{>\s*(\w+)\s*\}\}", lambda m: PARTIALS[m.group(1)](src), tpl)
    tpl = re.sub(r"\{\{([\w.]+)\}\}", lambda m: fmt(get(src, m.group(1)), m.group(1)), tpl)
    if "{{" in tpl:
        sys.exit("render_cantons: leftover placeholder")
    if "/" + "Users/" in tpl:  # no absolute local path
        sys.exit("render_cantons: local path in output")
    return tpl


def main():
    src = load()
    block = render((ROOT / "tools" / "README_cantons.template.md").read_text(), src)
    readme = (ROOT / "README.md").read_text()
    a, b = "<!-- cantons:start -->", "<!-- cantons:end -->"
    if a not in readme or b not in readme:
        sys.exit("render_cantons: README.md has no cantons markers (add them to tools/README.template.md)")
    readme = readme.split(a)[0] + a + "\n" + block.rstrip() + "\n" + b + readme.split(b, 1)[1]
    (ROOT / "README.md").write_text(readme)
    t = ROOT / "tools" / "CANTONS.template.md"
    if t.exists():
        (ROOT / "CANTONS.md").write_text("<!-- Generated from tools/CANTONS.template.md by tools/render_cantons.py. Edit the template. -->\n"
                                         + render(t.read_text(), src))
    print("rendered README.md cantonal section" + (" and CANTONS.md" if t.exists() else ""))


if __name__ == "__main__":
    main()
