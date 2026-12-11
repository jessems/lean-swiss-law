#!/usr/bin/env python3
"""Cantonal generator: parsed primary-source acts -> Lean data, check modules and results.

  python3 -I tools/generate_cantons.py --all                       every html/pdf act of the plan
  python3 -I tools/generate_cantons.py --canton BE --limit 50      a small selection (testing)
  python3 -I tools/generate_cantons.py --all --quarantine results/cantons/quarantine.json
  python3 -I tools/generate_cantons.py --regenerate                rerun with the last arguments (tools/build_cantons.sh)
  python3 -I tools/generate_cantons.py --scan-build-log LOG        add the acts whose modules failed in LOG to the
                                                                   quarantine file (tools/build_cantons.sh)
  python3 -I tools/generate_cantons.py --selftest                  internal checks only

Inputs (docs/CANTONS_SPEC.md, "Sources" paragraph first): the plan `data/cantons/primary_plan.json` and the parsed
JSON `.cache/cantons/primary/<ct>/<slug>/<lang>.json` (schema of spec section 2) of benjamin-arfa/swiss-law.
Every cantonal finding is a difference between the language versions as rendered in that repository.

Writes (every file only when its content changed, so Lake does not rebuild untouched modules):
  ChLaw/Cantons/D/<Mod>.lean   data: `def de`, `def fr` (GR: `def de`, `def it`) : Act, `sr` = actid
  ChLaw/Cantons/C/<Mod>.lean   check: one `theorem cross_ok : crossL [...] [D.<Mod>.de, ...] = some [...]`
  ChLaw/Cantons/All.lean       imports Basic, Correct, Test and every check module (sorted)
  results/cantons/             findings.csv.gz acts.csv not_compared.csv theorems.csv.gz provisions.csv
                               anomalies.csv generator_stats.json   (quarantine.json is written by build_cantons.sh)
Stale ChLaw/Cantons/D and C modules that are not in the selection are deleted. Federal files are never touched.

Module name: `A_` + actid with every non-alphanumeric character mapped to `_` (`be/101.1` -> `A_be_101_1`). Two actids
mapping to the same name abort the run.

Semantics (the kernel is the authority; this file only states what it will be asked to confirm):
* Per language the nodes are sorted by `enc(eid)`, duplicate eids dropped (first kept), a balanced tree is built by
  midpoint recursion, `parent` is the heap code of the parent eId's node in the same tree (0 = the act, or a parent
  that is no node, reported as anomaly `parent_not_node`).
* The claim is computed by `py_cross_l`, a transcription of `crossL` (ChLaw/Cantons/Basic.lean): the pairs (i, j) with
  i < j in list order, both directions, each by `py_merge`/`py_pair_diffs` (copies of the federal `merge`/`pairDiffs`).
* Duplicate eids: an act is flagged `dup_conflict` (never headline) when a dropped copy differs from the kept node, or
  cannot be compared (parser detail without `agrees=`).

Groups of results/cantons/findings.csv.gz (column `group`, first match wins):
  act_pdf            the act's text source is pdf in some language
  dup_conflict       the act has conflicting duplicate eids
  ctx_<name>         ctx is not body (preamble, transitional_final, amending, annex)
  range_or_positional  the node (in src or dst) has id_kind != designation, or lies UNDER (an eid-path prefix or a
                     parent in the parent chain is such a node) or BESIDE one (the node's parent, in src or dst, is the
                     parent of a range/positional node in src or dst)
  candidate          everything else: awaits the second reader (tools/corroborate_cantons.py)
"""
import argparse
import collections
import csv
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import generate as fed  # noqa: E402  (federal helpers; the federal generator is frozen, so this import is stable)

ROOT = os.path.dirname(HERE)
EXPECTED = {"BE": ("de", "fr"), "FR": ("de", "fr"), "VS": ("de", "fr"), "GR": ("de", "it")}
ALL_LANGS = ("de", "fr", "it", "rm")
COMPARED = ("html", "pdf")
CTX = fed.CTX
CTX_NAMES = fed.CTX_NAMES
GENERATOR = "tools/generate_cantons.py v1"
OPTIONS = fed.OPTIONS
SOURCE = "benjamin-arfa/swiss-law"
NODE_KEYS = ("eid", "kind", "des", "parent", "live", "ctx", "id_kind")
GROUPS = ("act_pdf", "dup_conflict", "ctx_preamble", "ctx_transitional_final", "ctx_amending", "ctx_annex",
          "range_or_positional", "candidate")


