#!/usr/bin/env python3
"""Check that results/counts_cantons.json and results/cantons/ agree with the claims the Lean kernel proved.

  python3 -I tools/check_counts_cantons.py [--root DIR]

Reads every `theorem cross_ok` in ChLaw/Cantons/C/*.lean (the statements, not the proofs: the kernel has already
confirmed them when the build passed) and recomputes, independently of tools/counts_cantons.py:
  * the claims against results/cantons/findings.csv.gz: the same multiset of (actid, src, dst, class, eid, ctx), the
    languages and the pair order of every claim (crossL pairs i < j in list order, both directions), and the group
    column against the rules that can be re-derived from the row itself (act_pdf, dup_conflict, ctx_<name>,
    candidate needs body + designation + html + no dup_conflict);
  * the node counts of results/cantons/provisions.csv against the Node literals of ChLaw/Cantons/D (nodes present in
    all languages, and those with ctx body in all of them; the designation subset can only be bounded);
  * every number of results/counts_cantons.json (acts by class, compared acts, findings per class x group x pair and
    per class x ctx, compared provisions, theorem counts, and, if results/cantons/corroboration.csv exists, the split
    of the candidates and the headline).
Exits 1 on any disagreement.
"""
import argparse, collections, csv, glob, gzip, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from leanlit import LexError, anon_literals, classify, lex, parse_value  # noqa: E402

ROOT = os.path.dirname(HERE)
CTX_NAMES = {0: "body", 1: "preamble", 2: "transitional_final", 3: "amending", 4: "annex"}
CLASSES = ("missing", "repealed_live")
FINDING_COLS = ["actid", "canton", "number", "src", "dst", "class", "eid", "kind", "des", "ctx", "id_kind",
                "act_class", "version", "url_src", "url_dst", "group"]
GROUPS = {"act_pdf", "dup_conflict", "ctx_preamble", "ctx_transitional_final", "ctx_amending", "ctx_annex",
          "range_or_positional", "candidate"}
THEOREM = re.compile(r"^theorem (\w+) :(.*?) := by decide \+kernel$", re.M | re.S)
DEF = re.compile(r"^(?:noncomputable\s+)?def\s+(\w+)", re.M)


