#!/usr/bin/env python3
"""Check that every key in the generated cantonal Lean data is the encoding of its eId.

  python3 -I tools/check_keys_cantons.py [--root DIR]

Same check as tools/check_keys.py, for ChLaw/Cantons/D/*.lean: every Node literal
⟨key, "<eid>", kind, des, parent, live, ctx⟩ has key == enc(eid) (same encoding as `enc` in ChLaw/Basic.lean;
a key may be a number or `enc "..."`; Lean string escapes are decoded first). A keyed literal that matches
no Node shape is an error, so a malformed node cannot be skipped silently. Also: every Act literal
⟨sr, lang, tree⟩ carries, as `sr`, the actid that results/cantons/acts.csv records for that module (if the file
exists) and a language of the check module's list. Prints counts; exits 1 on any mismatch or unreadable literal.
"""
import argparse, csv, glob, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from leanlit import LexError, anon_literals, classify, enc, key_like  # noqa: E402

ROOT = os.path.dirname(HERE)


def check_file(path, rel, counts, bad, actid):
    src = open(path, encoding="utf-8").read()
    mod = os.path.splitext(os.path.basename(path))[0]
    langs = set()
    try:
        for pos, fields in anon_literals(src):
            shape, values = classify(fields)
            line = src.count("\n", 0, pos) + 1
            if shape is None:
                if key_like(values):
                    bad.append(f"{rel}:{line}: keyed literal matches no Node shape")
                continue
            if shape == "act":
                counts["act"] += 1
                if values[0][0] != "str" or values[1][0] != "str":
                    bad.append(f"{rel}:{line}: Act literal with non-string sr/lang")
                    continue
                langs.add(values[1][1])
                if actid is not None and values[0][1] != actid:
                    bad.append(f"{rel}:{line}: Act sr {values[0][1]!r} is not the actid {actid!r} of {mod}")
                continue
            if shape != "node":
                bad.append(f"{rel}:{line}: unexpected {shape} literal in a cantonal data module")
                continue
            counts["node"] += 1
            key, name = values[0][1], values[1][1]
            if key != enc(name):
                bad.append(f"{rel}:{line}: node key {key} is not enc({name!r}) = {enc(name)}")
            if values[0][0] == "enc":
                counts["enc_expression"] += 1
    except LexError as e:
        bad.append(f"{rel}: cannot read literals: {e}")
    if len(langs) < 2:
        bad.append(f"{rel}: fewer than two Act literals (languages {sorted(langs)})")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=ROOT, help="repository root (default: this checkout)")
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    files = sorted(glob.glob(os.path.join(root, "ChLaw", "Cantons", "D", "*.lean")))
    if not files:
        sys.exit(f"no generated data modules under {os.path.join(root, 'ChLaw', 'Cantons', 'D')}")
    actid_of = {}
    acts = os.path.join(root, "results", "cantons", "acts.csv")
    if os.path.exists(acts):
        with open(acts, encoding="utf-8", newline="") as f:
            actid_of = {r["module"]: r["actid"] for r in csv.DictReader(f) if r["module"]}
    counts = {"node": 0, "act": 0, "enc_expression": 0}
    bad = []
    for path in files:
        mod = os.path.splitext(os.path.basename(path))[0]
        if actid_of and mod not in actid_of:
            bad.append(f"ChLaw/Cantons/D/{mod}.lean: module is not listed in results/cantons/acts.csv")
        check_file(path, os.path.relpath(path, root), counts, bad, actid_of.get(mod))
    if bad:
        print("\n".join(bad[:50]))
        print(f"{len(bad)} problem(s); keys checked: {counts['node']:,} nodes")
        sys.exit(1)
    print(f"ok: key = enc(eId) for {counts['node']:,} nodes in {len(files):,} cantonal data modules "
          f"({counts['enc_expression']:,} keys written as enc \"...\"; {counts['act']:,} Act literals, sr = actid)")


if __name__ == "__main__":
    main()
