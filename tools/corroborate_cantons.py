#!/usr/bin/env python3
"""Corroboration of the cantonal findings by the second reader (docs/CANTONS_SPEC.md section 4.2).

    python3 -I tools/corroborate_cantons.py [--findings PATH] [--primary-plan PATH] [--second-plan PATH]
                                            [--second-dir DIR] [--out PATH] [--drift PATH] [--drift-summary PATH]

Reads
  results/cantons/findings.csv.gz            kernel-checked differences of the primary (benjamin-arfa/swiss-law),
                                             columns of spec 4.1 (`--findings`)
  data/cantons/primary_plan.json             primary plan: per act and language `version_date`
  data/cantons/second_plan.json              second reader plan (swisslaw-git): per act and language `version`
  .cache/cantons/parsed/<ct>/<slug>/<lang>.json   second reader, parsed by tools/parse_md_canton.py (nodes: eid, live, rule)
and writes (atomic, UTF-8, LF, sorted, no timestamps: byte-identical across runs)
  results/cantons/corroboration.csv          every findings row + `second_status` + `second_reason`
  results/cantons/version_drift.csv          one row per act present in both plans
  results/cantons/version_drift_summary.json per-canton counts of the drift and of acts present in one source only
and prints per canton counts (group `candidate` and all groups) and the contradicted candidate findings.

The second reader is a single independent rendering of the same portal data. A finding of the primary is judged by
the second reader's key set and `live` flags; the second reader never adds findings (corroboration only).

Status and reason (spec 4.2; the columns are named `second_status` / `second_reason`, the older spec text said
`arfa_status` / `arfa_reason`; in the reason values `arfa_newer` / `arfa_older` "arfa" is the primary):
  not_comparable
    act_missing      the act (canton + number) is not in the second reader's plan
    lang_missing     the act is there, but `src` or `dst` is not one of its languages (or has no parsed file)
    version_differs  the version of the second reader is not the primary's `version_date` in both languages, and the
                     direction is not determinable (a version is null/unparseable, or one language is newer and the other
                     older)
    arfa_newer       versions differ and the primary is newer than the second reader (in one or both languages, never older)
    arfa_older       versions differ and the primary is older than the second reader (in one or both languages, never newer)
    key_absent_both  the finding's eid is in neither language of the second reader (the finding cannot be judged)
    key_absent_one   `repealed_live` only: the eid is in one language of the second reader only (not in the spec list; the
                     spec's rule "else not_comparable" leaves the reason open)
    live_unknown     `repealed_live` only: the eid is in both, but `live` is not determinable in a language
  corroborated / contradicted: reason `ok`.
Rules (only for acts and languages with equal versions):
  missing (src has the key, dst lacks it): corroborated iff the second reader has the key in src and not in dst;
      contradicted iff it has the key in dst; else not_comparable (key_absent_both).
  repealed_live (stub in src, live in dst): corroborated iff the second reader has the key in both with live false in src
      and true in dst; contradicted iff both present with `live` determinable in both and not (false, true); else
      not_comparable.
`live` is not determinable (null) for a node of the second reader with live false and rule `blank` or `blank_note` (weak
evidence: an empty paragraph may be text the rendering lost).

Version drift (`version_drift.csv`): per act in both plans, per common language the versions of both sources and the
relation equal | primary_newer | second_newer | mixed (languages disagree on the direction), or `unknown` when a version
is null in some common language. The primary is the fresher snapshot (2026-12-07 against 2026-10-27).
"""
import argparse
import csv
import gzip
import json
import os
import re
import sys
import tempfile
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

WEAK_RULES = ("blank", "blank_note")
CLASSES = ("missing", "repealed_live")
COMPARED_CLASSES = ("html", "pdf")
STATUS_COLUMNS = ("second_status", "second_reason")
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
RELATIONS = ("equal", "primary_newer", "second_newer", "mixed", "unknown")
NOT_COMPARABLE_REASONS = ("act_missing", "lang_missing", "version_differs", "arfa_newer", "arfa_older",
                          "key_absent_both", "key_absent_one", "live_unknown")