def read_csv(path, gz=False):
    with (gzip.open if gz else open)(path, "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def parse_claim(mod, stmt):
    """(langs, [(src, dst, [(ctx, eid)], [(ctx, eid)])]) of `crossL [langs] [D.mod.l, ...] = some [...]`."""
    toks = list(lex(stmt))
    eq = [i for i, t in enumerate(toks) if t[0] == "sym" and t[1] == "="]
    if len(eq) != 1:
        raise ValueError("statement needs exactly one `=`")
    lhs, rhs = toks[:eq[0]], toks[eq[0] + 1:]
    if not lhs or lhs[0][:2] != ("id", "crossL"):
        raise ValueError("statement is not about crossL")
    groups, cur = [], None
    for k, v, _ in lhs[1:]:
        if k == "sym" and v == "[":
            cur = []
        elif k == "sym" and v == "]":
            groups.append(cur)
            cur = None
        elif k == "sym" and v == ",":
            pass
        elif cur is not None and k in ("str", "id"):
            cur.append(v)
        else:
            raise ValueError(f"unexpected token {v!r} on the left side")
    if len(groups) != 2:
        raise ValueError("crossL needs a language list and an act list")
    langs, refs = groups
    if refs != [f"D.{mod}.{l}" for l in langs]:
        raise ValueError(f"acts {refs} are not the languages {langs} of {mod}")
    value, end = parse_value(rhs)
    if end != len(rhs) or not (isinstance(value, tuple) and value[0] == "some"):
        raise ValueError("claim is not `some [...]`")
    diffs = []
    for d in value[1]:
        if not (isinstance(d, tuple) and d[0] == "anon" and len(d[1]) == 4):
            raise ValueError("a Diff is not ⟨src, dst, missing, repealed⟩")
        src, dst, miss, rep = d[1]
        diffs.append((src, dst, pairs(miss), pairs(rep)))
    return langs, diffs


def pairs(items):
    out = []
    for it in items:
        if not (isinstance(it, tuple) and it[0] == "tuple" and len(it[1]) == 2):
            raise ValueError("a missing/repealed entry is not (ctx, eid)")
        out.append((it[1][0], it[1][1]))
    return out


def expected_pairs(langs):
    return [p for i in range(len(langs)) for j in range(i + 1, len(langs))
            for p in ((langs[i], langs[j]), (langs[j], langs[i]))]


def def_spans(src):
    starts = [(m.start(), m.group(1)) for m in DEF.finditer(src)]
    return [(pos, starts[k + 1][0] if k + 1 < len(starts) else len(src), name) for k, (pos, name) in enumerate(starts)]


def data_nodes(path):
    """{lang: {eid: ctx}} from the Node literals of a data module (def names `<lang>_nodes...`)."""
    src = open(path, encoding="utf-8").read()
    spans = def_spans(src)
    out = collections.defaultdict(dict)
    for pos, fields in anon_literals(src):
        shape, values = classify(fields)
        if shape != "node":
            continue
        name = next((n for a, b, n in spans if a <= pos < b), "")
        m = re.match(r"([a-z]+)_nodes", name)
        if not m:
            raise ValueError(f"Node literal outside a `<lang>_nodes` def in {os.path.basename(path)}")
        out[m.group(1)][values[1][1]] = values[6][1]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=ROOT, help="repository root (default: this checkout)")
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    res = os.path.join(root, "results", "cantons")
    bad = []
    files = sorted(glob.glob(os.path.join(root, "ChLaw", "Cantons", "C", "*.lean")))
    if not files:
        sys.exit(f"no cantonal check modules under {os.path.join(root, 'ChLaw', 'Cantons', 'C')}")
    for need in ("acts.csv", "findings.csv.gz", "provisions.csv", "theorems.csv.gz"):
        if not os.path.exists(os.path.join(res, need)):
            sys.exit(f"missing results/cantons/{need}")
    if not os.path.exists(os.path.join(root, "results", "counts_cantons.json")):
        sys.exit("missing results/counts_cantons.json")
    cj = json.load(open(os.path.join(root, "results", "counts_cantons.json"), encoding="utf-8"))
    acts = read_csv(os.path.join(res, "acts.csv"))
    findings = read_csv(os.path.join(res, "findings.csv.gz"), gz=True)
    provs = read_csv(os.path.join(res, "provisions.csv"))
    thm_rows = read_csv(os.path.join(res, "theorems.csv.gz"), gz=True)
    act_by_mod = {r["module"]: r for r in acts if r["module"]}

    # ---- claims
    claims, n_theorems = {}, 0
    for path in files:
        mod = os.path.splitext(os.path.basename(path))[0]
        text = open(path, encoding="utf-8").read()
        found = THEOREM.findall(text)
        n_theorems += len(found)
        if [n for n, _ in found] != ["cross_ok"]:
            bad.append(f"ChLaw/Cantons/C/{mod}.lean: expected exactly one `theorem cross_ok`, found {[n for n, _ in found]}")
            continue
        try:
            langs, diffs = parse_claim(mod, found[0][1])
        except (LexError, ValueError, IndexError, TypeError) as e:
            bad.append(f"ChLaw/Cantons/C/{mod}.lean: {e}")
            continue
        if [(s, d) for s, d, _, _ in diffs] != expected_pairs(langs):
            bad.append(f"ChLaw/Cantons/C/{mod}.lean: pairs {[(s, d) for s, d, _, _ in diffs]} are not the crossL pairs of {langs}")
        a = act_by_mod.get(mod)
        if a is None:
            bad.append(f"ChLaw/Cantons/C/{mod}.lean: module is not in acts.csv")
            continue
        if a["status"] != "checked":
            bad.append(f"{mod}: acts.csv status {a['status']!r} but a check module exists")
        if langs != a["langs"].split("+"):
            bad.append(f"{mod}: claim languages {langs} differ from acts.csv {a['langs']}")
        claims[mod] = (a, langs, diffs)
    for r in acts:
        if r["status"] == "checked" and r["module"] not in claims:
            bad.append(f"acts.csv: {r['actid']} is checked but has no (valid) cross_ok claim")

    claim_rows = collections.Counter()
    ctx_by_class = {ct: collections.Counter() for ct in {a["canton"] for a, _, _ in claims.values()}}
    for mod, (a, langs, diffs) in claims.items():
        for src, dst, miss, rep in diffs:
            for cls, lst in (("missing", miss), ("repealed_live", rep)):
                for ctx, eid in lst:
                    claim_rows[(a["actid"], src, dst, cls, eid, CTX_NAMES[ctx])] += 1
                    ctx_by_class[a["canton"]][(cls, CTX_NAMES[ctx])] += 1

    # ---- findings.csv.gz against the claims
    with gzip.open(os.path.join(res, "findings.csv.gz"), "rt", encoding="utf-8", newline="") as f:
        if next(csv.reader(f)) != FINDING_COLS:
            bad.append("findings.csv.gz: columns differ from the frozen list (spec 4.1)")
    row_counter = collections.Counter((r["actid"], r["src"], r["dst"], r["class"], r["eid"], r["ctx"]) for r in findings)
    for k in sorted(set(claim_rows) | set(row_counter)):
        if claim_rows[k] != row_counter[k]:
            bad.append(f"findings.csv.gz vs claims: {k}: claims {claim_rows[k]}, rows {row_counter[k]}")
            if len(bad) > 40:
                break
    for r in findings:
        g, ctx = r["group"], r["ctx"]
        if g not in GROUPS:
            bad.append(f"findings.csv.gz: unknown group {g!r} ({r['actid']} {r['eid']})")
        elif (g == "act_pdf") != (r["act_class"] == "pdf"):
            bad.append(f"findings.csv.gz: group {g} with act_class {r['act_class']} ({r['actid']} {r['eid']})")
        elif g.startswith("ctx_") and g != "ctx_" + ctx:
            bad.append(f"findings.csv.gz: group {g} with ctx {ctx} ({r['actid']} {r['eid']})")
        elif g == "candidate" and (ctx != "body" or r["id_kind"] != "designation" or r["act_class"] != "html"):
            bad.append(f"findings.csv.gz: candidate that is not body/designation/html ({r['actid']} {r['eid']})")
        elif ctx != "body" and g not in ("act_pdf", "dup_conflict", "ctx_" + ctx):
            bad.append(f"findings.csv.gz: non-body finding in group {g} ({r['actid']} {r['eid']})")
        elif r["canton"] != r["actid"].split("/", 1)[0].upper():
            bad.append(f"findings.csv.gz: canton {r['canton']} for {r['actid']}")
    dup_act = {r["actid"] for r in acts if r["dup_conflict"] == "1"}
    for r in findings:
        if (r["group"] == "dup_conflict") != (r["actid"] in dup_act and r["act_class"] == "html"):
            bad.append(f"findings.csv.gz: dup_conflict group disagrees with acts.csv ({r['actid']} {r['eid']})")
            break

    # ---- provisions.csv against the data modules
    n_nodes = 0
    for mod, (a, langs, _) in sorted(claims.items()):
        p = [r for r in provs if r["actid"] == a["actid"]]
        if len(p) != 1:
            bad.append(f"provisions.csv: {len(p)} rows for {a['actid']}")
            continue
        p = p[0]
        try:
            nodes = data_nodes(os.path.join(root, "ChLaw", "Cantons", "D", mod + ".lean"))
        except (LexError, ValueError, OSError) as e:
            bad.append(f"ChLaw/Cantons/D/{mod}.lean: {e}")
            continue
        if sorted(nodes) != sorted(langs):
            bad.append(f"{mod}: data module languages {sorted(nodes)} differ from {sorted(langs)}")
            continue
        n_nodes += sum(len(v) for v in nodes.values())
        for l in langs:
            if str(len(nodes[l])) != a["nodes_" + l]:
                bad.append(f"{mod}: acts.csv says {a['nodes_' + l]} {l} nodes, data module has {len(nodes[l])}")
        common = set.intersection(*[set(nodes[l]) for l in langs])
        body = [e for e in common if all(nodes[l][e] == 0 for l in langs)]
        if (str(len(common)), str(len(body))) != (p["common_all"], p["common_body"]):
            bad.append(f"{mod}: provisions.csv says common {p['common_all']}/{p['common_body']}, data modules give "
                       f"{len(common)}/{len(body)}")
        if int(p["common_body_designation"]) > len(body):
            bad.append(f"{mod}: common_body_designation {p['common_body_designation']} exceeds common_body {len(body)}")
    if len(thm_rows) != len(claims) or n_theorems != len(claims):
        bad.append(f"theorem counts: {len(claims)} claims, {n_theorems} theorem declarations, {len(thm_rows)} theorems.csv rows")

    # ---- counts_cantons.json, recomputed here
    def want(path, got):
        d = cj
        try:
            for part in path.split("."):
                d = d[part]
        except (KeyError, TypeError):
            bad.append(f"counts_cantons.json has no `{path}`")
            return
        if d != got:
            bad.append(f"{path}: recounted {got}, counts_cantons.json says {d}")

    want("lean.theorems", n_theorems)
    want("lean.cross_theorems", len(claims))
    corr = None
    cpath = os.path.join(res, "corroboration.csv")
    if os.path.exists(cpath):
        crow = read_csv(cpath)
        sk = "second_status" if crow and "second_status" in crow[0] else "arfa_status"
        corr = {(r["actid"], r["src"], r["dst"], r["class"], r["eid"]): r[sk] for r in crow}
    for ct in sorted(cj.get("cantons", {})):
        A = [r for r in acts if r["canton"] == ct]
        pre = f"cantons.{ct}."
        by_class = collections.Counter(r["class"] for r in A)
        for cls in sorted(set(by_class) | set(cj["cantons"][ct]["acts"]["by_class"])):
            want(pre + f"acts.by_class.{cls}", by_class[cls])
        want(pre + "acts.total", len(A))
        want(pre + "acts.compared", sum(1 for m, (a, _, _) in claims.items() if a["canton"] == ct))
        want(pre + "acts.quarantined", sum(1 for r in A if r["status"] == "quarantined"))
        want(pre + "acts.dup_conflict", sum(1 for m, (a, _, _) in claims.items() if a["canton"] == ct and a["dup_conflict"] == "1"))
        comp = sum(int(r["common_body_designation"]) for r in provs if r["canton"] == ct and r["act_class"] == "html"
                   and r["dup_conflict"] == "0")
        want(pre + "provisions.compared", comp)
        F = [r for r in findings if r["canton"] == ct]
        want(pre + "findings.total", len(F))
        want(pre + "findings.total", sum(ctx_by_class.get(ct, collections.Counter()).values()))
        cgp = collections.Counter((r["class"], r["group"], r["src"] + "-" + r["dst"]) for r in F)
        for (cls, g, pr), n in sorted(cgp.items()):
            want(pre + f"findings.by_class_group_pair.{cls}.{g}.{pr}", n)
        tot_json = sum(v for c in cj["cantons"][ct]["findings"]["by_class_group_pair"].values()
                       for g in c.values() for v in g.values())
        if tot_json != len(F):
            bad.append(f"{pre}findings.by_class_group_pair sums to {tot_json}, claims/findings give {len(F)}")
        for (cls, ctx), n in sorted(ctx_by_class.get(ct, collections.Counter()).items()):
            want(pre + f"findings.by_class_ctx.{cls}.{ctx}", n)
        if corr is not None:
            cands = [r for r in F if r["group"] == "candidate"]
            st = collections.Counter(corr.get((r["actid"], r["src"], r["dst"], r["class"], r["eid"]), "no_row") for r in cands)
            for k in ("corroborated", "contradicted", "not_comparable", "no_row"):
                want(pre + f"corroboration.status.{k}", st[k])
            want(pre + "corroboration.headline.total", st["corroborated"])
            if comp:
                want(pre + "corroboration.headline.per_1000_compared_provisions", round(1000.0 * st["corroborated"] / comp, 4))
        elif cj["cantons"][ct].get("corroboration", {}).get("available"):
            bad.append(f"{pre}corroboration is marked available but results/cantons/corroboration.csv is missing")
    for ct in {a["canton"] for a, _, _ in claims.values()}:
        if ct not in cj.get("cantons", {}):
            bad.append(f"counts_cantons.json has no canton {ct}")

    if bad:
        print("counts_cantons.json / results/cantons disagree with the proved claims or the data modules:")
        print("\n".join("  " + b for b in bad[:60]))
        print(f"{len(bad)} problem(s)")
        sys.exit(1)
    nm = sum(n for k, n in claim_rows.items() if k[3] == "missing")
    print(f"ok: counts_cantons.json and results/cantons agree with {len(claims):,} cross claims ({n_theorems:,} theorems, "
          f"{sum(claim_rows.values()):,} listed entries: {nm:,} missing, {sum(claim_rows.values()) - nm:,} repealed_live; "
          f"{n_nodes:,} data nodes recounted)"
          + ("; corroboration.csv checked" if corr is not None else "; no corroboration.csv"))


if __name__ == "__main__":
    main()