class Skip(Exception):
    pass


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------- names and loading

def module_name(actid):
    return "A_" + re.sub(r"[^0-9A-Za-z]", "_", actid)


def parsed_path(parsed_dir, act, lang):
    ct = act["actid"].split("/", 1)[0]
    for d in (ct, ct.lower(), ct.upper()):
        p = os.path.join(parsed_dir, d, act["slug"], lang + ".json")
        if os.path.exists(p):
            return p
    return os.path.join(parsed_dir, ct, act["slug"], lang + ".json")


def expected_langs(act):
    ls = act.get("expected_langs") or list(EXPECTED[act["canton"]])
    return list(ls)


def load_act(parsed_dir, act):
    """Parsed JSON of the expected languages of a planned act, validated. Raises Skip(reason)."""
    out = {}
    for lang in expected_langs(act):
        p = parsed_path(parsed_dir, act, lang)
        if not os.path.exists(p):
            raise Skip("not_parsed")
        try:
            out[lang] = read_json(p)
        except (ValueError, OSError) as e:
            raise Skip("bad_json_%s: %s" % (lang, e))
    for lang, j in out.items():
        for k in ("actid", "lang", "version", "nodes", "anomalies", "sha256"):
            if k not in j:
                raise Skip("parsed_%s_lacks_%s" % (lang, k))
        if j["lang"] != lang or j["actid"] != act["actid"]:
            raise Skip("parsed_%s_identity_mismatch" % lang)
    if len({j["version"] for j in out.values()}) != 1:
        raise Skip("parsed_version_mismatch")
    return out


def build_lang(lang, j):
    """Sorted, deduplicated nodes with heap codes and parent codes; anomalies. Raises Skip."""
    anomalies = []
    raw = j["nodes"]
    order = sorted(range(len(raw)), key=lambda i: (raw[i].get("order", i), i))
    kept, dropped = {}, []
    for i in order:
        n = raw[i]
        for k in NODE_KEYS:
            if k not in n:
                raise Skip("parsed_%s_node_lacks_%s" % (lang, k))
        eid = n["eid"]
        if not isinstance(eid, str) or eid == "" or "\x00" in eid:
            anomalies.append(("generator", "bad_eid", repr(eid), "node dropped"))
            continue
        if n["ctx"] not in CTX:
            raise Skip("unknown_ctx_%s_%s" % (lang, n["ctx"]))
        if eid in kept:
            dropped.append((eid, n))
        else:
            kept[eid] = n
    dup_diff = False
    for eid, n in dropped:
        k = kept[eid]
        diff = [f for f in ("kind", "des", "live") if k[f] != n[f]]
        if diff:
            dup_diff = True
        anomalies.append(("generator", "duplicate_eid_in_nodes", eid,
                          "first kept; dropped copy differs in: %s" % (",".join(diff) or "nothing")))
    items = sorted(kept.values(), key=lambda n: fed.enc(n["eid"]))
    if not items:
        raise Skip("empty_tree_%s" % lang)
    codes = fed.heap_codes(len(items))
    code_of = {n["eid"]: codes[i] for i, n in enumerate(items)}
    nodes = []
    for i, n in enumerate(items):
        p = n["parent"]
        if p == "" or p is None:
            pc = 0
        elif p in code_of:
            pc = code_of[p]
        else:
            pc = 0
            anomalies.append(("generator", "parent_not_node", n["eid"], "parent %r is no node; parent code 0" % p))
        nodes.append({"key": fed.enc(n["eid"]), "eid": n["eid"], "kind": n["kind"], "des": n["des"],
                      "parent": pc, "live": bool(n["live"]), "ctx": CTX[n["ctx"]], "code": codes[i],
                      "id_kind": n["id_kind"], "parent_eid": p or ""})
    for i, n in enumerate(nodes):
        if n["parent"] != 0:
            jj = fed.tree_at(len(items), n["parent"])
            if jj is None or items[jj]["eid"] != items[i]["parent"]:
                raise SystemExit("parent code check failed: %s" % n["eid"])
    dup_known_diff, dup_unknown, dup_seen = dup_diff, False, len(dropped)
    for a in j["anomalies"]:
        anomalies.append(("parser", a.get("type", ""), a.get("eid", ""), a.get("detail", "")))
        if a.get("type") != "duplicate_eid":
            continue
        dup_seen += 1
        m = re.search(r"agrees=(true|false)", a.get("detail", ""))
        if m:
            if m.group(1) == "false":
                dup_known_diff = True
        else:
            dup_unknown = True
    return {"nodes": nodes, "anomalies": anomalies, "dup_known_diff": dup_known_diff,
            "dup_unknown": dup_unknown, "dup_seen": dup_seen}


