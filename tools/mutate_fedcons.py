#!/usr/bin/env python3
"""Helper for tools/mutation_test_fedcons.sh: plant one wrong fact in a COPY of a generated data module.

  python3 -I tools/mutate_fedcons.py select ROOT            print the data module (e.g. F07) to mutate (read-only)
  python3 -I tools/mutate_fedcons.py apply ROOT MOD seq     in the first sequence [.., x, y, ..] with y = x + 1, make y = x + 2
  python3 -I tools/mutate_fedcons.py apply ROOT MOD eid     repeat the first code of the first eId group: (k, [c, ...]) -> (k, [c, c, ...])

`apply` changes ROOT/ChLaw/FedConsistency/D/MOD.lean, so ROOT must be a copy. Either change adds a
finding (a jump, a repeated eId) that the claim of the check module does not state, so its build
must fail. Choice: the smallest module, so the test is quick; deterministic. Stdlib only.
"""
import re
import sys
from pathlib import Path

SEQ = re.compile(r"\(\"[^\"]*\", \[(\d+), (\d+)")
EIDG = re.compile(r"_e : List \(Nat × List Nat\) :=\n  \[\((\d+), \[(\d+)")


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("select", "apply"):
        sys.exit(__doc__)
    root = Path(sys.argv[2])
    d = root / "ChLaw" / "FedConsistency" / "D"
    if sys.argv[1] == "select":
        mods = sorted((p.stat().st_size, p.stem) for p in d.glob("F*.lean"))
        print(mods[0][1])
        return
    mod, kind = sys.argv[3], sys.argv[4]
    p = d / f"{mod}.lean"
    src = p.read_text(encoding="utf-8")
    if kind == "seq":
        for m in SEQ.finditer(src):
            x, y = int(m.group(1)), int(m.group(2))
            if y == x + 1:
                new = src[:m.start(2)] + str(x + 2) + src[m.end(2):]
                print(f"mutated {p.name}: a sequence [{x}, {y}, ...] -> [{x}, {x + 2}, ...]")
                break
        else:
            sys.exit("no sequence to mutate")
    else:
        m = EIDG.search(src)
        if not m:
            sys.exit("no eId group to mutate")
        new = src[:m.start(2)] + m.group(2) + ", " + src[m.start(2):]
        print(f"mutated {p.name}: eId group {m.group(1)}: code {m.group(2)} repeated")
    p.write_text(new, encoding="utf-8")


if __name__ == "__main__":
    main()
