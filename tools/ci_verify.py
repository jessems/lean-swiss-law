#!/usr/bin/env python3
"""Helpers for .github/workflows/verify.yml (continuous verification). Stdlib only.

  python3 -I tools/ci_verify.py hash LAYER        print the content hash of everything LAYER's build depends on
  python3 -I tools/ci_verify.py hash guards       the same for the guard and mutation jobs
  python3 -I tools/ci_verify.py stats LAYER       print JSON: modules and theorems of LAYER
  python3 -I tools/ci_verify.py summary DIR       Markdown job summary from DIR/<layer>.json (written by ci_build_layer.sh)

A layer is one Lake target (lakefile.toml). Its hash covers the import closure of the target's root
module (followed through the `import` lines of the sources, so a new import is covered
automatically), lakefile.toml, lean-toolchain, lake-manifest.json, the workflow file and these CI
scripts. The workflow skips a layer's build only when a marker for exactly this hash exists, and a
marker is written only after the layer built green; a failed build never leaves a marker.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# layer -> (Lake target, root module, label). Order = order in the summary.
LAYERS = {
    "federal": ("ChLaw", "ChLaw", "Federal: cross-language comparison and footnote links"),
    "cantons": ("ChLawCantons", "ChLaw.Cantons.All", "Cantonal: cross-language comparison"),
    "consistency": ("ChLawConsistency", "ChLaw.Consistency.All", "Cantonal: numbering consistency"),
    "fedcons": ("ChLawFedConsistency", "ChLaw.FedConsistency.All", "Federal: numbering consistency and duplicate designations"),
    "dates": ("ChLawDates", "ChLaw.Dates.All", "Impossible calendar dates (cantonal and federal)"),
    "refs": ("ChLawRefs", "ChLaw.Refs.All", "Cantonal references (federal and same-canton targets)"),
}
COMMON = ["lakefile.toml", "lean-toolchain", "lake-manifest.json", ".github/workflows/verify.yml",
          "tools/ci_verify.py", "tools/ci_build_layer.sh"]
# what the guard and mutation jobs read: generated Lean, results, data, tools, tests
GUARD_DIRS = ["ChLaw", "results", "data", "tools", "tests", "vendor"]
GUARD_FILES = ["ChLaw.lean", "SNAPSHOT", "SNAPSHOT_CANTONS", ".gitmodules"]
IMPORT = re.compile(r"^import\s+(\S+)", re.M)
THEOREM = re.compile(r"^\s*theorem\s", re.M)


def module_file(mod):
    return ROOT / (mod.replace(".", "/") + ".lean")


def closure(root_mod):
    seen, todo = set(), [root_mod]
    while todo:
        m = todo.pop()
        if m in seen:
            continue
        p = module_file(m)
        if not p.exists():  # core Lean (Init, Std, ...) is pinned by lean-toolchain
            continue
        seen.add(m)
        todo += [x for x in IMPORT.findall(p.read_text(encoding="utf-8")) if x not in seen]
    return sorted(seen)


def digest(paths):
    h = hashlib.sha256()
    for rel in sorted(set(paths)):
        p = ROOT / rel
        h.update(rel.encode() + b"\0")
        h.update(hashlib.sha256(p.read_bytes()).digest() if p.exists() else b"absent")
    return h.hexdigest()


def layer_files(layer):
    _, root_mod, _ = LAYERS[layer]
    return [str(module_file(m).relative_to(ROOT)) for m in closure(root_mod)]


def cmd_hash(what):
    if what == "guards":
        files = list(GUARD_FILES) + COMMON
        for d in GUARD_DIRS:
            files += [str(p.relative_to(ROOT)) for p in (ROOT / d).rglob("*") if p.is_file()
                      and "__pycache__" not in p.parts]
    else:
        files = layer_files(what) + COMMON
    print(digest(files)[:32])


def stats(layer):
    """Modules and theorems of a layer, not counting modules it imports from the layers it builds on."""
    shared = set()
    for o in BUILDS_ON.get(layer, []):
        shared.update(layer_files(o))
    own = [f for f in layer_files(layer) if f not in shared]
    th = {f: len(THEOREM.findall((ROOT / f).read_text(encoding="utf-8"))) for f in own}
    gen = sum(n for f, n in th.items()
              if "/C/" in f or f.startswith("ChLaw/Refs/Cantons/") or f == "ChLaw/Index.lean")
    return {"modules": len(own), "generated_theorems": gen, "theorems": sum(th.values())}


# layers whose modules a layer imports (the cantonal and refs layers reuse federal kernel/data files)
BUILDS_ON = {"cantons": ["federal"], "fedcons": ["federal", "consistency"], "refs": ["federal"]}


def cmd_summary(d):
    d = Path(d)
    rows, ok_all, tot = [], True, [0, 0, 0]
    for layer, (target, _, label) in LAYERS.items():
        if not (ROOT / module_file(LAYERS[layer][1]).relative_to(ROOT)).exists():
            continue
        p = d / f"{layer}.json"
        r = json.loads(p.read_text()) if p.exists() else {"status": "no result"}
        st = r.get("status", "no result")
        ok_all &= st in ("passed", "already verified")
        s = stats(layer)
        tot = [tot[0] + s["modules"], tot[1] + s["generated_theorems"], tot[2] + s["theorems"]]
        mark = {"passed": "✅ passed", "already verified": "✅ already verified (same sources)"}.get(st, "❌ " + st)
        dur = f"{r['seconds']:,} s" if r.get("seconds") is not None else "–"
        rss = f"{r['peak_rss_gb']:.2f} GB" if r.get("peak_rss_gb") is not None else "–"
        mem = f"{r['peak_used_gb']:.2f} GB" if r.get("peak_used_gb") is not None else "–"
        rows.append(f"| {label} | `{target}` | {s['modules']:,} | {s['generated_theorems']:,} | {s['theorems']:,} "
                    f"| {mark} | {dur} | {rss} | {mem} |")
    out = ["## Kernel check (`lake build`, `decide +kernel`)", "",
           "| Layer | Lake target | Modules | Generated theorems | All theorems | Result | Build time | Peak RSS (one process) | Peak memory used (runner) |",
           "|---|---|---:|---:|---:|---|---:|---:|---:|", *rows,
           f"| **All layers** | | {tot[0]:,} | {tot[1]:,} | {tot[2]:,} | {'✅ passed' if ok_all else '❌ failed'} | | | |", ""]
    g = d / "guards.json"
    if g.exists():
        gr = json.loads(g.read_text())
        out += ["## Guards", "", "| Guard | Result |", "|---|---|"]
        out += [f"| `{k}` | {'✅' if v == 'passed' else '❌'} {v} |" for k, v in gr.items()]
        out.append("")
    out.append("A green check means: every generated theorem was re-checked by the Lean kernel from a clean checkout "
               "(or these exact sources were already checked green), and the guards agree with the claims. It does not "
               "check the parser or the Fedlex data the theorems are about.")
    print("\n".join(out))
    return 0 if ok_all else 1


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("hash", "stats", "summary"):
        sys.exit(__doc__)
    cmd, arg = sys.argv[1], sys.argv[2]
    if cmd == "hash":
        if arg != "guards" and arg not in LAYERS:
            sys.exit(f"unknown layer {arg}")
        cmd_hash(arg)
    elif cmd == "stats":
        print(json.dumps(stats(arg), sort_keys=True))
    else:
        sys.exit(cmd_summary(arg))


if __name__ == "__main__":
    main()
