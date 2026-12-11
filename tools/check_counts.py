#!/usr/bin/env python3
"""Check that results/counts.json agrees with the claims the Lean kernel proved.

  python3 -I tools/check_counts.py [--root DIR] [--results DIR]

Reads every theorem in ChLaw/C/*.lean and ChLaw/Index.lean (the statements, not the proofs: the
kernel has already confirmed them when the build passed), recounts the faults and link statuses
from the right-hand sides, and compares them with results/counts.json and with the two CSV files
results/faults_structure.csv.gz and results/links.csv.gz. Exits 1 on any disagreement.

Layout of results/counts.json that is checked (docs/SPEC.md section 3 names the contents, not the
keys). Only the keys below are read; tools/render_readme.py reads the same paths:
  acts.checked                              number of cross_ok claims (one per check module)
  lean.theorems / lean.cross_theorems / lean.link_theorems
  classes.<missing|repealed_live>.total     all contexts
  classes.<...>.body                        ctx 0 only (the headline)
  classes.<...>.by_ctx.<ctx name>           body, preamble, transitional_final, amending, annex
  classes.<...>.by_pair.<src>-<dst>         the six ordered pairs
  links.<0|1|2|3>                           tagged footnote links per status
The layout is written against the generator's contract in docs/SPEC.md; tools/generate.py must
emit these keys. If it cannot, change the paths here and in tools/README.template.md together.
"""
import argparse, collections, csv, glob, gzip, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from leanlit import LexError, lex, parse_value  # noqa: E402

ROOT = os.path.dirname(HERE)
CTX_NAMES = {0: "body", 1: "preamble", 2: "transitional_final", 3: "amending", 4: "annex"}
PAIRS = [("de", "fr"), ("fr", "de"), ("de", "it"), ("it", "de"), ("fr", "it"), ("it", "fr")]
CLASSES = ("missing", "repealed_live")          # counts.json keys and CSV classes; claims say "repealed"
# counts.json paths (see the layout note in the module docstring). Change these, not the checks.
PATH_ACTS_CHECKED = "acts.checked"
PATH_THEOREMS = "lean.theorems"
PATH_CROSS_THEOREMS = "lean.cross_theorems"
PATH_LINK_THEOREMS = "lean.link_theorems"
PATH_CLASS_TOTAL = "classes.{cls}.total"
PATH_CLASS_BODY = "classes.{cls}.body"
PATH_CLASS_BY_CTX = "classes.{cls}.by_ctx.{ctx}"
PATH_CLASS_BY_PAIR = "classes.{cls}.by_pair.{pair}"
PATH_LINKS = "links.{status}"
THEOREM = re.compile(r"^theorem (\w+) :(.*?) := by decide \+kernel$", re.M | re.S)


def ctx_name(v):
    """CSV and claims may carry the ctx number or its name."""
    return CTX_NAMES[int(v)] if str(v).isdigit() else str(v)


def dotted(d, path):
    for part in path.split("."):
        d = d[part]
    return d


