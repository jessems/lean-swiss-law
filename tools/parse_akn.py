#!/usr/bin/env python3
"""Akoma Ntoso (Fedlex AKN 3.0) parser: XML -> .cache/parsed/<actid>/<lang>.json

Usage (always run isolated, standard library only):

    python3 -I tools/parse_akn.py --sr 101 --sr 220          # selected SR numbers
    python3 -I tools/parse_akn.py --all [--limit N] [--jobs 4]  # every planned act that is fully downloaded

Reads data/plan.json and .cache/manifest.jsonl, writes one JSON file per act and language
(schema: docs/SPEC.md section 2, rules: docs/SPEC.md section 5), plus
.cache/parsed/summary.json (counts) and .cache/parsed/errors.jsonl (files that failed).

Design notes
* The parser never decides what the law means. It classifies markup: which elements are
  structural nodes, which are repealed stubs, which context (body, transitional, ...) a node
  sits in, and which footnote references point to SR acts.
* One recursive walk (`Walker.visit`) returns three booleans per element, bottom-up:
  (has_text, has_repeal_note, has_live_article). Everything else follows from them.
* Output is deterministic: no timestamps, sorted keys, explicit sorting where order is not
  document order. Two runs give byte-identical files.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
import unicodedata
import xml.etree.ElementTree as ET
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "data" / "plan.json"
MANIFEST = ROOT / ".cache" / "manifest.jsonl"
PARSED = ROOT / ".cache" / "parsed"
SCRIPT = Path(__file__).resolve()
LANGS = ("de", "fr", "it")

sys.setrecursionlimit(10000)

# --------------------------------------------------------------------------------------
# Rules (documented in docs/SPEC.md section 5; keep both in sync)
# --------------------------------------------------------------------------------------

#: Elements that can be a node of the output tree when they carry a non-empty `eId`.
#: `blockList` and `listIntroduction` are deliberately absent (list wrappers, no legal
#: designation; their `item` children are nodes and take the enclosing node as parent).
NODE_KINDS = frozenset(
    """book part title chapter subchapter section subsection subdivision level article
    paragraph item point subparagraph hcontainer transitional proviso preface preamble
    conclusions attachment annex""".split()
)

#: Node kinds that must carry an eId. Their absence is reported as anomaly `empty_eid`.
#: The wrapper kinds (preface, preamble, conclusions, attachment, annex, hcontainer) are
#: optional: without an eId they are transparent.
EID_REQUIRED = NODE_KINDS - {"preface", "preamble", "conclusions", "attachment", "annex", "hcontainer"}

#: Kinds judged by the stub rule (repealed iff blank text; since 21:55 no footnote needed).
LEAF_KINDS = frozenset({"article", "paragraph", "item", "point", "subparagraph"})
#: Every other node kind is a container judged by the container rule
#: (live iff it has a live descendant article or non-blank text).

#: False = the container rule exactly as in docs/SPEC.md section 2. True = additionally require a
#: repeal footnote in the container's subtree before it counts as repealed (see section 5, "known
#: limits": the literal rule also marks empty headings and empty annex placeholders as repealed).
CONTAINER_NEEDS_REPEAL_NOTE = True  # orchestrator 21:35: empty heading-only containers are not repeals

#: Elements with an eId that are never nodes (silently ignored, no anomaly).
NOT_NODE_WITH_EID = frozenset({"listIntroduction", "blockList", "mod", "TLCOrganization", "TLCRole",
                               "TLCReference", "TLCPerson", "TLCLocation", "TLCConcept", "TLCEvent",
                               "TLCObject", "TLCProcess", "TLCTerm", "TLCRole"})
#: Inside these elements no node is ever recognised (descendants only matter for text/notes).
NONODE_PARENTS = frozenset({"num", "heading", "listIntroduction", "table", "inline", "placeholder"})

#: Footnote text containing one of these (case-insensitive substring, NFC) is a repeal note.
REPEAL_RE = re.compile(r"aufgehoben|abrogé|abrogée|abrogato|abrogata|abrogati|abrogate", re.IGNORECASE)

#: Text that counts as "empty": whitespace, full stops, ellipsis characters, zero-width marks.
BLANK_RE = re.compile(r"[\W_]*")
#: Connective remainder of a joined repeal stub, e.g. "und 3 …", "et 3", "b. und c. …", "5−7 …"
#: (dash ranges added 23:00 after council seat carbon)
#: (orchestrator 21:55, after council seat grok showed such stubs read as live).
CONNECTIVE_STUB_RE = re.compile(r"[\W_]*(?:(?:\d{1,3}[a-z]?|[a-z])\b\.?[\W_]*)?(?:(?:(?:und|et|e|sowie|bis|à|a)\s+|[–−‑-]\s*)(?:\d{1,3}[a-z]?|[a-z])\b\.?[\W_]*)+", re.IGNORECASE)

#: Designation of an article, used only to raise `unparseable_designation`.
ARTICLE_DES_RE = re.compile(r"(?:Art\.|Artikel|Article|Articolo|Art\b|§)\s*(?:\d|[IVXLC]+\b)", re.IGNORECASE)

#: Contexts that descendants can never leave (annex content stays `annex` even under a heading
#: such as "Änderung bisherigen Rechts"; preamble content stays `preamble`).
STICKY_CTX = frozenset({"annex", "preamble"})

_ENUM_RE = re.compile(r"^(?:\d+|[IVXLC]+|[A-Za-z])[.)]\s+")
_TF_RE = re.compile(
    r"^(?:"
    r"übergangs\w*|schluss(?:-|bestimm\w*|vorschrift\w*|titel\b|artikel\b|teil\b)"
    r"|(?:dispositions?|droit|régime|règles?|mesures?)\s+(?:transitoires?|finales?)\b"
    r"|(?:disposizion[ei]|diritto|regime|norme?|misure)\s+(?:transitori[aeio]|finali|finale)\b"
    r")",
    re.IGNORECASE,
)
_AM_RE = re.compile(
    r"^(?:"
    r"(?:aufhebung(?:\s+und\s+änderung)?|änderung(?:\s+und\s+aufhebung)?|änderungen)\s+"
    r"(?:(?:des\s+|von\s+)?(?:bisherigen|geltenden)\s+rechts?|(?:anderer|weiterer|bisheriger)\s+erlasse\w*"
    r"|von\s+erlassen|eines\s+anderen\s+erlass\w*)"
    r"|(?:abrogation(?:\s+et\s+modification)?|modification(?:\s+et\s+abrogation)?)\s+"
    r"(?:du\s+droit\s+(?:en\s+vigueur|actuel|existant|antérieur)|d[’']autres\s+actes|des\s+autres\s+actes"
    r"|d[’']un\s+autre\s+acte)"
    r"|(?:abrogazione(?:\s+e\s+modifica)?|modifica(?:\s+e\s+abrogazione)?)\s+"
    r"(?:del\s+diritto\s+(?:vigente|previgente|in\s+vigore)|di\s+altri\s+atti|degli\s+altri\s+atti"
    r"|di\s+un\s+altro\s+atto)"
    r")",
    re.IGNORECASE,
)
_ANNEX_EID_RE = re.compile(r"^(?:annex|app)(?:_|$)")

#: ELI path of an SR/AS/BBl reference: eli/<cc|oc|fga>/<year>/<number>, dropping host,
#: version date, language, fragment and query.
_ELI_RE = re.compile(r"(?:^|/)(eli/(cc|oc|fga)/[^/?#]+/[^/?#]+)")

FEDLEX_NS = "{http://fedlex.admin.ch/}"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


def local(tag):
    """Local name of an ElementTree tag ('{ns}name' -> 'name'); '' for comments/PIs."""
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def norm(s):
    """NFC and whitespace normalisation (all Unicode whitespace, incl. NBSP, collapses to ' ')."""
    return " ".join(unicodedata.normalize("NFC", s).split())


def text_of(e, drop=frozenset({"authorialNote"})):
    """Concatenated text of `e` and its descendants, skipping subtrees whose tag is in `drop`
    (their tail text is kept). `<br/>` counts as a space. Result is NOT normalised."""
    out = []

    def rec(x):
        t = local(x.tag)
        if t in drop:
            return
        if x.text:
            out.append(x.text)
        if t == "br":
            out.append(" ")
        for c in x:
            rec(c)
            if c.tail:
                out.append(c.tail)

    rec(e)
    return "".join(out)


def is_blank(s):
    """True for a text fragment with no letters or digits (dots, ellipsis, punctuation)."""
    return BLANK_RE.fullmatch(unicodedata.normalize("NFC", s)) is not None


#: A provision whose whole own text is only a repeal word ("Abrogé", "Aufgehoben") is a stub
#: written out instead of "…" (orchestrator 22:15, after council seat sonnet).
REPEAL_WORD_ONLY_RE = re.compile(r"[\W_]*(?:aufgehoben|abrog[ée]e?s?|abrogat[oaie])[\W_]*", re.IGNORECASE)


REPEAL_WORD_RE = re.compile(r"\b(?:aufgehoben|abrog[ée]e?s?|abrogat[oaie])\b", re.IGNORECASE)


def is_stub_text(s):
    """The whole-node stub test: no letters or digits, a connective remainder ("und 3 …"), or
    a repeal word alone. Applied to the node's complete own text, never to one fragment."""
    t = unicodedata.normalize("NFC", s)
    if REPEAL_WORD_ONLY_RE.fullmatch(t) is not None:
        return True
    t = REPEAL_WORD_RE.sub(" ", t)  # "et 3. Abrogés" (orchestrator 22:45, council seat sonnet)
    return BLANK_RE.fullmatch(t) is not None or CONNECTIVE_STUB_RE.fullmatch(t) is not None


