#!/usr/bin/env python3
"""Pilot: internal consistency of cantonal acts (numbering), one language version at a time.

    python3 -I tools/consistency_pilot.py [--canton zh ...] [--sample N]
        -> results/cantons/consistency_pilot.json (summary + every hit)

Works for single-language cantons too: it checks each act against itself, not against another
language. Input: benjamin-arfa/swiss-law (.cache/swiss-law-arfa), parsed with the primary parser
(tools/parse_md_arfa.py, `parse_file`). Only acts in force (no `is_active: false`) whose text comes
from the canton's structured data (source LexWork / LexFind+LexWork, or bold article lines) are
checked: in PDF-derived text the numbering comes from page layout, so gaps would mostly measure
the PDF conversion.

Checks (all contexts except annexes, whose numbering restarts; BE-style T/A articles are skipped):
  article_gap      consecutive articles jump in their integer number (Art. 3 -> Art. 5) and no
                   range stub (Art. 3-5) or the article itself (as a stub) covers the missing number
  article_order    an article number is lower than the one before it (document order)
  paragraph_gap    paragraph numbers of an article are not 1..n (e.g. 1, 2, 4)
  letter_gap       list labels of one parent skip a letter or number (a, b, d / 1, 2, 4)
  duplicate        the parser saw the same designation twice and the copies disagree
Everything is about the Markdown rendering; a hit is a candidate until read against the official
text.
"""
import argparse
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import parse_md_arfa as P  # noqa: E402

ARFA = ROOT / ".cache" / "swiss-law-arfa" / "ch"
OUT = ROOT / "results" / "cantons" / "consistency_pilot.json"
LANGS = {"zh": ["de"], "be": ["de", "fr"], "lu": ["de"], "ur": ["de"], "sz": ["de"], "ow": ["de"],
         "nw": ["de"], "gl": ["de"], "zg": ["de"], "fr": ["fr", "de"], "so": ["de"], "bs": ["de"],
         "bl": ["de"], "sh": ["de"], "ar": ["de"], "ai": ["de"], "sg": ["de"], "gr": ["de", "it"],
         "ag": ["de"], "tg": ["de"], "ti": ["it"], "vd": ["fr"], "vs": ["fr", "de"], "ne": ["fr"],
         "ge": ["fr"], "ju": ["fr"]}
ART = re.compile(r"^art_(\d+)([a-z]*)$")
RANGE = re.compile(r"^art_(\d+)[a-z]*-(\d+)[a-z]*$")
PARA = re.compile(r"^(\d+)([a-z]*)$")
LETTERS = "abcdefghijklmnopqrstuvwxyz"


def files(ct, lang):
    d = ARFA / ct / lang
    if not d.is_dir():
        return []
    return sorted(p for p in d.rglob("*.md"))


def structured(fm, text):
    src = fm.get("source") or ""
    if "LexWork" in src or "ZHLex" in src:
        return True
    return bool(re.search(r"^\*\*(Art\.|Article|Articolo|§)", text, re.M))


DESIG = re.compile(r"^\**\s*(?:§|Art\.?|Article|Articolo|Artikel)\s*(\d+)([a-z]*)(?:\s*(?:–|−|bis zu|à|-)\s*(\d+)[a-z]*)?\b", re.I)
PARA_RANGE = re.compile(r"^(\d+)[a-z]?\s*[–−-]\s*(\d+)[a-z]?\s*(?:\*+)?\s*$")


