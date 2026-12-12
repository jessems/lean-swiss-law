#!/usr/bin/env python3
"""Federal numbering consistency and duplicate designations: sequences, findings, Lean modules.

    python3 -I tools/fedcons_build.py                 everything (needs .cache/fedcons from tools/fedcons_extract.py)
    python3 -I tools/fedcons_build.py --pilot ACTID.. print the sequences and findings of some acts (no files written)

Each language version of each act of the federal corpus is checked against itself (rules: docs/SPEC.md
section 8). From the elements of .cache/fedcons/<actid>/<lang>.json (every structural element, repeats
included, in document order) it builds:

  seqs   numbering sequences, each read by the kernel with a leading 0 (ChLaw.Consistency.checkAll):
           "<scope>|art"              article numbers in document order, consecutive repeats collapsed
           "<scope>|art <n>|let"      letter suffixes of the inserted articles <n>a, <n>b, ... (a=1)
           "<scope>|art <n><l>|lat"   Latin suffixes <n>bis, <n>ter, ... (bis=1), also after a letter
           "<eid>|para"               paragraph numbers of the paragraphs under one element (article)
           "<eid>|para <n>|lat"/"|let" paragraph suffixes (1bis, 2a)
           "<eid>|let" / "|num" / "|rom"  the labels of one list (letters, numbers, roman numerals)
           "<eid>|let <x>|lat", "<eid>|num <n>|lat"/"|let"  label suffixes (abis, 2bis, 1a)
         <scope> is the eId prefix of the article ("" = the act's main sequence) plus "@k" when the
         numbering restarts at a change of context (Art. 1 again in final provisions). A key gets
         "#k" for the k-th element with the same eId.
  des    designation groups: the articles of one scope, the paragraphs and the list items under one
         element; codes = canonical designations ("28a", "2bis", "c").
  eids   eId groups: key = eId prefix, codes = the last segment of every element under it.

Kept apart (not in any sequence, counted in summary.json): article designations that are not a plain
number (dotted "Art. 13.11a", unreadable): the whole scope; lists with bullets, [tab] placeholders,
dotted or mixed labels; quoted provisions inside another article (amendments). Generated identifiers
(lbl_tab, *_uN) are never designations; repeated generated eIds form their own class.

Outputs: ChLaw/FedConsistency/D/F<k>.lean, C/F<k>.lean, All.lean; results/fedcons/findings.csv.gz,
acts.csv, counts.json. Deterministic.
"""
import csv
import gzip
import io
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fedcons_desig as D  # noqa: E402
from generate import fedlex_link, is_generated_eid  # noqa: E402

SRC = ROOT / ".cache" / "fedcons"
LEAN = ROOT / "ChLaw" / "FedConsistency"
RES = ROOT / "results" / "fedcons"
LANGS = ("de", "fr", "it")
CHUNKS = 48
EID, KIND, DES, CTX, LIVE, PARENT, DUP, HEAD = range(8)
# The start of a heading that continues the designation (the <num> holds only part of it): a Latin
# suffix glued to the title ("novies" + "Confidentialité", SR 351.1 fr Art. 80dnovies), a letter
# before a range or a title ("Art. 66" + "a– 66e", "Art. 24" + "a, Durata"), a connector and a
# number ("Art. 697l" + "e Art. 697m", SR 220 it). Marginal enumerations ("b. auf Zifferblättern")
# are not continuations: a letter must be followed by a range connector or by ", " and a title.
_CONN = r"(?:[–\-−,]|à|a|e|et|und|bis)"
_NEXT = rf"(?:\s*{_CONN}\s*(?:Art\.?\s*)?\d+(?:[a-z]{{1,2}})?(?:{D.LAT})?(?![a-zà-ÿ]))"
HEAD_CONT = re.compile(rf"^(?:(?:{D.LAT})(?![a-z])|[a-z](?=\s*[–\-−]|\s*(?:à|a|e|et|und)\s*\d)|[a-z](?=,\s+[A-ZÀ-Ý]))?{_NEXT}*")


# ------------------------------------------------------------------ sequences of one file

def collapse(xs):
    out = []
    for x in xs:
        if not out or out[-1] != x:
            out.append(x)
    return out