def classify_ctx(kind, eid, heading, des):
    """Own context marker of a node, or None (then the node inherits its parent's context).

    Order: preamble kinds; `transitional`/`proviso` kinds or eId whose first segment starts
    `disp_`/`trans`; attachment kinds or first eId segment `annex*`/`app*`; heading (else
    designation) that STARTS with a transitional/final phrase; heading that STARTS with an
    amending phrase. Anchored at the start so that "Revision der Bundesverfassung und
    Übergangsbestimmungen" (a title that merely mentions the word) stays `body`.
    The caller (`Walker.open_node`) lets a marker override the inherited context except inside
    `annex` and `preamble` (STICKY_CTX).
    """
    first = eid.split("/", 1)[0]
    if kind in ("preface", "preamble"):
        return "preamble"
    if kind in ("transitional", "proviso") or first.startswith(("disp_", "trans")):
        return "transitional_final"
    if kind in ("attachment", "annex") or _ANNEX_EID_RE.match(first):
        return "annex"
    label = _ENUM_RE.sub("", heading or des)
    if _TF_RE.match(label):
        return "transitional_final"
    if _AM_RE.match(label):
        return "amending"
    return None


def normalise_target(url):
    """('eli/cc/1999/404', 'cc') for any URL or path that contains an ELI work path, else None."""
    m = _ELI_RE.search(url or "")
    return (m.group(1), m.group(2)) if m else None