# ---------------------------------------------------------------- the kernel's semantics in Python

def py_cross_l(ls, trees):
    """`crossL ls as` for well-formed trees: for the pairs (i, j), i < j, in list order, both directions.
    trees: {lang: sorted node dicts}. Returns [(src, dst, [(ctx, eid)], [(ctx, eid)])]."""
    out = []
    for i in range(len(ls)):
        for j in range(i + 1, len(ls)):
            out += fed.py_pair_diffs(ls[i], ls[j], fed.py_merge(trees[ls[i]], trees[ls[j]]))
    return out


def eid_prefixes(eid):
    """Proper eid-path prefixes: art_1/para_2/let_a -> art_1/para_2, art_1."""
    out = []
    while "/" in eid:
        eid = eid.rsplit("/", 1)[0]
        out.append(eid)
    return out


class Grouper:
    """Group of a finding of one act and one ordered pair (docs: module docstring, `range_or_positional`)."""

    def __init__(self, act_class, dup_conflict, trees):
        self.act_class = act_class
        self.dup_conflict = dup_conflict
        self.by = {l: {n["eid"]: n for n in ns} for l, ns in trees.items()}
        self.bad_eids, self.bad_parents = {}, {}
        for l, ns in trees.items():
            bad = [n for n in ns if n["id_kind"] != "designation"]
            self.bad_eids[l] = {n["eid"] for n in bad}
            self.bad_parents[l] = {n["parent_eid"] for n in bad}

    def chain(self, lang, eid):
        """eid-path prefixes and the parent chain of a node of `lang`."""
        out = set(eid_prefixes(eid))
        n = self.by[lang].get(eid)
        seen = 0
        while n is not None and n["parent_eid"] and seen < 1000:
            out.add(n["parent_eid"])
            n = self.by[lang].get(n["parent_eid"])
            seen += 1
        return out

    def group(self, src, dst, ctx, eid):
        """Returns (group, reason); reason is own|under|beside for range_or_positional, else ''."""
        if self.act_class == "pdf":
            return "act_pdf", ""
        if self.dup_conflict:
            return "dup_conflict", ""
        if ctx != 0:
            return "ctx_" + CTX_NAMES[ctx], ""
        n, m = self.by[src][eid], self.by[dst].get(eid)
        if n["id_kind"] != "designation" or (m is not None and m["id_kind"] != "designation"):
            return "range_or_positional", "own"
        bad = self.bad_eids[src] | self.bad_eids[dst]
        anc = self.chain(src, eid) | (self.chain(dst, eid) if m is not None else set())
        if anc & bad:
            return "range_or_positional", "under"
        parents = {n["parent_eid"]} | ({m["parent_eid"]} if m is not None else set())
        if parents & (self.bad_parents[src] | self.bad_parents[dst]):
            return "range_or_positional", "beside"
        return "candidate", ""


# ---------------------------------------------------------------- Lean modules

def header(what, extra=""):
    return ("/-\nGENERATED by `python3 -I tools/generate_cantons.py` (see tools/build_cantons.sh) -- do not edit.\n"
            f"{what}\n{extra}-/\n")


def emit_data_module(a):
    mod = a["module"]
    sha = "  ".join("%s %s" % (l, a["parsed"][l]["sha256"]) for l in a["langs"])
    out = [header(f"Act {a['actid']} ({a['canton']} {a['number']}), version {a['version']}, class {a['class']}",
                  f"Source {SOURCE}; .md sha256: {sha}\n"), "import ChLaw.Basic\n", OPTIONS,
           f"namespace ChLaw.Cantons.D.{mod}\n"]
    for lang in a["langs"]:
        fed.emit_tree(f"{lang}_nodes", a["tree"][lang], fed.node_lit, "Node", out)
        out.append(f"{fed.DATA_DEF} {lang} : Act := ⟨{fed.lean_str(a['actid'])}, {fed.lean_str(lang)}, {lang}_nodes⟩\n")
    out.append(f"end ChLaw.Cantons.D.{mod}\n")
    return "\n".join(out)


