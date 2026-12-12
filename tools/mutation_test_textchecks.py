#!/usr/bin/env python3
"""Mutation test for the three text-check kernels (dates, federal references, cantonal references).

    python3 -I tools/mutation_test_textchecks.py

For each kernel one generated act is taken (deterministic choice, see `pick_*`). Its data definition
and its claims are copied into ONE self-contained Lean file under .cache/mutation_textchecks/ (the
repository's own files are never changed), which imports the repository's built modules
(`lake env lean`, so `lake build` must have run). The copy must check as it is; then each mutation
plants one wrong fact in the copy's data and the check must fail:
  dates   (1) the impossible date of the claim is made possible (31 -> 30);
          (2) a possible date is made impossible (day 32).
  fedrefs (1) the eId of a reference the claim counts as ok is changed to one absent from the tree (key
          recomputed, so only the status claim can fail);
          (2) the target of a reference is changed to an act the index lists as not in force.
  canrefs (1) the index entry of a target the claim counts as in force is marked repealed;
          (2) a reference's number is changed to one absent from the index (key recomputed).
Prints PASS or FAIL per mutation; exit 0 only if every baseline checks and every mutation fails.
"""
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
M = ROOT / ".cache" / "mutation_textchecks"
sys.path.insert(0, str(ROOT / "tools"))


def enc(s):
    n = 0
    for ch in s:
        n = n * 1114112 + ord(ch)
    return n


def check(name, src):
    p = M / f"{name}.lean"
    p.write_text(src)
    env = dict(os.environ, PATH=str(Path.home() / ".elan" / "bin") + ":" + os.environ.get("PATH", ""))
    r = subprocess.run(["lake", "env", "lean", str(p)], cwd=ROOT, capture_output=True, text=True, env=env)
    (M / f"{name}.log").write_text(r.stdout + r.stderr)
    return r.returncode == 0 and "error" not in r.stdout


def block(text, start_pat):
    """The definition starting at `start_pat` up to the next blank line."""
    i = text.index(start_pat)
    ends = [j for j in (text.find(t, i + len(start_pat)) for t in ("\n/--", "\n\n", "\ntheorem ", "\nnoncomputable def ", "\ndef "))
            if j >= 0]
    return text[i: min(ends) if ends else len(text)]


def header(imports, opens):
    return "".join(f"import {m}\n" for m in imports) + "\nset_option maxRecDepth 100000\nset_option maxHeartbeats 0\n\n" + \
        f"namespace MutTest\nopen {opens}\n\n"


def pick_dates():
    d = (ROOT / "ChLaw" / "Dates" / "D" / "BS_de.lean").read_text()
    c = (ROOT / "ChLaw" / "Dates" / "C" / "BS_de.lean").read_text()
    nm = "x_561_121"
    data = block(d, f"def {nm} :")
    claim = next(l for l in c.splitlines() if l.startswith(f"theorem {nm}_ok"))
    claim = claim.replace(f"D.BS_de.{nm}", nm)
    return data, claim


def dates_cases():
    data, claim = pick_dates()
    base = header(["ChLaw.Dates.Basic"], "ChLaw.Dates") + data + "\n\n" + claim + "\n\nend MutTest\n"
    m1 = base.replace('("§ 10", 0, 31, 6, 0)', '("§ 10", 0, 30, 6, 0)', 1)
    vm = re.search(r'\(("[^"]*"), (\d), (\d+), (\d+), (\d+)\)', data)
    ok_entry = next(x for x in re.finditer(r'\(("[^"]*"), (\d), (\d+), (\d+), (\d+)\)', data) if x.group(0) != '("§ 10", 0, 31, 6, 0)')
    m2 = base.replace(ok_entry.group(0), f'({ok_entry.group(1)}, {ok_entry.group(2)}, 32, {ok_entry.group(4)}, {ok_entry.group(5)})', 1)
    assert m1 != base and m2 != base and vm
    return base, [("dates: impossible date made possible", m1), ("dates: possible date made impossible", m2)]


def fedrefs_cases():
    """The first act (in file order) of the smallest canton-language module that has a reference with status 5
    (repealed provision) and at least one ok article-level reference."""
    best = None
    for p in sorted((ROOT / "ChLaw" / "Refs" / "C").glob("[A-Z][A-Z]_*.lean"), key=lambda p: p.stat().st_size):
        c = p.read_text()
        d = (ROOT / "ChLaw" / "Refs" / "D" / p.name).read_text()
        for line in c.splitlines():
            m = re.match(r"theorem (x_\S+)_ok : refReport Index\.ix D\.(\S+)\.\1 = \(\[(.*)\], (\d+)\) := by decide \+kernel", line)
            if not (m and "(5, " in m.group(3) and int(m.group(4)) >= 1):
                continue
            data = block(d, f"noncomputable def {m.group(1)} :")
            refs = re.findall(r'⟨("[^"]*"), ("[^"]*"), ("[^"]*"), (\d+), ("[^"]*"), (\d+), ([^⟩]*)⟩', data)
            bad = {(s_, i, e) for s_, i, e in re.findall(r'\(\d, ("[^"]*"), ("[^"]*"), ("[^"]*")\)', m.group(3))}
            if any(r[4] != '""' and (r[0], r[2], r[4]) not in bad for r in refs):
                best = (p.stem, m.group(1), line)
                break
        if best:
            break
    mod, nm, claim = best
    d = (ROOT / "ChLaw" / "Refs" / "D" / f"{mod}.lean").read_text()
    data = block(d, f"noncomputable def {nm} :")
    used = sorted(set(re.findall(r"ChLaw\.D\.A_[A-Za-z0-9_]+", data)))
    imports = ["ChLaw.Refs.Basic"] + used
    claim = claim.replace(f"D.{mod}.{nm}", nm).replace("Index.ix", "ChLaw.Index.ix")
    base = header(imports + ["ChLaw.Index"], "ChLaw ChLaw.Refs") + data + "\n\n" + claim + "\n\nend MutTest\n"
    refs = re.findall(r'⟨("[^"]*"), ("[^"]*"), ("[^"]*"), (\d+), ("[^"]*"), (\d+), ([^⟩]*)⟩', data)
    bad = {(s, i, e) for s, i, e in re.findall(r'\(\d, ("[^"]*"), ("[^"]*"), ("[^"]*")\)', claim)}
    ok = next(r for r in refs if r[4] != '""' and (r[0], r[2], r[4]) not in bad)
    old = "⟨" + ", ".join(ok) + "⟩"
    new_eid = '"art_99999"'
    m1 = base.replace(old, "⟨" + ", ".join([ok[0], ok[1], ok[2], ok[3], new_eid, str(enc("art_99999")), ok[6]]) + "⟩", 1)
    rep = 'eli/cc/1/1_1_1'  # the Federal Constitution of 1874: in the index, not in force
    m2 = base.replace(old, "⟨" + ", ".join([ok[0], ok[1], f'"{rep}"', str(enc(rep)), ok[4], ok[5], ok[6]]) + "⟩", 1)
    assert m1 != base and m2 != base
    return f"{mod}.{nm}", base, [("fedrefs: ok provision replaced by an absent one", m1),
                                 ("fedrefs: target replaced by an act not in force", m2)]


