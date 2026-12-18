#!/usr/bin/env python3
"""Council calibration of the numbered-items reader (tools/pdf_layout.py read_ziffern).

    python3 -I tools/council_items.py sample     -> council/items/{sample.json, batches/*.json}
    python3 -I tools/council_items.py tally      -> council/items/precision.json

The numbering check reads an act without article headings by its top-level numbered items ("1.", "2." or "I.",
"II."), which stand in for article numbers (`units: "ziffern"` in the supplement files). No official structured
text numbers such items, so the reader cannot be calibrated against one, as the article reader was. Instead a
fixed-seed sample (seed 20261211) is read blind by three council seats from the act's PDF text
(`pdftotext -layout`), without the reader's answer:

  items    40 of the act versions read by their items: does the seats' list equal the reader's list?
  nothing  20 of the act versions the reader found neither article headings nor items in (not_numbered.csv,
           reason no_articles): do the seats find none either?

Each seat answers per act: "articles" (the act has article or § headings), "none" (neither headings nor
top-level numbered items), or the list of top-level item numbers as printed. The majority answer (two seats
of three) is the reference; with no majority the item is settled in council/items/adjudication.json (left out
if absent). Agreement = acts where the reader equals the reference / acts with a reference; Wilson 95 %
interval. A gap finding (`item_gap`) needs the reader's list to be right, so the agreement of the `items`
stratum is the precision the coverage page can quote for this reader; the `nothing` stratum measures what
the reader misses.

Rounds: round 1 (council/items/round1/: sample, batches, votes, tally; seed 20261211) was judged on the reader
before its rules were changed: its misses showed items without a full stop (a bold heading "1  Bemessungsgrundlage",
the paragraph numbers of a single unheaded article), a page whose column edge was not read, and Geneva's history
table ("1. n.t. : ...") read as items. The current sample (round 2) is drawn from the results of the changed
reader with a new seed (20261218), leaving out the acts round 1 judged, so that no act the rules were fitted on
is scored again.
"""
import csv
import json
import math
import random
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
C = ROOT / "council" / "items"
SUPP = ROOT / ".cache" / "official" / "sequences" / "supplement"
NOT_NUMBERED = ROOT / "results" / "cantons" / "consistency" / "not_numbered.csv"
SEED = 20261218  # round 2 (round 1: 20261211, council/items/round1/)
PER = {"items": 40, "nothing": 20}
BATCH = 10
MAX_CHARS = 20000
SEATS = ["sonnet", "carbon", "astra"]  # round 2 (round 1: sonnet, carbon, grok)


def safe(number):
    return re.sub(r"[^A-Za-z0-9._-]", "_", number)


def pdf_path(ct, lang, number, reader):
    base = ROOT / ".cache" / ("official/pdf" if reader == "pdf-layout" else "lexfind/pdf")
    return base / ct.lower() / lang / f"{safe(number)}.pdf"


def text(pdf):
    out = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"], capture_output=True, check=True)
    return out.stdout.decode("utf-8", errors="replace")


def population():
    items, nothing = [], []
    for p in sorted(SUPP.glob("*.json")):
        d = json.loads(p.read_text())
        for a in d["acts"]:
            if a.get("units") == "ziffern":
                items.append({"canton": d["canton"], "lang": d["lang"], "number": a["number"], "reader": a["reader"],
                              "reader_answer": a["arts"]})
    with open(NOT_NUMBERED, newline="", encoding="utf8") as f:
        for r in csv.DictReader(f):
            if r["reason"] == "no_articles" and r["source"] in ("lexfind-pdf", "pdf-layout"):
                nothing.append({"canton": r["canton"], "lang": r["lang"], "number": r["number"], "reader": r["source"],
                                "reader_answer": "none"})
    return {"items": items, "nothing": nothing}


