#!/usr/bin/env python3
"""Council precision sampling for the federal numbering and duplicate classes (as tools/council_cantons.py).

    python3 -I tools/council_fedcons.py sample   -> council/fedcons/sample.json, council/fedcons/batches/b<k>.json
    python3 -I tools/council_fedcons.py sample2  -> round 2: unjudged members of classes with <= 60 body members
    python3 -I tools/council_fedcons.py tally    -> council/fedcons/precision.json

Population: the body findings of each class in results/fedcons/findings.csv.gz (the kept-apart
contexts and the generated-eId class are not judged). Fixed seed 20261211: every member of a class
with at most 60 members, else 60 drawn at random. Seats see, per item, the finding in words, the
designations around it in each language (from .cache/fedcons) and an excerpt of the Fedlex XML of
the finding's language (num, heading and text of the elements concerned; footnotes shortened).
Three blind seats; majority vote counts (a three-way split counts as `split`); Wilson 95 %
interval; a class is published as findings only at >= 90 % (docs/SPEC.md section 4).
"""
import csv
import glob
import gzip
import json
import math
import random
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import parse_akn as PA  # noqa: E402
from fedcons_build import CLASS_DOC, LANGS, article_des  # noqa: E402

C = ROOT / "council" / "fedcons"
SEED = 20261211
PER_CLASS = 60
BATCH = 20
NOT_JUDGED = {"dup_eid_generated", "dup_eid_restart"}
THRESHOLD = 90.0


def manifest():
    out = {}
    for line in open(ROOT / ".cache" / "manifest.jsonl", encoding="utf-8"):
        if line.strip():
            x = json.loads(line)
            out[(PA.actid_of(x["abs"]), x["lang"])] = ROOT / x["path"]
    return out


def render(e, limit=1800):
    """Plain text of an element: designations as ⟦num⟧, headings as «heading», footnotes shortened."""
    out = []

    def rec(x):
        t = PA.local(x.tag)
        if t == "authorialNote":
            s = PA.norm(PA.text_of(x, drop=frozenset()))
            out.append(f" [footnote: {s[:140]}{'…' if len(s) > 140 else ''}] ")
            return
        if t == "num":
            out.append(" ⟦" + PA.norm(PA.text_of(x)) + "⟧ ")
            for c in x:
                if PA.local(c.tag) == "authorialNote":
                    rec(c)
            return
        if t == "heading":
            out.append(" «" + PA.norm(PA.text_of(x)) + "» ")
            for c in x:
                if PA.local(c.tag) == "authorialNote":
                    rec(c)
            return
        eid = x.get("eId")
        if t in ("article", "paragraph", "item", "level", "blockList") and eid:
            out.append(f"\n<{t} {eid}>")
        if x.text:
            out.append(x.text)
        for c in x:
            rec(c)
            if c.tail:
                out.append(c.tail)
    rec(e)
    s = re.sub(r"[ \t]+", " ", "".join(out))
    s = re.sub(r"\n\s+", "\n", s).strip()
    return s if len(s) <= limit else s[:limit] + " …[cut]"


def elements(path):
    root = ET.parse(path).getroot()
    by = defaultdict(list)
    for x in root.iter():
        if x.get("eId"):
            by[x.get("eId")].append(x)
    return by


def neighbours(els, eid, k=6):
    """Designations of the articles around `eid` (main sequence), as in the act's markup."""
    arts = [e for e in els if e[1] == "article" and "/" not in e[0]]
    idx = next((i for i, e in enumerate(arts) if e[0] == eid), None)
    if idx is None:
        return []
    return [article_des(e) + ("  (stub)" if not e[4] else "") for e in arts[max(0, idx - k): idx + k]]


def children(els, eid):
    """Designations of the children of every element with this eId (each occurrence separately)."""
    occ = [i for i, e in enumerate(els) if e[0] == eid]
    return [[f"{e[1]} {e[2] or '(no number)'}{' (stub)' if not e[4] else ''}" for e in els if e[5] == i] for i in occ]


def describe(r):
    k, x, y = r["key"], r["from_or_value"], r["to"]
    if r["family"] == "num":
        return (f"{CLASS_DOC[r['class']]}: in the sequence '{k}' the program read number position {x} followed by {y} "
                f"(0 = the start; letters a=1, b=2, ...; Latin suffixes bis=1, ter=2, ...)")
    if r["family"] == "des":
        return f"{CLASS_DOC[r['class']]}: designation '{x}' occurs more than once in the group '{k}'"
    return f"{CLASS_DOC[r['class']]}: eId '{r['eid']}' is used by more than one element"


_XML = {}