def suffix_seqs(key, toks, out):
    """Letter and Latin suffix sequences of a list of (n, letter, latin) tokens, keyed under `key`."""
    lets, lats = defaultdict(list), defaultdict(list)
    for n, l, t in toks:
        if l:
            lets[n].append(l)
        if t:
            lats[(n, l)].append(t)
    for n in sorted(lets, key=lambda n: [x[0] for x in toks].index(n)):
        ls = lets[n]
        if 11 in ls and 10 not in ls:      # older acts skip j (266i, 266k): read in the j-less alphabet
            ls = [x - 1 if x > 10 else x for x in ls]
        out.append((f"{key} {n}|let", collapse(ls)))
    for (n, l) in sorted(lats, key=lambda nl: [(x[0], x[1]) for x in toks].index(nl)):
        out.append((f"{key} {n}{D.letters(l)}|lat", collapse(lats[(n, l)])))


def build(els):
    """(seqs, des_groups, eid_groups, meta) of one file. meta: per key, the context and eIds needed
    to report a finding; counters of what was kept apart."""
    n = len(els)
    kids = defaultdict(list)
    for i, e in enumerate(els):
        kids[e[PARENT]].append(i)
    in_article = [False] * n          # has an article ancestor (quoted provision of an amendment)
    for i, e in enumerate(els):
        p = e[PARENT]
        in_article[i] = p >= 0 and (els[p][KIND] == "article" or in_article[p])
    occ = Counter()
    okey = {}
    for i, e in enumerate(els):           # "#k" for the k-th element with the same eId
        occ[e[EID]] += 1
        okey[i] = e[EID] + (f"#{occ[e[EID]]}" if occ[e[EID]] > 1 else "")
    seqs, des, meta, kept = [], [], {}, Counter()

    # articles, per scope (eId prefix), restarting at a change of context
    arts = [i for i, e in enumerate(els) if e[KIND] == "article" and not in_article[i]]
    scopes = defaultdict(list)
    for i in arts:
        eid = els[i][EID]
        scopes[eid.rsplit("/", 1)[0] if "/" in eid else ""].append(i)
    for prefix in sorted(scopes, key=lambda p: scopes[p][0]):
        parsed = [(i, D.article(article_des(els[i]))) for i in scopes[prefix]]
        if any(t is None for _, t in parsed):
            kept["article_scope_unreadable"] += 1
            kept["articles_unreadable_scope"] += len(parsed)
            continue
        segs, cur, last, lastctx = [], [], None, None
        for i, toks in parsed:
            if cur and els[i][CTX] != lastctx and toks[0] <= last:   # Art. 1 again, not Art. 15a after 15
                segs.append(cur)
                cur = []
            cur.append((i, toks))
            last, lastctx = toks[-1], els[i][CTX]
        segs.append(cur)
        for k, seg in enumerate(segs):
            scope = prefix + (f"@{k + 1}" if k else "")
            key = f"{scope}|art"
            flat = [t for _, toks in seg for t in toks]
            seqs.append((key, collapse([t[0] for t in flat])))
            meta[key] = {"ctx": [els[i][CTX] for i, toks in seg for _ in toks], "eid": [els[i][EID] for i, toks in seg for _ in toks],
                         "pos": collapse_pos([t[0] for t in flat])}
            suffix_seqs(f"{scope}|art", flat, seqs)
            for (sk, _) in seqs:
                if sk.startswith(f"{scope}|art ") and sk not in meta:
                    nn = int(re.match(r".*\|art (\d+)", sk).group(1))
                    idx = [j for j, t in enumerate(flat) if t[0] == nn]
                    meta[sk] = {"ctx": [meta[key]["ctx"][j] for j in idx], "eid": [meta[key]["eid"][j] for j in idx]}
            des.append((key, [D.canon(t) for t in flat]))
            kept["articles_checked"] += len(seg)

    # paragraphs: per article (numbering runs across the article's subdivisions, SchKG Art. 219), else
    # per parent element; list items: per parent element
    art_of = [None] * n
    for i, e in enumerate(els):
        p = e[PARENT]
        art_of[i] = p if p >= 0 and els[p][KIND] == "article" else (art_of[p] if p >= 0 else None)
    pgroups = defaultdict(list)       # (owner, k) -> paragraphs; k counts restarts at 1 under another parent
    runs = {}
    for i, e in enumerate(els):
        if e[KIND] == "paragraph" and e[PARENT] >= 0:
            owner = art_of[i] if art_of[i] is not None else e[PARENT]
            if els[owner][KIND] == "article" and in_article[owner]:          # a quoted article
                continue
            k, last_parent = runs.get(owner, (0, None))
            if last_parent is not None and e[PARENT] != last_parent and D.paragraph(e[DES].strip()) and \
                    D.paragraph(e[DES].strip())[0][0] == 1:
                k += 1                 # a subdivision that restarts at 1 is its own sequence
            runs[owner] = (k, e[PARENT])
            pgroups[(owner, k)].append(i)
    for (p, k) in sorted(pgroups):
        paras = pgroups[(p, k)]
        pk, pctx = okey[p] + (f"~{k + 1}" if k else ""), els[p][CTX]
        ps, expect = [], 1
        for i in paras:
            t = D.paragraph(paragraph_des(els[i], expect))
            ps.append((i, t))
            if t:
                expect = t[-1][0] + 1
        if any(t is None for _, t in ps):
            kept["paragraph_group_unreadable"] += 1
        else:
            toks = [t for _, ts in ps for t in ts]
            if toks:
                key = f"{pk}|para"
                seqs.append((key, collapse([t[0] for t in toks])))
                meta[key] = {"ctx": [pctx], "eid": [els[p][EID]]}
                before = len(seqs)
                suffix_seqs(key, toks, seqs)
                for sk, _ in seqs[before:]:
                    meta[sk] = meta[key]
                des.append((key, [D.canon(t) for t in toks]))
                kept["paragraph_groups_checked"] += 1
                if len(toks) < len(ps):
                    kept["paragraph_groups_partly_unnumbered"] += 1

    for p in sorted(kids):
        ch = kids[p]
        pk = okey[p] if p >= 0 else ""
        pctx = els[p][CTX] if p >= 0 else "body"
        if p >= 0 and (in_article[p] and els[p][KIND] == "article"):
            continue                                   # quoted article inside an amendment
        for lk, items in lists_of(els, ch, pk):
            res = list_seqs(lk, [els[i][DES] for i in items])
            if res is None:
                kept["list_not_checkable"] += 1
            else:
                key, sq, dl = res
                before = len(seqs)
                seqs.extend(sq)
                for sk, _ in seqs[before:]:
                    meta[sk] = {"ctx": [pctx], "eid": [els[p][EID] if p >= 0 else ""]}
                des.append((key, dl))
                kept["lists_checked"] += 1
    # every element under its eId prefix
    eg = defaultdict(list)
    for e in els:
        pre, _, last = e[EID].rpartition("/")
        eg[pre].append(last)
    eids = [(k, eg[k]) for k in sorted(eg, key=lambda k: (k.count("/"), k))]
    return seqs, des, eids, meta, kept


