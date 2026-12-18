#!/usr/bin/env python3
"""Rebuild .cache/official/sequences/<CT>_<lang>.json from the committed numbering modules.

    python3 -I tools/sequences_from_lean.py [CT_lang ...]

The numbering check (tools/consistency_build.py) reads the cantons taken from their official portals
(LexWork, Ticino, Geneva, Vaud HTML, and Neuchâtel) from sequence files that tools/official_reader.py
writes from the portals' cached pages. Those caches are not in git. The sequences themselves are:
every act's Nums value is written verbatim into ChLaw/Consistency/D/<CT>_<lang>.lean. This tool reads
them back, with the reader name from results/cantons/consistency/summary.json, the skip counts from
the same file and the act's page from findings.csv.gz, so that consistency_build.py can run on a
machine without the portal caches. Running consistency_build.py afterwards must reproduce the
committed outputs byte for byte (check with `git diff --exit-code ChLaw/Consistency results/cantons/consistency`).
Acts added from PDF (docstring "/-- CT number [reader] -/", tools/pdf_layout.py supplement) go back to
.cache/official/sequences/supplement/<CT>_<lang>.json.
"""
import ast
import csv
import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "ChLaw" / "Consistency" / "D"
RES = ROOT / "results" / "cantons" / "consistency"
OUT = ROOT / ".cache" / "official" / "sequences"
DEF = re.compile(r'^/-- (\S+) (.+) -/\ndef (\S+) : Nums := ⟨(.*)⟩$', re.M)


def main():
    summ = json.loads((RES / "summary.json").read_text())
    pages = {}
    with gzip.open(RES / "findings.csv.gz", "rt", newline="") as f:
        for r in csv.DictReader(f):
            pages.setdefault((r["canton"], r["lang"], r["number"]), r["page"])
    wanted = set(sys.argv[1:])
    OUT.mkdir(parents=True, exist_ok=True)
    for key, reader in sorted(summ["sources"].items()):
        ct, lang = key.split("/")
        if wanted and f"{ct}_{lang}" not in wanted:
            continue
        acts, supp = [], []
        for m in DEF.finditer((D / f"{ct}_{lang}.lean").read_text(encoding="utf-8")):
            assert m.group(1) == ct
            arts, paras, lets = ast.literal_eval("(" + m.group(4) + ")")
            number, tag, units = re.fullmatch(r"(.+?)(?: \[([\w-]+)(?:, (items))?\])?", m.group(2)).groups()
            a = {"number": number, "page": pages.get((ct, lang, number), ""), "arts": arts,
                 "paras": [list(p) for p in paras], "lets": [list(p) for p in lets]}
            if tag:
                a["reader"] = tag
            if units:
                a["units"] = "ziffern"
            (supp if tag else acts).append(a)
        left = []
        if (RES / "not_numbered.csv").exists():
            with open(RES / "not_numbered.csv", newline="") as f:
                left = sorted([r["number"], r["reason"], r["source"]] for r in csv.DictReader(f)
                              if (r["canton"], r["lang"]) == (ct, lang))
        if supp or left:
            (OUT / "supplement").mkdir(parents=True, exist_ok=True)
            skipped = {k[len("supplement_skipped_"):]: v for k, v in summ["cantons"][key].items()
                       if k.startswith("supplement_skipped_")}
            doc = {"canton": ct, "lang": lang, "acts": supp, "skipped": skipped, "skipped_acts": left,
                   "ziffern": sum(a.get("units") == "ziffern" for a in supp),
                   "note": "rebuilt from ChLaw/Consistency/D by tools/sequences_from_lean.py"}
            (OUT / "supplement" / f"{ct}_{lang}.json").write_text(json.dumps(doc, ensure_ascii=False, sort_keys=True) + "\n")
            print(ct, lang, "supplement", len(supp), "acts")
        if reader == "arfa":
            continue
        skipped = {k[len("skipped_"):]: v for k, v in summ["cantons"][key].items() if k.startswith("skipped_")}
        doc = {"canton": ct, "lang": lang, "reader": reader, "acts": acts, "skipped": skipped,
               "note": "rebuilt from ChLaw/Consistency/D by tools/sequences_from_lean.py"}
        (OUT / f"{ct}_{lang}.json").write_text(json.dumps(doc, ensure_ascii=False, sort_keys=True) + "\n")
        print(ct, lang, reader, len(acts), "acts", skipped)


if __name__ == "__main__":
    main()
