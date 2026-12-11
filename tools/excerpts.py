#!/usr/bin/env python3
"""Excerpts of a fault in all three languages, for review and council sampling.

  python3 -I tools/excerpts.py sample --class missing --n 60 --seed 20261210 --out council/precision/<name>.json
  python3 -I tools/excerpts.py show <actid> <eid>

For each item: the enclosing article (or the node's top-level container if not inside an
article) in de, fr and it, with structural eIds marked `{eid}` inline and footnotes shortened to
`[FN: first 60 chars]`. Headline faults only (ctx body, no dup_conflict, no generated id), unless
--all-classes. The sample is drawn with random.Random(seed).sample over the rows sorted by
(actid, src, dst, eid).
"""
import argparse, csv, gzip, json, os, random, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGS = ("de", "fr", "it")

def manifest():
    m = {}
    for line in open(os.path.join(ROOT, ".cache", "manifest.jsonl")):
        x = json.loads(line)
        m[(x["abs"].split("fedlex.data.admin.ch/")[-1].replace("/", "_"), x["lang"])] = os.path.join(ROOT, x["path"])
    return m

def anchor(eid):
    """The node's parent (so siblings are visible), or the node itself at top level."""
    segs = eid.split("/")
    return "/".join(segs[:-1]) or eid

def excerpt(path, eid, limit):
    s = open(path, encoding="utf-8").read()
    i = s.find('eId="%s"' % anchor(eid))
    if i < 0:
        # fall back to the node itself, then its parent
        for e in (eid, "/".join(eid.split("/")[:-1])):
            i = s.find('eId="%s"' % e) if e else -1
            if i >= 0: break
    if i < 0:
        return "(anchor %s not found in this language)" % anchor(eid)
    j = s.rfind("<", 0, i)
    seg = s[j: j + 12000]
    seg = re.sub(r"<authorialNote.*?</authorialNote>",
                 lambda m: "[FN: " + re.sub(r"<[^>]+>", "", m.group(0))[:60].strip() + "]", seg, flags=re.S)
    seg = re.sub(r'<[^>]+\beId="([^"]+)"[^>]*>', r" {\1} ", seg)
    seg = re.sub(r"<[^>]+>", "", seg)
    seg = re.sub(r"\s+", " ", seg).strip()
    # stop at the next article
    k = seg.find(" {art_", len(anchor(eid)) + 4)
    nxt = [m.start() for m in re.finditer(r" \{art_[^}/]+\} ", seg)]
    nxt = [p for p in nxt if p > 0]
    if nxt: seg = seg[: nxt[0]]
    return seg[:limit]

def siblings(actid, eid):
    """Per language: the eIds (last segment; a dagger marks a repealed stub) of the children of
    the fault's parent, from the parser output."""
    par = eid.rsplit("/", 1)[0] if "/" in eid else ""
    out = {}
    for l in LANGS:
        j = json.load(open(os.path.join(ROOT, ".cache", "parsed", actid, l + ".json")))
        if par:
            sib = [n["eid"].split("/")[-1] + ("" if n["live"] else "†") for n in j["nodes"]
                   if n["eid"].rsplit("/", 1)[0] == par and "/" in n["eid"]]
        else:
            sib = ["(top level: %d nodes; %s %s)" % (len(j["nodes"]), eid, "present" if any(n["eid"] == eid for n in j["nodes"]) else "absent")]
        out[l] = " ".join(sib[:40]) + (" ..." if len(sib) > 40 else "")
    return out

def rows():
    return list(csv.DictReader(gzip.open(os.path.join(ROOT, "results", "faults_structure.csv.gz"), "rt")))

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")
    a = sub.add_parser("sample"); a.add_argument("--class", dest="cls", required=True)
    a.add_argument("--n", type=int, default=60); a.add_argument("--seed", type=int, default=20261210)
    a.add_argument("--out", required=True); a.add_argument("--limit", type=int, default=900)
    b = sub.add_parser("show"); b.add_argument("actid"); b.add_argument("eid"); b.add_argument("--limit", type=int, default=900)
    args = ap.parse_args()
    m = manifest()
    if args.cmd == "show":
        for l in LANGS:
            print(l, ":", excerpt(m[(args.actid, l)], args.eid, args.limit)); print()
        return
    rs = [r for r in rows() if r["class"] == args.cls and r["ctx"] == "body"
          and r["dup_conflict"] == "0" and r.get("generated_id", "0") == "0"]
    rs.sort(key=lambda r: (r["actid"], r["src"], r["dst"], r["eid"]))
    pick = rs if len(rs) <= args.n else random.Random(args.seed).sample(rs, args.n)
    items = []
    for k, r in enumerate(pick, 1):
        items.append({"item": k, "actid": r["actid"], "sr": r["sr"], "class": r["class"], "src": r["src"],
                      "dst": r["dst"], "eid": r["eid"], "kind": r["kind"], "des": r["des"], "link": r["fedlex_link"],
                      "siblings_under_parent": siblings(r["actid"], r["eid"]),
                      "excerpts": {l: excerpt(m[(r["actid"], l)], r["eid"], args.limit) for l in LANGS}})
    os.makedirs(os.path.dirname(os.path.join(ROOT, args.out)), exist_ok=True)
    json.dump({"class": args.cls, "population": len(rs), "n": len(items), "seed": args.seed,
               "rule": "random.Random(seed).sample over headline rows sorted by (actid, src, dst, eid)",
               "items": items}, open(os.path.join(ROOT, args.out), "w"), ensure_ascii=False, indent=1, sort_keys=True)
    print("population %d, sampled %d -> %s" % (len(rs), len(items), args.out))

if __name__ == "__main__":
    main()