def actid_of(abs_uri):
    """Abstract ELI path from 'eli/' on, '/' -> '_': 'https://.../eli/cc/1999/404' -> 'eli_cc_1999_404'."""
    m = re.search(r"/(eli/.+)$", abs_uri)
    if not m:
        raise ValueError("no eli path in " + abs_uri)
    return m.group(1).replace("/", "_")


# --------------------------------------------------------------------------------------
# The walk
# --------------------------------------------------------------------------------------


class Walker:
    """Single pass over the act. Collects nodes, links, anomalies and counters."""

    def __init__(self):
        self.nodes = []  # kept nodes, document order
        self.seen = {}  # eid -> kind of the first node with this eid
        self.links = []
        self.anomalies = []
        self.fn = 0  # footnote counter (document order, 1-based)
        self.refs = {"sr": 0, "as": 0, "bbl": 0, "other": 0, "outside_note": 0}
        self.annex_docs = 0

    def anomaly(self, typ, eid, detail):
        self.anomalies.append({"type": typ, "eid": eid, "detail": detail})

    # -- footnotes ---------------------------------------------------------------------
    def note(self, e, site):
        """Handle one authorialNote: number it, extract SR links, test for a repeal word."""
        self.fn += 1
        nid = "fn_%d" % self.fn
        repeal = REPEAL_RE.search(unicodedata.normalize("NFC", text_of(e, drop=frozenset()))) is not None
        for r in e.iter():
            if local(r.tag) != "ref":
                continue
            rs_uri = r.get(FEDLEX_NS + "rs-uri")
            rs = r.get(FEDLEX_NS + "rs") or ""
            href = r.get("href") or ""
            cand = normalise_target(rs_uri) if rs_uri else None
            if cand is None:
                cand = normalise_target(href)
            if cand is None:
                if rs and not rs_uri:
                    self.anomaly("ref_without_target", site, "%s: SR %s has no ELI target" % (nid, rs))
                self.refs["other"] += 1
                continue
            target, collection = cand
            if collection == "cc":
                self.refs["sr"] += 1
                self.links.append({"site": site, "target": target, "rs": rs, "note": nid, "ctx": "footnote"})
            elif collection == "oc":
                self.refs["as"] += 1
            else:
                self.refs["bbl"] += 1
        return (False, repeal, False)

    # -- main recursion ----------------------------------------------------------------
    def visit(self, e, parent, ctx, nonode):
        """Visit element `e`. Returns (has_text, has_repeal_note, has_live_article) for its subtree.

        has_text: some text outside authorialNote/num/heading is not blank.
        has_repeal_note: some authorialNote in the subtree contains a repeal word.
        has_live_article: some article node in the subtree is live.
        """
        t = local(e.tag)
        if t == "meta":
            return (False, False, False)
        if t == "authorialNote":
            return self.note(e, parent)
        if t == "ref":
            self.refs["outside_note"] += 1
        eid = e.get("eId")
        rec = None
        cparent, cctx = parent, ctx
        if not nonode:
            if t in NODE_KINDS:
                if eid:
                    cparent = eid
                    rec = self.open_node(e, t, eid, parent, ctx)
                    cctx = rec["ctx"]
                elif eid == "" or t in EID_REQUIRED:
                    self.anomaly("empty_eid", "", "kind=%s role=%s under %s"
                                 % (t, e.get(FEDLEX_NS + "role") or "-", parent or "act"))
            elif eid and t not in NOT_NODE_WITH_EID:
                self.anomaly("unknown_kind", eid, "kind=%s" % t)
        cnonode = nonode or t in NONODE_PARENTS
        text = bool(e.text) and not is_blank(e.text)
        rep = False
        liveart = False
        n_before = len(self.nodes)
        for c in e:
            a, b, d = self.visit(c, cparent, cctx, cnonode)
            text = text or a
            rep = rep or b
            liveart = liveart or d
            if c.tail and not is_blank(c.tail):
                text = True
        if t in ("num", "heading"):
            return (False, rep, False)  # designation text is never node content
        if rec is not None:
            # Orchestrator 21:55 (council seat grok, repealed_live sample): the stub test is the
            # text alone. A leaf with no text is a stub whatever its footnote says (footnotes were
            # found with the repeal word missing, misspelled or replaced by "Introdotto").
            # A container is a stub when it has descendant nodes and none has text (and it has
            # no own text and no live article); a container with no descendant nodes (heading
            # only) is a stub only with a repeal note.
            if rec["kind"] in LEAF_KINDS:
                rec["live"] = text and not is_stub_text(
                    text_of(e, drop=frozenset({"authorialNote", "num", "heading"})))
            else:
                has_desc = len(self.nodes) > n_before
                rec["live"] = liveart or text or (not has_desc and not rep)
            if rec["kind"] == "article" and rec["live"]:
                liveart = True
            if rec.get("dup"):
                self.report_duplicate(rec)
        return (text, rep, liveart)

    def report_duplicate(self, rec):
        """Anomaly for a dropped duplicate, saying whether it agrees with the kept node on
        kind, des, parent, live and ctx (the generator keeps disagreeing acts out of the headline)."""
        kept = self.seen[rec["eid"]]
        differs = [f for f in ("kind", "des", "parent", "live", "ctx") if rec[f] != kept[f]]
        self.anomaly("duplicate_eid", rec["eid"], "kind=%s repeats kind=%s; first kept; agrees=%s; differs=%s"
                     % (rec["kind"], kept["kind"], "false" if differs else "true", ",".join(differs) or "-"))

    def open_node(self, e, kind, eid, parent, ctx):
        """Create the node record; kept nodes are appended in document order (their position is
        `order`). A repeated eId gives a record flagged `dup` that is not kept; the first one wins."""
        num = next((c for c in e if local(c.tag) == "num"), None)
        head = next((c for c in e if local(c.tag) == "heading"), None)
        des = norm(text_of(num)) if num is not None else ""
        heading = norm(text_of(head)) if head is not None else ""
        own = classify_ctx(kind, eid, heading, des)
        rec = {"eid": eid, "kind": kind, "des": des, "parent": parent, "live": True,
               "ctx": ctx if ctx in STICKY_CTX else (own or ctx), "order": len(self.nodes)}
        if eid in self.seen:
            rec["dup"] = True
            return rec
        self.seen[eid] = rec
        if num is not None and any(local(x.tag) == "placeholder" for x in num.iter()):
            self.anomaly("placeholder_designation", eid, "kind=%s des=%r" % (kind, des))
        elif kind == "article" and not ARTICLE_DES_RE.match(des):
            self.anomaly("unparseable_designation", eid, "kind=%s des=%r" % (kind, des))
        self.nodes.append(rec)
        return rec

    def run(self, act):
        """Walk the top-level children of the act. meta is skipped; preface/preamble set ctx
        `preamble`; components (annexes) set ctx `annex`; everything else is `body`."""
        for sec in act:
            t = local(sec.tag)
            if t == "meta":
                continue
            base = {"preface": "preamble", "preamble": "preamble", "components": "annex"}.get(t, "body")
            if t == "components":
                self.annex_docs += sum(1 for x in sec if local(x.tag) == "component")
            self.visit(sec, "", base, False)


