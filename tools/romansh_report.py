#!/usr/bin/env python3
"""Romansh side report: single rendering (swisslaw-git), unverified candidates. Python only, never Lean.

    python3 -I tools/romansh_report.py [--root DIR] [--second-plan PATH] [--second-dir DIR]
                                       [--out PATH] [--summary PATH] [--gz]

The primary source (benjamin-arfa/swiss-law) has no Romansh, so no Romansh difference is kernel-checked. This report
takes the Graubuenden acts of class `html` of the second reader's plan (swisslaw-git, `data/cantons/second_plan.json`)
that have German, Romansh and Italian, reads its parsed JSON (`.cache/cantons/parsed/gr/<slug>/<lang>.json`, written by
tools/parse_md_canton.py) and lists, for the ordered pairs de>rm, rm>de, rm>it, it>rm, the differences of the two
classes of the federal/cantonal layer:
  missing        the key is in `src` and not in `dst`
  repealed_live  the key is in both, `live` is false in `src` (a repealed stub) and true in `dst`
Every row is a candidate from ONE rendering by ONE reader (swisslaw-git) that nothing has confirmed: no second reader,
no kernel check, no portal check. Rows are labelled `single rendering (swisslaw-git), unverified candidates`.

Columns of results/cantons/romansh_single_rendering.csv: label, actid, canton, number, src, dst, pair, class, eid, kind, des,
ctx_src, ctx_dst, id_kind_src, id_kind_dst, live_src, live_dst, rule_src, rule_dst, weak, group, version, url_src, url_dst.
  rule_*   the parser's repeal rule of the node (tools/parse_md_canton.py 5.5; empty for a live node and for an absent key)
  weak     true when `rule_src` or `rule_dst` is `blank` or `blank_note` (weak evidence: an empty paragraph may be text the
           rendering lost)
  group    first match: `dup_conflict` (the act has a duplicate eid with agrees=false in one of de/rm/it), `ctx_<name>`
           (ctx of src or dst is not body), `range_or_positional` (id_kind of src or dst is not designation),
           else `candidate` (body, designation keys). This is the node's own shape only; the primary generator's
           `under`/`beside` range neighbourhood test is not applied here.
results/cantons/romansh_summary.json: counts per class and pair, per group, per rule, and how many involve weak rules.
"""
import argparse
import csv
import gzip
import io
import json
import os
import sys
import tempfile
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

LABEL = "single rendering (swisslaw-git), unverified candidates"
LANGS = ("de", "rm", "it")
PAIRS = (("de", "rm"), ("rm", "de"), ("rm", "it"), ("it", "rm"))
CLASSES = ("missing", "repealed_live")
WEAK_RULES = ("blank", "blank_note")
COLUMNS = ["label", "actid", "canton", "number", "src", "dst", "pair", "class", "eid", "kind", "des", "ctx_src", "ctx_dst",
           "id_kind_src", "id_kind_dst", "live_src", "live_dst", "rule_src", "rule_dst", "weak", "group", "version",
           "url_src", "url_dst"]
DEFAULTS = {
    "second_plan": os.path.join("data", "cantons", "second_plan.json"),
    "second_dir": os.path.join(".cache", "cantons", "parsed"),
    "out": os.path.join("results", "cantons", "romansh_single_rendering.csv"),
    "summary": os.path.join("results", "cantons", "romansh_summary.json"),
}


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_lang(directory, act, lang):
    """{"nodes": {eid: node} (first kept), "dup_conflict": bool, "version", "url"} or None."""
    path = os.path.join(directory, act["canton"].lower(), act["slug"], lang + ".json")
    if not os.path.isfile(path):
        return None
    doc = read_json(path)
    nodes = {}
    for n in doc["nodes"]:
        nodes.setdefault(n["eid"], n)
    # a repeated eid whose copy differs (agrees=false) or cannot be compared (no agrees=) keeps the act apart
    dup = any(a.get("type") == "duplicate_eid" and "agrees=true" not in a.get("detail", "")
              for a in doc.get("anomalies", []))
    return {"nodes": nodes, "dup_conflict": dup, "version": doc.get("version"), "url": doc.get("url", "")}


def group_of(dup_conflict, src_node, dst_node):
    if dup_conflict:
        return "dup_conflict"
    for n in (src_node, dst_node):
        if n is not None and n.get("ctx", "body") != "body":
            return "ctx_" + n["ctx"]
    for n in (src_node, dst_node):
        if n is not None and n.get("id_kind", "designation") != "designation":
            return "range_or_positional"
    return "candidate"


def differences(act, docs):
    """Rows (dicts) of the ordered pairs involving rm for one act with docs {lang: loaded}."""
    dup = any(d["dup_conflict"] for d in docs.values())
    rows = []
    for src, dst in PAIRS:
        s, d = docs[src]["nodes"], docs[dst]["nodes"]
        for eid in sorted(s):
            sn, dn = s[eid], d.get(eid)
            if dn is None:
                cls = "missing"
            elif sn.get("live") is False and dn.get("live") is True:
                cls = "repealed_live"
            else:
                continue
            rule_src, rule_dst = sn.get("rule", ""), (dn.get("rule", "") if dn is not None else "")
            rows.append({
                "label": LABEL, "actid": act["actid"], "canton": act["canton"], "number": act["number"],
                "src": src, "dst": dst, "pair": "%s-%s" % (src, dst), "class": cls, "eid": eid,
                "kind": sn.get("kind", ""), "des": sn.get("des", ""),
                "ctx_src": sn.get("ctx", ""), "ctx_dst": dn.get("ctx", "") if dn is not None else "",
                "id_kind_src": sn.get("id_kind", ""), "id_kind_dst": dn.get("id_kind", "") if dn is not None else "",
                "live_src": str(sn.get("live")).lower(),
                "live_dst": str(dn.get("live")).lower() if dn is not None else "",
                "rule_src": rule_src, "rule_dst": rule_dst,
                "weak": str(rule_src in WEAK_RULES or rule_dst in WEAK_RULES).lower(),
                "group": group_of(dup, sn, dn), "version": docs[src]["version"] or "",
                "url_src": docs[src]["url"], "url_dst": docs[dst]["url"]})
    return rows


