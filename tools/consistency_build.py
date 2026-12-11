#!/usr/bin/env python3
"""Internal numbering consistency of cantonal acts: sequences, findings, Lean modules.

    python3 -I tools/consistency_build.py

For every act in force of the structured cantons (benjamin-arfa/swiss-law, one language version at a
time; see tools/consistency_pilot.py for the source rules and the artefact filters), extracts three
kinds of numbering sequence:

  arts   the integer article numbers in document order, consecutive repeats collapsed (3, 3a, 3bis
         give one 3; annexes excluded; range stubs "Art. 3-5"
         and repealed articles printed without bold count as present; acts that number articles
         "1-6", "2-5" are skipped)
  paras  per article, the paragraph numbers 1..n that are present (paragraph range stubs "2-3 ..."
         count as present; a trailing stub numbered past the sequence is a repealed section heading
         and is dropped)
  lets   per paragraph or article, the list labels as positions (a=1 ... i=9, k=10, ...: Swiss
         drafting skips "j"; or 1, 2, 3), only for plain lists that start at a / 1 and are in order

A finding is a jump in a sequence: consecutive numbers (x, y) with y != x + 1; paragraph and label
sequences are read with a leading 0, so a list that starts at 2 reports (0, 2). y > x + 1 is a
gap, y <= x an order break. The same function is `ChLaw.Consistency.jumps` in Lean; the generator
writes the expected findings as one theorem per act, proved by `decide +kernel`, and
ChLaw/Consistency/Basic.lean proves what `jumps` computes.

Outputs: ChLaw/Consistency/D/<Mod>.lean, ChLaw/Consistency/C/<Mod>.lean (one module per canton
and language), ChLaw/Consistency/All.lean, results/cantons/consistency/findings.csv.gz,
results/cantons/consistency/acts.csv, results/cantons/consistency/summary.json. Deterministic.
"""
import csv
import gzip
import io
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import consistency_pilot as CP  # noqa: E402
import parse_md_arfa as P  # noqa: E402

LEAN = ROOT / "ChLaw" / "Consistency"
RES = ROOT / "results" / "cantons" / "consistency"
POS = "abcdefghiklmnopqrstuvwxyz"  # j is skipped in Swiss drafting
# Cantons whose structured text the parser reads (pilot: NE, ZH, GE formats are not read yet)
READABLE = ["be", "lu", "gl", "zg", "fr", "so", "bs", "bl", "ar", "sg", "gr", "ag", "tg", "vs"]
NOT_READABLE = {"ne": "format not read yet", "zh": "format not read yet", "ge": "format not read yet"}
PDF_ONLY = ["ur", "sz", "ow", "nw", "sh", "ai", "ti", "vd", "ju"]


def jumps(seq):
    return [(a, b) for a, b in zip(seq, seq[1:]) if b != a + 1]


