#!/usr/bin/env python3
"""Generator: parsed Fedlex acts (.cache/parsed) -> Lean data, check modules and results.

  python3 -I tools/generate.py --pilot                       SR 101, 172.021, 220
  python3 -I tools/generate.py --sr 101 --sr 220             selected SR numbers (all acts with that SR)
  python3 -I tools/generate.py --limit 300                   first 300 fully parsed acts in plan order
  python3 -I tools/generate.py --all                         every fully parsed planned act
  python3 -I tools/generate.py --all --quarantine results/quarantine.json
  python3 -I tools/generate.py --regenerate                  rerun with the last arguments (tools/build.sh)
  python3 -I tools/generate.py --scan-build-log LOG          add the acts whose modules failed in LOG to
                                                              the quarantine file (tools/build.sh)
  python3 -I tools/generate.py --selftest                    internal checks only

Writes (docs/SPEC.md sections 1 and 3; every file only when its content changed, so Lake does not
rebuild untouched modules):
  ChLaw/D/<Mod>.lean   data: `def de fr it : Act`, `def links_de links_fr links_it : List Link`
  ChLaw/C/<Mod>.lean   checks: `theorem cross_ok`, `theorem links_<lang>` (one line, `by decide +kernel`)
  ChLaw/Index.lean     the index of all consolidation abstracts (`ixTree`, `index_ok`, `ix`)
  ChLaw.lean           root: imports Basic, Test, Index and every C module (sorted)
  results/             faults_structure.csv.gz links.csv.gz anomalies.csv acts.csv skipped.csv
                       theorems.csv.gz counts.json   (quarantine.json is written by tools/build.sh)
  data/manifest.json   per generated act: consolidation, XML sha256 per language, module
Stale ChLaw/D and ChLaw/C modules that are not in the selection are deleted.

Module name: `A_` + actid (ELI path with `/` -> `_`), every non-alphanumeric character -> `_`
(docs/SPEC.md section 0; the SPEC example `ChLaw.D.A_eli_cc_1999_404` is authoritative).

Semantics (the kernel is the authority; this file only states what it will be asked to confirm):
* Per language the nodes are sorted by `enc(eid)` (eId characters as digits in base 0x110000),
  duplicate eIds dropped (first kept), a balanced tree is built by midpoint recursion, `parent` is
  the heap code of the parent eId's node in the same tree (0 = the act, or a parent that is no node,
  reported as anomaly `parent_not_node`).
* `cross_ok` claims are computed by `py_merge` / `py_cross`, a literal transcription of `merge`,
  `sel`, `pairDiffs`, `cross` in ChLaw/Basic.lean; `links_<lang>` by `py_link_report` (`linkReport`).
* Duplicate eIds: the parser drops them itself (anomaly `duplicate_eid`, "first kept") and says in the
  detail whether the dropped copy agrees with the kept node (`agrees=true|false; differs=...`). An act is
  flagged `dup_conflict` (kept out of the headline counts, reported separately) when a dropped copy
  differs from the kept node (`dup_status` = conflict) or cannot be compared (`unverified`: old parser
  output without the `agrees=` field and equal kinds). `agreed` = duplicates exist, all identical.
  The generator also compares duplicates it finds in `nodes` itself (kind, des, live).
* A fault's Fedlex link is `https://www.fedlex.admin.ch/<eli/cc/...>/<src lang>#<eid with / -> _>`
  (best effort: it opens the current version of the source-language text; the analysed consolidation
  is in acts.csv; the fragment is Fedlex's anchor convention as far as known and is not verified).

results/counts.json layout (read by tools/check_counts.py and tools/render_readme.py):
  snapshot, command, generator
  acts:    corpus (acts in force, non-treaty, from plan.json), checked (emitted, one cross_ok each),
           quarantined, skipped (corpus - checked - quarantined, all listed in skipped.csv),
           not_selected (part of skipped: outside --sr/--limit), dup_conflict (part of checked), ...
  lean:    theorems, cross_theorems, link_theorems, index_entries, nodes{de,fr,it}
  classes: <missing|repealed_live>: total, body, by_ctx{body,preamble,transitional_final,amending,annex},
           by_pair{de-fr,fr-de,de-it,it-de,fr-it,it-fr}        (all emitted acts; = the claims)
  headline: same classes, ctx body only and without dup_conflict acts: body, by_pair
  dup_conflict: acts, and the body faults of those acts, reported separately
  links:   "0","1","2","3" (all emitted acts, all languages = the claims), total, by_lang, ignored_non_cc
  precision, examples: copied from council/precision/*.json
"""
import argparse
import collections
import csv
import glob
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGS = ("de", "fr", "it")
PAIRS = (("de", "fr"), ("fr", "de"), ("de", "it"), ("it", "de"), ("fr", "it"), ("it", "fr"))
CTX = {"body": 0, "preamble": 1, "transitional_final": 2, "amending": 3, "annex": 4}
CTX_NAMES = {v: k for k, v in CTX.items()}
PILOT_SR = ("101", "172.021", "220")
HOST = "https://fedlex.data.admin.ch/"
CHUNK = 256
# data defs are `noncomputable`: measured D module for SR 220 18.7 s, 1.9 GB (def) vs 13.1 s, 1.0 GB.
DATA_DEF = "noncomputable def"
GENERATOR = "tools/generate.py v1"
OPTIONS = "set_option maxRecDepth 100000\nset_option maxHeartbeats 0\n"


# ---------------------------------------------------------------- encoding and Lean text


GENERATED_SEG = re.compile(r"^[a-z]+_u\d+$|^lbl_tab$")
LATIN = {"bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "novies", "nonies", "decies",
         "undecies", "duodecies", "terdecies", "quaterdecies", "quinquiesdecies"}