def build(second_plan, second_dir):
    """(rows, stats) for the GR acts of class html with de, rm and it in the second reader."""
    acts = second_plan["acts"] if isinstance(second_plan, dict) else second_plan
    rows, considered, with_diff, missing_files = [], 0, set(), []
    gr_html = 0
    for act in sorted(acts, key=lambda a: a["actid"]):
        if act["canton"].upper() != "GR" or act["class"] != "html":
            continue
        gr_html += 1
        if not all(l in act["langs"] for l in LANGS):
            continue
        docs = {l: load_lang(second_dir, act, l) for l in LANGS}
        if any(v is None for v in docs.values()):
            missing_files.append(act["actid"])
            continue
        considered += 1
        found = differences(act, docs)
        if found:
            with_diff.add(act["actid"])
        rows.extend(found)
    rows.sort(key=lambda r: (r["actid"], r["src"], r["dst"], r["class"], r["eid"]))
    stats = {"gr_html_acts_in_second_plan": gr_html, "acts_considered": considered,
             "acts_without_parsed_file": sorted(missing_files), "acts_with_differences": len(with_diff)}
    return rows, stats


def summarize(rows, stats):
    by_pair = {c: {"%s-%s" % p: 0 for p in PAIRS} for c in CLASSES}
    for r in rows:
        by_pair[r["class"]][r["pair"]] += 1
    weak = [r for r in rows if r["weak"] == "true"]
    weak_pair = {c: {"%s-%s" % p: 0 for p in PAIRS} for c in CLASSES}
    for r in weak:
        weak_pair[r["class"]][r["pair"]] += 1
    rules = Counter()
    for r in rows:
        if r["class"] == "repealed_live":
            rules[r["rule_src"] or "(none)"] += 1
    return {
        "label": LABEL,
        "note": "one rendering of the portal data (swisslaw-git, parsed by tools/parse_md_canton.py); no kernel check, no "
                "second reader, no portal check; the primary source (benjamin-arfa/swiss-law) has no Romansh",
        "pairs": ["%s-%s" % p for p in PAIRS],
        **stats,
        "rows": len(rows),
        "by_class_pair": by_pair,
        "by_class": {c: sum(by_pair[c].values()) for c in CLASSES},
        "by_group": dict(sorted(Counter(r["group"] for r in rows).items())),
        "by_group_class_pair": {g: dict(sorted(Counter("%s %s" % (r["class"], r["pair"]) for r in rows
                                                       if r["group"] == g).items()))
                                for g in sorted({r["group"] for r in rows})},
        "repealed_live_by_rule_src": dict(sorted(rules.items())),
        "weak": {"rows_with_weak_rule": len(weak), "by_class_pair": weak_pair,
                 "weak_rules": list(WEAK_RULES)},
        "acts": sorted({r["actid"] for r in rows}),
    }


def csv_text(rows):
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLUMNS)
    for r in rows:
        w.writerow([r[c] for c in COLUMNS])
    return buf.getvalue()


def atomic_write(path, data, binary=False):
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb" if binary else "w", **({} if binary else {"encoding": "utf-8", "newline": ""})) as f:
            f.write(data)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--second-plan")
    ap.add_argument("--second-dir")
    ap.add_argument("--out", help="default results/cantons/romansh_single_rendering.csv (with --gz: .csv.gz)")
    ap.add_argument("--summary")
    ap.add_argument("--gz", action="store_true", help="write the csv gzip-compressed (reproducible: mtime 0)")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    plan = args.second_plan or os.path.join(args.root, DEFAULTS["second_plan"])
    directory = args.second_dir or os.path.join(args.root, DEFAULTS["second_dir"])
    out = args.out or os.path.join(args.root, DEFAULTS["out"] + (".gz" if args.gz else ""))
    summary_path = args.summary or os.path.join(args.root, DEFAULTS["summary"])

    rows, stats = build(read_json(plan), directory)
    text = csv_text(rows)
    if out.endswith(".gz"):
        buf = io.BytesIO()
        with gzip.GzipFile(filename="", mode="wb", fileobj=buf, mtime=0) as g:
            g.write(text.encode("utf-8"))
        atomic_write(out, buf.getvalue(), binary=True)
    else:
        atomic_write(out, text)
    summary = summarize(rows, stats)
    atomic_write(summary_path, json.dumps(summary, sort_keys=True, ensure_ascii=False, indent=1) + "\n")
    if not args.quiet:
        print(LABEL)
        print("GR html acts (second plan): %d, with de+rm+it parsed: %d, with differences: %d, rows: %d, weak: %d" % (
            stats["gr_html_acts_in_second_plan"], stats["acts_considered"], stats["acts_with_differences"], len(rows),
            summary["weak"]["rows_with_weak_rule"]))
        for c in CLASSES:
            print("  %-14s %s" % (c, ", ".join("%s=%d" % kv for kv in summary["by_class_pair"][c].items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