def read_claims(root, bad):
    """Return (cross claims, link claims, theorem count). A cross claim is (mod, diffs);
    a link claim is (mod, lang, [(status, site, id)], n3)."""
    files = sorted(glob.glob(os.path.join(root, "ChLaw", "C", "*.lean")))
    index = os.path.join(root, "ChLaw", "Index.lean")
    if not files:
        sys.exit(f"no check modules under {os.path.join(root, 'ChLaw', 'C')}")
    if not os.path.exists(index):
        sys.exit(f"missing {index}")
    cross, links, theorems = [], [], 0
    seen_cross = collections.Counter()
    for path in files + [index]:
        rel = os.path.relpath(path, root)
        mod = os.path.splitext(os.path.basename(path))[0]
        text = open(path, encoding="utf-8").read()
        for m in THEOREM.finditer(text):
            theorems += 1
            name, stmt = m.group(1), m.group(2)
            try:
                toks = list(lex(stmt))
                eq = [i for i, t in enumerate(toks) if t[0] == "sym" and t[1] == "="]
                if len(eq) != 1:
                    raise ValueError("statement needs exactly one `=`")
                lhs, rhs = toks[:eq[0]], toks[eq[0] + 1:]
                head = lhs[0][1]
                refs = [t[1] for t in lhs if t[0] == "id"]
                value, end = parse_value(rhs)
                if end != len(rhs):
                    raise ValueError("unexpected tokens after the claimed value")
                if head == "cross":
                    if refs != ["cross", f"D.{mod}.de", f"D.{mod}.fr", f"D.{mod}.it"]:
                        raise ValueError(f"cross refers to {refs[1:]}, expected the three languages of {mod}")
                    if not (isinstance(value, tuple) and value[0] == "some"):
                        raise ValueError("cross claim is not `some [...]`")
                    diffs = []
                    for d in value[1]:
                        if not (isinstance(d, tuple) and d[0] == "anon" and len(d[1]) == 4):
                            raise ValueError("a Diff is not ⟨src, dst, missing, repealed⟩")
                        src, dst, miss, rep = d[1]
                        diffs.append((src, dst, _pairs(miss), _pairs(rep)))
                    if [(s, d) for s, d, _, _ in diffs] != PAIRS:
                        raise ValueError("cross claim does not list the six ordered pairs in the fixed order")
                    cross.append((mod, diffs))
                    seen_cross[mod] += 1
                elif head == "linkReport":
                    lang = name[len("links_"):] if name.startswith("links_") else None
                    if lang not in ("de", "fr", "it") or refs != ["linkReport", "Index.ix", f"D.{mod}.links_{lang}"]:
                        raise ValueError(f"linkReport refers to {refs[1:]}, expected D.{mod}.links_<lang>")
                    if not (isinstance(value, tuple) and value[0] == "tuple" and len(value[1]) == 2):
                        raise ValueError("linkReport claim is not (list, count)")
                    rows, n3 = value[1]
                    entries = []
                    for r in rows:
                        if not (isinstance(r, tuple) and r[0] == "tuple" and len(r[1]) == 3):
                            raise ValueError("a link row is not (status, site, id)")
                        st, site, tid = r[1]
                        if st not in (0, 1, 2):
                            raise ValueError(f"link status {st} listed; only 0, 1, 2 are listed")
                        entries.append((st, site, tid))
                    links.append((mod, lang, entries, n3))
                elif head == "indexOk":
                    pass
                else:
                    raise ValueError(f"unrecognised theorem head `{head}`")
            except (LexError, ValueError, IndexError, TypeError) as e:
                bad.append(f"{rel}: theorem {name}: {e}")
    for mod, n in seen_cross.items():
        if n != 1:
            bad.append(f"ChLaw/C/{mod}.lean: {n} cross_ok claims (expected 1)")
    return cross, links, theorems


