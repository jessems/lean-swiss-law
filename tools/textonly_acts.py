#!/usr/bin/env python3
"""Cantonal acts read for the text checks only (no numbering check): results/cantons/textonly/acts.csv.

    python3 -I tools/textonly_acts.py            write the list
    python3 -I tools/textonly_acts.py --check    fail if the list on disk differs

The numbering check (tools/consistency_build.py) reads structured renderings only. Acts whose
benjamin-arfa/swiss-law file is text extracted from a PDF were skipped by every cantonal check:
all of Jura and Schwyz, most of Zurich, and the PDF-only acts of the other cantons. Their text is
good enough for checks that read words and dates, not for numbering sequences (page breaks, side
headings and footnote calls move numbers around). This list makes them available to
tools/cantonal_dates.py as a separate layer:

  pdf-copy   the arfa file, when it is not a structured rendering (consistency_pilot.structured)
             and the act is not in the numbering check for that language. Source: LexFind's text
             of the canton's PDF. Schwyz is read from this copy only: www.sz.ch's robots.txt asks AI
             crawlers not to fetch it, and no request is made to it.
  zh-pdf     Zurich acts whose arfa file is the ZHLex page only, or that are missing from arfa or
             marked inactive there while the official page gives no repeal date: the official PDF,
             fetched by tools/zh_pdf.py (results/cantons/textonly/zh_pdf.csv).
  ju-pdf,    acts the snapshot lacks, read from the official site when it shows them in force:
  ne-html,   catalogue-only Jura and Neuchâtel acts, and acts a LexWork canton's index lists in
  lexwork    force (tools/missing_official.py, results/cantons/textonly/missing_official.csv).

Acts marked `is_active: false` are left out. An act with less than 200 characters of body text is
listed with status `empty` and not read.
"""
import csv
import json
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import cantonal_text as T  # noqa: E402
import consistency_pilot as CP  # noqa: E402
import parse_md_arfa as P  # noqa: E402

ARFA = ROOT / ".cache" / "swiss-law-arfa" / "ch"
OUT = ROOT / "results" / "cantons" / "textonly" / "acts.csv"
ZH_LOG = ROOT / "results" / "cantons" / "textonly" / "zh_pdf.csv"
CAT_LOG = ROOT / "results" / "cantons" / "textonly" / "missing_official.csv"
NUMBERING = ROOT / "results" / "cantons" / "consistency" / "acts.csv"
SUPPLEMENT = ROOT / ".cache" / "official" / "sequences" / "supplement"
CANTONS = ["AG", "AI", "AR", "BE", "BL", "BS", "FR", "GE", "GL", "GR", "JU", "LU", "NE", "NW", "OW",
           "SG", "SH", "SO", "SZ", "TG", "TI", "UR", "VD", "VS", "ZG", "ZH"]
COLS = ["canton", "lang", "number", "source", "status", "chars", "page"]
MIN_CHARS = 200


def build(main_only=False):
    """The text-only list as CSV text. main_only: count as numbered only the acts of each canton's main source,
    so that the acts tools/pdf_layout.py supplement added are listed again (its candidates)."""
    with open(NUMBERING, newline="") as f:
        rows_ = list(csv.DictReader(f))
    if main_only:
        # the supplement's acts (in its files; an act numbered by its items may carry the main reader's name)
        added = set()
        for p in sorted(SUPPLEMENT.glob("*.json")) if SUPPLEMENT.is_dir() else []:
            d = json.loads(p.read_text())
            added |= {(d["canton"], d["lang"], a["number"]) for a in d["acts"]}
        main = json.loads((NUMBERING.parent / "summary.json").read_text())["sources"]
        rows_ = [r for r in rows_ if r["source"] == main.get(f"{r['canton']}/{r['lang']}")
                 and (r["canton"], r["lang"], r["number"]) not in added]
    numbering = {(r["canton"], r["lang"], r["number"]) for r in rows_}
    zh = {}
    if ZH_LOG.exists():
        with open(ZH_LOG, newline="") as f:
            zh = {r["number"]: r for r in csv.DictReader(f) if r["status"] == "ok"}
    rows = []
    for CT in CANTONS:
        for lang in ("de", "fr", "it"):
            d = ARFA / CT.lower() / lang
            if not d.is_dir():
                continue
            for p in sorted(d.rglob("*.md")):  # Glarus numbers have slashes ("II G/1/1"): nested files
                number = str(p.relative_to(d).with_suffix(""))
                if (CT, lang, number) in numbering:
                    continue
                text = p.read_text(encoding="utf-8", errors="replace")
                fm, _, _ = P.split_front_matter(text)
                if CT == "ZH" and number in zh:  # the official page says it is not repealed
                    source, page = "zh-pdf", zh[number]["url"]
                elif str(fm.get("is_active")).lower() == "false":
                    continue
                elif CP.structured(fm, text) or "Aufhebungsdatum" in text:
                    continue  # structured rendering (numbering check) or a ZHLex page without text
                else:
                    source = "pdf-copy"
                    page = f"https://github.com/benjamin-arfa/swiss-law/blob/main/ch/{CT.lower()}/{lang}/{number}.md"
                segs = T.read_act(CT, lang, number, source) or []
                chars = sum(len(t) for _, k, t in segs if k == "body")
                rows.append([CT, lang, number, source, "read" if chars >= MIN_CHARS else "empty", chars, page])
    listed = {(r[0], r[1], r[2]) for r in rows}
    for number in sorted(zh):  # Zurich acts with no arfa file at all
        if ("ZH", "de", number) not in listed and ("ZH", "de", number) not in numbering:
            segs = T.read_act("ZH", "de", number, "zh-pdf") or []
            chars = sum(len(t) for _, k, t in segs if k == "body")
            rows.append(["ZH", "de", number, "zh-pdf", "read" if chars >= MIN_CHARS else "empty", chars, zh[number]["url"]])
    if CAT_LOG.exists():  # acts the snapshot lacks, read from the official site (JU, NE, LexWork cantons)
        with open(CAT_LOG, newline="") as f:
            for r in csv.DictReader(f):
                key = (r["canton"], r["lang"], r["number"])
                if r["status"] != "ok" or key in listed or key in numbering:
                    continue
                segs = T.read_act(*key, r["source"]) or []
                chars = sum(len(t) for _, k, t in segs if k == "body")
                rows.append([*key, r["source"], "read" if chars >= MIN_CHARS else "empty", chars, r["url"]])
    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLS)
    w.writerows(rows)
    return buf.getvalue()


def main():
    text = build()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            raise SystemExit(f"{OUT.relative_to(ROOT)} is stale: run python3 -I tools/textonly_acts.py")
        print("textonly acts.csv is current")
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text)
    rows = list(csv.DictReader(io.StringIO(text)))
    by = {}
    for r in rows:
        by.setdefault((r["canton"], r["source"], r["status"]), 0)
        by[(r["canton"], r["source"], r["status"])] += 1
    for k in sorted(by):
        print(*k, by[k])
    print(len(rows), "acts")


if __name__ == "__main__":
    main()
