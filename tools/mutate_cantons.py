#!/usr/bin/env python3
"""Helper for tools/mutation_test_cantons.sh: plant one wrong fact in a COPY of a generated cantonal data module.

  python3 -I tools/mutate_cantons.py select ROOT              print the module (e.g. A_be_101_1) to mutate (read-only)
  python3 -I tools/mutate_cantons.py apply ROOT MODULE live   flip one `live` true -> false in the last language's tree
  python3 -I tools/mutate_cantons.py apply ROOT MODULE drop   drop one leaf node from the last language's tree

`apply` changes ROOT/ChLaw/Cantons/D/MODULE.lean, so ROOT must be a copy (mutation_test_cantons.sh uses
.cache/mutation_cantons/). Choice: the smallest data module whose last-language tree has (live) a node that is live and
also present in the first language, and (drop) a one-line leaf literal `(.node .leaf ⟨...⟩ .leaf)` of a node that is
present in the first language; then the node with the smallest eId, so the choice is deterministic. Either change makes
the claim of the check module wrong (a repealed or missing entry appears or disappears), so its build must fail.
Stdlib only.
"""
import glob, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from leanlit import anon_literals, classify  # noqa: E402

DEF = re.compile(r"^(?:noncomputable\s+)?def\s+(\w+)", re.M)
LEAF = re.compile(r"\(\.node \.leaf (⟨[^\n]*⟩) \.leaf\)")


def nodes_by_lang(src):
    """{lang: [(eid, pos, fields, live)]} for the Node literals of a data module (defs `<lang>_nodes...`)."""
    starts = [(m.start(), m.group(1)) for m in DEF.finditer(src)]
    spans = [(a, starts[k + 1][0] if k + 1 < len(starts) else len(src), n) for k, (a, n) in enumerate(starts)]
    out = {}
    for pos, fields in anon_literals(src):
        shape, values = classify(fields)
        if shape != "node":
            continue
        name = next((n for a, b, n in spans if a <= pos < b), "")
        m = re.match(r"([a-z]+)_nodes", name)
        if m:
            out.setdefault(m.group(1), []).append((values[1][1], pos, fields, values[5][1]))
    return out


def langs_of(src):
    return re.findall(r"^noncomputable def ([a-z]+) : Act", src, re.M)


def pick(root, mod, kind):
    path = os.path.join(root, "ChLaw", "Cantons", "D", mod + ".lean")
    src = open(path, encoding="utf-8").read()
    ls = langs_of(src)
    if len(ls) < 2:
        return None
    first, last = ls[0], ls[-1]
    nb = nodes_by_lang(src)
    in_first = {e for e, _, _, _ in nb.get(first, [])}
    cands = sorted((e, pos, fields, live) for e, pos, fields, live in nb.get(last, []) if e in in_first)
    if kind == "live":
        for eid, pos, fields, live in cands:
            if live:
                return eid, fields[5][1][2], src
        return None
    for eid, pos, fields, live in cands:
        # the literal of this node must be a one-line leaf: find the match that starts just before its `⟨`
        for m in LEAF.finditer(src):
            if m.start(1) == pos:
                return eid, (m.start(), m.end()), src
    return None


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("select", "apply"):
        sys.exit(__doc__)
    cmd, root = sys.argv[1], os.path.abspath(sys.argv[2])
    if cmd == "select":
        mods = []
        for p in glob.glob(os.path.join(root, "ChLaw", "Cantons", "D", "*.lean")):
            mods.append((os.path.getsize(p), os.path.splitext(os.path.basename(p))[0]))
        for _, mod in sorted(mods):
            if pick(root, mod, "live") and pick(root, mod, "drop"):
                print(mod)
                return
        sys.exit("no cantonal data module has a node that can be both flipped and dropped")
    mod, kind = sys.argv[3], sys.argv[4]
    hit = pick(root, mod, kind)
    if not hit:
        sys.exit(f"{mod} cannot be mutated by `{kind}`")
    eid, where, src = hit
    path = os.path.join(root, "ChLaw", "Cantons", "D", mod + ".lean")
    if kind == "live":
        if src[where:where + 4] != "true":
            sys.exit("internal error: no `true` at the expected position")
        new = src[:where] + "false" + src[where + 4:]
        print(f"mutated ChLaw/Cantons/D/{mod}.lean: node {eid!r} in the last language: live true -> false")
    else:
        a, b = where
        new = src[:a] + ".leaf" + src[b:]
        print(f"mutated ChLaw/Cantons/D/{mod}.lean: node {eid!r} dropped from the last language")
    open(path, "w", encoding="utf-8").write(new)


if __name__ == "__main__":
    main()