DEFAULTS = {
    "findings": os.path.join("results", "cantons", "findings.csv.gz"),
    "primary_plan": os.path.join("data", "cantons", "primary_plan.json"),
    "second_plan": os.path.join("data", "cantons", "second_plan.json"),
    "second_dir": os.path.join(".cache", "cantons", "parsed"),
    "out": os.path.join("results", "cantons", "corroboration.csv"),
    "drift": os.path.join("results", "cantons", "version_drift.csv"),
    "drift_summary": os.path.join("results", "cantons", "version_drift_summary.json"),
}


# ---------------------------------------------------------------- small helpers

def live_flag(node):
    """True / False / None (not determinable) for a node of the second reader (tools/parse_md_canton.py)."""
    live = node.get("live")
    if not isinstance(live, bool):
        return None
    if live is False and node.get("rule", "") in WEAK_RULES:
        return None
    return live


def version_relation(primary_version, second_version):
    """equal | primary_newer | second_newer | unknown, for one language."""
    if not primary_version or not second_version:
        return "unknown"
    if primary_version == second_version:
        return "equal"
    if ISO_DATE.match(primary_version) and ISO_DATE.match(second_version):
        return "primary_newer" if primary_version > second_version else "second_newer"
    return "unknown"


def act_relation(rels):
    """Relation of an act from the per-language relations (non-empty list)."""
    if not rels or "unknown" in rels:
        return "unknown"
    newer, older = "primary_newer" in rels, "second_newer" in rels
    if newer and older:
        return "mixed"
    if newer:
        return "primary_newer"
    if older:
        return "second_newer"
    return "equal"


def version_gate(primary_versions, second_versions, langs):
    """None when the versions are equal in all `langs`, else the not_comparable reason."""
    rels = [version_relation(primary_versions.get(l), second_versions.get(l)) for l in langs]
    if all(r == "equal" for r in rels):
        return None
    rel = act_relation(rels)
    if rel == "primary_newer":
        return "arfa_newer"
    if rel == "second_newer":
        return "arfa_older"
    return "version_differs"


def judge_keys(cls, eid, src_keys, dst_keys):
    """(status, reason) for a finding of class `cls` given the second reader's {eid: live|None} of src and dst."""
    if cls == "missing":
        if eid in dst_keys:
            return "contradicted", "ok"
        if eid in src_keys:
            return "corroborated", "ok"
        return "not_comparable", "key_absent_both"
    if cls == "repealed_live":
        in_src, in_dst = eid in src_keys, eid in dst_keys
        if not in_src and not in_dst:
            return "not_comparable", "key_absent_both"
        if not in_src or not in_dst:
            return "not_comparable", "key_absent_one"
        live_src, live_dst = src_keys[eid], dst_keys[eid]
        if live_src is False and live_dst is True:
            return "corroborated", "ok"
        if live_src is None or live_dst is None:
            return "not_comparable", "live_unknown"
        return "contradicted", "ok"
    raise ValueError("unknown finding class %r" % (cls,))


# ---------------------------------------------------------------- inputs

def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def plan_index(plan):
    """{(CANTON, number): act} of a plan document."""
    acts = plan["acts"] if isinstance(plan, dict) else plan
    return {(a["canton"].upper(), a["number"]): a for a in acts}


class SecondReader:
    """Parsed JSON of the second reader (`.cache/cantons/parsed/<ct>/<slug>/<lang>.json`), loaded once per file."""

    def __init__(self, directory):
        self.directory = directory
        self.cache = {}

    def load(self, act, lang):
        """{"version": str|None, "keys": {eid: live|None}} or None when there is no parsed file."""
        key = (act["actid"], lang)
        if key not in self.cache:
            path = os.path.join(self.directory, act["canton"].lower(), act["slug"], lang + ".json")
            if not os.path.isfile(path):
                self.cache[key] = None
            else:
                doc = read_json(path)
                keys = {}
                for n in doc["nodes"]:
                    keys.setdefault(n["eid"], live_flag(n))      # first kept (the parser already drops repeats)
                version = doc.get("version")
                if version is None:
                    version = act.get("langs", {}).get(lang, {}).get("version")
                self.cache[key] = {"version": version, "keys": keys}
        return self.cache[key]