# --------------------------------------------------------------------------------------
# One file
# --------------------------------------------------------------------------------------


def act_meta(act, lang):
    """(title, short, language) from the act's own FRBRWork/FRBRname and FRBRExpression/FRBRlanguage."""
    title = short = ""
    language = ""
    for el in act.iter():
        t = local(el.tag)
        if t == "FRBRname" and el.get(XML_LANG) == lang and not title:
            title, short = norm(el.get("value") or ""), norm(el.get("shortForm") or "")
        elif t == "FRBRlanguage" and not language:
            language = el.get("language") or ""
        elif t == "body":
            break
    return title, short, language


def parse_bytes(data, lang):
    """Parse AKN bytes. Returns (nodes, links, anomalies, title, short, counters)."""
    root = ET.fromstring(data)
    if local(root.tag) != "akomaNtoso":
        raise ValueError("root element is %r, not akomaNtoso" % local(root.tag))
    acts = [c for c in root if isinstance(c.tag, str)]
    if len(acts) != 1:
        raise ValueError("expected one document element under akomaNtoso, found %d" % len(acts))
    act = acts[0]
    title, short, language = act_meta(act, lang)
    w = Walker()
    if language and language != lang:
        w.anomaly("lang_mismatch", "", "file declares %s, expected %s" % (language, lang))
    w.run(act)
    if not title:
        pre = next((c for c in act if local(c.tag) == "preface"), None)
        dt = next((x for x in pre.iter() if local(x.tag) == "docTitle"), None) if pre is not None else None
        title = norm(text_of(dt)) if dt is not None else ""
    w.anomalies.sort(key=lambda a: (a["type"], a["eid"], a["detail"]))
    return w, title, short


