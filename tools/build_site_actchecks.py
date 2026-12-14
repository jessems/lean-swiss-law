#!/usr/bin/env python3
"""Split the per-act test cells in site/data/coverage.json into one small file per
jurisdiction (site/data/act_checks/<CODE>.json), keyed by act number, so that act
pages can show which checks ran without loading the whole ledger.

Run after build_site_coverage.py. --check fails if any file is stale.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site/data"
OUT = SITE / "act_checks"


def build():
    data = json.loads((SITE / "coverage.json").read_text(encoding="utf-8"))
    files = {}
    for code, group in data["collections"].items():
        acts = {row[0]: row[7] for row in group["rows"]}
        files[code] = json.dumps({"tests": data["tests"], "snapshot": data["federal" if code == "CH" else "cantonal"],
                                  "acts": acts}, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    files = build()
    if args.check:
        stale = [c for c, text in files.items() if not (OUT / f"{c}.json").exists() or (OUT / f"{c}.json").read_text(encoding="utf-8") != text]
        extra = [p.stem for p in OUT.glob("*.json") if p.stem not in files] if OUT.exists() else []
        if stale or extra:
            sys.exit(f"act_checks stale: {stale + extra}. Run tools/build_site_actchecks.py")
        print(f"act_checks current ({len(files)} files)")
        return
    OUT.mkdir(exist_ok=True)
    for code, text in files.items():
        (OUT / f"{code}.json").write_text(text, encoding="utf-8")
    print(f"wrote {len(files)} files to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
