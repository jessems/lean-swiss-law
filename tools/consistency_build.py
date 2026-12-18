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

Acts a canton publishes only as PDF while its other acts come from a structured source, and acts its main
source lacks while the portal has their structured text, are added to that canton's module from
.cache/official/sequences/supplement/<CT>_<lang>.json (tools/pdf_layout.py supplement), each with its own source:
in its docstring ("/-- AG 425.050 [lexfind-pdf] -/"), in acts.csv and findings.csv.gz; summary.json lists them
under "supplements". An act without article headings numbered by its items ("1.", "2." or "I.", "II.") has the
items' numbers as its article sequence ("/-- ZH 173.41 [pdf-layout, items] -/"; a jump is of kind item_gap).

Outputs: ChLaw/Consistency/D/<Mod>.lean, ChLaw/Consistency/C/<Mod>.lean (one module per canton
and language), ChLaw/Consistency/All.lean, results/cantons/consistency/findings.csv.gz,
results/cantons/consistency/acts.csv, results/cantons/consistency/summary.json,
results/cantons/consistency/not_numbered.csv (the supplement's candidates that print neither article headings
nor numbered items, or whose PDF could not be read). Deterministic.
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
POS_IT = "abcdefghilmnopqrstuvz"      # Italian drafting also skips k (and w, x, y)
# Cantons whose structured text the parser reads (pilot: NE, ZH, GE formats are not read yet)
READABLE = ["be", "lu", "gl", "zg", "fr", "so", "bs", "bl", "ar", "sg", "gr", "ag", "tg", "vs"]


def jumps(seq):
    return [(a, b) for a, b in zip(seq, seq[1:]) if b != a + 1]


def sequences(nodes, lines, lang="de"):
    seq = sorted((n for n in nodes if n.get("ctx") != "annex"), key=lambda n: n.get("order", 0))
    present, compound = set(), False
    for raw in lines:
        m = CP.DESIG.match(raw.strip())
        if not m:
            continue
        a = int(m.group(1))
        present.add(a)
        if m.group(3):
            if "–" in raw or "−" in raw or " à " in raw or "bis zu" in raw:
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
        pos = POS_IT if lang == "it" else POS
        plain = [x for x in labels if len(x) == 1 and x in pos]
        if (len(plain) >= 2 and plain == sorted(plain, key=pos.index) and plain[0] == "a"
                and len(plain) == len([x for x in labels if x.isalpha()])):
            lets.append((parent, [pos.index(x) + 1 for x in plain]))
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


def typed_findings(arts, paras, lets, items=False):
    """findings() with the kind of sequence each jump comes from: article (item, in an act without articles
    numbered by its items), paragraph or label. The place alone cannot tell: a list directly under an article has
    the article's eid, like the article's paragraph sequence."""
    out = [("item" if items else "article", "", a, b) for a, b in jumps(arts)]
    for eid, l in paras:
        out += [("paragraph", eid, a, b) for a, b in jumps([0] + l)]
    for eid, l in lets:
        out += [("label", eid, a, b) for a, b in jumps([0] + l)]
    return out


def lean_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def lean_nats(l):
    return "[" + ", ".join(str(x) for x in l) + "]"


def lean_pairs(ps):
    return "[" + ", ".join(f"({lean_str(e)}, {lean_nats(l)})" for e, l in ps) + "]"


def ident(number):
    return "x_" + re.sub(r"[^A-Za-z0-9]", lambda m: "_" if m.group(0) == "." else f"_{ord(m.group(0)):x}_", number)


OFFICIAL_SEQ = ROOT / ".cache" / "official" / "sequences"
SOURCE_LABEL = {"arfa": "benjamin-arfa/swiss-law (structured rendering)",
                "lexwork": "official portal (LexWork structured text)",
                "ti-html": "official portal (Raccolta delle leggi, HTML)",
                "ge-html": "official portal (silgeneve.ch, HTML)",
                "vd-akn": "official portal (BLV, Akoma Ntoso HTML)",
                "ne-rendering": "benjamin-arfa/swiss-law (copied from rsn.ne.ch; portal unreachable)",
                "ne-html": "official portal (rsn.ne.ch, HTML)",
                "pdf-layout": "official portal (PDF; structure read from its layout by tools/pdf_layout.py)",
                "lexfind-pdf": "LexFind's copy of the official PDF (structure read from its layout by tools/pdf_layout.py)"}
