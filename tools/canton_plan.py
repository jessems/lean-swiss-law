#!/usr/bin/env python3
"""Cantonal plan: .cache/swisslaw-git/index.csv -> data/cantons/second_plan.json

Usage (standard library only, isolated interpreter):

    python3 -I tools/canton_plan.py

One entry per act directory `cantons/<ct>/<x>/<number>` of the third-party Markdown rendering
(swisslaw-git) for the cantons Bern, Fribourg, Valais and Graubünden (docs/CANTONS_SPEC.md section 1).

Entry fields: actid ("<ct>/<number>", ct lower case), slug (path-safe number), canton, number,
expected_langs, class, langs {<lang>: {file, text, version, url, title, short}} for every language
present in the index. Class (exactly one, first match wins):
  missing_language  an expected language file is absent
  version_mismatch  the present languages carry different `version`
  pdf               any language has text = pdf
  html              headline candidate
Only `html` and `pdf` acts are compared downstream; the first two are listed only.

Deterministic: acts sorted by actid, keys sorted, relative paths only, no timestamps.
"""
import csv
import hashlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / ".cache" / "swisslaw-git" / "index.csv"
OUT = ROOT / "data" / "cantons" / "second_plan.json"

#: Cantons in scope and the languages every act of the canton is expected to have.
EXPECTED = {
    "BE": ("de", "fr"),
    "FR": ("de", "fr"),
    "VS": ("de", "fr"),
    "GR": ("de", "rm", "it"),
}
CLASSES = ("missing_language", "version_mismatch", "pdf", "html")
_SLUG_BAD = re.compile(r"[^A-Za-z0-9._-]")


def build_plan(index_path=INDEX):
    raw = Path(index_path).read_bytes()
    rows = list(csv.DictReader(raw.decode("utf-8").splitlines()))
    acts = {}
    for r in rows:
        ct = r["jurisdiction"]
        if ct not in EXPECTED or r["kind"] != "cantonal":
            continue
        parts = r["file"].split("/")
        if len(parts) != 5 or parts[0] != "cantons" or parts[1] != ct.lower():
            raise SystemExit("unexpected path layout: %r" % r["file"])
        number = r["number"]
        if parts[3] != number:
            raise SystemExit("number %r differs from directory %r" % (number, parts[3]))
        actid = "%s/%s" % (ct.lower(), number)
        a = acts.setdefault(actid, {
            "actid": actid, "slug": _SLUG_BAD.sub("_", number), "canton": ct, "number": number,
            "expected_langs": list(EXPECTED[ct]), "langs": {},
        })
        if r["language"] in a["langs"]:
            raise SystemExit("duplicate language file for %s %s" % (actid, r["language"]))
        a["langs"][r["language"]] = {
            "file": r["file"], "text": r["text"], "version": r["version"], "url": r["url"],
            "title": r["title"], "short": r["short"],
        }
    out = []
    for actid in sorted(acts):
        a = acts[actid]
        langs = a["langs"]
        versions = {v["version"] for v in langs.values()}
        if any(l not in langs for l in a["expected_langs"]):
            cls = "missing_language"
        elif len(versions) > 1:
            cls = "version_mismatch"
        elif any(v["text"] == "pdf" for v in langs.values()):
            cls = "pdf"
        else:
            cls = "html"
        a["class"] = cls
        out.append(a)
    slugs = Counter((a["canton"], a["slug"]) for a in out)
    dup = [k for k, v in slugs.items() if v > 1]
    if dup:
        raise SystemExit("slug collision: %r" % dup[:5])
    return {
        "source": {"index_csv_sha256": hashlib.sha256(raw).hexdigest(), "index_rows": len(rows)},
        "acts": out,
    }


def write_atomic(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp%d" % os.getpid())
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def main():
    plan = build_plan()
    text = json.dumps(plan, sort_keys=True, ensure_ascii=False, indent=1) + "\n"
    if str(ROOT) in text:
        raise SystemExit("plan contains an absolute path")
    write_atomic(OUT, text)
    counts = Counter((a["canton"], a["class"]) for a in plan["acts"])
    print("acts per canton and class (%d acts) -> %s" % (len(plan["acts"]), OUT.relative_to(ROOT)))
    for ct in EXPECTED:
        row = ["%s=%d" % (c, counts[(ct, c)]) for c in CLASSES]
        print("  %s  total=%d  %s" % (ct, sum(counts[(ct, c)] for c in CLASSES), "  ".join(row)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