def article_des(e):
    """The article's designation; the start of its heading is appended when it continues the
    designation (HEAD_CONT)."""
    m = HEAD_CONT.match(e[HEAD])
    if not m or not m.group(0).strip():
        return e[DES]
    cont = re.sub(r"Art\.?\s*", "", m.group(0)).strip()
    return e[DES] + (" " if re.match(rf"{_CONN}\s*\d", cont) else "") + cont


STUB_CONT = re.compile(r"^\s*(?:und|et|e|à|a|bis|–|-|−)\s*(\d+)(?:\s?[a-z])?\b\.?")
LEAD_NUM = re.compile(r"^(\d+)\s+\S")


def paragraph_des(e, expect):
    """The paragraph's number: its <num>; if that is empty, a further <num> ("2" in the second num,
    SR 131.219 fr) or a leading number in its text that is the expected next one ("1 La couverture",
    the num element missing); for a repealed stub, a connector and number at the start of its text
    continue the designation ("3" + "und 4 …" = 3 und 4)."""
    lead, _, more = e[HEAD].partition("\t")
    d = e[DES].strip()
    if not d.rstrip(".").strip():
        extra = [x for x in more.split("\t") if x.strip()] if more else []
        if extra:
            d = extra[0]
        else:
            m = LEAD_NUM.match(lead)
            if m and int(m.group(1)) == expect:
                d = m.group(1)
    if d and not e[LIVE]:
        m = STUB_CONT.match(lead)
        if m:
            d = d.rstrip(".").strip() + " " + lead[:m.end()].strip().rstrip(".")
    return d