def is_generated_seg(seg):
    """A Fedlex-generated counter (`bull_u3`), the placeholder label `lbl_tab`, or a label or
    paragraph id made from translated text (`lbl_5mois`, `para_4et`): any letter run other than
    a single letter, a doubled letter (`aa`, Swiss sub-sub-items), a Latin ordinal suffix (`bis`),
    or a letter plus such a suffix (`fbis`)."""
    if GENERATED_SEG.match(seg):
        return True
    for pre in ("lbl_", "para_"):
        if seg.startswith(pre):
            for w in re.findall(r"[^\W\d_]+", seg[len(pre):].lower()):
                # allowed: a single letter (`lbl_a`), a Latin suffix (`bis`), or a letter plus a
                # Latin suffix (`lbl_fbis`); anything else is label text (`5mois`, `4et`)
                if len(w) == 1 or w in LATIN or (w[1:] in LATIN) or (len(w) <= 3 and w == w[0] * len(w)):
                    continue
                return True
    return False

def is_generated_eid(eid):
    return any(is_generated_seg(seg) for seg in eid.split("/"))

def placeholder_parents(trees):
    """Parent eIds (eId minus its last segment) under which any language has a generated
    child. Siblings of a placeholder cannot be matched across languages by eId, so every fault
    among the children of such a parent is classed with the generated ids."""
    out = set()
    for nodes in trees:
        for n in nodes:
            e = n["eid"]
            if "/" in e and is_generated_seg(e.rsplit("/", 1)[1]):
                out.add(e.rsplit("/", 1)[0])
    return out

def in_generated_class(eid, pparents):
    """Generated id, a sibling of one, or the parent of one (its text sits in a child that
    cannot be matched by eId)."""
    return is_generated_eid(eid) or eid in pparents or ("/" in eid and eid.rsplit("/", 1)[0] in pparents)

def enc(s):
    """Same as `enc` in ChLaw/Basic.lean: characters as digits in base 0x110000."""
    n = 0
    for c in s:
        n = n * 1114112 + ord(c)
    return n


def lean_str(s):
    """Lean string literal: escape backslash, quote and every control character; keep the rest."""
    out = ['"']
    for c in s:
        if c == "\\":
            out.append("\\\\")
        elif c == '"':
            out.append('\\"')
        elif c == "\n":
            out.append("\\n")
        elif c == "\t":
            out.append("\\t")
        elif c == "\r":
            out.append("\\r")
        elif unicodedata.category(c) == "Cc":
            out.append("\\x%02x" % ord(c))
        else:
            out.append(c)
    out.append('"')
    return "".join(out)


def lean_bool(b):
    return "true" if b else "false"


def heap_codes(n):
    """Heap code of every index 0..n-1 of the balanced tree over the in-order list (midpoint
    recursion). Root = 1; for the path b_0..b_{d-1} from the root (0 = left, 1 = right) the code is
    sum(b_i << i) + (1 << d)."""
    codes = [0] * n
    stack = [(0, n, 0, 0)]  # lo, hi, path bits so far, depth
    while stack:
        lo, hi, path, depth = stack.pop()
        if lo >= hi:
            continue
        m = (lo + hi) // 2
        codes[m] = path + (1 << depth)
        stack.append((lo, m, path, depth + 1))                      # left: bit 0
        stack.append((m + 1, hi, path | (1 << depth), depth + 1))   # right: bit 1
    return codes


def tree_at(n, code):
    """Index (in-order) of the node with heap code `code` in the balanced tree over n items, or
    None. Walks the codes like `T.at` in Basic.lean: lowest bit first, 0 = left, 1 = right."""
    lo, hi = 0, n
    while lo < hi:
        m = (lo + hi) // 2
        if code == 1:
            return m
        if code == 0:
            return None
        if code % 2 == 0:
            hi = m
        else:
            lo = m + 1
        code //= 2
    return None


def emit_tree(name, items, render, tyname, out, chunk=CHUNK):
    """Append `def name : T tyname` for the balanced tree over `items` (in-order, sorted). Every
    subtree of <= `chunk` items below the root becomes its own def `name_<k>` (emitted first), so
    the elaboration depth stays bounded. One node literal per line."""
    counter = [0]

    def inner(lo, hi, ind):
        if lo >= hi:
            return ".leaf"
        m = (lo + hi) // 2
        if hi - lo == 1:
            return f"(.node .leaf {render(items[m])} .leaf)"
        pad = " " * (ind + 2)
        return (f"(.node\n{pad}{inner(lo, m, ind + 2)}\n{pad}{render(items[m])}\n"
                f"{pad}{inner(m + 1, hi, ind + 2)})")

    def top(lo, hi, ind):
        if lo >= hi:
            return ".leaf"
        if hi - lo <= chunk and hi - lo < len(items):
            sub = f"{name}_{counter[0]}"
            counter[0] += 1
            out.append(f"{DATA_DEF} {sub} : T {tyname} :=\n  {inner(lo, hi, 2)}\n")
            return sub
        m = (lo + hi) // 2
        pad = " " * (ind + 2)
        return (f"(.node\n{pad}{top(lo, m, ind + 2)}\n{pad}{render(items[m])}\n"
                f"{pad}{top(m + 1, hi, ind + 2)})")

    body = top(0, len(items), 2) if len(items) > chunk else inner(0, len(items), 2)
    out.append(f"{DATA_DEF} {name} : T {tyname} :=\n  {body}\n")


def module_name(actid):
    return "A_" + re.sub(r"[^0-9A-Za-z]", "_", actid)


def actid_of(abs_uri):
    assert abs_uri.startswith(HOST), abs_uri
    return abs_uri[len(HOST):].replace("/", "_")


def eli_path(abs_uri):
    assert abs_uri.startswith(HOST), abs_uri
    return abs_uri[len(HOST):]


def fedlex_link(abs_uri, lang, eid):
    return "https://www.fedlex.admin.ch/%s/%s#%s" % (eli_path(abs_uri), lang, eid.replace("/", "_"))


# ---------------------------------------------------------------- the kernel's semantics in Python

