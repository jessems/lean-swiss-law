#!/usr/bin/env python3
"""Every structural element of each federal act and language, duplicates included (numbering layer).

    python3 -I tools/fedcons_extract.py [--jobs 4] [--actid ACTID ...]
        -> .cache/fedcons/<actid>/<lang>.json

`tools/parse_akn.py` keeps the first element of a repeated eId and drops the others (SPEC 5.7);
the numbering and duplicate checks need every element. This reader runs the parser's own walker
(`parse_akn.Walker`, unchanged: same node kinds, designations, `live` and `ctx` rules) and records
every element it opens, in document order, including the dropped repeats, with the position of
its nearest structural ancestor element (so the children of two elements that share an eId stay
apart). Acts: those of results/acts.csv with status `checked` (the federal corpus); files from
.cache/manifest.jsonl, sha256 checked. Output per file:

  {"actid", "lang", "sr", "abs", "sha256",
   "els": [[eid, kind, des, ctx, live, parent_index, dup, head], ...]}   (parent_index -1 = the act)

`head` is the article's own heading text: in a few files the designation continues there ("Art. 697l"
+ heading "e Art. 697m", SR 220 it). For a paragraph it is the start of its own text (40 characters,
without designations and footnotes), then a tab and the texts of any further <num> children; else "".

Deterministic: byte-identical across runs and --jobs. Skips a file whose output is newer than the
XML and than this script and parse_akn.py.
"""
import argparse
import csv
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import parse_akn as PA  # noqa: E402

OUT = ROOT / ".cache" / "fedcons"
LANGS = ("de", "fr", "it")


class AllWalker(PA.Walker):
    """The parser's walker, also recording every opened element (kept or repeated)."""

    def __init__(self):
        super().__init__()
        self.every = []

    def open_node(self, e, kind, eid, parent, ctx):
        rec = super().open_node(e, kind, eid, parent, ctx)
        self.every.append((e, rec))
        return rec


def read(path, lang):
    data = Path(path).read_bytes()
    root = ET.fromstring(data)
    acts = [c for c in root if isinstance(c.tag, str)]
    if PA.local(root.tag) != "akomaNtoso" or len(acts) != 1:
        raise ValueError("not a single-document akomaNtoso file")
    w = AllWalker()
    w.run(acts[0])
    parent_of = {c: p for p in acts[0].iter() for c in p}
    pos = {id(e): i for i, (e, _) in enumerate(w.every)}
    els = []
    for e, rec in w.every:
        p, pi = parent_of.get(e), -1
        while p is not None:
            if id(p) in pos:
                pi = pos[id(p)]
                break
            p = parent_of.get(p)
        head = ""
        if rec["kind"] == "article":
            h = next((c for c in e if PA.local(c.tag) == "heading"), None)
            head = PA.norm(PA.text_of(h)) if h is not None else ""
        elif rec["kind"] == "paragraph":
            # paragraphs: the texts of further <num> children (the first may be empty) and the start
            # of the own text without designations and footnotes ("und 4 …", "1 Die …")
            nums = [PA.norm(PA.text_of(c)) for c in e if PA.local(c.tag) == "num"][1:]
            lead = PA.norm(PA.text_of(e, drop=frozenset({"authorialNote", "num", "heading"})))[:40]
            head = "\t".join([lead] + nums)
        els.append([rec["eid"], rec["kind"], rec["des"], rec["ctx"], bool(rec["live"]), pi, bool(rec.get("dup")), head])
    return hashlib.sha256(data).hexdigest(), els


def jobs_from(actids):
    acts = {r["actid"]: r for r in csv.DictReader(open(ROOT / "results" / "acts.csv", encoding="utf-8"))
            if r["status"] == "checked"}
    man = {}
    for line in open(ROOT / ".cache" / "manifest.jsonl", encoding="utf-8"):
        if line.strip():
            x = json.loads(line)
            man[(PA.actid_of(x["abs"]), x["lang"])] = x
    out = []
    for actid in sorted(acts):
        if actids and actid not in actids:
            continue
        parsed = ROOT / ".cache" / "parsed" / actid
        for lang in LANGS:
            pj = json.loads((parsed / f"{lang}.json").read_text(encoding="utf-8"))
            m = man[(actid, lang)]
            if m["cons"] != pj["cons"]:
                raise SystemExit(f"{actid} {lang}: manifest consolidation differs from the parsed one")
            out.append({"actid": actid, "lang": lang, "sr": pj["sr"], "abs": pj["abs"], "path": m["path"],
                        "sha256": pj["sha256"]})
    return out


def work(job):
    dst = OUT / job["actid"] / f"{job['lang']}.json"
    src = ROOT / job["path"]
    newest = max(src.stat().st_mtime, Path(__file__).stat().st_mtime, Path(PA.__file__).stat().st_mtime)
    if dst.exists() and dst.stat().st_mtime > newest:
        return 0
    sha, els = read(src, job["lang"])
    if sha != job["sha256"]:
        raise SystemExit(f"{job['actid']} {job['lang']}: sha256 differs from the parsed file")
    doc = {k: job[k] for k in ("actid", "lang", "sr", "abs", "sha256")}
    doc["els"] = els
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(dst)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--actid", nargs="*")
    a = ap.parse_args()
    jobs = jobs_from(set(a.actid or []))
    with ProcessPoolExecutor(max_workers=max(1, min(a.jobs, 8))) as ex:
        done = sum(ex.map(work, jobs, chunksize=8))
    print(f"fedcons_extract: {len(jobs)} files, {done} (re)written, {len(jobs) - done} up to date")


if __name__ == "__main__":
    main()
