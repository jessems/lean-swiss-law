#!/usr/bin/env python3
"""Council precision for the cantonal reference checks (Check 2: federal targets, Check 3: cantonal targets).

    python3 -I tools/council_textrefs.py sample     -> council/textrefs/{sample.json, batches/*.json}
    python3 -I tools/council_textrefs.py tally      -> council/textrefs/precision.json

Same procedure as council/cantons and council/precision: a fixed-seed sample (seed 20261211) per
check, language and class: 30 findings, or all of them when the class has 30 or fewer. Only the
classes that could be published as findings are sampled (Check 2: act_repealed, act_no_longer_in_sr,
act_status_unknown, article_repealed, article_absent, act_outside_corpus, recent_lt_1y; Check 3:
target_repealed, target_not_found, target_not_in_force, recent_lt_1y). The kept-apart classes (footnotes, repeal or
amendment clauses, citing act not in force) are never published as findings and are not sampled.
Three blind seats (council/textrefs/prompt.md), batches of 25 items; the majority vote counts; a
three-way split is settled in council/textrefs/adjudication.json (kept apart if absent). A sampled finding
that the current results no longer report is `withdrawn` and not judged (the rest is still a random sample
of the current class; `population` is the class now, `population_at_sample` when drawn). Precision =
real / judged; Wilson 95 % interval; a class is published as findings only at >= 90 % and with at least 10
members (the rule of the numbering check, tools/build_site_consistency.py).

Rounds: round 1 (council/textrefs/round1/: sample, batches, votes, tally) was judged on the rules before the
changes logged in CORRECTIONS.md on 2026-12-11 12:30-12:45; the seats' reasons showed systematic artefacts and
the rules were changed. The current sample (round 2) is drawn with the same seed from the new results.
"""
import collections
import csv
import gzip
import json
import math
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
C = ROOT / "council" / "textrefs"
SEED = 20261211
PER = 30
BATCH = 25
SEATS = ["sonnet", "carbon", "grok"]
SAMPLED = {"fedrefs": ["act_repealed", "act_no_longer_in_sr", "act_status_unknown", "article_repealed", "article_absent",
                       "act_outside_corpus", "recent_lt_1y"],
           "canrefs": ["target_repealed", "target_not_found", "target_not_in_force", "recent_lt_1y"]}


def rows(check):
    with open(ROOT / "results" / "cantons" / check / "findings.csv", newline="") as f:
        return list(csv.DictReader(f))


_TEXTS = {}


def fed_text(actid, lang, eid):
    """The target provision's own text and its sibling article designations, from the federal XML."""
    import tierb_refs as TR
    key = (actid, lang)
    if key not in _TEXTS:
        man = TR.load_manifest() if "man" not in _TEXTS else _TEXTS["man"]
        _TEXTS["man"] = man
        abs_ = "https://fedlex.data.admin.ch/" + actid.replace("_", "/", 2)
        m = None
        for (a, lg), v in man.items():
            if lg == lang and a.split("fedlex.data.admin.ch/", 1)[1].replace("/", "_") == actid:
                m = v
                break
        _TEXTS[key] = TR.extract_texts((ROOT / m["path"]).read_bytes()) if m else {}
    texts = _TEXTS[key]
    t = texts.get(eid)
    art = eid.split("/")[0]
    base = re.match(r"art_(\d+)", art)
    sib = sorted(e for e in texts if "/" not in e and base and re.match(rf"art_{base.group(1)}(?:_|$)", e))
    return (t[:900] if t else None), sib[:12]


def item_fed(r):
    t, sib = (None, [])
    if r["target_eid"]:
        t, sib = fed_text(r["target_id"].replace("/", "_"), r["lang"], r["target_eid"])
    return {"check": "federal", "canton": r["canton"], "act": r["number"], "lang": r["lang"], "where": r["where"],
            "context": r["context"], "citation": r["span"], "excerpt": r["excerpt"],
            "resolved_to": {"sr": r["target_sr"], "title": r["target_title"], "eId": r["target_eid"] or None},
            "reported": r["class"], "fedlex_repeal_date": r["repeal_date"] or None,
            "target_text": t, "target_act_articles_with_this_number": sib, "resolution_note": r["reason"] or None}


def item_can(r):
    return {"check": "cantonal", "canton": r["canton"], "act": r["number"], "lang": r["lang"], "where": r["where"],
            "context": r["context"], "citation": r["span"], "how_found": r["how"], "excerpt": r["excerpt"],
            "resolved_to": {"number": r["target"], "official_title": r["target_title"] or None},
            "reported": r["class"], "official_repeal_date": r["repeal_date"] or None,
            "rendering_flag_of_target": r.get("rendering_flag") or None, "resolution_note": r["reason"] or None}