def emit_check_module(a):
    """Returns (text, theorem rows)."""
    mod = a["module"]
    ls = a["langs"]
    langs_lit = "[" + ", ".join(fed.lean_str(l) for l in ls) + "]"
    acts_lit = "[" + ", ".join(f"D.{mod}.{l}" for l in ls) + "]"
    stmt = (f"theorem cross_ok : crossL {langs_lit} {acts_lit} = some {fed.cross_claim_text(a['cross'])} "
            ":= by decide +kernel")
    out = [header(f"Checks for act {a['actid']} ({a['canton']} {a['number']}), version {a['version']}"),
           f"import ChLaw.Cantons.Basic\nimport ChLaw.Cantons.D.{mod}\n", OPTIONS,
           f"namespace ChLaw.Cantons.C.{mod}\nopen ChLaw ChLaw.Cantons\n", stmt,
           f"\nend ChLaw.Cantons.C.{mod}\n"]
    nfaults = sum(len(m) + len(r) for _, _, m, r in a["cross"])
    return "\n".join(out), [("cross_ok", "cross", "+".join(ls), nfaults, len(stmt.encode("utf-8")))]


def emit_all(mods):
    lines = ["/-", "GENERATED by `python3 -I tools/generate_cantons.py` -- do not edit.", "-/",
             "import ChLaw.Cantons.Basic", "import ChLaw.Cantons.Correct", "import ChLaw.Cantons.Test"]
    lines += [f"import ChLaw.Cantons.C.{m}" for m in sorted(mods)]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- selftest

def selftest():
    def node(eid, ctx=0, live=True, idk="designation", parent=""):
        return {"key": fed.enc(eid), "eid": eid, "ctx": ctx, "live": live, "id_kind": idk, "parent_eid": parent}

    def srt(ns):
        return sorted(ns, key=lambda n: n["key"])
    de = srt([node("art_1"), node("art_2", 2), node("art_1/para_1"), node("art_1/para_2")])
    fr = srt([node("art_1"), node("art_1/para_1"), node("art_1/para_2", 0, False)])
    # same answer as the federal py_cross on de, fr, it (crossL on three languages = cross)
    assert py_cross_l(["de", "fr", "it"], {"de": de, "fr": fr, "it": de}) == fed.py_cross(de, fr, de)
    # two languages: both directions of the one pair; one language: nothing
    assert py_cross_l(["de", "fr"], {"de": de, "fr": fr}) == [
        ("de", "fr", [(2, "art_2")], []), ("fr", "de", [], [(0, "art_1/para_2")])]
    assert py_cross_l(["de"], {"de": de}) == []
    # order of three: (a,b),(b,a),(a,c),(c,a),(b,c),(c,b)
    r = py_cross_l(["de", "rm", "it"], {"de": de, "rm": de, "it": fr})
    assert [(s, d) for s, d, _, _ in r] == [("de", "rm"), ("rm", "de"), ("de", "it"), ("it", "de"),
                                            ("rm", "it"), ("it", "rm")]
    assert eid_prefixes("art_1/para_2/let_a") == ["art_1/para_2", "art_1"] and eid_prefixes("art_1") == []
    assert module_name("be/101.1") == "A_be_101_1" and module_name("gr/110.100") == "A_gr_110_100"
    # groups: pdf > dup_conflict > ctx > range_or_positional (own, under, beside) > candidate
    t = {"de": srt([node("art_1"), node("art_2"), node("art_3-5", 0, True, "range"), node("art_4", 0, True, "designation", "hd_1"),
                    node("hd_1"), node("art_9", 0, True, "designation", "hd_2"), node("art_9/para_1", 0, True, "designation", "art_9")]),
         "fr": srt([node("art_1"), node("art_3"), node("hd_1"), node("art_9", 0, True, "designation", "hd_2")])}
    g = Grouper("html", False, t)
    assert g.group("de", "fr", 0, "art_3-5") == ("range_or_positional", "own")
    assert g.group("de", "fr", 0, "art_2") == ("range_or_positional", "beside")       # top-level sibling of the range
    assert g.group("de", "fr", 0, "art_9") == ("candidate", "")                        # parent hd_2: no bad sibling
    assert g.group("de", "fr", 0, "art_4") == ("candidate", "")                        # parent hd_1: no bad sibling
    assert g.group("de", "fr", 2, "art_2") == ("ctx_transitional_final", "")
    assert Grouper("pdf", True, t).group("de", "fr", 3, "art_2") == ("act_pdf", "")
    assert Grouper("html", True, t).group("de", "fr", 3, "art_2") == ("dup_conflict", "")
    t["de"] = srt(t["de"] + [node("art_9/para_2", 0, True, "positional", "art_9")])
    g = Grouper("html", False, t)
    assert g.group("de", "fr", 0, "art_9/para_1") == ("range_or_positional", "beside")
    t2 = {"de": srt([node("x", 0, True, "positional"), node("x/y", 0, True, "designation", "x")]), "fr": srt([node("z")])}
    assert Grouper("html", False, t2).group("de", "fr", 0, "x/y") == ("range_or_positional", "under")