def read_findings(path):
    with gzip.open(path, "rt", encoding="utf-8", newline="") if path.endswith(".gz") else \
            open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        header = list(reader.fieldnames or [])
        rows = list(reader)
    return header, rows


# ---------------------------------------------------------------- corroboration

def corroborate(rows, primary_acts, second_acts, second_reader):
    """List of (row, status, reason) in the sorted output order. Also returns the stale-version rows."""
    stale = []
    out = []
    for row in rows:
        key = (row["canton"].upper(), row["number"])
        pact = primary_acts.get(key)
        if pact is None:
            raise ValueError("finding of %s is not in the primary plan" % row["actid"])
        src, dst = row["src"], row["dst"]
        pv = {l: pact["langs"].get(l, {}).get("version_date") for l in (src, dst)}
        if (row.get("version") or None) != pv[src] or (row.get("version") or None) != pv[dst]:
            stale.append(row)
        sact = second_acts.get(key)
        if sact is None:
            out.append((row, "not_comparable", "act_missing"))
            continue
        docs = {l: (second_reader.load(sact, l) if l in sact.get("langs", {}) else None) for l in (src, dst)}
        if docs[src] is None or docs[dst] is None:
            out.append((row, "not_comparable", "lang_missing"))
            continue
        reason = version_gate(pv, {l: docs[l]["version"] for l in (src, dst)}, (src, dst))
        if reason:
            out.append((row, "not_comparable", reason))
            continue
        status, reason = judge_keys(row["class"], row["eid"], docs[src]["keys"], docs[dst]["keys"])
        out.append((row, status, reason))
    out.sort(key=lambda t: (t[0]["actid"], t[0]["src"], t[0]["dst"], t[0]["class"], t[0]["eid"]))
    return out, stale


def summarize(results):
    """{scope: {canton: {"total", "corroborated", "contradicted", "not_comparable", "reasons": {reason: n}}}} for
    scope `candidate` (group candidate) and `all`."""
    out = {"candidate": {}, "all": {}}
    for row, status, reason in results:
        scopes = ["all"] + (["candidate"] if row["group"] == "candidate" else [])
        for scope in scopes:
            c = out[scope].setdefault(row["canton"], {"total": 0, "corroborated": 0, "contradicted": 0,
                                                      "not_comparable": 0, "reasons": {}})
            c["total"] += 1
            c[status] += 1
            if status == "not_comparable":
                c["reasons"][reason] = c["reasons"].get(reason, 0) + 1
    for scope in out.values():
        for c in scope.values():
            c["reasons"] = dict(sorted(c["reasons"].items()))
    return {s: dict(sorted(v.items())) for s, v in out.items()}


# ---------------------------------------------------------------- version drift

DRIFT_LANGS = {"primary": ("de", "fr", "it"), "second": ("de", "fr", "it", "rm")}
DRIFT_COLUMNS = (["actid", "canton", "number", "primary_class", "second_class", "common_langs"]
                 + ["primary_version_" + l for l in DRIFT_LANGS["primary"]]
                 + ["second_version_" + l for l in DRIFT_LANGS["second"]]
                 + ["relation"])


def drift_rows(primary_acts, second_acts):
    """One dict per act present in both plans, sorted by actid."""
    rows = []
    for key in sorted(set(primary_acts) & set(second_acts), key=lambda k: primary_acts[k]["actid"]):
        p, s = primary_acts[key], second_acts[key]
        common = [l for l in ("de", "fr", "it", "rm") if l in p["langs"] and l in s["langs"]]
        pv = {l: p["langs"][l].get("version_date") for l in p["langs"]}
        sv = {l: s["langs"][l].get("version") for l in s["langs"]}
        rels = [version_relation(pv[l], sv[l]) for l in common]
        row = {"actid": p["actid"], "canton": key[0], "number": key[1], "primary_class": p["class"],
               "second_class": s["class"], "common_langs": ",".join(common),
               "relation": act_relation(rels)}
        for l in DRIFT_LANGS["primary"]:
            row["primary_version_" + l] = (pv.get(l) or "") if l in pv else ""
        for l in DRIFT_LANGS["second"]:
            row["second_version_" + l] = (sv.get(l) or "") if l in sv else ""
        rows.append(row)
    return rows