def check_act(nodes, anomalies, lines):
    """Numbering checks on one parsed act; `lines` = raw Markdown lines (1-based via node `line`)."""
    hits = []
    seq = sorted((n for n in nodes if n.get("ctx") != "annex"), key=lambda n: n.get("order", 0))
    # Every article number present in the rendering, bold or not, including range stubs
    present = set()
    compound = False
    for raw in lines:
        m = DESIG.match(raw.strip())
        if not m:
            continue
        a = int(m.group(1))
        present.add(a)
        if m.group(3):
            if "–" in raw or " à " in raw or "bis zu" in raw:
                present.update(range(a, int(m.group(3)) + 1))
            else:
                compound = True  # "Art. 1-6": chapter-article numbering, not a range
    # --- articles (document order) --------------------------------------------
    arts = []
    for n in seq:
        if n["kind"] != "article" or "/" in n["eid"]:
            continue
        if "-" in n["eid"][4:] and "–" not in (n.get("des") or ""):
            compound = True
        m = ART.match(n["eid"])
        if m:
            arts.append((int(m.group(1)), n))
    if not compound:
        for (pa, pn), (ca, cn) in zip(arts, arts[1:]):
            if ca < pa:
                hits.append({"check": "article_order", "eid": cn["eid"], "after": pn["eid"], "line": cn.get("line")})
            elif ca > pa + 1:
                missing = [k for k in range(pa + 1, ca) if k not in present]
                if missing:
                    hits.append({"check": "article_gap", "eid": cn["eid"], "after": pn["eid"],
                                 "missing": missing[:10], "line": cn.get("line")})
    # line span of each article, to find paragraph range stubs ("2–3 …") in the raw text
    art_lines = sorted((n.get("line") or 0, n["eid"]) for n in nodes if n["kind"] == "article" and "/" not in n["eid"])
    span = {}
    for i, (ln, eid) in enumerate(art_lines):
        span[eid] = (ln, art_lines[i + 1][0] if i + 1 < len(art_lines) else len(lines) + 1)
    # --- paragraphs and list labels per parent --------------------------------
    kids = defaultdict(list)
    for n in seq:
        if "/" in n["eid"]:
            kids[n["eid"].rsplit("/", 1)[0]].append(n)
    for parent, ks in kids.items():
        top = parent.split("/")[0]
        if not ART.match(top):
            continue  # only provisions inside numbered articles (no T/A articles, no free-standing nodes)
        if parent == top:
            nums = []
            stub_of = {}
            for k in ks:
                last = k["eid"].rsplit("/", 1)[1]
                if last.startswith("para_"):
                    m = PARA.match(last[5:])
                    if m and not m.group(2):
                        nums.append(int(m.group(1)))
                        stub_of[int(m.group(1))] = not k.get("live", True)
            # A trailing stub numbered beyond the sequence ("4 … *****" right before the next
            # article) is a repealed section heading the parser read as a paragraph: drop it.
            while len(nums) > 1 and stub_of.get(nums[-1]) and nums[-1] > nums[-2] + 1:
                nums.pop()
            if len(nums) > 1:
                covered = set(nums)
                lo, hi = span.get(top, (0, 0))
                for raw in lines[max(0, lo - 1):max(0, hi - 1)]:
                    m = PARA_RANGE.match(raw.strip())
                    if m:
                        covered.update(range(int(m.group(1)), int(m.group(2)) + 1))
                missing = [x for x in range(1, max(nums) + 1) if x not in covered]
                if missing:
                    hits.append({"check": "paragraph_gap", "eid": parent, "have": nums[:20], "missing": missing[:10],
                                 "line": ks[0].get("line")})
        lets = [k["eid"].rsplit("/", 1)[1][4:] for k in ks if k["eid"].rsplit("/", 1)[1].startswith("let_")]
        plain = [x for x in lets if len(x) == 1 and x in LETTERS]
        if len(plain) >= 2 and plain == sorted(plain) and len(plain) == len([x for x in lets if x.isalpha()]):
            idx = [LETTERS.index(x) for x in plain]
            # Swiss drafting skips "j" (a ... i, k)
            missing = [LETTERS[i] for i in range(idx[0], idx[-1] + 1) if i not in idx and LETTERS[i] != "j"]
            if missing and idx[0] == 0:
                hits.append({"check": "letter_gap", "eid": parent, "have": plain, "missing": missing,
                             "line": ks[0].get("line")})
        digits = [int(x) for x in lets if x.isdigit()]
        if len(digits) >= 2 and digits == sorted(digits) and min(digits) == 1:
            missing = [i for i in range(1, max(digits) + 1) if i not in digits]
            if missing:
                hits.append({"check": "letter_gap", "eid": parent, "have": digits[:20], "missing": missing[:10],
                             "line": ks[0].get("line")})
    for a in anomalies:
        if (a.get("type") == "duplicate_eid" and "agrees=false" in a.get("detail", "")
                and ART.match(a["eid"].split("/")[0])):
            hits.append({"check": "duplicate", "eid": a["eid"], "detail": a["detail"][:160]})
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--canton", nargs="*")
    ap.add_argument("--sample", type=int, default=0, help="per canton and language, fixed seed")
    args = ap.parse_args()
    cts = args.canton or list(LANGS)
    rng = random.Random(20261211)
    report = {"seed": 20261211, "cantons": {}, "hits": []}
    for ct in cts:
        for lang in LANGS[ct]:
            fs = files(ct, lang)
            if args.sample:
                fs = sorted(rng.sample(fs, min(args.sample, len(fs))))
            c = Counter()
            for p in fs:
                text, _ = P.read_file(p)
                fm, _, _ = P.split_front_matter(text)
                if str(fm.get("is_active")).lower() == "false":
                    c["not_in_force"] += 1
                    continue
                if not structured(fm, text):
                    c["pdf_derived_skipped"] += 1
                    continue
                try:
                    fm, _, nodes, anomalies = P.parse_file(p, ct, lang, p.stem, "structured")
                except Exception as e:  # noqa: BLE001
                    c["parse_error"] += 1
                    continue
                c["acts_checked"] += 1
                c["articles"] += sum(1 for n in nodes if n["kind"] == "article")
                hs = check_act(nodes, anomalies, text.splitlines())
                if hs:
                    c["acts_with_hits"] += 1
                for h in hs:
                    c[h["check"]] += 1
                    h.update({"canton": ct.upper(), "lang": lang, "number": p.stem,
                              "file": str(p.relative_to(ARFA.parent.parent))})
                    report["hits"].append(h)
            report["cantons"][f"{ct}/{lang}"] = dict(sorted(c.items()))
            print(ct, lang, dict(sorted(c.items())), flush=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