def sequences(nodes, lines):
    seq = sorted((n for n in nodes if n.get("ctx") != "annex"), key=lambda n: n.get("order", 0))
    present, compound = set(), False
    for raw in lines:
        m = CP.DESIG.match(raw.strip())
        if not m:
            continue
        a = int(m.group(1))
        present.add(a)
        if m.group(3):
            if "–" in raw or " à " in raw or "bis zu" in raw:
                present.update(range(a, int(m.group(3)) + 1))
            else:
                compound = True
    arts = []
    for n in seq:
        if n["kind"] != "article" or "/" in n["eid"]:
            continue
        if "-" in n["eid"][4:] and "–" not in (n.get("des") or ""):
            compound = True
        m = CP.ART.match(n["eid"])
        if m and not (arts and arts[-1] == int(m.group(1))):  # 3, 3a, 3bis -> one entry 3
            arts.append(int(m.group(1)))
    if compound:
        arts = []
    filled = []
    for i, a in enumerate(arts):
        if i and a > arts[i - 1] + 1:
            filled.extend(k for k in range(arts[i - 1] + 1, a) if k in present)
        filled.append(a)
    art_lines = sorted((n.get("line") or 0, n["eid"]) for n in nodes if n["kind"] == "article" and "/" not in n["eid"])
    span = {eid: (ln, art_lines[i + 1][0] if i + 1 < len(art_lines) else len(lines) + 1)
            for i, (ln, eid) in enumerate(art_lines)}
    kids = defaultdict(list)
    for n in seq:
        if "/" in n["eid"]:
            kids[n["eid"].rsplit("/", 1)[0]].append(n)
    paras, lets = [], []
    for parent in sorted(kids, key=lambda p: (kids[p][0].get("order", 0), p)):
        ks = kids[parent]
        top = parent.split("/")[0]
        if not CP.ART.match(top):
            continue
        if parent == top:
            nums, stub = [], {}
            for k in ks:
                last = k["eid"].rsplit("/", 1)[1]
                if last.startswith("para_"):
                    m = CP.PARA.match(last[5:])
                    if m and not m.group(2):
                        nums.append(int(m.group(1)))
                        stub[int(m.group(1))] = not k.get("live", True)
            while len(nums) > 1 and stub.get(nums[-1]) and nums[-1] > nums[-2] + 1:
                nums.pop()
            if len(nums) > 1:
                cov = set(nums)
                lo, hi = span.get(top, (0, 0))
                for raw in lines[max(0, lo - 1):max(0, hi - 1)]:
                    m = CP.PARA_RANGE.match(raw.strip())
                    if m:
                        cov.update(range(int(m.group(1)), int(m.group(2)) + 1))
                paras.append((parent, sorted(x for x in cov if 1 <= x <= max(nums))))
        labels = [k["eid"].rsplit("/", 1)[1][4:] for k in ks if k["eid"].rsplit("/", 1)[1].startswith("let_")]
        plain = [x for x in labels if len(x) == 1 and x in POS]
        if (len(plain) >= 2 and plain == sorted(plain, key=POS.index) and plain[0] == "a"
                and len(plain) == len([x for x in labels if x.isalpha()])):
            lets.append((parent, [POS.index(x) + 1 for x in plain]))
        digits = [int(x) for x in labels if x.isdigit()]
        if len(digits) >= 2 and digits == sorted(digits) and digits[0] == 1:
            lets.append((parent + "#n", digits))
    return filled, paras, lets


def findings(arts, paras, lets):
    out = [("", a, b) for a, b in jumps(arts)]
    for eid, l in paras:
        out += [(eid, a, b) for a, b in jumps([0] + l)]
    for eid, l in lets:
        out += [(eid, a, b) for a, b in jumps([0] + l)]
    return out


def lean_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def lean_nats(l):
    return "[" + ", ".join(str(x) for x in l) + "]"


def lean_pairs(ps):
    return "[" + ", ".join(f"({lean_str(e)}, {lean_nats(l)})" for e, l in ps) + "]"


def ident(number):
    return "x_" + re.sub(r"[^A-Za-z0-9]", lambda m: "_" if m.group(0) == "." else f"_{ord(m.group(0)):x}_", number)