def drift_summary(primary_acts, second_acts, rows):
    """Per-canton counts. `compared` = primary class html/pdf (in force, compared) and second class html/pdf."""
    cantons = sorted({k[0] for k in primary_acts} | {k[0] for k in second_acts})
    out = {"label": "version drift between the primary (benjamin-arfa/swiss-law) and the second reader (swisslaw-git)",
           "definitions": {
               "relation": "per act over the languages present in both plans: equal | primary_newer | second_newer | "
                           "mixed (languages disagree on the direction) | unknown (a version is null in some common "
                           "language)",
               "compared": "primary class html or pdf (in force, compared) and second reader class html or pdf",
               "primary_only": "primary act of class html/pdf with no act of the same canton and number in the second plan",
               "second_only": "second reader act of class html/pdf with no act of the same canton and number in the "
                              "primary plan",
           },
           "cantons": {}}
    by_canton = defaultdict(list)
    for r in rows:
        by_canton[r["canton"]].append(r)

    def rel_counts(rs):
        c = Counter(r["relation"] for r in rs)
        return {k: c.get(k, 0) for k in RELATIONS}

    totals = {"acts_in_both": 0, "compared_in_both": 0, "primary_only": 0, "second_only": 0,
              "relation_all": Counter(), "relation_compared": Counter()}
    for ct in cantons:
        rs = by_canton[ct]
        comp = [r for r in rs if r["primary_class"] in COMPARED_CLASSES and r["second_class"] in COMPARED_CLASSES]
        p_acts = {k: a for k, a in primary_acts.items() if k[0] == ct}
        s_acts = {k: a for k, a in second_acts.items() if k[0] == ct}
        p_only = sorted(k[1] for k, a in p_acts.items() if a["class"] in COMPARED_CLASSES and k not in s_acts)
        s_only = sorted(k[1] for k, a in s_acts.items() if a["class"] in COMPARED_CLASSES and k not in p_acts)
        s_other = Counter(p_acts[k]["class"] for k, a in s_acts.items()
                          if a["class"] in COMPARED_CLASSES and k in p_acts and p_acts[k]["class"] not in COMPARED_CLASSES)
        p_other = Counter(s_acts[k]["class"] for k, a in p_acts.items()
                          if a["class"] in COMPARED_CLASSES and k in s_acts and s_acts[k]["class"] not in COMPARED_CLASSES)
        cross = Counter("%s|%s" % (r["primary_class"], r["second_class"]) for r in rs)
        by_pair = {}
        for pair in sorted({"%s|%s" % (r["primary_class"], r["second_class"]) for r in comp}):
            by_pair[pair] = rel_counts([r for r in comp if "%s|%s" % (r["primary_class"], r["second_class"]) == pair])
        rel_all, rel_comp = rel_counts(rs), rel_counts(comp)
        out["cantons"][ct] = {
            "acts_primary": len(p_acts), "acts_second": len(s_acts),
            "acts_in_both": len(rs),
            "relation_all": rel_all,
            "primary_newer_than_second_all": rel_all["primary_newer"],
            "second_newer_than_primary_all": rel_all["second_newer"],
            "compared_in_both": len(comp),
            "relation_compared": rel_comp,
            "relation_compared_by_class_primary_second": by_pair,
            "primary_newer_than_second_compared": rel_comp["primary_newer"],
            "second_newer_than_primary_compared": rel_comp["second_newer"],
            "primary_only_compared": len(p_only),
            "second_only_compared": len(s_only),
            "second_compared_primary_other_class": dict(sorted(s_other.items())),
            "primary_compared_second_other_class": dict(sorted(p_other.items())),
            "class_crosstab_primary_second": dict(sorted(cross.items())),
        }
        totals["acts_in_both"] += len(rs)
        totals["compared_in_both"] += len(comp)
        totals["primary_only"] += len(p_only)
        totals["second_only"] += len(s_only)
        totals["relation_all"].update(r["relation"] for r in rs)
        totals["relation_compared"].update(r["relation"] for r in comp)
    out["total"] = {
        "acts_in_both": totals["acts_in_both"], "compared_in_both": totals["compared_in_both"],
        "primary_only_compared": totals["primary_only"], "second_only_compared": totals["second_only"],
        "relation_all": {k: totals["relation_all"].get(k, 0) for k in RELATIONS},
        "relation_compared": {k: totals["relation_compared"].get(k, 0) for k in RELATIONS},
    }
    return out