def py_merge(xs, ys):
    """`merge` of ChLaw/Basic.lean. xs, ys: lists of dicts with key, ctx, eid, live, sorted by key
    with distinct keys. Entries (tag, ctx, eid): 0 in xs only, 1 in ys only, 2 repealed in xs and
    live in ys (ctx, eid of x), 3 repealed in ys and live in xs (ctx, eid of y)."""
    out, i, j = [], 0, 0
    nx, ny = len(xs), len(ys)
    while i < nx and j < ny:
        x, y = xs[i], ys[j]
        if y["key"] < x["key"]:
            out.append((1, y["ctx"], y["eid"]))
            j += 1
        elif y["key"] == x["key"]:
            if (not x["live"]) and y["live"]:
                out.append((2, x["ctx"], x["eid"]))
            elif x["live"] and not y["live"]:
                out.append((3, y["ctx"], y["eid"]))
            i += 1
            j += 1
        else:
            out.append((0, x["ctx"], x["eid"]))
            i += 1
    for x in xs[i:]:
        out.append((0, x["ctx"], x["eid"]))
    for y in ys[j:]:
        out.append((1, y["ctx"], y["eid"]))
    return out


def py_sel(tag, m):
    return [(c, e) for t, c, e in m if t == tag]


def py_pair_diffs(a, b, m):
    return [(a, b, py_sel(0, m), py_sel(2, m)), (b, a, py_sel(1, m), py_sel(3, m))]


def py_cross(de, fr, it):
    """`cross` for three well-formed language lists (sorted dict lists). Six (src, dst, missing,
    repealed) in the order of the kernel."""
    return (py_pair_diffs("de", "fr", py_merge(de, fr)) + py_pair_diffs("de", "it", py_merge(de, it))
            + py_pair_diffs("fr", "it", py_merge(fr, it)))


def py_link_status(index, path):
    """0 not in the index, 1 not in force, 2 in force but outside the corpus, 3 in the corpus."""
    e = index.get(path)
    if e is None:
        return 0
    if not e["inForce"]:
        return 1
    if not e["inCorpus"]:
        return 2
    return 3


def py_link_report(index, links):
    """`linkReport`: ([(status, site, id) for status 0, 1, 2 in order], number with status 3)."""
    rows, n3 = [], 0
    for q in links:
        s = py_link_status(index, q["id"])
        if s == 3:
            n3 += 1
        else:
            rows.append((s, q["site"], q["id"]))
    return rows, n3


# ---------------------------------------------------------------- loading the parsed data

class Skip(Exception):
    pass


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_act(parsed_dir, plan_act):
    """Parsed JSON of the three languages of a planned act, validated. Raises Skip(reason)."""
    actid = actid_of(plan_act["abs"])
    d = os.path.join(parsed_dir, actid)
    out = {}
    for lang in LANGS:
        p = os.path.join(d, lang + ".json")
        if not os.path.exists(p):
            raise Skip("not_parsed")
        try:
            out[lang] = read_json(p)
        except (ValueError, OSError) as e:
            raise Skip("bad_json_%s: %s" % (lang, e))
    for lang in LANGS:
        j = out[lang]
        for k in ("actid", "abs", "cons", "sr", "lang", "sha256", "nodes", "links", "anomalies"):
            if k not in j:
                raise Skip("parsed_%s_lacks_%s" % (lang, k))
        if j["lang"] != lang or j["actid"] != actid or j["abs"] != plan_act["abs"]:
            raise Skip("parsed_%s_identity_mismatch" % lang)
    if len({out[l]["cons"] for l in LANGS}) != 1 or out["de"]["cons"] != plan_act["cons"]:
        raise Skip("consolidation_mismatch")
    return out


def build_lang(act, lang, j):
    """Sorted, deduplicated nodes with heap codes and parent codes; links; anomalies.
    Returns a dict. Raises Skip for data the contract does not allow."""
    anomalies = []
    raw = j["nodes"]
    order = sorted(range(len(raw)), key=lambda i: (raw[i].get("order", i), i))
    kept, dropped = {}, []
    for i in order:
        n = raw[i]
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
    dup_diff = []
    for eid, n in dropped:
        k = kept[eid]
        diff = [f for f in ("kind", "des", "live") if k[f] != n[f]]
        if diff:
            dup_diff.append(eid)
        anomalies.append(("generator", "duplicate_eid_in_nodes", eid,
                          "first kept; dropped copy differs in: %s" % (",".join(diff) or "nothing")))
    items = sorted(kept.values(), key=lambda n: enc(n["eid"]))
    if not items:
        raise Skip("empty_tree_%s" % lang)
    codes = heap_codes(len(items))
    code_of = {n["eid"]: codes[i] for i, n in enumerate(items)}
    nodes = []
    for i, n in enumerate(items):
        p = n["parent"]
        if p == "":
            pc = 0
        elif p in code_of:
            pc = code_of[p]
        else:
            pc = 0
            anomalies.append(("generator", "parent_not_node", n["eid"], "parent %r is no node; parent code 0" % p))
        nodes.append({"key": enc(n["eid"]), "eid": n["eid"], "kind": n["kind"], "des": n["des"],
                      "parent": pc, "live": bool(n["live"]), "ctx": CTX[n["ctx"]], "code": codes[i]})
    # Parent links are not checked by the kernel (see wfList in Basic.lean): check every parent
    # code here, by walking it like `T.at` does.
    idx_of = {n["eid"]: i for i, n in enumerate(items)}
    for n in nodes:
        if n["parent"] != 0:
            jj = tree_at(len(items), n["parent"])
            if jj is None or items[jj]["eid"] != items[idx_of[n["eid"]]]["parent"]:
                raise SystemExit("parent code check failed: %s" % n["eid"])
    # Parser anomalies `duplicate_eid`: the parser drops the repeated element itself and states in
    # `detail` whether it agrees with the kept node ("agrees=true|false; differs=<fields>"). Older
    # output only says "kind=A repeats kind=B": then only a kind difference is known.
    dup_known_diff = bool(dup_diff)
    dup_unknown = False
    dup_seen = len(dropped)
    for a in j["anomalies"]:
        anomalies.append(("parser", a.get("type", ""), a.get("eid", ""), a.get("detail", "")))
        if a.get("type") != "duplicate_eid":
            continue
        dup_seen += 1
        det = a.get("detail", "")
        m = re.search(r"agrees=(true|false)", det)
        if m:
            if m.group(1) == "false":
                dup_known_diff = True
            continue
        m = re.match(r"kind=(\w+) repeats kind=(\w+)", det)
        if m and m.group(1) != m.group(2):
            dup_known_diff = True
        else:
            dup_unknown = True   # des and live of the dropped copy are not recorded
    links, ignored = [], 0
    for q in j["links"]:
        t = q["target"]
        if not t.startswith("eli/cc/"):
            ignored += 1
            anomalies.append(("generator", "link_not_cc", q.get("site", ""), t))
            continue
        links.append({"site": q["site"], "id": t, "key": enc(t), "rs": q.get("rs", "")})
    return {"nodes": nodes, "links": links, "anomalies": anomalies, "ignored_links": ignored,
            "dup_known_diff": dup_known_diff, "dup_unknown": dup_unknown, "dup_seen": dup_seen}