def collapse_pos(xs):
    out = []
    for j, x in enumerate(xs):
        if not out or xs[out[-1]] != x:
            out.append(j)
    return out


def restarts(des):
    """A label that opens a list: a, 1, i (or aa)."""
    x = D.label(des)
    return x is not None and ((x[0] == "let" and x[1] in ("a", "aa", "i")) or (x[0] == "num" and x[1] == 1)) \
        and not x[2] and (x[0] != "num" or not x[3])


def lists_of(els, ch, pk):
    """The lists among the children `ch` of one element, in document order. Items under another
    list wrapper (`.../list_u2/lbl_b`) or after another structural child continue the current list,
    unless their first label restarts it (a, 1, i): Fedlex splits one list around a table or a
    footnote block into several wrappers (SR 412.101.222.01 fr art. 17 para. 1: a. in list_u1, a
    table, b. in list_u2). Keyed `<parent key>`, then `<parent key>~<k>` for the k-th list."""
    lists, cur, curpre, broken = [], [], None, False
    for i in ch:
        if els[i][KIND] != "item":
            broken = bool(cur)
            continue
        pre = els[i][EID].rpartition("/")[0]
        if cur and (pre != curpre or broken) and restarts(els[i][DES]):
            lists.append(cur)
            cur = []
        cur.append(i)
        curpre, broken = pre, False
    if cur:
        lists.append(cur)
    return [(pk if k == 0 else f"{pk}~{k + 1}", items) for k, items in enumerate(lists)]


def list_seqs(pk, labels):
    """Sequences of one list, or None when it cannot be checked (bullets, placeholders, dotted or
    mixed labels)."""
    raw = [re.sub(r"[.)]$", "", x.strip()).strip() for x in labels]
    parsed = [D.label(x) for x in labels]
    if any(x is None for x in parsed):
        return None
    kinds = {x[0] for x in parsed}
    if kinds == {"let"} and raw and raw[0] == "i" and all(D.roman(x[1]) for x in parsed) and \
            any(len(x[1]) > 1 or x[1] in "vx" for x in parsed):
        nums = [D.roman(x[1]) for x in parsed]
        return f"{pk}|rom", [(f"{pk}|rom", collapse(nums))], [x[1] for x in parsed]
    if kinds == {"let"}:
        letters = [x[1] for x in parsed]
        double = {len(x) for x in letters}
        if double != {1} and double != {2}:
            return None
        base = [x[0] for x in letters]
        alpha = D.ALPHA_NO_J if ("k" in base and "j" not in base) else D.ALPHA
        pos = [alpha.index(x) + 1 for x in base]
        key = f"{pk}|let"
        out = [(key, collapse(pos))]
        lats = defaultdict(list)
        for x, (_, _, t) in zip(base, parsed):
            if t:
                lats[x].append(t)
        for x in sorted(lats, key=base.index):
            out.append((f"{key} {x}|lat", collapse(lats[x])))
        return key, out, [x[1] + (D.LATIN[x[2] - 1] if x[2] else "") for x in parsed]
    if kinds == {"num"}:
        key = f"{pk}|num"
        toks = [(x[1], x[3], x[2]) for x in parsed]
        out = [(key, collapse([t[0] for t in toks]))]
        suffix_seqs(key, toks, out)
        return key, out, [D.canon(t) for t in toks]
    return None


# ------------------------------------------------------------------ findings (same as the kernel)

def jumps(seq):
    return [(a, b) for a, b in zip(seq, seq[1:]) if b != a + 1]


def check_all(seqs):
    return [(k, a, b) for k, l in seqs for a, b in jumps([0] + l)]


def dups(l):
    seen, out = set(), []
    for x in l:
        if x in seen:
            out.append(x)
        seen.add(x)
    return out