def make_item(r, k, population, item_no, man, rnd=1):
    """One sample item: the finding in words, designations in all three languages, an XML excerpt."""
    actid, lang = r["actid"], r["lang"]
    per = {}
    anchor = r["eid"].split("#")[0]
    for l in LANGS:
        els = json.loads((ROOT / ".cache" / "fedcons" / actid / f"{l}.json").read_text(encoding="utf-8"))["els"]
        if r["family"] == "num" and r["class"].startswith("article"):
            per[l] = {"articles_around": neighbours(els, anchor)}
        elif r["family"] == "eid":
            per[l] = {"elements_with_this_eid": sum(1 for e in els if e[0] == anchor)}
        else:
            per[l] = {"children_of_" + anchor: children(els, anchor)}
    if (actid, lang) not in _XML:
        _XML.clear()
        _XML[(actid, lang)] = elements(man[(actid, lang)])
    xs = _XML[(actid, lang)].get(anchor, [])
    if r["family"] == "num" and r["class"].startswith("article"):
        excerpt = "\n---\n".join(render(x, 900) for x in xs[:1])
    else:
        excerpt = "\n---\n".join(render(x, 2400 // max(1, min(len(xs), 3))) for x in xs[:3])
    return {"item": item_no, "council_class": k, "population": population, "round": rnd,
            "actid": actid, "sr": r["sr"], "lang": lang, "class": k, "finding": describe(r),
            "key": r["key"], "from_or_value": r["from_or_value"], "to": r["to"], "eid": r["eid"],
            "same_finding_in_languages": r["langs_with_same_finding"], "fedlex_link": r["fedlex_link"],
            "designations_per_language": per, "xml_excerpt_" + lang: excerpt}


def sample2():
    """Round 2: the members of classes with at most 60 body members that a rule change after round 1
    brought into the class unjudged (every member of such a class must be judged). Appended to
    sample.json as items after the last one, in batch file r2_b01.json."""
    s = json.loads((C / "sample.json").read_text())
    judged = {(it["actid"], it["lang"], it["class"], it["key"], it["from_or_value"], it["to"]) for it in s["items"]}
    rows = [r for r in csv.DictReader(gzip.open(ROOT / "results" / "fedcons" / "findings.csv.gz", "rt", encoding="utf-8"))
            if r["ctx"] == "body" and r["class"] not in NOT_JUDGED]
    pop = Counter(r["class"] for r in rows)
    new = [r for r in sorted(rows, key=lambda r: (r["class"], r["actid"], r["lang"], r["key"], r["from_or_value"], r["to"]))
           if pop[r["class"]] <= PER_CLASS and (r["actid"], r["lang"], r["class"], r["key"], r["from_or_value"], r["to"]) not in judged]
    if any(it.get("round") == 2 for it in s["items"]):
        sys.exit("round 2 already sampled")
    man = manifest()
    n0 = max(it["item"] for it in s["items"])
    add = [make_item(r, r["class"], pop[r["class"]], n0 + i + 1, man, rnd=2) for i, r in enumerate(new)]
    s["items"] += add
    s["round2"] = {"why": "rule changes after round 1 (CORRECTIONS.md, federal numbering, 2026-12-11 12:00) brought these members into classes of at most 60 body members",
                   "populations": dict(sorted(pop.items()))}
    (C / "sample.json").write_text(json.dumps(s, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    batch = [{k: v for k, v in it.items() if k not in ("council_class", "population", "round")} for it in add]
    (C / "batches" / "r2_b01.json").write_text(json.dumps({"batch": "r2_b01", "items": batch}, ensure_ascii=False,
                                                          indent=1, sort_keys=True) + "\n")
    print(f"round 2: {len(add)} items", Counter(it["class"] for it in add))


def sample():
    if any((C / "votes").glob("*.json")):
        sys.exit("votes exist for this sample; it is fixed (use sample2 for members added later)")
    rows = [r for r in csv.DictReader(gzip.open(ROOT / "results" / "fedcons" / "findings.csv.gz", "rt", encoding="utf-8"))
            if r["ctx"] == "body" and r["class"] not in NOT_JUDGED]
    rows.sort(key=lambda r: (r["class"], r["actid"], r["lang"], r["key"], r["from_or_value"], r["to"]))
    groups = defaultdict(list)
    for r in rows:
        groups[r["class"]].append(r)
    rng = random.Random(SEED)
    chosen = {}
    for k in sorted(groups):
        g = groups[k]
        chosen[k] = g if len(g) <= PER_CLASS else sorted(rng.sample(g, PER_CLASS), key=g.index)
    man = manifest()
    items = [make_item(r, k, len(groups[k]), i + 1, man) for i, (k, r) in
             enumerate((k, r) for k in sorted(chosen) for r in chosen[k])]
    C.mkdir(parents=True, exist_ok=True)
    (C / "batches").mkdir(exist_ok=True)
    for old in (C / "batches").glob("b*.json"):
        old.unlink()
    (C / "sample.json").write_text(json.dumps({"seed": SEED, "populations": {k: len(v) for k, v in sorted(groups.items())},
                                               "items": items}, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    for b in range(0, len(items), BATCH):
        name = f"b{b // BATCH + 1:02d}"
        batch = [{k: v for k, v in it.items() if k not in ("council_class", "population")} for it in items[b:b + BATCH]]
        (C / "batches" / f"{name}.json").write_text(json.dumps({"batch": name, "items": batch}, ensure_ascii=False,
                                                               indent=1, sort_keys=True) + "\n")
    print({k: (len(groups[k]), len(chosen[k])) for k in sorted(groups)}, "items", len(items),
          "batches", (len(items) + BATCH - 1) // BATCH)


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    a = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round(max(0.0, 100 * (c - a) / d), 1) + 0.0, round(min(100.0, 100 * (c + a) / d), 1) + 0.0)


def tally():
    s = json.loads((C / "sample.json").read_text())
    items = {it["item"]: it for it in s["items"]}
    votes, models = defaultdict(dict), {}
    for f in sorted(glob.glob(str(C / "votes" / "*__*.json"))):
        batch, seat = Path(f).stem.split("__")
        d = json.loads(Path(f).read_text())
        models[seat] = d.get("model")
        for v in d["votes"]:
            votes[int(v["item"])][seat] = v["vote"]
    # only items still in their class count (a rule fixed after the vote removes an item; as tools/council_tally.py)
    cur = Counter()
    for r in csv.DictReader(gzip.open(ROOT / "results" / "fedcons" / "findings.csv.gz", "rt", encoding="utf-8")):
        if r["ctx"] == "body":
            cur[(r["actid"], r["lang"], r["class"], r["key"], r["from_or_value"], r["to"])] += 1
    pop = Counter(k[2] for k in cur.elements())
    dropped = [i for i, it in items.items()
               if (it["actid"], it["lang"], it["class"], it["key"], it["from_or_value"], it["to"]) not in cur]
    judged_keys = {(it["actid"], it["lang"], it["class"], it["key"], it["from_or_value"], it["to"]) for it in items.values()}
    unjudged = sorted(k for k in cur if k not in judged_keys and k[2] not in NOT_JUDGED)
    per, detail, incomplete = defaultdict(Counter), [], []
    for i, it in sorted(items.items()):
        if i in dropped:
            continue
        vs = votes.get(i, {})
        if len(vs) < 3:
            incomplete.append(i)
        c = Counter(vs.values())
        top, n = (c.most_common(1)[0] if c else (None, 0))
        maj = top if n >= 2 else "split"
        per[it["council_class"]][maj] += 1
        detail.append({"item": i, "actid": it["actid"], "sr": it["sr"], "lang": it["lang"], "key": it["key"],
                       "from_or_value": it["from_or_value"], "to": it["to"], "class": it["class"], "votes": vs,
                       "majority": maj})
    out = {"method": "three blind seats, majority; Wilson 95 %; threshold 90 %", "seed": s["seed"], "models": models,
           "incomplete_items": incomplete, "dropped_items_rule_changed": sorted(dropped),
           "current_members_not_judged": [list(k) for k in unjudged], "classes": {}, "items": detail}
    for k, c in sorted(per.items()):
        judged = sum(c.values())
        real = c.get("real", 0)
        lo, hi = wilson(real, judged)
        prec = round(100 * real / judged, 1) if judged else None
        out["classes"][k] = {"population": pop[k], "population_at_sampling": s["populations"][k], "judged": judged, "votes": dict(sorted(c.items())),
                             "precision": prec, "wilson_low": lo, "wilson_high": hi,
                             "published_as": "findings" if prec is not None and prec >= THRESHOLD else "unverified candidates"}
    (C / "precision.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    for k, v in out["classes"].items():
        print(f"{k:24} {v['judged']:3} {v['votes']} {v['precision']} [{v['wilson_low']}-{v['wilson_high']}] {v['published_as']}")
    if incomplete:
        print("incomplete items:", incomplete[:20])
    print("dropped (rule changed after the vote):", len(dropped), "; current members not judged:", unjudged)


if __name__ == "__main__":
    {"sample": sample, "sample2": sample2, "tally": tally}[sys.argv[1]]()