def parse_act_file(path, sr, abs_uri, cons, lang, sha256=None, check_sha=True):
    """Parse one XML file into the SPEC section 2 document (dict). Raises on any problem."""
    data = Path(path).read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if check_sha and sha256 and actual != sha256:
        raise ValueError("sha256 mismatch: manifest %s, file %s" % (sha256, actual))
    w, title, short = parse_bytes(data, lang)
    doc = {
        "actid": actid_of(abs_uri),
        "abs": abs_uri,
        "sr": sr,
        "lang": lang,
        "cons": cons,
        "sha256": sha256 or actual,
        "title": title,
        "short": short,
        "nodes": w.nodes,
        "links": w.links,
        "anomalies": w.anomalies,
    }
    return doc, w


def stats_of(doc, w):
    """Per act-language counts for summary.json."""
    kinds, ctxs, anomalies = {}, {}, {}
    repealed = 0
    for n in doc["nodes"]:
        kinds[n["kind"]] = kinds.get(n["kind"], 0) + 1
        ctxs[n["ctx"]] = ctxs.get(n["ctx"], 0) + 1
        repealed += 0 if n["live"] else 1
    for a in doc["anomalies"]:
        anomalies[a["type"]] = anomalies.get(a["type"], 0) + 1
    return {
        "sr": doc["sr"],
        "nodes": len(doc["nodes"]),
        "kinds": kinds,
        "ctx": ctxs,
        "repealed": repealed,
        "links": len(doc["links"]),
        "refs_as": w.refs["as"],
        "refs_bbl": w.refs["bbl"],
        "refs_other": w.refs["other"],
        "refs_outside_note": w.refs["outside_note"],
        "footnotes": w.fn,
        "annex_docs": w.annex_docs,
        "anomalies": anomalies,
    }