def kind_of(key):
    """Class of a numbering finding from its sequence key."""
    tail = key.split("|", 1)[1]
    if tail == "art":
        return "article"
    if tail.startswith("art "):
        return "article_suffix"
    if tail == "para":
        return "paragraph"
    if tail.startswith("para "):
        return "paragraph_suffix"
    if " " in tail:
        return "label_suffix"
    return "label"


CLASS_DOC = {
    "article_gap": "article numbers skip (Art. 11 → Art. 14)",
    "article_start": "an article sequence does not start at 1",
    "article_order": "article order breaks (a number not above the one before)",
    "article_suffix_gap": "inserted-article suffixes skip (Art. 28a → 28c, 5bis → 5quater)",
    "article_suffix_start": "inserted-article suffixes do not start at a / bis",
    "article_suffix_order": "inserted-article suffixes out of order",
    "paragraph_gap": "paragraph numbers skip (1, 2, 4)",
    "paragraph_start": "paragraph numbers do not start at 1",
    "paragraph_order": "paragraph order breaks",
    "paragraph_suffix_gap": "paragraph suffixes skip (1bis → 1quater)",
    "paragraph_suffix_start": "paragraph suffixes do not start at bis / a",
    "paragraph_suffix_order": "paragraph suffixes out of order",
    "label_gap": "list letters or numbers skip (a, b, d)",
    "label_start": "a list does not start at a / 1",
    "label_order": "list letters or numbers out of order",
    "label_suffix_gap": "list suffixes skip (abis → aquater)",
    "label_suffix_start": "list suffixes do not start at bis",
    "label_suffix_order": "list suffixes out of order",
    "dup_article": "the same article designation twice in one numbering context",
    "dup_paragraph": "the same paragraph number twice in one article",
    "dup_label": "the same list label twice in one list",
    "dup_eid": "the same eId on two elements in the same context",
    "dup_eid_restart": "the same eId in two contexts where numbering restarts (body and final provisions, annexes)",
    "dup_eid_generated": "the same generated eId (lbl_tab, *_uN) twice",
}
CLASSES = list(CLASS_DOC)


def num_class(key, a, b):
    kind = kind_of(key)
    if b <= a:
        return f"{kind}_order"
    if a == 0:
        return f"{kind}_start"
    return f"{kind}_gap"


def lean_str(x):
    return '"' + x.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def lean_nats(l):
    return "[" + ", ".join(map(str, l)) + "]"


def anchors(key, seq, meta):
    """Per pair index j of [0] + seq: the eId of the element at the right of the pair."""
    m = meta.get(key, {})
    if "pos" in m:
        return [m["eid"][m["pos"][j]] for j in range(len(seq))]
    return [(m.get("eid") or [""])[0]] * len(seq)


def ctx_at(key, j, meta):
    m = meta.get(key, {})
    if "pos" in m:
        return m["ctx"][m["pos"][j]]
    return (m.get("ctx") or ["body"])[0]


def gap_candidates(key, a, b, anchor):
    """eIds that would fill a numbering gap, to look them up in the `missing` class."""
    kind = kind_of(key)
    head = key.split("|", 1)[0].split("#")[0].split("~")[0]
    rng = range(a + 1, b)
    if kind == "article" and head == "":
        return [f"art_{k}" for k in rng]
    if kind == "paragraph":
        return [f"{head}/para_{k}" for k in rng]
    if kind == "label":
        if key.endswith("|let"):
            alpha = D.ALPHA
            return [f"{head}/lbl_{alpha[k - 1]}" for k in rng if 0 < k <= 26]
        if key.endswith("|num"):
            return [f"{head}/lbl_{k}" for k in rng]
    if kind == "article_suffix":
        m = re.match(r"^\|art (\d+)\|let$", key)
        if m:
            return [f"art_{m.group(1)}_{D.letters(k)}" for k in rng]
    return []