def cmd_sample():
    rng = random.Random(SEED)
    C.joinpath("batches").mkdir(parents=True, exist_ok=True)
    sample = []
    for check, classes in SAMPLED.items():
        rs = rows(check)
        for lang in ("de", "fr", "it"):
            for cls in classes:
                pool = [r for r in rs if r["lang"] == lang and r["class"] == cls]
                pick = pool if len(pool) <= PER else rng.sample(pool, PER)
                pick.sort(key=lambda r: (r["canton"], r["number"], r["where"], r["span"]))
                for r in pick:
                    sample.append({"check": check, "lang": lang, "class": cls, "population": len(pool),
                                   "item": item_fed(r) if check == "fedrefs" else item_can(r)})
    for i, s in enumerate(sample, 1):
        s["id"] = i
    (C / "sample.json").write_text(json.dumps({"seed": SEED, "per_class": PER, "items": sample}, ensure_ascii=False, indent=1) + "\n")
    for b in range(0, len(sample), BATCH):
        name = f"b{b // BATCH + 1:02d}"
        items = [dict(s["item"], item=s["id"]) for s in sample[b:b + BATCH]]
        (C / "batches" / f"{name}.json").write_text(json.dumps({"batch": name, "items": items}, ensure_ascii=False, indent=1) + "\n")
    print(len(sample), "items in", (len(sample) + BATCH - 1) // BATCH, "batches")
    print(collections.Counter((s["check"], s["lang"], s["class"]) for s in sample))


def wilson(k, n, z=1.96):
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, round(100 * (c - h) / d, 1)), min(100.0, round(100 * (c + h) / d, 1))


def cmd_tally():
    sample = json.loads((C / "sample.json").read_text())["items"]
    votes = collections.defaultdict(dict)
    models = {}
    for p in sorted((C / "votes").glob("*.json")):
        d = json.loads(p.read_text())
        models[d["seat"]] = d.get("model")
        for v in d["votes"]:
            votes[v["item"]][d["seat"]] = v["vote"]
    adj = json.loads((C / "adjudication.json").read_text()) if (C / "adjudication.json").exists() else {}
    # A sampled finding the current results no longer report (a later rule change made it unresolved) is
    # withdrawn: not judged. The rest is still a random sample of the current class, whose size is `population`.
    current = collections.Counter()
    for check in SAMPLED:
        for r in rows(check):
            current[(check, r["canton"], r["number"], r["lang"], r["span"], r["class"])] += 1  # not `where`: re-read texts relabel provisions
    pool = collections.Counter((check, r["lang"], r["class"]) for check in SAMPLED for r in rows(check))
    out = collections.defaultdict(lambda: collections.Counter())
    pop, pop0 = {}, {}
    items = []
    for s in sample:
        vs = votes.get(s["id"], {})
        c = collections.Counter(vs.values())
        top, n = c.most_common(1)[0] if c else (None, 0)
        verdict = top if n >= 2 else adj.get(str(s["id"]), "split")
        it = s["item"]
        if not current[(s["check"], it["canton"], it["act"], it["lang"], it["citation"], s["class"])]:
            verdict = "withdrawn"
        key = (s["check"], s["lang"], s["class"])
        out[key][verdict] += 1
        out[key]["judged"] += 1 if verdict not in ("split", "withdrawn") else 0
        pop[key], pop0[key] = pool[key], s["population"]
        items.append({"id": s["id"], "check": s["check"], "lang": s["lang"], "class": s["class"], "votes": vs, "verdict": verdict})
    res = []
    for key in sorted(out):
        c = out[key]
        n = c["judged"]
        k = c["real"]
        lo, hi = wilson(k, n)
        prec = round(100 * k / n, 1) if n else None
        res.append({"check": key[0], "lang": key[1], "class": key[2], "population": pop[key], "population_at_sample": pop0[key],
                    "judged": n, "withdrawn": c["withdrawn"],
                    "real": k, "artefact": c["artefact"], "legit": c["legit"], "cannot": c["cannot"], "split": c["split"],
                    "precision": prec, "wilson_low": lo, "wilson_high": hi,
                    # as for the numbering check: findings need >= 90 % and a class of at least 10
                    "published_as": "findings" if prec is not None and prec >= 90 and pop[key] >= 10 else "unverified candidates"})
    (C / "precision.json").write_text(json.dumps({"seed": SEED, "seats": models, "classes": res, "items": items},
                                                 ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    for r in res:
        print(r["check"], r["lang"], r["class"], r["population"], r["judged"], r["real"], r["precision"], r["wilson_low"], r["wilson_high"], r["published_as"])


if __name__ == "__main__":
    {"sample": cmd_sample, "tally": cmd_tally}[sys.argv[1]]()