def cmd_sample():
    pop = population()
    r1 = ROOT / "council" / "items" / "round1" / "sample.json"
    seen = {(s["canton"], s["lang"], s["number"]) for s in json.loads(r1.read_text())["items"]} if r1.exists() else set()
    rng = random.Random(SEED)
    sample = []
    for stratum, n in PER.items():
        rows = sorted(pop[stratum], key=lambda r: (r["canton"], r["lang"], r["number"]))
        rows = [r for r in rows if pdf_path(r["canton"], r["lang"], r["number"], r["reader"]).exists()
                and (r["canton"], r["lang"], r["number"]) not in seen]
        for r in rng.sample(rows, min(n, len(rows))):
            sample.append({"stratum": stratum, **r, "population": len(pop[stratum])})
    rng.shuffle(sample)  # strata mixed in the batches: the seats cannot tell them apart
    for i, s in enumerate(sample, 1):
        s["item"] = i
    (C / "batches").mkdir(parents=True, exist_ok=True)
    for b in range(0, len(sample), BATCH):
        name = f"b{b // BATCH + 1:02d}"
        acts = []
        for s in sample[b:b + BATCH]:
            t = text(pdf_path(s["canton"], s["lang"], s["number"], s["reader"]))
            acts.append({"item": s["item"], "canton": s["canton"], "lang": s["lang"], "number": s["number"],
                         "truncated": len(t) > MAX_CHARS, "text": t[:MAX_CHARS]})
        (C / "batches" / f"{name}.json").write_text(json.dumps({"batch": name, "acts": acts}, ensure_ascii=False, indent=1) + "\n")
    (C / "sample.json").write_text(json.dumps({"seed": SEED, "round": 2, "round1_left_out": len(seen), "per": PER, "items": sample}, ensure_ascii=False, indent=1) + "\n")
    print(len(sample), "acts in", math.ceil(len(sample) / BATCH), "batches;", {k: len(v) for k, v in pop.items()})


def norm(answer):
    if isinstance(answer, str):
        a = answer.strip().lower()
        return a if a in ("articles", "none") else None
    if isinstance(answer, list) and answer:
        try:
            return tuple(int(x) for x in answer)
        except (TypeError, ValueError):
            return None
    return None


def wilson(k, n, z=1.96):
    if not n:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round(100 * (c - r) / d, 1), round(100 * (c + r) / d, 1)


def cmd_tally():
    sample = json.loads((C / "sample.json").read_text())["items"]
    votes = {}
    for p in sorted((C / "votes").glob("*.json")):
        d = json.loads(p.read_text())
        for v in d["answers"]:
            votes[(v["item"], d["seat"])] = norm(v["answer"])
    adj = json.loads((C / "adjudication.json").read_text()) if (C / "adjudication.json").exists() else {}
    out, items = {}, []
    for stratum in PER:
        agree = judged = 0
        for s in [x for x in sample if x["stratum"] == stratum]:
            got = [votes.get((s["item"], seat)) for seat in SEATS]
            top = Counter(g for g in got if g is not None).most_common(1)
            ref = top[0][0] if top and top[0][1] >= 2 else None
            how = "majority"
            if ref is None and str(s["item"]) in adj:
                ref, how = norm(adj[str(s["item"])]["answer"]), "adjudicated"
            mine = "none" if s["reader_answer"] == "none" else tuple(s["reader_answer"])
            ok = None if ref is None else mine == ref
            if ok is not None:
                judged += 1
                agree += ok
            items.append({"item": s["item"], "stratum": stratum, "canton": s["canton"], "lang": s["lang"],
                          "number": s["number"], "reader": list(mine) if isinstance(mine, tuple) else mine,
                          "seats": {seat: (list(g) if isinstance(g, tuple) else g) for seat, g in zip(SEATS, got)},
                          "reference": list(ref) if isinstance(ref, tuple) else ref, "how": how, "agree": ok})
        lo, hi = wilson(agree, judged)
        out[stratum] = {"population": next((x["population"] for x in sample if x["stratum"] == stratum), 0),
                        "sampled": sum(1 for x in sample if x["stratum"] == stratum), "judged": judged, "agree": agree,
                        "agreement": round(100 * agree / judged, 1) if judged else None, "wilson_low": lo, "wilson_high": hi}
    (C / "precision.json").write_text(json.dumps({"seed": SEED, "seats": SEATS, "strata": out, "items": items},
                                                 ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"sample": cmd_sample, "tally": cmd_tally}[sys.argv[1] if len(sys.argv) > 1 else "sample"]()