# ---------------------------------------------------------------- Lean modules

def header(what, extra=""):
    return ("/-\nGENERATED by `python3 -I tools/generate.py` (see tools/run-all.sh) -- do not edit.\n"
            f"{what}\n{extra}-/\n")


def node_lit(n):
    return "⟨%d, %s, %s, %s, %d, %s, %d⟩" % (n["key"], lean_str(n["eid"]), lean_str(n["kind"]),
                                              lean_str(n["des"]), n["parent"], lean_bool(n["live"]), n["ctx"])


def link_lit(q):
    return "⟨%s, %s, %d⟩" % (lean_str(q["site"]), lean_str(q["id"]), q["key"])


def entry_lit(e):
    return "⟨%d, %s, %s, %s, %s⟩" % (e["key"], lean_str(e["id"]), lean_str(e["sr"]),
                                      lean_bool(e["inForce"]), lean_bool(e["inCorpus"]))


def emit_data_module(a):
    mod = a["module"]
    sha = "  ".join("%s %s" % (l, a["parsed"][l]["sha256"]) for l in LANGS)
    out = [header(f"Act {eli_path(a['abs'])} (SR {a['sr']}), consolidation {a['cons']}",
                  f"XML sha256: {sha}\n"), "import ChLaw.Basic\n", OPTIONS,
           f"namespace ChLaw.D.{mod}\n"]
    for lang in LANGS:
        L = a["lang"][lang]
        emit_tree(f"{lang}_nodes", L["nodes"], node_lit, "Node", out)
        out.append(f"{DATA_DEF} {lang} : Act := ⟨{lean_str(a['actid'])}, {lean_str(lang)}, {lang}_nodes⟩\n")
    for lang in LANGS:
        ls = a["lang"][lang]["links"]
        if ls:
            out.append(f"{DATA_DEF} links_{lang} : List Link :=\n  [" + ",\n   ".join(link_lit(q) for q in ls) + "]\n")
        else:
            out.append(f"{DATA_DEF} links_{lang} : List Link := []\n")
    out.append(f"end ChLaw.D.{mod}\n")
    return "\n".join(out)


def cross_claim_text(diffs):
    def pairs(lst):
        return "[" + ", ".join("(%d, %s)" % (c, lean_str(e)) for c, e in lst) + "]"
    return "[" + ", ".join("⟨%s, %s, %s, %s⟩" % (lean_str(s), lean_str(d), pairs(m), pairs(r))
                           for s, d, m, r in diffs) + "]"


def link_claim_text(rows, n3):
    return "([" + ", ".join("(%d, %s, %s)" % (s, lean_str(site), lean_str(i)) for s, site, i in rows) + "], %d)" % n3


def emit_check_module(a):
    """Returns (text, theorem rows)."""
    mod = a["module"]
    out = [header(f"Checks for act {eli_path(a['abs'])} (SR {a['sr']}), consolidation {a['cons']}"),
           f"import ChLaw.D.{mod}\nimport ChLaw.Index\n", OPTIONS,
           f"namespace ChLaw.C.{mod}\nopen ChLaw\n"]
    thms = []
    stmt = f"theorem cross_ok : cross D.{mod}.de D.{mod}.fr D.{mod}.it = some {cross_claim_text(a['cross'])} := by decide +kernel"
    out.append(stmt)
    nfaults = sum(len(m) + len(r) for _, _, m, r in a["cross"])
    thms.append(("cross_ok", "cross", "", nfaults, "", len(stmt.encode("utf-8"))))
    for lang in LANGS:
        if a["lang"][lang]["links"]:
            rows, n3 = a["link_report"][lang]
            stmt = f"theorem links_{lang} : linkReport Index.ix D.{mod}.links_{lang} = {link_claim_text(rows, n3)} := by decide +kernel"
            out.append(stmt)
            thms.append((f"links_{lang}", "links", lang, len(rows), n3, len(stmt.encode("utf-8"))))
    out.append(f"\nend ChLaw.C.{mod}\n")
    return "\n".join(out), thms


def emit_index(entries):
    out = [header(f"Index of {len(entries)} consolidation abstracts (.cache/index/abstracts.csv), keyed by ELI path"),
           "import ChLaw.Basic\n", OPTIONS, "namespace ChLaw.Index\n"]
    emit_tree("ixTree", entries, entry_lit, "Entry", out)
    out.append("theorem index_ok : indexOk ixTree = true := by decide +kernel")
    out.append("")
    out.append(f"{DATA_DEF} ix : Index := ⟨ixTree, index_ok⟩\n")
    out.append("end ChLaw.Index\n")
    return "\n".join(out)


def emit_root(mods, command):
    lines = ["/-", f"GENERATED by `{command}` -- do not edit.", "-/", "import ChLaw.Basic", "import ChLaw.Test", "import ChLaw.Correct",
             "import ChLaw.Index"]
    lines += [f"import ChLaw.C.{m}" for m in sorted(mods)]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- output helpers

