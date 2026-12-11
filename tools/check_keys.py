#!/usr/bin/env python3
"""Check that every key in the generated Lean data is the encoding of its eId.

  python3 -I tools/check_keys.py [--root DIR]

The kernel compares keys, not strings (docs/SPEC.md section 1, trust boundary 1), so this script
is what ties a key to the text it stands for. It reads every literal in ChLaw/D/*.lean and
ChLaw/Index.lean and checks, with the same encoding as `enc` in ChLaw/Basic.lean:
  Node   ⟨key, "<eid>", kind, des, parent, live, ctx⟩   key == enc(eid)
  Entry  ⟨key, "<id>", sr, inForce, inCorpus⟩           key == enc(id)
  Link   ⟨"<site>", "<id>", key⟩                        key == enc(id)
A key may be a number or `enc "..."`. Lean string escapes are decoded first. A keyed literal that
matches none of these shapes is an error, so a malformed node cannot be skipped silently.
Prints counts; exits 1 on any mismatch or unreadable literal.
"""
import argparse, glob, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from leanlit import LexError, anon_literals, classify, enc, key_like  # noqa: E402

ROOT = os.path.dirname(HERE)


def check_file(path, rel, counts, bad):
    src = open(path, encoding="utf-8").read()
    try:
        for pos, fields in anon_literals(src):
            shape, values = classify(fields)
            if shape is None:
                if key_like(values):
                    line = src.count("\n", 0, pos) + 1
                    bad.append(f"{rel}:{line}: keyed literal matches no Node/Entry/Link shape")
                continue
            if shape == "act":
                counts["act"] += 1
                continue
            counts[shape] += 1
            key = values[0][1] if shape != "link" else values[2][1]
            name = values[1][1]
            if key != enc(name):
                line = src.count("\n", 0, pos) + 1
                bad.append(f"{rel}:{line}: {shape} key {key} is not enc({name!r}) = {enc(name)}")
            if values[0][0] == "enc" or (shape == "link" and values[2][0] == "enc"):
                counts["enc_expression"] += 1
    except LexError as e:
        bad.append(f"{rel}: cannot read literals: {e}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=ROOT, help="repository root (default: this checkout)")
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    files = sorted(glob.glob(os.path.join(root, "ChLaw", "D", "*.lean")))
    index = os.path.join(root, "ChLaw", "Index.lean")
    if not files:
        sys.exit(f"no generated data modules under {os.path.join(root, 'ChLaw', 'D')}")
    if not os.path.exists(index):
        sys.exit(f"missing {index}")
    counts = {"node": 0, "entry": 0, "link": 0, "act": 0, "enc_expression": 0}
    bad = []
    for path in files + [index]:
        check_file(path, os.path.relpath(path, root), counts, bad)
    if bad:
        print("\n".join(bad[:50]))
        print(f"{len(bad)} problem(s); keys checked: {counts['node']:,} nodes, "
              f"{counts['entry']:,} entries, {counts['link']:,} links")
        sys.exit(1)
    print(f"ok: key = enc(eId) for {counts['node']:,} nodes in {len(files):,} data modules, "
          f"{counts['entry']:,} index entries, {counts['link']:,} links "
          f"({counts['enc_expression']:,} keys written as enc \"...\"; {counts['act']:,} act literals skipped)")


if __name__ == "__main__":
    main()
