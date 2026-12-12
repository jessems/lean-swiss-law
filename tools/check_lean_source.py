#!/usr/bin/env python3
"""Check that no Lean file weakens the proofs.

  python3 -I tools/check_lean_source.py [--root DIR]

Scans ChLaw.lean and every ChLaw/**/*.lean after blanking comments and string literals (law titles
contain words like "extern"). Fails on any of:
  - sorry, admit, sorryAx, axiom, native_decide, ofReduceBool, reduceBool, reduceNat (proof holes or
    native code run by the compiler instead of the kernel);
  - implemented_by, extern, unsafe, opaque, partial (escape hatches that skip checking);
  - `set_option` other than maxRecDepth / maxHeartbeats, and skipKernelTC (kernel bypass);
  - in ChLaw/C/*.lean, ChLaw/Cantons/C/*.lean, ChLaw/Consistency/C/*.lean, ChLaw/FedConsistency/C/*.lean,
    ChLaw/Dates/C/*.lean, ChLaw/Refs/C/*.lean, ChLaw/Refs/Cantons/*.lean and ChLaw/Index.lean: any `theorem`, `lemma` or `example` that
    is not one line ending `:= by decide +kernel`. `lemma` and `example` are not allowed there at all.
Also scans lakefile.toml for skipKernelTC. `noncomputable` (ChLaw/Basic.lean) is allowed.
"""
import argparse, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FORBIDDEN = re.compile(
    r"(?<![\w'])(sorry|sorryAx|admit|axiom|native_decide|ofReduceBool|reduceBool|reduceNat"
    r"|implemented_by|extern|unsafe|opaque|partial|skipKernelTC)(?![\w'])")
SET_OPTION = re.compile(r"^\s*set_option\s+(\S+)", re.M)
ALLOWED_OPTIONS = {"maxRecDepth", "maxHeartbeats"}
DECL_IN_C = re.compile(r"^\s*(theorem|lemma|example)\b")
ONE_LINE_THEOREM = ":= by decide +kernel"


def code_only(src):
    """Lean source with comments and string literals blanked (line breaks kept)."""
    out, i, n, depth = [], 0, len(src), 0
    while i < n:
        if depth:
            if src.startswith("/-", i):
                depth += 1; i += 2
            elif src.startswith("-/", i):
                depth -= 1; i += 2
            else:
                out.append("\n" if src[i] == "\n" else " "); i += 1
        elif src.startswith("/-", i):
            depth = 1; i += 2
        elif src.startswith("--", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
        elif src[i] == "'" and (i == 0 or not (src[i - 1].isalnum() or src[i - 1] in "_'.")) \
                and i + 2 < n and (src[i + 2] == "'" or src[i + 1] == "\\"):
            # character literal such as '"' or '\n': blank it so its quote does not open a string
            j = i + 1
            if src[j] == "\\":
                j += 1
            j = src.find("'", j + 1)
            if j < 0:
                raise SystemExit(f"unterminated character literal near offset {i}")
            out.append("''"); i = j + 1
        elif src[i] == '"':
            i += 1
            while i < n and src[i] != '"':
                i += 2 if src[i] == "\\" else 1
            if i >= n:
                raise SystemExit(f"unterminated string literal near offset {i}")
            i += 1
            out.append('""')
        else:
            out.append(src[i]); i += 1
    return "".join(out)


def is_check_module(rel):
    """Generated check modules across all layers, plus ChLaw/Index.lean."""
    rel = rel.replace(os.sep, "/")
    return rel.startswith((
        "ChLaw/C/",
        "ChLaw/Cantons/C/",
        "ChLaw/Consistency/C/",
        "ChLaw/FedConsistency/C/",
        "ChLaw/Dates/C/",
        "ChLaw/Refs/C/",
        "ChLaw/Refs/Cantons/",
    )) or rel == "ChLaw/Index.lean"


def lean_files(root):
    files = [os.path.join(root, "ChLaw.lean")]
    for d, _, names in os.walk(os.path.join(root, "ChLaw")):
        files += [os.path.join(d, x) for x in names if x.endswith(".lean")]
    return sorted(files)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=ROOT, help="repository root (default: this checkout)")
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    files = lean_files(root)
    if not files:
        sys.exit(f"no Lean files under {root}")
    bad, theorems, cantonal, fedcons = [], 0, 0, 0
    for p in files:
        rel = os.path.relpath(p, root)
        raw = open(p, encoding="utf-8").read()
        code = code_only(raw)
        for ln, line in enumerate(code.split("\n"), 1):
            m = FORBIDDEN.search(line)
            if m:
                bad.append(f"{rel}:{ln}: `{m.group(1)}`")
        for m in SET_OPTION.finditer(code):
            if m.group(1) not in ALLOWED_OPTIONS:
                ln = code.count("\n", 0, m.start()) + 1
                bad.append(f"{rel}:{ln}: `set_option {m.group(1)}` is not allowed")
        if is_check_module(rel):
            for ln, line in enumerate(code.split("\n"), 1):
                if DECL_IN_C.match(line):
                    kw = DECL_IN_C.match(line).group(1)
                    if kw != "theorem":
                        bad.append(f"{rel}:{ln}: `{kw}` is not allowed in generated check modules")
                    else:
                        theorems += 1
                        cantonal += rel.replace(os.sep, "/").startswith("ChLaw/Cantons/C/")
                        fedcons += rel.replace(os.sep, "/").startswith("ChLaw/FedConsistency/C/")
                        if not line.rstrip().endswith(ONE_LINE_THEOREM):
                            bad.append(f"{rel}:{ln}: theorem not one line ending `{ONE_LINE_THEOREM}`")
    lake = os.path.join(root, "lakefile.toml")
    if os.path.exists(lake):
        for ln, line in enumerate(open(lake, encoding="utf-8"), 1):
            if "skipKernelTC" in line:
                bad.append(f"lakefile.toml:{ln}: `skipKernelTC`")
    if bad:
        print("\n".join(bad[:50]))
        print(f"{len(bad)} problem(s)")
        sys.exit(1)
    extra = f" ({cantonal:,} of them in ChLaw/Cantons/C" if cantonal else ""
    extra += (f", {fedcons:,} in ChLaw/FedConsistency/C" if fedcons else "") + (")" if cantonal else "")
    print(f"ok: {len(files)} Lean files, {theorems:,} theorems in check modules{extra}, all proved `by decide +kernel`; "
          "no sorry/admit/native_decide/axiom/implemented_by/extern/unsafe/opaque/partial")


if __name__ == "__main__":
    main()
