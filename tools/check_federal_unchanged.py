#!/usr/bin/env python3
"""Guard: the federal results are byte-identical to the frozen baseline.

  python3 -I tools/check_federal_unchanged.py            check (exit 1 on any difference)
  python3 -I tools/check_federal_unchanged.py --write    write the baseline (only once, before cantonal work)

The baseline `data/federal_baseline.sha256` lists the sha256 of every file directly under
`results/` (the federal namespace; cantonal results live in `results/cantons/` and
`results/counts_cantons.json`, which are excluded). A federal number can therefore not change
as a side effect of the cantonal layer.
"""
import hashlib, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "data" / "federal_baseline.sha256"
EXCLUDE = {"counts_cantons.json"}
FED_BASE_COMMIT = "40bc63f"  # last federal commit before the cantonal layer


def current():
    out = {}
    for p in sorted((ROOT / "results").iterdir()):
        if p.is_file() and p.name not in EXCLUDE:
            out[f"results/{p.name}"] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def main():
    cur = current()
    if "--write" in sys.argv:
        if BASE.exists():
            sys.exit("baseline exists; refusing to overwrite")
        BASE.write_text("".join(f"{h}  {f}\n" for f, h in cur.items()))
        print(f"wrote {len(cur)} entries"); return
    base = {}
    for line in BASE.read_text().splitlines():
        h, f = line.split("  ", 1)
        base[f] = h
    bad = [f for f in sorted(set(base) | set(cur)) if base.get(f) != cur.get(f)]
    for f in bad:
        print(f"FEDERAL CHANGED: {f} baseline={base.get(f, 'absent')[:12]} now={cur.get(f, 'absent')[:12]}")
    # the federal Lean sources and generated federal modules must not change either
    import subprocess
    fed = ["ChLaw/Basic.lean", "ChLaw/Correct.lean", "ChLaw/Test.lean", "ChLaw/Index.lean",
           "ChLaw/C", "ChLaw/D", "tools/generate.py", "tools/parse_akn.py"]
    r = subprocess.run(["git", "diff", "--stat", FED_BASE_COMMIT, "--"] + fed, cwd=ROOT,
                       capture_output=True, text=True)
    if r.returncode != 0 or r.stdout.strip():
        print("FEDERAL LEAN/TOOLS CHANGED since", FED_BASE_COMMIT, r.stdout.strip()[:2000], r.stderr.strip())
        bad.append("lean")
    if bad:
        sys.exit(1)
    print(f"federal results unchanged: {len(base)} files byte-identical to the baseline; "
          f"federal Lean modules and federal tools identical to {FED_BASE_COMMIT}")


if __name__ == "__main__":
    main()
