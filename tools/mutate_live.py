#!/usr/bin/env python3
"""Helper for tools/mutation_test.sh: plant one wrong fact in a COPY of the generated data.

  python3 -I tools/mutate_live.py select ROOT          prints the act (check module name) to mutate
  python3 -I tools/mutate_live.py apply  ROOT MODULE   flips one `live` from true to false in the
                                                       fr tree of MODULE's data module (in ROOT)

ROOT must be a copy (mutation_test.sh uses .cache/mutation/). Stdlib only.

Choice of act: a check module whose cross_ok claim lists no repealed entries at all, and whose fr
tree holds a node that is live in fr and also live in de or it. Flipping that node's `live` adds a
repealed entry the claim does not state, so the build must fail. Among the candidates the smallest
data module is taken, then the node with the smallest eId, so the choice is deterministic.

A tree may be split into helper defs (`def t_fr_l : T Node := ...`). The fr tree is therefore the
closure of `def fr` over the identifiers used in each def body.
"""
import glob, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from leanlit import LexError, anon_literals, classify, lex, parse_value  # noqa: E402

DEF = re.compile(r"^(?:noncomputable\s+)?def\s+(\w+)", re.M)
IDENT = re.compile(r"[^\W\d]\w*")
CROSS = re.compile(r"^theorem cross_ok :(.*?) := by decide \+kernel$", re.M | re.S)


def def_spans(src):
    starts = [(m.start(), m.group(1)) for m in DEF.finditer(src)]
    spans = {}
    for k, (pos, name) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(src)
        spans[name] = (pos, end)
    return spans


def closure(src, spans, root):
    """Ranges of `root` and of every def it uses, transitively."""
    todo, seen = [root], []
    while todo:
        name = todo.pop()
        if name in seen or name not in spans:
            continue
        seen.append(name)
        a, b = spans[name]
        for m in IDENT.finditer(src, a, b):
            if m.group() in spans and m.group() not in seen:
                todo.append(m.group())
    return [spans[n] for n in seen]


def all_nodes(src):
    """(eid, pos, fields, live) for every Node literal in the file, sorted by eid."""
    out = []
    for pos, fields in anon_literals(src):
        shape, values = classify(fields)
        if shape == "node":
            out.append((values[1][1], pos, fields, values[5][1]))
    return sorted(out, key=lambda t: (t[0], t[1]))


def in_ranges(nodes_, ranges):
    return [t for t in nodes_ if any(a <= t[1] < b for a, b in ranges)]


def trees(root, mod):
    path = os.path.join(root, "ChLaw", "D", mod + ".lean")
    src = open(path, encoding="utf-8").read()
    spans = def_spans(src)
    every = all_nodes(src)
    return path, src, {lang: in_ranges(every, closure(src, spans, lang)) for lang in ("de", "fr", "it")}


def cross_has_no_repealed(root, mod):
    text = open(os.path.join(root, "ChLaw", "C", mod + ".lean"), encoding="utf-8").read()
    m = CROSS.search(text)
    if not m:
        return False
    toks = list(lex(m.group(1)))
    eq = [i for i, t in enumerate(toks) if t[0] == "sym" and t[1] == "="]
    value, _ = parse_value(toks[eq[0] + 1:])
    return all(d[1][3] == [] for d in value[1])


def pick(root, mod):
    """Return (eid, position of the `true` token) of the node to flip, or None."""
    if not cross_has_no_repealed(root, mod):
        return None
    _, _, t = trees(root, mod)
    if len(t["fr"]) < 2:
        return None
    de_live = {eid for eid, _, _, live in t["de"] if live}
    it_live = {eid for eid, _, _, live in t["it"] if live}
    for eid, pos, fields, live in t["fr"]:
        if live and (eid in de_live or eid in it_live):
            bool_field = fields[5]
            return eid, bool_field[1][2]
    return None


def candidates(root):
    """Check modules that can be mutated, smallest data module first."""
    mods = []
    for path in glob.glob(os.path.join(root, "ChLaw", "C", "*.lean")):
        mod = os.path.splitext(os.path.basename(path))[0]
        dpath = os.path.join(root, "ChLaw", "D", mod + ".lean")
        if os.path.exists(dpath):
            mods.append((os.path.getsize(dpath), mod))
    for _, mod in sorted(mods):
        try:
            if pick(root, mod):
                yield mod
        except (LexError, ValueError, IndexError, TypeError) as e:
            print(f"skip {mod}: {e}", file=sys.stderr)


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("select", "apply"):
        sys.exit(__doc__)
    cmd, root = sys.argv[1], os.path.abspath(sys.argv[2])
    if cmd == "select":
        mod = next(candidates(root), None)
        if mod is None:
            sys.exit("no check module has a fr node that can be flipped without touching a repealed claim")
        print(mod)
        return
    mod = sys.argv[3]
    hit = pick(root, mod)
    if not hit:
        sys.exit(f"{mod} is not a mutable module")
    eid, tpos = hit
    path = os.path.join(root, "ChLaw", "D", mod + ".lean")
    src = open(path, encoding="utf-8").read()
    if src[tpos:tpos + 4] != "true":
        sys.exit(f"internal error: no `true` at the expected position in {mod}")
    open(path, "w", encoding="utf-8").write(src[:tpos] + "false" + src[tpos + 4:])
    print(f"mutated ChLaw/D/{mod}.lean: node {eid!r} in fr: live true -> false")


if __name__ == "__main__":
    main()