def main():
    acts = {r["actid"]: r for r in csv.DictReader(open(ROOT / "results" / "acts.csv", encoding="utf-8"))
            if r["status"] == "checked"}
    missing = defaultdict(list)       # (actid, dst, eid) -> [src]: the existing cross-language class
    missing_eids = defaultdict(list)
    for r in csv.DictReader(gzip.open(ROOT / "results" / "faults_structure.csv.gz", "rt", encoding="utf-8")):
        if r["class"] == "missing":
            missing[(r["actid"], r["dst"], r["eid"])].append(r["src"])
            missing_eids[(r["actid"], r["dst"])].append(r["eid"])
    per = {}                          # (actid, lang) -> data
    for actid in sorted(acts):
        for lang in LANGS:
            d = json.loads((SRC / actid / f"{lang}.json").read_text(encoding="utf-8"))
            seqs, des, eids, meta, kept = build(d["els"])
            per[(actid, lang)] = (d, seqs, des, eids, meta, kept)
    # findings with their identity for the cross-language mark
    found = {}
    ids = defaultdict(set)
    for (actid, lang), (d, seqs, des, eids, meta, kept) in per.items():
        rows = []
        for key, seq in seqs:
            full = [0] + seq
            anc = anchors(key, seq, meta)
            for j in range(len(seq)):
                a, b = full[j], full[j + 1]
                if b != a + 1:
                    rows.append(("num", num_class(key, a, b), key, a, b, anc[j], ctx_at(key, j, meta)))
        els = d["els"]
        ectx = defaultdict(list)
        for e in els:
            ectx[e[EID]].append(e[CTX])
        for key, codes in des:
            for x in dups(codes):
                kind = {"art": "dup_article", "para": "dup_paragraph"}.get(key.split("|", 1)[1].split(" ")[0], "dup_label")
                m = meta.get(key, {})
                anc = m["eid"][0] if m.get("eid") else ""
                if kind == "dup_article":         # the element that repeats the designation
                    rep = [j for j, y in enumerate(codes) if y == x][1]
                    anc, cx = m["eid"][rep], m["ctx"][rep]
                else:
                    cx = (m.get("ctx") or [ctx_of_key(key, per[(actid, lang)])])[0]
                rows.append(("des", kind, key, x, None, anc, cx))
        for pre, segs in eids:
            for x in dups(segs):
                full = f"{pre}/{x}" if pre else x
                cs = ectx[full]
                if is_generated_eid(full):
                    kind = "dup_eid_generated"
                elif len(set(cs)) > 1:
                    kind = "dup_eid_restart"
                else:
                    kind = "dup_eid"
                rows.append(("eid", kind, pre, x, None, full, cs[-1]))
        found[(actid, lang)] = rows
        for r in rows:
            ids[(actid,) + r[:5]].add(lang)
    out_rows, theorems = [], 0
    counts = {"classes": {c: {"total": 0, "body": 0, "by_lang": {l: 0 for l in LANGS}, "by_ctx": {},
                              "body_by_lang": {l: 0 for l in LANGS},
                              "cross": {"all_three": 0, "two": 0, "one": 0, "one_with_missing": 0}}
                          for c in CLASSES}}
    for (actid, lang), rows in found.items():
        a = acts[actid]
        for fam, kind, key, x, y, anc, cx in rows:
            langs = sorted(ids[(actid, fam, kind, key, x, y)], key=LANGS.index)
            ref = ""
            if len(langs) < 3 and fam == "num" and y is not None and y > x + 1:
                cands = gap_candidates(key, x, y, anc)
                if kind_of(key) == "article" and key.split("|")[0] == "":   # also range stubs art_5_8
                    cands += [e for e in missing_eids.get((actid, lang), [])
                              if re.match(r"art_(\d+)(_|$)", e) and "/" not in e
                              and x < int(re.match(r"art_(\d+)", e).group(1)) < y]
                for c in cands:
                    srcs = missing.get((actid, lang, c))
                    if srcs:
                        ref = f"missing {'/'.join(sorted(set(srcs)))}->{lang} {c}"
                        break
            link = fedlex_link(a and per[(actid, lang)][0]["abs"], lang, anc.split("#")[0]) if anc else \
                fedlex_link(per[(actid, lang)][0]["abs"], lang, "")
            out_rows.append([actid, a["sr"], lang, fam, kind, cx, key, x, "" if y is None else y, anc,
                             ",".join(langs), ref, link])
            c = counts["classes"][kind]
            c["total"] += 1
            c["by_lang"][lang] += 1
            c["by_ctx"][cx] = c["by_ctx"].get(cx, 0) + 1
            if cx == "body":
                c["body"] += 1
                c["body_by_lang"][lang] += 1
                c["cross"]["all_three" if len(langs) == 3 else "two" if len(langs) == 2 else "one"] += 1
                if len(langs) == 1 and ref:
                    c["cross"]["one_with_missing"] += 1
        theorems += 1
    write_lean(per, found)
    out_rows.sort()
    RES.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["actid", "sr", "lang", "family", "class", "ctx", "key", "from_or_value", "to", "eid",
                "langs_with_same_finding", "missing_ref", "fedlex_link"])
    w.writerows(out_rows)
    with gzip.GzipFile(RES / "findings.csv.gz", "wb", mtime=0) as f:
        f.write(buf.getvalue().encode())
    kept_tot = Counter()
    act_rows = []
    for (actid, lang), (d, seqs, des, eids, meta, kept) in sorted(per.items()):
        kept_tot.update(kept)
        n = Counter(r[1] for r in found[(actid, lang)])
        act_rows.append([actid, d["sr"], lang, len(seqs), sum(len(l) for _, l in des), len(d["els"]),
                         sum(n[c] for c in CLASSES if not c.startswith("dup")), sum(n[c] for c in CLASSES if c.startswith("dup"))])
    with open(RES / "acts.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["actid", "sr", "lang", "sequences", "designations", "elements", "numbering_findings", "duplicate_findings"])
        w.writerows(act_rows)
    pp = ROOT / "council" / "fedcons" / "precision.json"
    if pp.exists():                     # the council's measurement, copied as tools/generate.py does
        pr = json.loads(pp.read_text(encoding="utf-8"))
        counts["precision"] = {k: {x: v[x] for x in ("population", "judged", "votes", "precision", "wilson_low",
                                                    "wilson_high", "published_as")}
                               for k, v in pr["classes"].items()}
        counts["council_models"] = pr["models"]
    ep = ROOT / "council" / "fedcons" / "examples.json"
    if ep.exists():
        counts["examples"] = json.loads(ep.read_text(encoding="utf-8"))
    counts.update({"acts": len(acts), "theorems": theorems, "languages": list(LANGS),
                   "class_doc": CLASS_DOC, "kept_apart": dict(sorted(kept_tot.items())),
                   "findings_total": len(out_rows), "snapshot": (ROOT / "SNAPSHOT").read_text().strip()})
    (RES / "counts.json").write_text(json.dumps(counts, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"fedcons: {len(acts)} acts, {theorems} theorems, {len(out_rows)} findings; kept apart {dict(kept_tot)}")
    for cname in CLASSES:
        c = counts["classes"][cname]
        if c["total"]:
            print(f"  {cname:24} total {c['total']:6}  body {c['body']:5} {c['body_by_lang']}  cross(body) {c['cross']}")


def ctx_of_key(key, data):
    return "body"


def write_lean(per, found):
    """Chunked data and check modules; one theorem per act and language."""
    for sub in ("D", "C"):
        (LEAN / sub).mkdir(parents=True, exist_ok=True)

    def put(path, text):              # write only what changed, so a running build never sees a gap
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
    sizes = defaultdict(int)
    for (actid, lang), v in per.items():
        sizes[actid] += len(v[0]["els"])
    chunks = [[] for _ in range(CHUNKS)]
    load = [0] * CHUNKS
    for actid in sorted(sizes, key=lambda a: (-sizes[a], a)):
        k = min(range(CHUNKS), key=lambda i: (load[i], i))
        chunks[k].append(actid)
        load[k] += sizes[actid]
    mods = []
    for k, ch in enumerate(chunks):
        mod = f"F{k:02d}"
        mods.append(mod)
        dl = [f"import ChLaw.FedConsistency.Basic\n\n/-! GENERATED by `python3 -I tools/fedcons_build.py` -- do not edit.\n"
              f"Numbering sequences, designation groups and eId groups of federal acts, one language each. -/\n\n"
              f"set_option maxRecDepth 100000\nset_option maxHeartbeats 0\n\nnamespace ChLaw.FedConsistency.D.{mod}\nopen ChLaw.FedConsistency\n"]
        cl = [f"import ChLaw.FedConsistency.D.{mod}\n\n/-! GENERATED by `python3 -I tools/fedcons_build.py` -- do not edit. -/\n\n"
              f"set_option maxRecDepth 100000\nset_option maxHeartbeats 0\n\nnamespace ChLaw.FedConsistency.C.{mod}\nopen ChLaw.FedConsistency\n"]
        for actid in sorted(ch):
            for lang in LANGS:
                d, seqs, des, eids, meta, kept = per[(actid, lang)]
                names, code = [], {}

                def c(x):
                    if x not in code:
                        code[x] = len(names)
                        names.append(x)
                    return code[x]
                dg = [(c(k), [c(x) for x in l]) for k, l in des]
                eg = [(c(k), [c(x) for x in l]) for k, l in eids]
                nm = f"a_{actid}_{lang}"
                dl.append(f"/-- SR {d['sr']} ({lang}): numbering sequences -/\ndef {nm}_s : List (String × List Nat) :=\n  "
                          + "[" + ", ".join(f"({lean_str(k)}, {lean_nats(l)})" for k, l in seqs) + "]")
                dl.append(f"def {nm}_n : List String :=\n  [" + ", ".join(lean_str(x) for x in names) + "]")
                dl.append(f"def {nm}_d : List (Nat × List Nat) :=\n  [" + ", ".join(f"({k}, {lean_nats(l)})" for k, l in dg) + "]")
                dl.append(f"def {nm}_e : List (Nat × List Nat) :=\n  [" + ", ".join(f"({k}, {lean_nats(l)})" for k, l in eg) + "]")
                dl.append(f"def {nm} : Act := ⟨{nm}_s, {nm}_n, {nm}_d, {nm}_e⟩\n")
                rows = found[(actid, lang)]
                nums = [r for r in rows if r[0] == "num"]
                dd = [r for r in rows if r[0] == "des"]
                ee = [r for r in rows if r[0] == "eid"]
                claim = ("([" + ", ".join(f"({lean_str(r[2])}, {r[3]}, {r[4]})" for r in nums) + "], ["
                         + ", ".join(f"({lean_str(r[2])}, {lean_str(r[3])})" for r in dd) + "], ["
                         + ", ".join(f"({lean_str(r[2])}, {lean_str(r[3])})" for r in ee) + "])")
                cl.append(f"theorem {nm}_ok : report D.{mod}.{nm} = {claim} := by decide +kernel")
        dl.append(f"end ChLaw.FedConsistency.D.{mod}\n")
        cl.append(f"\nend ChLaw.FedConsistency.C.{mod}\n")
        put(LEAN / "D" / f"{mod}.lean", "\n".join(dl))
        put(LEAN / "C" / f"{mod}.lean", "\n".join(cl))
    for sub in ("D", "C"):
        for stale in (LEAN / sub).glob("F*.lean"):
            if stale.stem not in mods:
                stale.unlink()
    put(LEAN / "All.lean", "-- GENERATED by `python3 -I tools/fedcons_build.py` -- do not edit.\n"
                                   "import ChLaw.FedConsistency.Basic\n" +
                                   "".join(f"import ChLaw.FedConsistency.C.{m}\n" for m in mods))


if __name__ == "__main__" and "--pilot" in sys.argv:
    for actid in sys.argv[sys.argv.index("--pilot") + 1:]:
        for lang in LANGS:
            d = json.loads((SRC / actid / f"{lang}.json").read_text())
            seqs, des, eids, meta, kept = build(d["els"])
            print(f"== {actid} {lang} SR {d['sr']}: {len(seqs)} sequences; kept apart {dict(kept)}")
            for k, a, b in check_all(seqs):
                print("  jump", kind_of(k), k, a, "->", b, meta.get(k, {}).get("ctx", ["?"])[:1])
            for k, l in des:
                for x in dups(l):
                    print("  dup designation", k, x)
            for k, l in eids:
                for x in dups(l):
                    print("  dup eid", (k + "/" if k else "") + x)
    sys.exit(0)

if __name__ == "__main__":
    main()