def main():
    LEAN.joinpath("D").mkdir(parents=True, exist_ok=True)
    LEAN.joinpath("C").mkdir(parents=True, exist_ok=True)
    RES.mkdir(parents=True, exist_ok=True)
    rows, acts_rows, mods = [], [], []
    summ = {"cantons": {}, "not_checkable": {}}
    for ct in READABLE:
        for lang in CP.LANGS[ct]:
            c = Counter()
            entries = []
            for p in CP.files(ct, lang):
                text, _ = P.read_file(p)
                fm, _, _ = P.split_front_matter(text)
                if str(fm.get("is_active")).lower() == "false":
                    continue
                if not CP.structured(fm, text):
                    c["pdf_derived_skipped"] += 1
                    continue
                try:
                    fm, _, nodes, _ = P.parse_file(p, ct, lang, p.stem, "structured")
                except Exception:  # noqa: BLE001
                    c["parse_error"] += 1
                    continue
                number = str(p.relative_to(CP.ARFA / ct / lang).with_suffix(""))
                arts, paras, lets = sequences(nodes, text.splitlines())
                fs = findings(arts, paras, lets)
                c["acts"] += 1
                c["articles"] += len(arts)
                c["acts_with_findings"] += bool(fs)
                for eid, a, b in fs:
                    kind = ("article" if eid == "" else "label" if ("/" in eid or eid.endswith("#n")) else "paragraph")
                    kind_full = f"{kind}_{'gap' if b > a + 1 else 'order'}"
                    c[kind_full] += 1
                    rows.append([ct.upper(), lang, number, kind_full, eid.replace("#n", ""), a, b,
                                 f"{P.slug_of(number)}"])
                acts_rows.append([ct.upper(), lang, number, len(arts), len(paras), len(lets), len(fs)])
                entries.append((number, arts, paras, lets, fs))
            mod = f"{ct.upper()}_{lang}"
            mods.append(mod)
            names = {}
            dl = [f"import ChLaw.Consistency.Basic\n\n/-! GENERATED by `python3 -I tools/consistency_build.py` -- do not edit.\n"
                  f"Numbering sequences of the acts in force of {ct.upper()} ({lang}), as read from\nbenjamin-arfa/swiss-law. -/\n\n"
                  f"set_option maxRecDepth 100000\n\nnamespace ChLaw.Consistency.D.{mod}\nopen ChLaw.Consistency\n"]
            cl = [f"import ChLaw.Consistency.D.{mod}\n\n/-! GENERATED by `python3 -I tools/consistency_build.py` -- do not edit. -/\n\n"
                  f"set_option maxRecDepth 100000\n\nnamespace ChLaw.Consistency.C.{mod}\nopen ChLaw.Consistency\n"]
            for number, arts, paras, lets, fs in entries:
                nm = ident(number)
                assert nm not in names, (ct, lang, number)
                names[nm] = number
                dl.append(f"/-- {ct.upper()} {number} -/\ndef {nm} : Nums := ⟨{lean_nats(arts)}, {lean_pairs(paras)}, {lean_pairs(lets)}⟩")
                claim = "[" + ", ".join(f"({lean_str(e)}, {a}, {b})" for e, a, b in fs) + "]"
                cl.append(f"theorem {nm}_ok : check D.{mod}.{nm} = {claim} := by decide +kernel")
            dl.append(f"\nend ChLaw.Consistency.D.{mod}\n")
            cl.append(f"\nend ChLaw.Consistency.C.{mod}\n")
            (LEAN / "D" / f"{mod}.lean").write_text("\n".join(dl))
            (LEAN / "C" / f"{mod}.lean").write_text("\n".join(cl))
            summ["cantons"][f"{ct.upper()}/{lang}"] = dict(sorted(c.items()))
            print(ct, lang, dict(sorted(c.items())), flush=True)
    for ct, why in NOT_READABLE.items():
        summ["not_checkable"][ct.upper()] = why
    for ct in PDF_ONLY:
        summ["not_checkable"][ct.upper()] = "PDF-derived text only in the source"
    (LEAN / "All.lean").write_text("-- GENERATED by `python3 -I tools/consistency_build.py` -- do not edit.\n"
                                   "import ChLaw.Consistency.Basic\n" +
                                   "".join(f"import ChLaw.Consistency.C.{m}\n" for m in mods))
    rows.sort()
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["canton", "lang", "number", "kind", "where", "from", "to", "slug"])
    w.writerows(rows)
    with gzip.GzipFile(RES / "findings.csv.gz", "wb", mtime=0) as f:
        f.write(buf.getvalue().encode())
    acts_rows.sort()
    with open(RES / "acts.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["canton", "lang", "number", "articles_in_sequence", "articles_with_paragraph_sequence",
                    "label_sequences", "findings"])
        w.writerows(acts_rows)
    summ["total_findings"] = len(rows)
    summ["theorems"] = len(acts_rows)
    (RES / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
