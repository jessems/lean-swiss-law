#!/usr/bin/env python3
"""Tally council precision votes (majority of three blind seats; splits adjudicated by the
orchestrator in council/precision/adjudication.json) and write council/precision/precision.json,
which tools/generate.py copies into results/counts.json.

  python3 -I tools/council_tally.py
"""
import collections, csv, glob, gzip, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "council", "precision")
CLASSES = {"missing": ("missing", "tierA_missing_sample.json"),
           "missing_r2": ("missing", "tierA_missing_sample_r2.json"),  # second, independent round
           "stub_vs_text": ("repealed_live", "tierA_stub_vs_text_sample.json"),
           # Tier B: one batch of the first 30 items of each sample (batches/tierb_*_b1.json)
           "tierb_figures": ("tierb_figures", "batches/tierb_figures_b1.json"),
           "tierb_refs": ("tierb_refs_de", "batches/tierb_refs_b1.json")}
TIERB_POP = {"tierb_figures": ("results/tierb_figures_summary.json", None),
             "tierb_refs": ("results/tierb_refs_summary.json", "de")}
THRESHOLD = 90.0
VOTES = ("real", "artefact", "legit", "cannot")

def main():
    adj = {}
    ap = os.path.join(P, "adjudication.json")
    if os.path.exists(ap):
        adj = json.load(open(ap))
    cur = set()
    for r in csv.DictReader(gzip.open(os.path.join(ROOT, "results", "faults_structure.csv.gz"), "rt")):
        if r["ctx"] == "body" and r["dup_conflict"] == "0" and r.get("generated_id", "0") == "0":
            cur.add((r["class"], r["actid"], r["src"], r["dst"], r["eid"]))
    out, report = [], {}
    for prefix, (cls, sample) in sorted(CLASSES.items()):
        s = json.load(open(os.path.join(P, sample)))
        offset = {}
        per_item = collections.defaultdict(dict)
        seats = set()
        for f in sorted(glob.glob(os.path.join(P, "votes", prefix + "_b*__*.json"))):
            name = os.path.basename(f)[:-5]
            batch, seat = name.split("__")
            b = int(batch.rsplit("_b", 1)[1])
            j = json.load(open(f))
            seats.add(seat)
            for v in j["votes"]:
                size = 30 if prefix.startswith("missing") else 20
                item = (b - 1) * size + int(v["item"]) if int(v["item"]) <= size and b > 1 else int(v["item"])
                per_item[item][seat] = v["vote"]
        if prefix.startswith("tierb"):
            live_items = [it["item"] for it in s["items"]]
        else:
            live_items = [it["item"] for it in s["items"]
                          if (cls, it["actid"], it["src"], it["dst"], it["eid"]) in cur]
        dropped = [it["item"] for it in s["items"] if it["item"] not in set(live_items)]
        n = len(live_items)
        final, splits, missing_votes = {}, [], []
        for i in live_items:
            vs = per_item.get(i, {})
            if len(vs) < 3:
                missing_votes.append(i)
            c = collections.Counter(vs.values())
            top, k = (c.most_common(1)[0] if c else (None, 0))
            key = "%s:%d" % (prefix, i)
            if key in adj:
                final[i] = adj[key]["vote"]
                if k < 2:
                    splits.append(i)
            elif k >= 2:
                final[i] = top
            else:
                splits.append(i)
                final[i] = "cannot"
        cnt = collections.Counter(final.values())
        pct = round(100.0 * cnt["real"] / n, 1) if n else 0.0
        status = "faults" if pct >= THRESHOLD and len(seats) >= 3 and not missing_votes else "unverified"
        entry = {"class": cls, "n": n, "real": cnt["real"], "artefact": cnt["artefact"], "legit": cnt["legit"],
                 "cannot": cnt["cannot"], "pct": pct, "status": status, "population": s.get("population"),
                 "seed": s.get("seed"), "seats": sorted(seats)}
        out.append(entry)
        if prefix.startswith("tierb"):
            f, lang = TIERB_POP[prefix]
            j = json.load(open(os.path.join(ROOT, f)))
            if lang:
                bc = j["languages"][lang]["headline_eligible_body"]
                entry["population_now"] = bc["target_missing"] + bc["target_repealed"]
            else:
                entry["population_now"] = sum(j["by_class"].values())
            entry["population"] = entry["population_now"]
            entry["seed"] = {"tierb_figures": 20261210, "tierb_refs": 42}[prefix]  # first 30 items of the sample file
        else:
            entry["population_now"] = sum(1 for c in cur if c[0] == cls)
        if prefix.startswith("missing"):
            entry["round"] = 2 if prefix.endswith("_r2") else 1
        # Wilson 95% interval for the share of `real`
        import math
        z, ph = 1.96, (cnt["real"] / n if n else 0.0)
        den = 1 + z * z / n if n else 1
        mid = (ph + z * z / (2 * n)) / den if n else 0.0
        half = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den if n else 0.0
        entry["ci95"] = [round(100 * max(0.0, mid - half), 1), round(100 * min(1.0, mid + half), 1)]
        report[prefix] = {"entry": entry, "splits": splits, "items_without_three_votes": missing_votes,
                          "items_no_longer_in_population": dropped,
                          "per_seat": {st: dict(collections.Counter(per_item[i].get(st) for i in live_items))
                                       for st in sorted(seats)}}
    json.dump({"precision": out}, open(os.path.join(P, "precision.json"), "w"), indent=1, sort_keys=True)
    json.dump(report, open(os.path.join(P, "tally_report.json"), "w"), indent=1, sort_keys=True)
    print(json.dumps(report, indent=1, sort_keys=True))

if __name__ == "__main__":
    main()