# ---------------------------------------------------------------- output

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


def csv_text(header, rows):
    import io
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


def json_text(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=1) + "\n"


def print_summary(summary, results, out=sys.stdout):
    for scope in ("candidate", "all"):
        print("== findings, scope: %s ==" % scope, file=out)
        print("%-4s %6s %12s %12s %15s  %s" % ("ct", "total", "corroborated", "contradicted", "not_comparable", "reasons"),
              file=out)
        tot = Counter()
        reasons = Counter()
        for ct, c in summary[scope].items():
            print("%-4s %6d %12d %12d %15d  %s" % (ct, c["total"], c["corroborated"], c["contradicted"],
                                                  c["not_comparable"],
                                                  ", ".join("%s=%d" % kv for kv in c["reasons"].items())), file=out)
            tot.update({k: c[k] for k in ("total", "corroborated", "contradicted", "not_comparable")})
            reasons.update(c["reasons"])
        print("%-4s %6d %12d %12d %15d  %s" % ("all", tot["total"], tot["corroborated"], tot["contradicted"],
                                              tot["not_comparable"],
                                              ", ".join("%s=%d" % kv for kv in sorted(reasons.items()))), file=out)
    print("== contradicted candidate findings (actid, src>dst, class, eid) ==", file=out)
    n = 0
    for row, status, _ in results:
        if status == "contradicted" and row["group"] == "candidate":
            print("%s %s>%s %s %s" % (row["actid"], row["src"], row["dst"], row["class"], row["eid"]), file=out)
            n += 1
    print("(%d)" % n, file=out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=ROOT, help="repository root (default: this checkout)")
    for name in DEFAULTS:
        ap.add_argument("--" + name.replace("_", "-"), default=None,
                        help="default: %s (relative to --root)" % DEFAULTS[name])
    ap.add_argument("--quiet", action="store_true", help="no summary on stdout")
    args = ap.parse_args(argv)
    path = {n: (getattr(args, n) or os.path.join(args.root, d)) for n, d in DEFAULTS.items()}

    primary_acts = plan_index(read_json(path["primary_plan"]))
    second_acts = plan_index(read_json(path["second_plan"]))

    drows = drift_rows(primary_acts, second_acts)
    atomic_write(path["drift"], csv_text(DRIFT_COLUMNS, [[r[c] for c in DRIFT_COLUMNS] for r in drows]))
    atomic_write(path["drift_summary"], json_text(drift_summary(primary_acts, second_acts, drows)))

    if not os.path.isfile(path["findings"]):
        print("no findings file at %s: the generator has not written it yet" % os.path.relpath(path["findings"], args.root),
              file=sys.stderr)
        return 2
    header, rows = read_findings(path["findings"])
    missing = [c for c in ("actid", "canton", "number", "src", "dst", "class", "eid", "group", "version") if c not in header]
    if missing:
        print("findings file lacks columns: %s" % ", ".join(missing), file=sys.stderr)
        return 2
    clash = [c for c in STATUS_COLUMNS if c in header]
    if clash:
        print("findings file already has columns: %s" % ", ".join(clash), file=sys.stderr)
        return 2
    results, stale = corroborate(rows, primary_acts, second_acts, SecondReader(path["second_dir"]))
    atomic_write(path["out"], csv_text(header + list(STATUS_COLUMNS),
                                       [[row[c] for c in header] + [status, reason] for row, status, reason in results]))
    if stale:
        print("warning: %d finding rows carry a version that differs from the primary plan (stale findings?), first: %s"
              % (len(stale), stale[0]["actid"]), file=sys.stderr)
    if not args.quiet:
        print_summary(summarize(results), results)
    return 0


if __name__ == "__main__":
    sys.exit(main())