# ---------------------------------------------------------------- build-log scan (tools/build_cantons.sh)

def scan_build_log(log_path, state_path, quarantine_path):
    """Add the acts whose C or D module failed in the Lake log to the quarantine file.
    Prints the number added; exit code 0 if >= 1 added, 2 if nothing could be attributed to an act."""
    with open(log_path, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    state = read_json(state_path)
    mod2act = state["modules"]
    failed, first = collections.OrderedDict(), {}
    name = r"ChLaw[./]Cantons[./](?:C|D)[./](A_[0-9A-Za-z_]+)"
    for ln, line in enumerate(lines):
        m = re.search(r"Building\s+ChLaw\.Cantons\.(?:C|D)\.(A_[0-9A-Za-z_]+)", line) \
            if line.lstrip().startswith("✖") else None
        if m:
            failed.setdefault(m.group(1), ln)
        m = re.match(r"\s*-\s+ChLaw\.Cantons\.(?:C|D)\.(A_[0-9A-Za-z_]+)\s*$", line)
        if m:
            failed.setdefault(m.group(1), ln)
        m = re.search(r"error:.*?" + name + r"\.lean:\d+:\d+", line)
        if m:
            failed.setdefault(m.group(1), ln)
    for mod, ln in failed.items():
        msg = None
        for line in lines:
            if re.search(name.replace(r"(A_[0-9A-Za-z_]+)", re.escape(mod)) + r"\.lean:\d+:\d+:?\s*error", line) or \
                    (("ChLaw/Cantons/C/%s.lean" % mod in line or "ChLaw/Cantons/D/%s.lean" % mod in line) and "error" in line):
                msg = line.strip()
                break
        first[mod] = msg or lines[ln].strip()
    other = [l for l in lines if re.search(r"error: .*ChLaw/(Basic|Cantons/(Basic|Correct|Test|All))\.lean", l)]
    q = read_json(quarantine_path) if os.path.exists(quarantine_path) else {}
    added = 0
    for mod in failed:
        actid = mod2act.get(mod)
        if actid is None or actid in q:
            continue
        q[actid] = {"module": mod, "first_error": first[mod][:600]}
        added += 1
    os.makedirs(os.path.dirname(quarantine_path), exist_ok=True)
    with open(quarantine_path, "w", encoding="utf-8") as f:
        json.dump(q, f, indent=1, sort_keys=True, ensure_ascii=False)
        f.write("\n")
    print("failed modules in log: %d; added to quarantine: %d; core errors: %d" % (len(failed), added, len(other)))
    for mod in failed:
        print("  %s: %s" % (mod, first[mod][:200]))
    return 0 if added else 2


# ---------------------------------------------------------------- main

def lang_version(v):
    return v.get("version") or v.get("version_date") or ""


def act_versions(act):
    vs = {l: lang_version(v) for l, v in sorted(act["langs"].items())}
    return next(iter(vs.values())) if len(set(vs.values())) == 1 else "; ".join("%s=%s" % kv for kv in vs.items())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--canton", action="append", default=[], help="canton code (BE FR VS GR), repeatable")
    ap.add_argument("--act", action="append", default=[], help="actid, e.g. be/101.1, repeatable")
    ap.add_argument("--limit", type=int, default=0, help="first N parsed html/pdf acts in plan order (after --canton/--act)")
    ap.add_argument("--quarantine", default=None, help="JSON {actid: {...}}; those acts are not emitted "
                    "(default: results/cantons/quarantine.json if it exists)")
    ap.add_argument("--regenerate", action="store_true", help="reuse the arguments of the last run")
    ap.add_argument("--scan-build-log", default=None, metavar="LOG")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--root", default=ROOT, help="output root holding ChLaw/ and results/ (default: repo)")
    ap.add_argument("--parsed", default=None, help="parsed JSON directory (default ROOT/.cache/cantons/primary)")
    ap.add_argument("--plan", default=None, help="plan (default ROOT/data/cantons/primary_plan.json)")
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    state_path = os.path.join(root, ".cache", "generate_cantons_state.json")
    qpath = args.quarantine or os.path.join(root, "results", "cantons", "quarantine.json")
    if args.scan_build_log:
        sys.exit(scan_build_log(args.scan_build_log, state_path, qpath))
    selftest()
    if args.selftest:
        print("selftest ok")
        return
    if args.regenerate:
        argv = list(read_json(state_path)["args"])
        new_q = args.quarantine
        args = ap.parse_args(argv)
        if new_q and not args.quarantine:
            args.quarantine = new_q
            argv += ["--quarantine", new_q]
        root = os.path.abspath(args.root)
        qpath = args.quarantine or os.path.join(root, "results", "cantons", "quarantine.json")
    else:
        argv = list(sys.argv[1:])
    if not (args.all or args.canton or args.act or args.limit):
        ap.error("select acts with --all, --canton, --act or --limit")

    parsed_dir = os.path.abspath(args.parsed) if args.parsed else os.path.join(ROOT, ".cache", "cantons", "primary")
    plan_path = os.path.abspath(args.plan) if args.plan else os.path.join(ROOT, "data", "cantons", "primary_plan.json")
    plan = read_json(plan_path)
    plan_acts = plan["acts"] if isinstance(plan, dict) else plan
    plan_acts = sorted(plan_acts, key=lambda a: a["actid"])
    shown, skip = [], False
    for x in argv:
        if skip:
            skip = False
        elif x in ("--root", "--parsed", "--plan"):
            skip = True      # test-only options are not part of the recorded command
        elif x != "--regenerate":
            shown.append(x)
    command = "python3 -I tools/generate_cantons.py " + " ".join(shown)

    quarantine = read_json(qpath) if os.path.exists(qpath) else {}

    # ---- selection and loading
    cantons = {c.upper() for c in args.canton}
    wanted_ids = set(args.act)
    sel = [p for p in plan_acts if (not cantons or p["canton"] in cantons) and (not wanted_ids or p["actid"] in wanted_ids)]
    not_compared = []   # (act, class, reason)
    ready = []          # (plan act, parsed)
    for p in sel:
        if p["class"] not in COMPARED:
            continue
        try:
            ready.append((p, load_act(parsed_dir, p)))
        except Skip as e:
            not_compared.append((p, p["class"], "skipped: " + str(e)))
    if args.limit:
        ready = ready[:args.limit]
    for p in sel:
        if p["class"] not in COMPARED:
            langs = p.get("langs", {})
            if p["class"] == "missing_language":
                reason = "missing language file: " + " ".join(l for l in expected_langs(p) if l not in langs)
            elif p["class"] == "version_mismatch":
                reason = "versions differ: " + "; ".join("%s=%s" % (l, lang_version(v)) for l, v in sorted(langs.items()))
            elif p["class"] == "not_in_force":
                dates = sorted({v["repealed_date"] for v in langs.values() if v.get("repealed_date")})
                reason = "not in force" + (" (repealed %s)" % ", ".join(dates) if dates else "")
            else:
                reason = "not compared (act class %s)" % p["class"]
            not_compared.append((p, p["class"], reason))

    # ---- build the acts
    acts, quarantined = [], []
    seen_mod = {}
    for p, parsed in ready:
        mod = module_name(p["actid"])
        if mod in seen_mod:
            raise SystemExit("module name clash: %s and %s" % (p["actid"], seen_mod[mod]))
        seen_mod[mod] = p["actid"]
    for p, parsed in ready:
        mod = module_name(p["actid"])
        ls = expected_langs(p)
        a = {"actid": p["actid"], "module": mod, "canton": p["canton"], "number": p["number"], "class": p["class"],
             "langs": ls, "plan": p, "parsed": parsed, "version": parsed[ls[0]]["version"], "lang": {}, "tree": {}}
        try:
            for lang in ls:
                a["lang"][lang] = build_lang(lang, parsed[lang])
                a["tree"][lang] = a["lang"][lang]["nodes"]
        except Skip as e:
            not_compared.append((p, p["class"], "skipped: " + str(e)))
            continue
        a["cross"] = py_cross_l(ls, a["tree"])
        known = any(a["lang"][l]["dup_known_diff"] for l in ls)
        unknown = any(a["lang"][l]["dup_unknown"] for l in ls)
        a["dup_conflict"] = known or unknown
        seen = sum(a["lang"][l]["dup_seen"] for l in ls)
        a["dup_status"] = "conflict" if known else "unverified" if unknown else "agreed" if seen else "none"
        (quarantined if a["actid"] in quarantine else acts).append(a)
    acts.sort(key=lambda a: a["actid"])
    quarantined.sort(key=lambda a: a["actid"])
    not_compared.sort(key=lambda t: (t[0]["actid"], t[2]))

    # ---- Lean files
    w = fed.Writer()
    lean = os.path.join(root, "ChLaw", "Cantons")
    theorem_rows = []
    for a in acts:
        w.text(os.path.join(lean, "D", a["module"] + ".lean"), emit_data_module(a))
        text, thms = emit_check_module(a)
        w.text(os.path.join(lean, "C", a["module"] + ".lean"), text)
        for name, kind, langs, n, nbytes in thms:
            theorem_rows.append((a["actid"], a["module"], name, kind, langs, n, nbytes))
    w.text(os.path.join(lean, "All.lean"), emit_all([a["module"] for a in acts]))
    written = set(w.written)
    for sub in ("D", "C"):
        for path in sorted(glob.glob(os.path.join(lean, sub, "*.lean"))):
            if path not in written:
                os.remove(path)

    # ---- results
    res = os.path.join(root, "results", "cantons")
    finding_rows, anomaly_rows, act_rows, prov_rows, nc_rows = [], [], [], [], []
    reasons = collections.Counter()          # (canton, reason) of range_or_positional findings
    counts_group = collections.Counter()     # (canton, group)
    parent_not_node = collections.Counter()  # canton
    for a in acts:
        grouper = Grouper(a["class"], a["dup_conflict"], a["tree"])
        pl = a["plan"]["langs"]
        for (s, d, miss, rep) in a["cross"]:
            for cls, lst in (("missing", miss), ("repealed_live", rep)):
                for ctx, eid in lst:
                    n = grouper.by[s][eid]
                    group, reason = grouper.group(s, d, ctx, eid)
                    if reason:
                        reasons[(a["canton"], reason)] += 1
                    counts_group[(a["canton"], group)] += 1
                    finding_rows.append((a["actid"], a["canton"], a["number"], s, d, cls, eid, n["kind"], n["des"],
                                         CTX_NAMES[ctx], n["id_kind"], a["class"], a["version"],
                                         a["parsed"][s].get("url", pl.get(s, {}).get("url", "")),
                                         a["parsed"][d].get("url", pl.get(d, {}).get("url", "")), group))
        common = set.intersection(*[set(n["eid"] for n in a["tree"][l]) for l in a["langs"]])
        by = {l: {n["eid"]: n for n in a["tree"][l]} for l in a["langs"]}
        body = [e for e in common if all(by[l][e]["ctx"] == 0 for l in a["langs"])]
        bodyd = [e for e in body if all(by[l][e]["id_kind"] == "designation" for l in a["langs"])]
        prov_rows.append((a["actid"], a["canton"], a["class"], 1 if a["dup_conflict"] else 0, "+".join(a["langs"]),
                          len(common), len(body), len(bodyd)))
    for a in acts + quarantined:
        for l in a["langs"]:
            for src, typ, eid, detail in a["lang"][l]["anomalies"]:
                if typ == "parent_not_node":
                    parent_not_node[a["canton"]] += 1
                else:
                    anomaly_rows.append((a["actid"], l, src, typ, eid, detail))
    status_of = {a["actid"]: ("quarantined" if a["actid"] in quarantine else "checked") for a in acts + quarantined}
    by_actid = {a["actid"]: a for a in acts + quarantined}
    nc_ids = {t[0]["actid"] for t in not_compared}
    for p in sel:
        a = by_actid.get(p["actid"])
        langs = p.get("langs", {})
        nodes = [str(len(a["tree"][l])) if a is not None and l in a["tree"] else "" for l in ALL_LANGS]
        status = status_of.get(p["actid"]) or ("not_compared" if p["actid"] in nc_ids else "not_selected")
        act_rows.append([p["actid"], p["canton"], p["number"], p["class"], act_versions(p),
                         "+".join(l for l in ALL_LANGS if l in langs)]
                        + [langs.get(l, {}).get("title", "") for l in ALL_LANGS] + nodes
                        + [langs.get(l, {}).get("url", "") for l in ALL_LANGS]
                        + [a["module"] if a else "", (1 if a["dup_conflict"] else 0) if a else "",
                           a["dup_status"] if a else "", status])
    for p, cls, reason in not_compared:
        langs = p.get("langs", {})
        nc_rows.append((p["actid"], p["canton"], p["number"], cls, reason, "+".join(l for l in ALL_LANGS if l in langs),
                        act_versions(p)))
    act_rows.sort(key=lambda r: r[0])
    finding_rows.sort(key=lambda r: (r[0], r[3], r[4], r[5], r[6]))
    prov_rows.sort()
    anomaly_rows.sort()
    theorem_rows.sort()

    w.gz(os.path.join(res, "findings.csv.gz"), fed.csv_text(
        ["actid", "canton", "number", "src", "dst", "class", "eid", "kind", "des", "ctx", "id_kind", "act_class",
         "version", "url_src", "url_dst", "group"], finding_rows))
    w.text(os.path.join(res, "acts.csv"), fed.csv_text(
        ["actid", "canton", "number", "class", "version", "langs"] + ["title_" + l for l in ALL_LANGS]
        + ["nodes_" + l for l in ALL_LANGS] + ["url_" + l for l in ALL_LANGS]
        + ["module", "dup_conflict", "dup_status", "status"], act_rows))
    w.text(os.path.join(res, "not_compared.csv"), fed.csv_text(
        ["actid", "canton", "number", "class", "reason", "langs_present", "versions"], nc_rows))
    w.gz(os.path.join(res, "theorems.csv.gz"), fed.csv_text(
        ["actid", "module", "theorem", "kind", "langs", "listed", "statement_bytes"], theorem_rows))
    w.text(os.path.join(res, "provisions.csv"), fed.csv_text(
        ["actid", "canton", "act_class", "dup_conflict", "langs", "common_all", "common_body",
         "common_body_designation"], prov_rows))
    w.text(os.path.join(res, "anomalies.csv"), fed.csv_text(
        ["actid", "lang", "source", "type", "eid", "detail"], anomaly_rows))
    stats = {"generator": GENERATOR, "command": command, "source": SOURCE,
             "plan_acts_selected": len(sel), "acts_emitted": len(acts), "acts_quarantined": len(quarantined),
             "acts_not_compared": len(not_compared),
             "findings_by_canton_group": {c: {g: counts_group[(c, g)] for g in GROUPS if counts_group[(c, g)]}
                                          for c in sorted({k[0] for k in counts_group})},
             "range_or_positional_reasons": {c: {r: reasons[(c, r)] for r in ("own", "under", "beside")}
                                             for c in sorted({k[0] for k in reasons})},
             "parent_not_node_anomalies": dict(sorted(parent_not_node.items()))}
    w.text(os.path.join(res, "generator_stats.json"), json.dumps(stats, indent=1, sort_keys=True, ensure_ascii=False) + "\n")

    os.makedirs(os.path.dirname(state_path), exist_ok=True)
    with open(state_path, "w", encoding="utf-8") as f:
        json.dump({"args": [x for x in argv if x != "--regenerate"],
                   "modules": {a["module"]: a["actid"] for a in acts}}, f, sort_keys=True, indent=1)

    print("acts: %d emitted (%d dup_conflict), %d quarantined, %d not compared; %d theorems; files written/changed: %d/%d"
          % (len(acts), sum(1 for a in acts if a["dup_conflict"]), len(quarantined), len(not_compared),
             len(theorem_rows), len(w.written), w.changed))
    for c in sorted({a["canton"] for a in acts}):
        print("  %s: %s" % (c, ", ".join("%s=%d" % (g, counts_group[(c, g)]) for g in GROUPS if counts_group[(c, g)])
                            or "no findings"))


if __name__ == "__main__":
    main()