def canrefs_cases():
    best = None
    for p in sorted((ROOT / "ChLaw" / "Refs" / "C").glob("CR_*.lean"), key=lambda p: p.stat().st_size):
        for line in p.read_text().splitlines():
            m = re.match(r"theorem (x_\S+)_ok : linkReport Cantons\.IX_(\w+)\.ix D\.(\S+)\.\1 = \(\[(.*)\], (\d+)\) := by decide \+kernel", line)
            if m and int(m.group(5)) >= 1:
                best = (p.stem, m.group(1), m.group(2), line)
                break
        if best:
            break
    mod, nm, ct, claim = best
    d = (ROOT / "ChLaw" / "Refs" / "D" / f"{mod}.lean").read_text()
    data = block(d, f"/-- {ct} ").split("\n", 1)[1] if False else block(d, f"def {nm} :")
    ix = (ROOT / "ChLaw" / "Refs" / "Cantons" / f"IX_{ct}.lean").read_text()
    tree = block(ix, "noncomputable def tree :")
    claim = claim.replace(f"D.{mod}.{nm}", nm).replace(f"Cantons.IX_{ct}.ix", "ix")
    base = (header(["ChLaw.Basic"], "ChLaw") + tree + "\n\ntheorem tree_ok : indexOk tree = true := by decide +kernel\n\n"
            "noncomputable def ix : Index := ⟨tree, tree_ok⟩\n\n" + data + "\n\n" + claim + "\n\nend MutTest\n")
    links = re.findall(r'⟨("[^"]*"), ("[^"]*"), (\d+)⟩', data)
    bad = set(re.findall(r'\(\d, "[^"]*", ("[^"]*")\)', claim))
    ok = next(l for l in links if l[1] not in bad)
    target = ok[1].strip('"')
    entry = re.search(r"⟨" + str(enc(target)) + r", " + re.escape(ok[1]) + r", " + re.escape(ok[1]) + r", true, true⟩", base)
    m1 = base.replace(entry.group(0), entry.group(0).replace("true, true", "false, true"), 1)
    fake = "999.999.999"
    m2 = base.replace("⟨" + ", ".join(ok) + "⟩", f'⟨{ok[0]}, "{fake}", {enc(fake)}⟩', 1)
    assert m1 != base and m2 != base
    return f"{mod}.{nm}", base, [("canrefs: in-force target marked repealed in the index", m1),
                                 ("canrefs: target replaced by a number absent from the index", m2)]


def main():
    M.mkdir(parents=True, exist_ok=True)
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT / "ChLaw").rglob("*.lean")}
    ok = True
    suites = [("dates BS 561.121",) + dates_cases()]
    w, b, cases = fedrefs_cases()
    suites.append((f"fedrefs {w}", b, cases))
    w, b, cases = canrefs_cases()
    suites.append((f"canrefs {w}", b, cases))
    needed = sorted({m for _, base, _ in suites for m in re.findall(r"^import (\S+)", base, re.M)})
    env = dict(os.environ, PATH=str(Path.home() / ".elan" / "bin") + ":" + os.environ.get("PATH", ""))
    rb = subprocess.run(["lake", "build"] + needed, cwd=ROOT, capture_output=True, text=True, env=env)
    if rb.returncode != 0:
        print(f"FAIL: could not build dependencies ({len(needed)} modules):\n{rb.stdout}\n{rb.stderr}")
        sys.exit(1)
    for k, (what, base, cases) in enumerate(suites):
        if not check(f"s{k}_baseline", base):
            print(f"FAIL: baseline of {what} does not check (see {M}/s{k}_baseline.log)")
            ok = False
            continue
        print(f"baseline {what}: checks")
        for j, (label, src) in enumerate(cases):
            if check(f"s{k}_m{j}", src):
                print(f"FAIL: {label}: the check passed with a wrong fact")
                ok = False
            else:
                print(f"PASS: {label}: the check fails as required")
                log = (M / f"s{k}_m{j}.log").read_text()
                err = next((ln for ln in log.splitlines() if "error" in ln), "")
                if err:
                    print(f"  kernel error: {err[:200]}")
    after = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT / "ChLaw").rglob("*.lean")}
    if before != after:
        print("FAIL: a repository Lean file changed")
        ok = False
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