def _pairs(items):
    """A list of (ctx, eid) tuples as Python pairs."""
    out = []
    for it in items:
        if not (isinstance(it, tuple) and it[0] == "tuple" and len(it[1]) == 2):
            raise ValueError("a missing/repealed entry is not (ctx, eid)")
        out.append((it[1][0], it[1][1]))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=ROOT, help="repository root (default: this checkout)")
    ap.add_argument("--results", default=None, help="results directory (default: ROOT/results)")
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    res = os.path.abspath(args.results) if args.results else os.path.join(root, "results")
    bad = []
    counts_path = os.path.join(res, "counts.json")
    if not os.path.exists(counts_path):
        sys.exit(f"missing {counts_path}")
    c = json.load(open(counts_path, encoding="utf-8"))

    cross, links, theorems = read_claims(root, bad)

    # recount from the claims
    tot = {k: collections.Counter() for k in CLASSES}       # class -> ctx name -> n
    pair = {k: collections.Counter() for k in CLASSES}      # class -> "src-dst" -> n
    status = collections.Counter()                          # 0..3 -> n
    for mod, diffs in cross:
        for src, dst, miss, rep in diffs:
            for cls, lst in (("missing", miss), ("repealed_live", rep)):
                for ctx, _eid in lst:
                    tot[cls][ctx_name(ctx)] += 1
                    pair[cls][f"{src}-{dst}"] += 1
    for mod, lang, entries, n3 in links:
        for st, _site, _id in entries:
            status[str(st)] += 1
        status["3"] += n3

    def want(path, got):
        try:
            have = dotted(c, path)
        except (KeyError, TypeError):
            bad.append(f"counts.json has no `{path}`")
            return
        if have != got:
            bad.append(f"{path}: recounted {got}, counts.json says {have}")

    want(PATH_ACTS_CHECKED, len(cross))
    want(PATH_THEOREMS, theorems)
    want(PATH_CROSS_THEOREMS, len(cross))
    want(PATH_LINK_THEOREMS, len(links))
    for cls in CLASSES:
        want(PATH_CLASS_TOTAL.format(cls=cls), sum(tot[cls].values()))
        want(PATH_CLASS_BODY.format(cls=cls), tot[cls]["body"])
        for name in CTX_NAMES.values():
            want(PATH_CLASS_BY_CTX.format(cls=cls, ctx=name), tot[cls][name])
        for s, d in PAIRS:
            want(PATH_CLASS_BY_PAIR.format(cls=cls, pair=f"{s}-{d}"), pair[cls][f"{s}-{d}"])
    for s in ("0", "1", "2", "3"):
        want(PATH_LINKS.format(status=s), status[s])

    # the two CSV files must agree with the claims
    csv_rows = {}
    try:
        with gzip.open(os.path.join(res, "faults_structure.csv.gz"), "rt", encoding="utf-8", newline="") as f:
            fr = collections.Counter()
            for r in csv.DictReader(f):
                cls = r["class"]
                fr[(cls, ctx_name(r["ctx"]))] += 1
                fr[(cls, f"{r['src']}-{r['dst']}", "pair")] += 1
            csv_rows["faults"] = fr
        with gzip.open(os.path.join(res, "links.csv.gz"), "rt", encoding="utf-8", newline="") as f:
            lr = collections.Counter(r["status"] for r in csv.DictReader(f))
            csv_rows["links"] = lr
    except FileNotFoundError as e:
        sys.exit(f"missing results file: {e.filename}")
    for cls in CLASSES:
        for name in CTX_NAMES.values():
            if csv_rows["faults"][(cls, name)] != tot[cls][name]:
                bad.append(f"faults_structure.csv.gz: {cls} ctx {name} has {csv_rows['faults'][(cls, name)]} rows, claims say {tot[cls][name]}")
        for s, d in PAIRS:
            if csv_rows["faults"][(cls, f"{s}-{d}", "pair")] != pair[cls][f"{s}-{d}"]:
                bad.append(f"faults_structure.csv.gz: {cls} {s}-{d} rows disagree with the claims")
    for s in ("0", "1", "2", "3"):
        if csv_rows["links"][s] != status[s]:
            bad.append(f"links.csv.gz: status {s} has {csv_rows['links'][s]} rows, claims say {status[s]}")

    if bad:
        print("counts.json disagrees with the proved claims or the CSV files:")
        print("\n".join("  " + b for b in bad[:60]))
        print(f"{len(bad)} problem(s)")
        sys.exit(1)
    print(f"ok: counts.json agrees with {len(cross):,} cross claims, {len(links):,} link claims "
          f"({theorems:,} theorems), and with the CSV files: missing {sum(tot['missing'].values()):,}, "
          f"repealed_live {sum(tot['repealed_live'].values()):,}, links by status "
          f"{', '.join(str(status[s]) for s in ('0', '1', '2', '3'))}")


if __name__ == "__main__":
    main()
