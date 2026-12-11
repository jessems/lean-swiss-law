#!/usr/bin/env python3
"""Council precision sampling for the cantonal layer (as tools/council_tally.py for the federal one).

    python3 -I tools/council_cantons.py sample     -> council/cantons/sample.json, batches/*.json
    python3 -I tools/council_cantons.py tally      -> council/cantons/precision.json

Classes judged (fixed seed 20261211): every cantonal finding outside the PDF-derived class (BE:
all of them, in kept-apart groups or `candidate`), every GR PDF-derived finding, and a random 30
of the FR PDF-derived findings. VS has no findings. Seats see, per language, an excerpt of the
primary Markdown (benjamin-arfa/swiss-law) from the article that holds the item, and the sibling
keys under the item's parent (a dagger marks a stub). Three blind seats; majority vote counts;
Wilson 95 % interval; a class is publishable as findings only at >= 90 %.
"""
import csv
import glob
import gzip
import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
C = ROOT / "council" / "cantons"
SEED = 20261211
BATCH = 25
LANGS = {"BE": ["de", "fr"], "FR": ["de", "fr"], "VS": ["de", "fr"], "GR": ["de", "it"]}
ARFA = ROOT / ".cache" / "swiss-law-arfa"


def klass(r):
    if r["act_class"] == "pdf":
        return f"pdf_{r['canton']}"
    return f"html_{r['canton']}"


def parsed(ct, num, lang):
    p = ROOT / ".cache" / "cantons" / "primary" / ct.lower() / num / f"{lang}.json"
    return json.loads(p.read_text()) if p.exists() else None


def md_lines(ct, num, lang):
    p = ARFA / "ch" / ct.lower() / lang / f"{num}.md"
    return p.read_text(encoding="utf-8").splitlines() if p.exists() else []


def excerpt(doc, lines, eid):
    """Markdown from the article that holds `eid` (or the nearest article before its position)."""
    nodes = doc["nodes"]
    art = eid.split("/")[0]
    by = {n["eid"]: n for n in nodes}
    start = by.get(art) or by.get(eid)
    if start is None:  # absent here: take the article just before the item's sort position
        prev = [n for n in nodes if n["eid"].startswith("art_") and "/" not in n["eid"]
                and n["eid"] < art]
        start = prev[-1] if prev else (nodes[0] if nodes else None)
    if start is None or not lines:
        return ""
    i = max(0, start.get("line", 1) - 1)
    out, size = [], 0
    for line in lines[i:i + 80]:
        out.append(line)
        size += len(line) + 1
        if size > 1600:
            break
    return "\n".join(out)


def siblings(doc, eid):
    by = {n["eid"]: n for n in doc["nodes"]}
    parent = eid.rsplit("/", 1)[0] if "/" in eid else ""
    kids = [n for n in doc["nodes"] if (n["eid"].rsplit("/", 1)[0] if "/" in n["eid"] else "") == parent]
    if not parent:
        kids = [n for n in doc["nodes"] if "/" not in n["eid"] and n["eid"].startswith("art_")]
        # around the item only
        names = [n["eid"] for n in kids]
        pos = sum(1 for x in names if x < eid)
        kids = kids[max(0, pos - 6): pos + 6]
    return [n["eid"].rsplit("/", 1)[-1] + ("" if n["live"] else "†") for n in kids]


def sample():
    rows = list(csv.DictReader(gzip.open(ROOT / "results" / "cantons" / "findings.csv.gz", "rt")))
    rows.sort(key=lambda r: (r["actid"], r["src"], r["dst"], r["class"], r["eid"]))
    groups = defaultdict(list)
    for r in rows:
        groups[klass(r)].append(r)
    rng = random.Random(SEED)
    chosen = {}
    for k in sorted(groups):
        g = groups[k]
        chosen[k] = g if len(g) <= 30 else sorted(rng.sample(g, 30), key=lambda r: (r["actid"], r["src"], r["dst"], r["eid"]))
    items = []
    for k in sorted(chosen):
        for r in chosen[k]:
            ct, num = r["canton"], r["number"]
            ex, sib = {}, {}
            for lang in LANGS[ct]:
                d = parsed(ct, num, lang)
                ex[lang] = excerpt(d, md_lines(ct, num, lang), r["eid"]) if d else ""
                sib[lang] = siblings(d, r["eid"]) if d else []
            items.append({"item": len(items) + 1, "council_class": k, "population": len(groups[k]),
                          "actid": r["actid"], "canton": ct, "number": num, "src": r["src"], "dst": r["dst"],
                          "class": r["class"], "eid": r["eid"], "kind": r["kind"], "des": r["des"],
                          "ctx": r["ctx"], "group": r["group"], "act_class": r["act_class"],
                          "siblings_under_parent": sib, "excerpts": ex})
    (C / "sample.json").write_text(json.dumps({"seed": SEED, "populations": {k: len(v) for k, v in sorted(groups.items())},
                                               "items": items}, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    for b in range(0, len(items), BATCH):
        name = f"b{b // BATCH + 1}"
        batch = [{k: v for k, v in it.items() if k not in ("council_class", "population", "group")}
                 for it in items[b:b + BATCH]]
        (C / "batches" / f"{name}.json").write_text(json.dumps({"batch": name, "items": batch},
                                                               ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print({k: (len(groups[k]), len(chosen[k])) for k in sorted(groups)}, "items", len(items))


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    a = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round(100 * (c - a) / d, 1), round(100 * (c + a) / d, 1))


def tally():
    s = json.loads((C / "sample.json").read_text())
    items = {it["item"]: it for it in s["items"]}
    votes = defaultdict(dict)
    models = {}
    for f in sorted(glob.glob(str(C / "votes" / "*__*.json"))):
        name = Path(f).stem
        batch, seat = name.split("__")
        d = json.loads(Path(f).read_text())
        models[seat] = d.get("model")
        for v in d["votes"]:
            votes[v["item"]][seat] = v["vote"]
    adj = {}
    ap = C / "adjudication.json"
    if ap.exists():
        adj = {int(k): v for k, v in json.loads(ap.read_text()).items()}
    per = defaultdict(Counter)
    detail = []
    for i, it in sorted(items.items()):
        vs = votes.get(i, {})
        c = Counter(vs.values())
        top, n = (c.most_common(1)[0] if c else (None, 0))
        maj = top if n >= 2 else adj.get(i, {}).get("vote") if i in adj else "split"
        per[it["council_class"]][maj] += 1
        detail.append({"item": i, "actid": it["actid"], "eid": it["eid"], "src": it["src"], "dst": it["dst"],
                       "class": it["class"], "council_class": it["council_class"], "votes": vs, "majority": maj})
    out = {"method": "three blind seats, majority; Wilson 95 %; threshold 90 %", "seed": s["seed"], "models": models,
           "classes": {}, "items": detail}
    for k, c in sorted(per.items()):
        judged = sum(c.values())
        real = c.get("real", 0)
        lo, hi = wilson(real, judged)
        prec = round(100 * real / judged, 1) if judged else None
        out["classes"][k] = {"population": s["populations"][k], "judged": judged, "votes": dict(sorted(c.items())),
                             "precision": prec, "wilson_low": lo, "wilson_high": hi,
                             "published_as": ("kept apart (PDF-derived, never headline)" if k.startswith("pdf_")
                                              else "kept apart (no class member in the headline)" if k.startswith("html_")
                                              else "findings" if prec is not None and prec >= 90 else "unverified candidates")}
    (C / "precision.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(json.dumps(out["classes"], indent=1))


if __name__ == "__main__":
    {"sample": sample, "tally": tally}[sys.argv[1]]()