NOT_CHECKABLE = {"ZH": "official consolidated text is published as PDF only",
                 "JU": "official consolidated text is published as PDF only",
                 "SZ": "the canton's website asks AI crawlers not to fetch it (robots.txt); not crawled"}


def arfa_entries(ct, lang):
    c, entries = Counter(), []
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
        arts, paras, lets = sequences(nodes, text.splitlines(), lang)
        entries.append((number, arts, paras, lets, ""))
    return c, entries


def official_entries(path):
    d = json.loads(path.read_text())
    c = Counter({f"skipped_{k}": v for k, v in d.get("skipped", {}).items()})
    entries = [(a["number"], a["arts"], [tuple(x) for x in a["paras"]], [tuple(x) for x in a["lets"]], a.get("page", ""))
               for a in sorted(d["acts"], key=lambda a: a["number"])]
    return d["canton"], d["lang"], d["reader"], c, entries


def main():
    LEAN.joinpath("D").mkdir(parents=True, exist_ok=True)
    LEAN.joinpath("C").mkdir(parents=True, exist_ok=True)
    RES.mkdir(parents=True, exist_ok=True)
    rows, acts_rows, mods = [], [], []
    summ = {"cantons": {}, "not_checkable": {}, "sources": {}, "supplements": {}}

    supplements = {}
    for path in sorted((OFFICIAL_SEQ / "supplement").glob("*.json")) if (OFFICIAL_SEQ / "supplement").is_dir() else []:
        d = json.loads(path.read_text())
        supplements[(d["canton"], d["lang"])] = d

    def emit(CT, lang, source, c, entries):
        mod = f"{CT}_{lang}"
        mods.append(mod)
        names = {}
        sup = supplements.get((CT, lang))
        extra = ""
        if sup:
            have = {e[0] for e in entries}
            add = [(a["number"], a["arts"], [tuple(x) for x in a["paras"]], [tuple(x) for x in a["lets"]], a.get("page", ""),
                    a["reader"], a.get("units", "")) for a in sup["acts"] if a["number"] not in have]
            entries = sorted(list(entries) + add, key=lambda e: e[0])
            c["supplement_acts"] += len(add)
            c["supplement_items"] += sum(a[6] == "ziffern" for a in add)
            for k, v in sup.get("skipped", {}).items():
                c[f"supplement_skipped_{k}"] += v
            readers = sorted({a[5] for a in add})
            extra = ("\nActs published as PDF only (marked in their docstring) are read from " +
                     ", ".join(SOURCE_LABEL[r] for r in readers) + "." if add else "")
            if add:
                summ["supplements"][f"{CT}/{lang}"] = {"acts": len(add), "readers": readers,
                                                       "by_reader": dict(sorted(Counter(a[5] for a in add).items())),
                                                       "items": sum(a[6] == "ziffern" for a in add)}
        dl = [f"import ChLaw.Consistency.Basic\n\n/-! GENERATED by `python3 -I tools/consistency_build.py` -- do not edit.\n"
              f"Numbering sequences of the acts in force of {CT} ({lang}), as read from\n{SOURCE_LABEL[source]}.{extra} -/\n\n"
              f"set_option maxRecDepth 100000\n\nnamespace ChLaw.Consistency.D.{mod}\nopen ChLaw.Consistency\n"]
        cl = [f"import ChLaw.Consistency.D.{mod}\n\n/-! GENERATED by `python3 -I tools/consistency_build.py` -- do not edit. -/\n\n"
              f"set_option maxRecDepth 100000\n\nnamespace ChLaw.Consistency.C.{mod}\nopen ChLaw.Consistency\n"]
        for number, arts, paras, lets, page, *own in entries:
            src = own[0] if own else source
            items = len(own) > 1 and own[1] == "ziffern"
            fs = findings(arts, paras, lets)
            typed = typed_findings(arts, paras, lets, items)
            assert [(e, x, y) for _, e, x, y in typed] == fs
            c["acts"] += 1
            c["articles"] += len(arts)
            c["acts_with_findings"] += bool(fs)
            for kind, eid, a, b in typed:
                kind_full = f"{kind}_{'gap' if b > a + 1 else 'order'}"
                c[kind_full] += 1
                rows.append([CT, lang, number, kind_full, eid.replace("#n", ""), a, b, P.slug_of(number), src, page])
            acts_rows.append([CT, lang, number, len(arts), len(paras), len(lets), len(fs), src])
            nm = ident(number)
            assert nm not in names, (CT, lang, number)
            names[nm] = number
            dl.append(f"/-- {CT} {number}{' [' + src + (', items' if items else '') + ']' if own else ''} -/\n"
                      f"def {nm} : Nums := ⟨{lean_nats(arts)}, {lean_pairs(paras)}, {lean_pairs(lets)}⟩")
            claim = "[" + ", ".join(f"({lean_str(e)}, {a}, {b})" for e, a, b in fs) + "]"
            cl.append(f"theorem {nm}_ok : check D.{mod}.{nm} = {claim} := by decide +kernel")
        dl.append(f"\nend ChLaw.Consistency.D.{mod}\n")
        cl.append(f"\nend ChLaw.Consistency.C.{mod}\n")
        (LEAN / "D" / f"{mod}.lean").write_text("\n".join(dl))
        (LEAN / "C" / f"{mod}.lean").write_text("\n".join(cl))
        summ["cantons"][f"{CT}/{lang}"] = dict(sorted(c.items()))
        summ["sources"][f"{CT}/{lang}"] = source
        print(CT, lang, source, dict(sorted(c.items())), flush=True)

    for ct in READABLE:
        for lang in CP.LANGS[ct]:
            c, entries = arfa_entries(ct, lang)
            emit(ct.upper(), lang, "arfa", c, entries)
    for path in sorted(OFFICIAL_SEQ.glob("*.json")) if OFFICIAL_SEQ.is_dir() else []:
        CT, lang, reader, c, entries = official_entries(path)
        if f"{CT}/{lang}" in summ["cantons"]:
            continue
        emit(CT, lang, reader, c, entries)
    checked = {k.split("/")[0] for k in summ["cantons"]}
    for ct, why in NOT_CHECKABLE.items():
        if ct not in checked:
            summ["not_checkable"][ct] = why
    for ct in ["ZH", "BE", "LU", "UR", "SZ", "OW", "NW", "GL", "ZG", "FR", "SO", "BS", "BL", "SH", "AR", "AI",
               "SG", "GR", "AG", "TG", "TI", "VD", "VS", "NE", "GE", "JU"]:
        if ct not in checked and ct not in summ["not_checkable"]:
            summ["not_checkable"][ct] = "official text not read yet"
    (LEAN / "All.lean").write_text("-- GENERATED by `python3 -I tools/consistency_build.py` -- do not edit.\n"
                                   "import ChLaw.Consistency.Basic\n" +
                                   "".join(f"import ChLaw.Consistency.C.{m}\n" for m in mods))
    rows.sort()
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["canton", "lang", "number", "kind", "where", "from", "to", "slug", "source", "page"])
    w.writerows(rows)
    with gzip.GzipFile(RES / "findings.csv.gz", "wb", mtime=0) as f:
        f.write(buf.getvalue().encode())
    acts_rows.sort()
    with open(RES / "acts.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["canton", "lang", "number", "articles_in_sequence", "articles_with_paragraph_sequence",
                    "label_sequences", "findings", "source"])
        w.writerows(acts_rows)
    # acts read for the numbering check that print neither article headings nor numbered items (or whose PDF could
    # not be read): the coverage table shows "nothing to check" for the first kind
    nn = sorted([d["canton"], d["lang"], n, why, reader] for d in supplements.values()
                for n, why, reader in d.get("skipped_acts", []))
    with open(RES / "not_numbered.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["canton", "lang", "number", "reason", "source"])
        w.writerows(nn)
    summ["not_numbered"] = dict(sorted(Counter(r[3] for r in nn).items()))
    summ["total_findings"] = len(rows)
    summ["theorems"] = len(acts_rows)
    (RES / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
