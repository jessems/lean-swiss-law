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
           "consprec": j("results/cantons/consistency/precision.json")}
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
    }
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
             "vd-akn": "official portal (BLV)", "ne-rendering": "benjamin-arfa/swiss-law only (portal unreachable): unverified",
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


PARTIALS = {"consistency_sources": consistency_sources, "consistency_table": consistency_table, "second_table": second_table, "groups_table": groups_table, "canton_table": canton_table, "council_table": council_table, "drift_table": drift_table,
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