class Writer:
    def __init__(self):
        self.written = []
        self.changed = 0

    def text(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        data = text.encode("utf-8")
        self.written.append(path)
        if os.path.exists(path):
            with open(path, "rb") as f:
                if f.read() == data:
                    return
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
        self.changed += 1

    def gz(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        buf = io.BytesIO()
        with gzip.GzipFile(filename="", mode="wb", fileobj=buf, mtime=0, compresslevel=9) as g:
            g.write(text.encode("utf-8"))
        data = buf.getvalue()
        self.written.append(path)
        if os.path.exists(path):
            with open(path, "rb") as f:
                if f.read() == data:
                    return
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
        self.changed += 1


def csv_text(header_row, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header_row)
    w.writerows(rows)
    return buf.getvalue()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- selftest


def tierb_counts():
    """Tier B (heuristic, Python only) totals copied from the Tier B summaries, kept under their
    own key so they are never mixed into Tier A numbers."""
    out = {}
    f = os.path.join(ROOT, "results", "tierb_figures_summary.json")
    if os.path.exists(f):
        j = read_json(f)
        out["figures"] = {"provisions_compared": j.get("provisions_compared"),
                          "with_differences": j.get("provisions_with_differences", sum(j.get("by_class", {}).values())),
                          "body": j.get("differences_by_ctx", {}).get("body"),
                          "odd_one_out": j.get("by_class", {}).get("odd_one_out"),
                          "all_differ": j.get("by_class", {}).get("all_differ")}
    f = os.path.join(ROOT, "results", "tierb_refs_summary.json")
    if os.path.exists(f):
        j = read_json(f)["languages"]
        out["refs"] = {l: {"refs": v["refs"], "by_class": v["by_class"], "body": v["headline_eligible_body"]}
                       for l, v in sorted(j.items())}
    return out

def selftest():
    # enc agrees with the values fixed in ChLaw/Test.lean (computed there by Lean)
    assert enc("art_1/para_1") == 318412101015016085700774789848957787213099752894187806178668970967089
    assert enc("eli/cc/2003/510") == 458485619668339019198787923757915727776714025596922632505039769086662101733727006687280
    assert enc("Ä") == 196
    # heap codes: root 1, left 2, right 3, right-then-left 5 (SPEC section 1); T.at agrees
    c = heap_codes(7)
    assert c == [4, 2, 6, 1, 5, 3, 7], c
    for n in (1, 2, 3, 5, 8, 100, 257, 1000):
        codes = heap_codes(n)
        assert len(set(codes)) == n
        for i, code in enumerate(codes):
            assert tree_at(n, code) == i, (n, i, code)
        assert tree_at(n, 0) is None
    # fixture of ChLaw/Test.lean: de has art_1/para_1 = 1, art_2 = 2, art_1/para_2 = 3, art_1 = 4
    assert heap_codes(4) == [4, 2, 1, 3]
    assert lean_str('a"b\\c\nd\te\x01ä') == '"a\\"b\\\\c\\nd\\te\\x01ä"'
    # merge agrees with a dictionary model on random lists, and with the fixture of Test.lean
    import random
    rnd = random.Random(7)
    for _ in range(300):
        def mk():
            ks = sorted(rnd.sample(range(40), rnd.randint(0, 25)))
            return [{"key": k, "eid": "e%d" % k, "ctx": rnd.randint(0, 4), "live": rnd.random() < 0.7} for k in ks]
        xs, ys = mk(), mk()
        m = py_merge(xs, ys)
        dx, dy = {n["key"]: n for n in xs}, {n["key"]: n for n in ys}
        exp = []
        for k in sorted(set(dx) | set(dy)):
            if k in dx and k not in dy:
                exp.append((0, dx[k]["ctx"], dx[k]["eid"]))
            elif k in dy and k not in dx:
                exp.append((1, dy[k]["ctx"], dy[k]["eid"]))
            elif not dx[k]["live"] and dy[k]["live"]:
                exp.append((2, dx[k]["ctx"], dx[k]["eid"]))
            elif dx[k]["live"] and not dy[k]["live"]:
                exp.append((3, dy[k]["ctx"], dy[k]["eid"]))
        assert m == exp
    def node(eid, ctx=0, live=True):
        return {"key": enc(eid), "eid": eid, "ctx": ctx, "live": live}
    de = sorted([node("art_1"), node("art_2", 2), node("art_1/para_1"), node("art_1/para_2")], key=lambda n: n["key"])
    fr = sorted([node("art_1"), node("art_1/para_1"), node("art_1/para_2", 0, False)], key=lambda n: n["key"])
    assert py_cross(de, fr, de) == [
        ("de", "fr", [(2, "art_2")], []), ("fr", "de", [], [(0, "art_1/para_2")]),
        ("de", "it", [], []), ("it", "de", [], []),
        ("fr", "it", [], [(0, "art_1/para_2")]), ("it", "fr", [(2, "art_2")], [])]
    ix = {"eli/cc/1/1": {"inForce": False, "inCorpus": False}, "eli/cc/1/2": {"inForce": True, "inCorpus": False},
          "eli/cc/2003/510": {"inForce": True, "inCorpus": True}}
    ls = [{"site": s, "id": i} for s, i in (("art_1", "eli/cc/2003/510"), ("art_2", "eli/cc/1/1"), ("art_3", "eli/cc/9/9"),
                                           ("art_4", "eli/cc/1/2"), ("art_5", "eli/cc/2003/510"))]
    assert py_link_report(ix, ls) == ([(1, "art_2", "eli/cc/1/1"), (0, "art_3", "eli/cc/9/9"), (2, "art_4", "eli/cc/1/2")], 2)


# ---------------------------------------------------------------- build-log scan (tools/build.sh)

def scan_build_log(log_path, state_path, quarantine_path):
    """Add the acts whose C or D module failed in the Lake log to the quarantine file.
    Prints the number added; exit code 0 if >= 1 added, 2 if nothing could be attributed to an act."""
    with open(log_path, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    state = read_json(state_path)
    mod2act = state["modules"]
    failed, first = collections.OrderedDict(), {}
    name = r"ChLaw[./](?:C|D)[./](A_[0-9A-Za-z_]+)"
    for ln, line in enumerate(lines):
        m = re.match(r"\s*(?:✖|error:)?.*?(?:Building|building)\s+ChLaw\.(?:C|D)\.(A_[0-9A-Za-z_]+)", line) \
            if line.lstrip().startswith("✖") else None
        if m:
            failed.setdefault(m.group(1), ln)
        m = re.match(r"\s*-\s+ChLaw\.(?:C|D)\.(A_[0-9A-Za-z_]+)\s*$", line)
        if m:
            failed.setdefault(m.group(1), ln)
        m = re.search(r"error:.*?" + name + r"\.lean:\d+:\d+", line)
        if m:
            failed.setdefault(m.group(1), ln)
    for mod, ln in failed.items():
        msg = None
        for line in lines:
            if re.search(r"ChLaw[./](?:C|D)[./]" + re.escape(mod) + r"\.lean:\d+:\d+:?\s*error", line) or \
                    (("ChLaw/C/%s.lean" % mod in line or "ChLaw/D/%s.lean" % mod in line) and "error" in line):
                msg = line.strip()
                break
        first[mod] = msg or lines[ln].strip()
    other = [l for l in lines if re.search(r"error: .*ChLaw/(Basic|Test|Index)\.lean", l)]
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

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sr", action="append", default=[], help="SR number (repeatable)")
    ap.add_argument("--pilot", action="store_true", help="SR 101, 172.021, 220")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="first N fully parsed acts in plan order")
    ap.add_argument("--quarantine", default=None, help="JSON {actid: {...}}; those acts are not emitted")
    ap.add_argument("--regenerate", action="store_true", help="reuse the arguments of the last run")
    ap.add_argument("--scan-build-log", default=None, metavar="LOG")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--root", default=ROOT, help="output root holding ChLaw/, results/, data/ (default: repo)")
    ap.add_argument("--parsed", default=None, help="parsed JSON directory (default ROOT/.cache/parsed)")
    ap.add_argument("--plan", default=None, help="plan.json (default ROOT/data/plan.json)")
    ap.add_argument("--index", default=None, help="abstracts.csv (default ROOT/.cache/index/abstracts.csv)")
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    state_path = os.path.join(root, ".cache", "generate_state.json")
    if args.scan_build_log:
        q = args.quarantine or os.path.join(root, "results", "quarantine.json")
        sys.exit(scan_build_log(args.scan_build_log, state_path, q))
    selftest()
    if args.selftest:
        print("selftest ok")
        return
    if args.regenerate:
        # same selection as the last run; `--quarantine PATH` on the command line is added to it
        argv = list(read_json(state_path)["args"])
        new_q = args.quarantine
        args = ap.parse_args(argv)
        if new_q and not args.quarantine:
            args.quarantine = new_q
            argv += ["--quarantine", new_q]
        root = os.path.abspath(args.root)
    else:
        argv = [a for a in sys.argv[1:]]
    if not (args.sr or args.pilot or args.all or args.limit):
        ap.error("select acts with --pilot, --sr, --limit or --all")

    parsed_dir = args.parsed or os.path.join(ROOT, ".cache", "parsed")
    plan_path = args.plan or os.path.join(ROOT, "data", "plan.json")
    index_path = args.index or os.path.join(ROOT, ".cache", "index", "abstracts.csv")
    snapshot = open(os.path.join(ROOT, "SNAPSHOT"), encoding="utf-8").read().strip()
    plan = read_json(plan_path)
    shown, skip = [], False
    for a in argv:
        if skip:
            skip = False
        elif a in ("--root", "--parsed", "--plan", "--index"):
            skip = True      # test-only options are not part of the recorded command
        elif a != "--regenerate":
            shown.append(a)
    command = "python3 -I tools/generate.py " + " ".join(shown)

    # ---- selection
    planned = plan["planned"]
    sr_wanted = set(args.sr) | (set(PILOT_SR) if args.pilot else set())
    if sr_wanted:
        wanted = [p for p in planned if p["sr"] in sr_wanted]
        missing_sr = sorted(sr_wanted - {p["sr"] for p in planned})
        if missing_sr:
            print("warning: SR not in plan: %s" % ", ".join(missing_sr), file=sys.stderr)
    else:
        wanted = list(planned)
    quarantine = {}
    if args.quarantine and os.path.exists(args.quarantine):
        quarantine = read_json(args.quarantine)
    skipped = []       # (actid, sr, reason)
    ready = []         # (plan act, parsed)
    wanted_ids = {actid_of(p["abs"]) for p in wanted}
    for p in planned:
        if actid_of(p["abs"]) not in wanted_ids:
            skipped.append((actid_of(p["abs"]), p["sr"], "not_selected"))
    for p in wanted:
        try:
            ready.append((p, load_act(parsed_dir, p)))
        except Skip as e:
            skipped.append((actid_of(p["abs"]), p["sr"], str(e)))
    if args.limit and not sr_wanted:
        for p, _ in ready[args.limit:]:
            skipped.append((actid_of(p["abs"]), p["sr"], "not_selected"))
        ready = ready[:args.limit]
    for s in plan.get("skipped", []):
        skipped.append((actid_of(s["abs"]), s["sr"], "plan: " + s.get("reason", "")))

    # ---- build the acts
    acts, quarantined = [], []
    seen_mod = {}
    for p, parsed in ready:
        actid = actid_of(p["abs"])
        mod = module_name(actid)
        if mod in seen_mod:
            raise SystemExit("module name clash: %s and %s" % (actid, seen_mod[mod]))
        seen_mod[mod] = actid
        a = {"actid": actid, "module": mod, "abs": p["abs"], "sr": p["sr"], "cons": p["cons"],
             "is_version_in_force": p["is_version_in_force"], "parsed": parsed,
             "title": parsed["de"].get("title", ""), "lang": {}}
        try:
            for lang in LANGS:
                a["lang"][lang] = build_lang(a, lang, parsed[lang])
        except Skip as e:
            skipped.append((actid, p["sr"], str(e)))
            continue
        d, f, i = (a["lang"][l]["nodes"] for l in LANGS)
        a["cross"] = py_cross(d, f, i)
        a["dup_known"] = any(a["lang"][l]["dup_known_diff"] for l in LANGS)
        a["dup_unknown"] = any(a["lang"][l]["dup_unknown"] for l in LANGS)
        a["dup_conflict"] = a["dup_known"] or a["dup_unknown"]
        seen = sum(a["lang"][l]["dup_seen"] for l in LANGS)
        a["dup_status"] = ("conflict" if a["dup_known"] else "unverified" if a["dup_unknown"]
                           else "agreed" if seen else "none")
        if actid in quarantine:
            quarantined.append(a)
        else:
            acts.append(a)
    acts.sort(key=lambda a: a["actid"])
    quarantined.sort(key=lambda a: a["actid"])
    skipped.sort()
    corpus_n = plan["acts_in_force_non_treaty"]

    # ---- the index: every abstract, one entry per ELI path
    rows = {}
    with open(index_path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            path = eli_path(r["abs"])
            e = rows.setdefault(path, {"id": path, "sr": r["sr"], "inForce": False})
            if r["status"].endswith("enforcement-status/0"):
                e["inForce"] = True
    # Abstracts without an SR number (historicalLegalId) are outside the corpus but are valid
    # link targets (orchestrator 22:30: 2,225 links pointed to such acts and were reported as
    # "not in the index").
    nosr = os.path.join(os.path.dirname(index_path), "abstracts_nosr.csv")
    if os.path.exists(nosr):
        with open(nosr, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                path = eli_path(r["abs"])
                e = rows.setdefault(path, {"id": path, "sr": "", "inForce": False})
                if r["status"].endswith("enforcement-status/0"):
                    e["inForce"] = True
    corpus_paths = {eli_path(a["abs"]) for a in acts}
    index = {}
    for path, e in rows.items():
        e["key"] = enc(path)
        e["inCorpus"] = path in corpus_paths
        index[path] = e
    missing_idx = sorted(corpus_paths - set(index))
    if missing_idx:
        raise SystemExit("acts missing from the index: %s" % missing_idx[:5])
    entries = sorted(index.values(), key=lambda e: e["key"])
    assert len({e["key"] for e in entries}) == len(entries)

    # ---- link reports and result rows
    for a in acts:
        a["link_report"] = {l: py_link_report(index, a["lang"][l]["links"]) for l in LANGS}

    w = Writer()
    for a in acts:
        w.text(os.path.join(root, "ChLaw", "D", a["module"] + ".lean"), emit_data_module(a))
    theorem_rows = []
    for a in acts:
        text, thms = emit_check_module(a)
        w.text(os.path.join(root, "ChLaw", "C", a["module"] + ".lean"), text)
        for name, kind, lang, n, n3, nbytes in thms:
            theorem_rows.append((a["actid"], a["module"], name, kind, lang, n, n3, nbytes))
    theorem_rows.append(("", "Index", "index_ok", "index", "", len(entries), "", 0))
    w.text(os.path.join(root, "ChLaw", "Index.lean"), emit_index(entries))
    w.text(os.path.join(root, "ChLaw.lean"), emit_root([a["module"] for a in acts], command))
    # delete stale modules
    for sub in ("D", "C"):
        for path in sorted(glob.glob(os.path.join(root, "ChLaw", sub, "*.lean"))):
            if path not in set(w.written):
                os.remove(path)

    # ---- results
    res = os.path.join(root, "results")
    fault_rows, link_rows, anomaly_rows, act_rows = [], [], [], []
    classes = {c: {"total": 0, "body": 0, "by_ctx": {n: 0 for n in CTX}, "by_pair": {"%s-%s" % p: 0 for p in PAIRS}}
               for c in ("missing", "repealed_live")}
    headline = {c: {"body": 0, "by_pair": {"%s-%s" % p: 0 for p in PAIRS}} for c in classes}
    dupc = {"acts": 0, "missing_body": 0, "repealed_live_body": 0}
    # Faults on Fedlex-generated identifiers (a path segment like `bull_u3`, `lvl_u2`, or the
    # placeholder label `lbl_tab`): these eIds are counters/placeholders produced by the markup,
    # not designations, so they are kept apart from the headline (orchestrator decision 21:50).
    # The rule is a function of the eId string in the proved claim, so it is recomputable.
    genid = {"missing_body": 0, "repealed_live_body": 0, "missing_total": 0, "repealed_live_total": 0}
    links_total = {"0": 0, "1": 0, "2": 0, "3": 0}
    links_lang = {l: {"0": 0, "1": 0, "2": 0, "3": 0} for l in LANGS}
    nodes_total = {l: 0 for l in LANGS}
    ignored = 0
    for a in acts:
        byk = {l: {n["eid"]: n for n in a["lang"][l]["nodes"]} for l in LANGS}
        pparents = placeholder_parents([a["lang"][l]["nodes"] for l in LANGS])
        for (s, dst, miss, rep) in a["cross"]:
            for cls, lst in (("missing", miss), ("repealed_live", rep)):
                for ctx, eid in lst:
                    n = byk[s][eid]
                    gen = in_generated_class(eid, pparents)
                    fault_rows.append((a["actid"], a["sr"], s, dst, cls, eid, n["kind"], n["des"], CTX_NAMES[ctx],
                                       fedlex_link(a["abs"], s, eid), 1 if a["dup_conflict"] else 0, 1 if gen else 0))
                    if gen:
                        genid[cls + "_total"] += 1
                    c = classes[cls]
                    c["total"] += 1
                    c["by_ctx"][CTX_NAMES[ctx]] += 1
                    c["by_pair"]["%s-%s" % (s, dst)] += 1
                    if ctx == 0:
                        c["body"] += 1
                        if a["dup_conflict"]:
                            dupc[cls + "_body"] += 1
                        elif gen:
                            genid[cls + "_body"] += 1
                        else:
                            headline[cls]["body"] += 1
                            headline[cls]["by_pair"]["%s-%s" % (s, dst)] += 1
        if a["dup_conflict"]:
            dupc["acts"] += 1
        for l in LANGS:
            L = a["lang"][l]
            nodes_total[l] += len(L["nodes"])
            ignored += L["ignored_links"]
            rows_, n3 = a["link_report"][l]
            statuses = collections.Counter(s for s, _, _ in rows_)
            for k in ("0", "1", "2"):
                links_total[k] += statuses[int(k)]
                links_lang[l][k] += statuses[int(k)]
            links_total["3"] += n3
            links_lang[l]["3"] += n3
            for q in L["links"]:
                link_rows.append((a["actid"], a["sr"], l, q["site"], q["id"], py_link_status(index, q["id"])))
    for a in acts + quarantined:
        for l in LANGS:
            for src, typ, eid, detail in a["lang"][l]["anomalies"]:
                anomaly_rows.append((a["actid"], a["sr"], l, src, typ, eid, detail))
        status = "quarantined" if a["actid"] in quarantine else "checked"
        act_rows.append((a["actid"], a["sr"], a["module"], a["title"], a["cons"],
                         1 if a["is_version_in_force"] else 0,
                         len(a["lang"]["de"]["nodes"]), len(a["lang"]["fr"]["nodes"]), len(a["lang"]["it"]["nodes"]),
                         len(a["lang"]["de"]["links"]), len(a["lang"]["fr"]["links"]), len(a["lang"]["it"]["links"]),
                         1 if a["dup_conflict"] else 0, a["dup_status"], status))
    fault_rows.sort(key=lambda r: (r[0], PAIRS.index((r[2], r[3])), 0 if r[4] == "missing" else 1))  # stable: key order kept
    anomaly_rows.sort(key=lambda r: (r[0], r[2], r[3], r[4], r[5], r[6]))
    act_rows.sort()
    n_cross = len(acts)
    n_link_thms = sum(1 for r in theorem_rows if r[3] == "links")
    prec, examples = [], []
    for pth in sorted(glob.glob(os.path.join(ROOT, "council", "precision", "*.json"))):
        try:
            j = read_json(pth)
        except ValueError:
            continue
        if isinstance(j, list):
            prec.extend(j)
        elif isinstance(j, dict):
            if "class" in j and "pct" in j:
                prec.append(j)
            prec.extend(j.get("precision", []))
            examples.extend(j.get("examples", []))
    n_skipped = len(skipped)
    counts = {
        "snapshot": snapshot,
        "command": command,
        "generator": GENERATOR,
        "acts": {
            "corpus": corpus_n,
            "checked": n_cross,
            "quarantined": len(quarantined),
            "skipped": n_skipped,
            "not_selected": sum(1 for s in skipped if s[2] == "not_selected"),
            "not_parsed": sum(1 for s in skipped if s[2] == "not_parsed"),
            "dup_conflict": dupc["acts"],
            "selected": len(ready),
        },
        "lean": {"theorems": len(theorem_rows), "cross_theorems": n_cross, "link_theorems": n_link_thms,
                 "index_entries": len(entries), "nodes": nodes_total},
        "classes": classes,
        "headline": headline,
        "dup_conflict": dupc,
        "generated_id": genid,
        "links": dict(links_total, total=sum(links_total.values()), by_lang=links_lang, ignored_non_cc=ignored),
        "precision": prec,
        "tierb": tierb_counts(),
        "examples": examples,
    }
    assert n_cross + len(quarantined) + n_skipped == corpus_n, (n_cross, len(quarantined), n_skipped, corpus_n)
    w.gz(os.path.join(res, "faults_structure.csv.gz"), csv_text(
        ["actid", "sr", "src", "dst", "class", "eid", "kind", "des", "ctx", "fedlex_link", "dup_conflict", "generated_id"], fault_rows))
    w.gz(os.path.join(res, "links.csv.gz"), csv_text(["actid", "sr", "lang", "site", "target", "status"], link_rows))
    w.text(os.path.join(res, "anomalies.csv"), csv_text(
        ["actid", "sr", "lang", "source", "type", "eid", "detail"], anomaly_rows))
    w.text(os.path.join(res, "acts.csv"), csv_text(
        ["actid", "sr", "module", "title", "consolidation", "is_version_in_force", "nodes_de", "nodes_fr", "nodes_it",
         "links_de", "links_fr", "links_it", "dup_conflict", "dup_status", "status"], act_rows))
    w.text(os.path.join(res, "skipped.csv"), csv_text(["actid", "sr", "reason"], skipped))
    w.gz(os.path.join(res, "theorems.csv.gz"), csv_text(
        ["actid", "module", "theorem", "kind", "lang", "listed", "count3", "statement_bytes"], theorem_rows))
    w.text(os.path.join(res, "counts.json"), json.dumps(counts, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
    manifest = {"snapshot": snapshot, "generator": GENERATOR, "index_sha256": sha256_file(index_path),
                "acts": [{"actid": a["actid"], "module": a["module"], "sr": a["sr"], "cons": a["cons"],
                          "sha256": {l: a["parsed"][l]["sha256"] for l in LANGS},
                          "nodes": {l: len(a["lang"][l]["nodes"]) for l in LANGS}} for a in acts]}
    w.text(os.path.join(root, "data", "manifest.json"), json.dumps(manifest, indent=1, sort_keys=True, ensure_ascii=False) + "\n")

    # state for --regenerate and --scan-build-log (not a result; under .cache)
    os.makedirs(os.path.dirname(state_path), exist_ok=True)
    with open(state_path, "w", encoding="utf-8") as f:
        json.dump({"args": [x for x in argv if x != "--regenerate"],
                   "modules": {a["module"]: a["actid"] for a in acts}}, f, sort_keys=True, indent=1)

    h = headline
    print("acts: %d checked (%d dup_conflict), %d quarantined, %d skipped (%d not selected); %d theorems"
          % (n_cross, dupc["acts"], len(quarantined), n_skipped, counts["acts"]["not_selected"], len(theorem_rows)))
    print("faults (all ctx): missing %d, repealed_live %d; headline (body, no dup_conflict): missing %d, repealed_live %d"
          % (classes["missing"]["total"], classes["repealed_live"]["total"], h["missing"]["body"], h["repealed_live"]["body"]))
    print("links: status 0/1/2/3 = %s; files written/changed: %d/%d" % (
        "/".join(str(links_total[k]) for k in "0123"), len(w.written), w.changed))


if __name__ == "__main__":
    main()