def write_json(path, obj):
    """Atomic, deterministic JSON write (sorted keys, no ASCII escaping, one item per line)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp%d" % os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, sort_keys=True, ensure_ascii=False, indent=0)
        f.write("\n")
    os.replace(tmp, path)


def work(job):
    """Pool worker: parse one file and write its output. Never raises."""
    actid, lang = job["actid"], job["lang"]
    try:
        doc, w = parse_act_file(ROOT / job["path"], job["sr"], job["abs"], job["cons"], lang, job["sha256"])
        write_json(PARSED / actid / (lang + ".json"), doc)
        return {"actid": actid, "lang": lang, "ok": True, "stats": stats_of(doc, w)}
    except Exception as exc:  # noqa: BLE001 - a bad file must not stop the run
        return {"actid": actid, "lang": lang, "ok": False, "path": job["path"],
                "error": "%s: %s" % (type(exc).__name__, exc)}


# --------------------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------------------


def load_manifest():
    """(abs, lang) -> manifest entry (last line wins)."""
    out = {}
    if MANIFEST.exists():
        with open(MANIFEST, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    x = json.loads(line)
                    out[(x["abs"], x["lang"])] = x
    return out


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def build_summary(entries):
    """entries: {actid: {lang: stats}} -> summary dict with totals per language and overall."""
    totals = {}
    for lang in LANGS + ("all",):
        totals[lang] = {"files": 0, "nodes": 0, "repealed": 0, "links": 0, "kinds": {}, "ctx": {}, "anomalies": {}}
    for actid in sorted(entries):
        for lang, st in sorted(entries[actid].items()):
            for key in (lang, "all"):
                t = totals.setdefault(key, {"files": 0, "nodes": 0, "repealed": 0, "links": 0, "kinds": {}, "ctx": {}, "anomalies": {}})
                t["files"] += 1
                for k in ("nodes", "repealed", "links"):
                    t[k] += st[k]
                for group in ("kinds", "ctx", "anomalies"):
                    for k, v in st[group].items():
                        t[group][k] = t[group].get(k, 0) + v
    return {"acts": {a: entries[a] for a in sorted(entries)}, "totals": totals}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Parse cached Fedlex AKN XML into .cache/parsed/")
    ap.add_argument("--sr", action="append", default=[], help="SR number to parse (repeatable)")
    ap.add_argument("--all", action="store_true", help="parse every planned act whose three files are downloaded")
    ap.add_argument("--limit", type=int, default=0, help="parse at most N acts (sorted by actid)")
    ap.add_argument("--jobs", type=int, default=4, help="processes (max 4)")
    ap.add_argument("--force", action="store_true", help="ignore the up-to-date check")
    args = ap.parse_args(argv)
    if not args.all and not args.sr:
        ap.error("give --all or at least one --sr")
    jobs = max(1, min(4, args.jobs))
    t0 = time.time()

    plan = read_json(PLAN, None)
    if plan is None:
        print("cannot read %s" % PLAN, file=sys.stderr)
        return 2
    manifest = load_manifest()
    wanted = set(args.sr)
    acts = [a for a in plan["planned"] if args.all or a["sr"] in wanted]
    unknown = wanted - {a["sr"] for a in plan["planned"]}
    if unknown:
        print("SR not in plan: %s" % ", ".join(sorted(unknown)))

    script_mtime = SCRIPT.stat().st_mtime_ns
    summary_path = PARSED / "summary.json"
    old_summary = read_json(summary_path, {}).get("acts", {})
    summary_mtime = summary_path.stat().st_mtime_ns if summary_path.exists() else 0

    complete, incomplete, stale = [], 0, 0
    for a in sorted(acts, key=lambda x: actid_of(x["abs"])):
        entries = {}
        for lang in LANGS:
            m = manifest.get((a["abs"], lang))
            if m is None or not (ROOT / m["path"]).is_file():
                entries = None
                break
            if m["cons"] != a["cons"] or m["url"] != a.get("files", {}).get(lang, m["url"]):
                stale += 1
                entries = None
                break
            entries[lang] = m
        if entries is None:
            incomplete += 1
        else:
            complete.append((a, entries))
    if args.limit > 0:
        complete = complete[: args.limit]
    print("planned acts selected: %d; fully downloaded: %d; skipped (files missing or stale): %d (stale: %d)"
          % (len(acts), len(complete), incomplete, stale))

    todo, kept, attempted = [], {}, set()
    for a, entries in complete:
        actid = actid_of(a["abs"])
        for lang in LANGS:
            m = entries[lang]
            attempted.add((actid, lang))
            out = PARSED / actid / (lang + ".json")
            fresh = False
            if out.exists() and not args.force:
                om = out.stat().st_mtime_ns
                fresh = (om > (ROOT / m["path"]).stat().st_mtime_ns and om > script_mtime
                         and summary_mtime >= om and lang in old_summary.get(actid, {}))
            if fresh:
                kept.setdefault(actid, {})[lang] = old_summary[actid][lang]
            else:
                todo.append({"actid": actid, "lang": lang, "path": m["path"], "sr": a["sr"], "abs": a["abs"],
                             "cons": a["cons"], "sha256": m["sha256"], "size": m["bytes"]})
    print("files to parse: %d; up to date: %d" % (len(todo), sum(len(v) for v in kept.values())))

    todo.sort(key=lambda j: (-j["size"], j["actid"], j["lang"]))  # big files first: better balance
    results = []
    if todo:
        if jobs > 1 and len(todo) > 1:
            with Pool(min(jobs, len(todo)), maxtasksperchild=40) as pool:
                for r in pool.imap_unordered(work, todo, chunksize=1):
                    results.append(r)
        else:
            results = [work(j) for j in todo]

    # merge summary: previous entries whose output still exists, kept entries, new results
    entries = {}
    for actid, langs in old_summary.items():
        for lang, st in langs.items():
            if (PARSED / actid / (lang + ".json")).exists() and (actid, lang) not in attempted:
                entries.setdefault(actid, {})[lang] = st
    for actid, langs in kept.items():
        entries.setdefault(actid, {}).update(langs)
    errors_old = {}
    for line in (PARSED / "errors.jsonl").read_text(encoding="utf-8").splitlines() if (PARSED / "errors.jsonl").exists() else []:
        if line.strip():
            e = json.loads(line)
            errors_old[(e["actid"], e["lang"])] = e
    for key in attempted:
        errors_old.pop(key, None)
    n_ok = n_err = 0
    for r in results:
        if r["ok"]:
            entries.setdefault(r["actid"], {})[r["lang"]] = r["stats"]
            n_ok += 1
        else:
            errors_old[(r["actid"], r["lang"])] = {k: r[k] for k in ("actid", "lang", "path", "error")}
            n_err += 1
            print("ERROR %s/%s: %s" % (r["actid"], r["lang"], r["error"]), file=sys.stderr)
    PARSED.mkdir(parents=True, exist_ok=True)
    write_json(summary_path, build_summary(entries))
    with open(PARSED / "errors.jsonl", "w", encoding="utf-8") as f:
        for key in sorted(errors_old):
            f.write(json.dumps(errors_old[key], sort_keys=True, ensure_ascii=False) + "\n")
    print("parsed ok: %d; errors: %d; elapsed %.1fs" % (n_ok, n_err, time.time() - t0))
    return 0 if n_err == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
