#!/usr/bin/env python3
"""Tier B cross-language figure comparison across DE, FR, and IT Fedlex AKN XML.

Usage (always run isolated, standard library only):

    python3 -I tools/tierb_figures.py --sr 101 --sr 172.021 --sr 220 --no-write --print-examples 15
    python3 -I tools/tierb_figures.py --all
    python3 -I tools/tierb_figures.py --all --sample 60 --seed 42

Tier B is heuristic and never mixed into Tier A numbers.
Writes only to:
  - results/tierb_figures.csv.gz (gzip mtime=0)
  - results/tierb_figures_summary.json
  - council/precision/tierb_figures_sample.json (only when --sample N is given)
"""
import argparse
import collections
import csv
import gzip
import io
import json
import os
import random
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
RESULTS = ROOT / "results"
PRECISION_OUT = ROOT / "council" / "precision" / "tierb_figures_sample.json"
LANGS = ("de", "fr", "it")
CTXS = ("body", "preamble", "transitional_final", "amending", "annex", "unknown")
FIG_TYPES = ("amount", "cross_ref", "date", "number", "percentage")

sys.setrecursionlimit(10000)

# --------------------------------------------------------------------------------------
# XML traversal and leaf provision text extraction
# --------------------------------------------------------------------------------------

NODE_KINDS = frozenset(
    """book part title chapter subchapter section subsection subdivision level article
    paragraph item point subparagraph hcontainer transitional proviso preface preamble
    conclusions attachment annex""".split()
)
PROVISION_KINDS = frozenset({"article", "paragraph", "item", "point", "subparagraph"})
DROP_TAGS = frozenset({"meta", "authorialNote"})
DESIGNATION_TAGS = frozenset({"num", "heading"})
BLOCK_TAGS = frozenset({"p", "listIntroduction", "listWrapUp", "tr", "td", "th", "li", "block", "br", "eol"})
BLANK_RE = re.compile(r"[\s.…․‥·\u200b\ufeff\u00ad]*")
SUBJECT_INDEX_RE = re.compile(
    r"^(?:Sachverzeichnis|Sachregister|Index\s+(?:des\s+mati[èe]res|alphab[ée]tique)|Indice\s+(?:delle\s+materie|alfabetico))\b",
    re.IGNORECASE,
)


def local(tag):
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def actid_of(abs_uri):
    m = re.search(r"/(eli/.+)$", abs_uri)
    if not m:
        raise ValueError("no eli path in " + abs_uri)
    return m.group(1).replace("/", "_")


def is_blank(s):
    return BLANK_RE.fullmatch(unicodedata.normalize("NFC", s)) is not None


def clean_inline_ws(s):
    return " ".join(unicodedata.normalize("NFC", s).split())


def heading_text_of(el):
    h = next((c for c in el if local(c.tag) == "heading"), None)
    if h is None:
        return ""
    out = []

    def rec(x):
        if local(x.tag) in DROP_TAGS:
            return
        if x.text:
            out.append(x.text)
        for c in x:
            rec(c)
            if c.tail:
                out.append(c.tail)

    rec(h)
    return clean_inline_ws("".join(out))


_LEADING_PARA_SUP_RE = re.compile(
    r"^\s*\d+(?:[a-z]|bis|ter|quater|quinquies|sexies|septies|octies|novies|decies)?\s*$",
    re.IGNORECASE,
)


def extract_provisions_from_xml(path):
    """Return {eid: (raw_blocks_text, clean_excerpt_text)} for text-holding provisions."""
    data = Path(path).read_bytes()
    root = ET.fromstring(data)
    if local(root.tag) != "akomaNtoso":
        raise ValueError("root element is %r, not akomaNtoso" % local(root.tag))
    docs = [c for c in root if isinstance(c.tag, str)]
    if len(docs) != 1:
        raise ValueError("expected 1 doc under akomaNtoso, found %d" % len(docs))
    act = docs[0]

    provisions = {}
    seen = set()

    def collect_own_text(el):
        chunks = []

        def rec(x, is_root):
            t = local(x.tag)
            if t in DROP_TAGS:
                return
            if not is_root and t in DESIGNATION_TAGS:
                return
            if not is_root and t in NODE_KINDS and x.get("eId"):
                return
            is_blk = t in BLOCK_TAGS
            if is_blk:
                chunks.append("\n")
            if x.text:
                chunks.append(x.text)
            has_leading_text = bool(x.text and x.text.strip())
            for idx, c in enumerate(x):
                # Strip inline paragraph numbering <p><sup>1</sup> ...</p>
                if (
                    t == "p"
                    and idx == 0
                    and not has_leading_text
                    and local(c.tag) == "sup"
                    and len(c) == 0
                    and _LEADING_PARA_SUP_RE.match(c.text or "")
                ):
                    if c.tail:
                        chunks.append(c.tail)
                    continue
                rec(c, False)
                if c.tail:
                    chunks.append(c.tail)
            if is_blk:
                chunks.append("\n")

        rec(el, True)
        return unicodedata.normalize("NFC", "".join(chunks))

    def walk(el):
        t = local(el.tag)
        if t in DROP_TAGS:
            return
        if t not in PROVISION_KINDS:
            htxt = heading_text_of(el)
            if htxt and SUBJECT_INDEX_RE.match(htxt):
                return
        eid = el.get("eId")
        if t in PROVISION_KINDS and eid:
            if eid not in seen:
                seen.add(eid)
                raw = collect_own_text(el)
                clean = clean_inline_ws(raw)
                if not is_blank(clean):
                    provisions[eid] = (raw, clean)
        if t in DESIGNATION_TAGS:
            return
        for c in el:
            walk(c)

    walk(act)
    return provisions


# --------------------------------------------------------------------------------------
# Figure extraction and normalisation
# --------------------------------------------------------------------------------------

MONTHS = {
    # 01
    "januar": 1, "jänner": 1, "jan": 1, "janvier": 1, "janv": 1, "gennaio": 1, "gen": 1,
    # 02
    "februar": 2, "febr": 2, "feb": 2, "février": 2, "fevrier": 2, "févr": 2, "fevr": 2,
    "fév": 2, "fev": 2, "febbraio": 2, "febbr": 2,
    # 03
    "märz": 3, "maerz": 3, "mars": 3, "marzo": 3, "mar": 3,
    # 04
    "april": 4, "apr": 4, "avril": 4, "avr": 4, "aprile": 4,
    # 05
    "mai": 5, "maggio": 5, "mag": 5,
    # 06
    "juni": 6, "juin": 6, "giugno": 6, "giu": 6,
    # 07
    "juli": 7, "juillet": 7, "juil": 7, "luglio": 7, "lug": 7,
    # 08
    "august": 8, "aug": 8, "août": 8, "aout": 8, "agosto": 8, "ago": 8,
    # 09
    "september": 9, "sept": 9, "sep": 9, "septembre": 9, "settembre": 9, "set": 9,
    # 10
    "oktober": 10, "okt": 10, "octobre": 10, "oct": 10, "ottobre": 10, "ott": 10,
    # 11
    "november": 11, "nov": 11, "novembre": 11,
    # 12
    "dezember": 12, "dez": 12, "décembre": 12, "decembre": 12, "déc": 12, "dec": 12,
    "dicembre": 12, "dic": 12,
}

_MONTH_ALT = "|".join(sorted((re.escape(k) for k in MONTHS), key=len, reverse=True))

# Swiss number core (no newline inside thousand sep; horizontal space / NBSP / NNBSP / thin space / apostrophe)
_THOU_SEP = r"[ \u00a0\u202f\u2009'’]"
_NUM_CORE = (
    r"(?:"
    r"[1-9]\d{0,2}(?:" + _THOU_SEP + r"\d{3})+(?:[.,]\d+)?"
    r"|[1-9]\d{0,2}(?:\.\d{3})+(?:,\d+)?(?![.\d])"
    r"|\d+(?:[.,]\d+)?"
    r")"
    r"(?:[.,][—–-]+)?"
)

_ORD_SUFFIX = r"(?:er|re|ère|e|ème|ᵉʳ|ʳᵉ|ᵉ|[ \u00a0\u202f]*[°ºª](?![CFK]\b))"
_RANGE_CONN = r"(?:bis|à|a|[–—−-]|und|oder|et|ou|e|ed|o)"
_CURR_PREFIX = r"(?:CHF|SFr\.|sFr\.|Fr\.|fr\.)"
_CURR_SUFFIX = r"(?:CHF\b|SFr\.|sFr\.|Franken\b|Fr\.(?!\w)|francs?\b|franchi\b|franco\b)"
_PCT_UNIT = r"(?:%|Prozent(?:en|e|s)?\b|pour[- ]cent\b|pourcents?\b|per[ \u00a0\u202f]+cento\b|percento\b)"

# Sentence ordinals ("1re phrase", "2e phrase", "1. Satz", "Satz 2", "1° periodo"):
# FR uses numeric ordinals ("1re phrase") where DE/IT use ordinal words ("erster Satz", "primo periodo").
SENTENCE_REF_RE = re.compile(
    r"(?:"
    r"(?<!\w)\d+(?:\.|" + _ORD_SUFFIX + r")?[ \u00a0\u202f]+(?:phrases?|Satz|Sätze[n]?|period[oi])\b"
    r"|\b(?:phrases?|Satz|Sätze[n]?|period[oi])[ \u00a0\u202f]+\d+(?:[ \u00a0\u202f]*(?:[,;]|[–—−-]|\b(?:bis|à|a|und|oder|et|ou|e|o)\b)[ \u00a0\u202f]*\d+)*\b"
    r")",
    re.IGNORECASE,
)

# Cross-reference grammar
_REF_HEAD = (
    r"\b(?:"
    r"Art\.|Artikel[ns]?|art\.|articles?|articol[oi]|§§?"
    r"|Abs\.|Absatz(?:es)?|Absätze[n]?|al\.|alinéas?|cpv\.|capovers[oi]"
    r"|Ziff\.|Ziffern?|ch\.|chiffres?|nn?\.|n[°º]|numer[oi]"
    r")"
)
_LATIN_MULT = r"(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|decies)"
_REF_SUB_WORDS = (
    r"(?:"
    r"Abs\.|Absatz(?:es)?|Absätze[n]?|al\.|alinéas?|cpv\.|capovers[oi]"
    r"|Ziff\.|Ziffern?|ch\.|chiffres?|nn?\.|n[°º]|numer[oi]"
    r"|Bst\.|Buchstaben?|let\.|lettres?|lett\.|letter[ae]|lit\."
    r")"
)
# No space before _LATIN_MULT so German range "20 bis 26" treats "bis" as range word, not "20bis"
_REF_NUM_ITEM = r"\d+(?:" + _LATIN_MULT + r"|[a-z])?(?!\w)"
_REF_ALPHA_ITEM = r"[a-z](?:" + _LATIN_MULT + r")?(?!\w)"
_REF_PREP = r"(?:(?:agli|alle|ai|all['’]|aux|au|des|der|von|vom|du|de[ \u00a0\u202f]+l['’]|della|del|dello|dell['’])[ \u00a0\u202f]*)?"
_REF_CONJ = r"(?:und|oder|sowie|ainsi[ \u00a0\u202f]+que|et|ou|e|ed|o)"
_REF_CONNECTOR = (
    r"(?:"
    r"[,;](?:[ \u00a0\u202f]*" + _REF_CONJ + r"\b)?"
    r"|[–—−-]"
    r"|\b(?:bis|à|a|al|au|aux|" + _REF_CONJ + r")\b"
    r")[ \u00a0\u202f]*" + _REF_PREP
)
_REF_CHAIN = (
    _REF_HEAD
    + r"[ \u00a0\u202f]*"
    + _REF_NUM_ITEM
    + r"(?:[ \u00a0\u202f]*(?:"
    + _REF_CONNECTOR + r"(?:" + _REF_SUB_WORDS + r"[ \u00a0\u202f]*)?(?:" + _REF_NUM_ITEM + r"|" + _REF_ALPHA_ITEM + r")"
    + r"|" + _REF_SUB_WORDS + r"[ \u00a0\u202f]*(?:" + _REF_NUM_ITEM + r"|" + _REF_ALPHA_ITEM + r")"
    + r"))*"
)

_PRE_ORD_REF = (
    r"(?<!\w)(\d+)(?:\.|" + _ORD_SUFFIX + r")?[ \u00a0\u202f]+"
    r"(?:Absatz(?:es)?|Abs\.|alinéas?|al\.|capovers[oi]|cpv\.|Artikel[ns]?|articles?|articol[oi]|Ziffern?|chiffres?|numer[oi])\b"
)

DATE_TEXT_RE = re.compile(
    r"(?<![\d.])([0-3]?\d)(?:\.|" + _ORD_SUFFIX + r")?[ \u00a0\u202f]+"
    r"(" + _MONTH_ALT + r")\.?[ \u00a0\u202f]+(\d{4})(?!\d)",
    re.IGNORECASE,
)
DATE_NUM_RE = re.compile(r"(?<![\d.])([0-3]?\d)\.([01]?\d)\.(\d{4})(?![\d.])")

AMT_PAIR_SUFFIX_RE = re.compile(
    r"(?<!\d)(" + _NUM_CORE + r")[ \u00a0\u202f]*" + _RANGE_CONN + r"[ \u00a0\u202f]*(" + _NUM_CORE + r")[ \u00a0\u202f]*" + _CURR_SUFFIX,
    re.IGNORECASE,
)
AMT_PREFIX_PAIR_RE = re.compile(
    r"(?<!\w)" + _CURR_PREFIX + r"[ \u00a0\u202f]*(" + _NUM_CORE + r")[ \u00a0\u202f]*" + _RANGE_CONN + r"[ \u00a0\u202f]*(?:" + _CURR_PREFIX + r"[ \u00a0\u202f]*)?(" + _NUM_CORE + r")",
)
AMT_PREFIX_RE = re.compile(r"(?<!\w)" + _CURR_PREFIX + r"[ \u00a0\u202f]*(" + _NUM_CORE + r")")
AMT_SUFFIX_RE = re.compile(r"(?<!\d)(" + _NUM_CORE + r")[ \u00a0\u202f]*" + _CURR_SUFFIX)

PCT_PAIR_RE = re.compile(
    r"(?<!\d)(" + _NUM_CORE + r")[ \u00a0\u202f]*" + _RANGE_CONN + r"[ \u00a0\u202f]*(" + _NUM_CORE + r")[ \u00a0\u202f]*" + _PCT_UNIT,
    re.IGNORECASE,
)
PCT_SINGLE_RE = re.compile(r"(?<!\d)(" + _NUM_CORE + r")[ \u00a0\u202f]*" + _PCT_UNIT, re.IGNORECASE)

REF_CHAIN_RE = re.compile(_REF_CHAIN)
PRE_ORD_REF_RE = re.compile(_PRE_ORD_REF, re.IGNORECASE)
INT_IN_REF_RE = re.compile(r"\d+")

# Untagged list numbering at the start of a block line, e.g. "<p>1. Text...</p>" (run AFTER dates)
BLOCK_LIST_NUM_RE = re.compile(r"(?m)^[ \t\u00a0\u202f]*\d+[.)][ \t\u00a0\u202f]+(?=[A-ZÄÖÜÀÂÇÉÈÊËÎÏÔÙÛÜÌÒÙa-zäöüàâçéèêëîïôùûüìòù])")

# Multi-dot code like SR 211.112.2 (2+ dots, not a pure 1.000.000 thousand-grouped number)
MULTIDOT_CODE_RE = re.compile(r"(?<!\d)\d+(?:\.\d+){2,}(?!\d)")
THOU_DOT_FULL_RE = re.compile(r"^[1-9]\d{0,2}(?:\.\d{3})+$")

ORD_NUM_RE = re.compile(r"(?<!\d)(\d+)" + _ORD_SUFFIX)
PLAIN_NUM_RE = re.compile(r"(?<!\d)(" + _NUM_CORE + r")(?:" + _LATIN_MULT + r"|[a-z])?(?!\d)")


def norm_num(raw):
    """Normalise a matched numeric string to canonical integer/decimal form."""
    s = re.sub(r"[.,][—–-]+$", "", raw.strip())
    s = re.sub(r"[ \u00a0\u202f\u2009'’]", "", s)
    if "." in s and "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    elif "." in s:
        if THOU_DOT_FULL_RE.match(s):
            s = s.replace(".", "")
    if "." in s:
        ip, fp = s.split(".", 1)
        ip = ip.lstrip("0") or "0"
        fp = fp.rstrip("0")
        return ip + "." + fp if fp else ip
    return s.lstrip("0") or "0"


def format_token(ftype, val):
    if ftype == "date":
        return val
    if ftype == "amount":
        return "CHF " + val
    if ftype == "percentage":
        return val + "%"
    # Cross-reference numbers normalise to numbers only ("Art. 41" -> "41"), avoiding chain-break noise
    return val


def extract_figures(raw_text):
    """Extract ordered list of (pos, ftype, canonical_token) from raw_text."""
    chars = list(raw_text)
    found = []

    def blank_span(a, b):
        for i in range(a, b):
            if chars[i] != "\n":
                chars[i] = " "

    def run_step(rx, handler):
        cur = "".join(chars)
        spans = []
        for m in rx.finditer(cur):
            res = handler(m)
            if res is not None:
                spans.append((m.start(), m.end(), res))
        for a, b, items in spans:
            blank_span(a, b)
            for ftype, val in items:
                found.append((a, ftype, format_token(ftype, val)))

    # 0. Mask sentence-number ordinals ("1re phrase" / "Satz 1")
    run_step(SENTENCE_REF_RE, lambda m: [])

    # 1. Textual dates
    def _on_date_text(m):
        day = int(m.group(1))
        mkey = m.group(2).rstrip(".").lower()
        month = MONTHS.get(mkey)
        year = int(m.group(3))
        if month and 1 <= day <= 31 and 1000 <= year <= 2999:
            return [("date", "%04d-%02d-%02d" % (year, month, day))]
        return None

    run_step(DATE_TEXT_RE, _on_date_text)

    # 2. Numeric dates DD.MM.YYYY
    def _on_date_num(m):
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= day <= 31 and 1 <= month <= 12 and 1800 <= year <= 2100:
            return [("date", "%04d-%02d-%02d" % (year, month, day))]
        return None

    run_step(DATE_NUM_RE, _on_date_num)

    # 3. Amounts (pairs before singles)
    for rx in (AMT_PAIR_SUFFIX_RE, AMT_PREFIX_PAIR_RE):
        run_step(rx, lambda m: [("amount", norm_num(m.group(1))), ("amount", norm_num(m.group(2)))])
    for rx in (AMT_PREFIX_RE, AMT_SUFFIX_RE):
        run_step(rx, lambda m: [("amount", norm_num(m.group(1)))])

    # 4. Percentages (pairs before singles)
    run_step(PCT_PAIR_RE, lambda m: [("percentage", norm_num(m.group(1))), ("percentage", norm_num(m.group(2)))])
    run_step(PCT_SINGLE_RE, lambda m: [("percentage", norm_num(m.group(1)))])

    # 5. Cross-references
    def _on_ref_chain(m):
        nums = [n.lstrip("0") or "0" for n in INT_IN_REF_RE.findall(m.group(0))]
        return [("cross_ref", n) for n in nums] if nums else None

    run_step(REF_CHAIN_RE, _on_ref_chain)
    run_step(PRE_ORD_REF_RE, lambda m: [("cross_ref", m.group(1).lstrip("0") or "0")])

    # 6. Mask untagged block list markers ("<p>1. Foo</p>") after dates/refs are claimed
    run_step(BLOCK_LIST_NUM_RE, lambda m: [])

    # 7. Multi-dot SR/classification codes (e.g. 211.112.2) that are not thousand-separated integers
    run_step(
        MULTIDOT_CODE_RE,
        lambda m: [("number", m.group(0))] if not THOU_DOT_FULL_RE.match(m.group(0)) else None,
    )

    # 8. Remaining numeric ordinals (1er, 1°, 2e -> integer)
    run_step(ORD_NUM_RE, lambda m: [("number", m.group(1).lstrip("0") or "0")])

    # 9. General integers and decimals
    run_step(PLAIN_NUM_RE, lambda m: [("number", norm_num(m.group(1)))])

    found.sort(key=lambda x: x[0])
    return found


# --------------------------------------------------------------------------------------
# Excerpt builder (<= 200 chars, windowed around first differing figure if text > 200)
# --------------------------------------------------------------------------------------


def make_excerpt(clean_text, raw_text, tokens, focus_tokens, max_len=200):
    if len(clean_text) <= max_len:
        return clean_text
    focus_raw_pos = None
    for pos, _, tok in tokens:
        if tok in focus_tokens:
            focus_raw_pos = pos
            break
    if focus_raw_pos is None and tokens:
        focus_raw_pos = tokens[0][0]
    if focus_raw_pos is None:
        return clean_text[: max_len - 1] + "…"
    prefix_clean = clean_inline_ws(raw_text[:focus_raw_pos])
    center = len(prefix_clean)
    half = (max_len - 2) // 2
    start = max(0, center - half)
    if start == 0:
        return clean_text[: max_len - 1] + "…"
    if start + (max_len - 1) >= len(clean_text):
        tail = clean_text[-(max_len - 1) :]
        return "…" + tail
    body = clean_text[start : start + (max_len - 2)]
    return "…" + body + "…"


# --------------------------------------------------------------------------------------
# Per-act comparison worker
# --------------------------------------------------------------------------------------


def load_ctx_map(actid):
    """eid -> ctx from .cache/parsed/<actid>/<lang>.json when available."""
    ctx_map = {}
    for lang in ("it", "fr", "de"):
        p = PARSED / actid / (lang + ".json")
        if p.is_file():
            try:
                doc = json.loads(p.read_text(encoding="utf-8"))
                for n in doc.get("nodes", ()):
                    eid = n.get("eid")
                    ctx = n.get("ctx")
                    if eid and ctx:
                        ctx_map[eid] = ctx
            except (OSError, ValueError):
                pass
    return ctx_map


def fmt_multiset(counter):
    items = []
    for tok in sorted(counter):
        for _ in range(counter[tok]):
            items.append(tok)
    return "; ".join(items)


def process_act(job):
    actid = job["actid"]
    sr = job["sr"]
    paths = job["paths"]
    try:
        per_lang = {lang: extract_provisions_from_xml(ROOT / paths[lang]) for lang in LANGS}
        ctx_map = load_ctx_map(actid)

        common_eids = sorted(set(per_lang["de"]) & set(per_lang["fr"]) & set(per_lang["it"]))
        rows = []
        ctx_counts = {c: [0, 0] for c in CTXS}
        extracted_by_type = {ft: {l: 0 for l in LANGS} for ft in FIG_TYPES}
        diffs_by_type = {ft: 0 for ft in FIG_TYPES}
        with_figures = 0

        for eid in common_eids:
            ctx = ctx_map.get(eid, "unknown")
            if ctx not in ctx_counts:
                ctx = "unknown"
            ctx_counts[ctx][0] += 1

            toks = {}
            multisets = {}
            tok_types_in_provision = collections.defaultdict(set)
            any_fig = False
            for lang in LANGS:
                raw, _ = per_lang[lang][eid]
                extracted = extract_figures(raw)
                toks[lang] = extracted
                if extracted:
                    any_fig = True
                ms = collections.Counter()
                for _, ftype, tok in extracted:
                    ms[tok] += 1
                    tok_types_in_provision[tok].add(ftype)
                    extracted_by_type[ftype][lang] += 1
                multisets[lang] = ms

            if any_fig:
                with_figures += 1

            ms_de, ms_fr, ms_it = multisets["de"], multisets["fr"], multisets["it"]
            if ms_de == ms_fr == ms_it:
                continue

            ctx_counts[ctx][1] += 1
            if ms_de == ms_fr:
                diff_class, odd_lang = "odd_one_out", "it"
            elif ms_de == ms_it:
                diff_class, odd_lang = "odd_one_out", "fr"
            elif ms_fr == ms_it:
                diff_class, odd_lang = "odd_one_out", "de"
            else:
                diff_class, odd_lang = "all_differ", ""

            all_toks = set(ms_de) | set(ms_fr) | set(ms_it)
            focus = {t for t in all_toks if not (ms_de[t] == ms_fr[t] == ms_it[t])}

            differing_type_set = set()
            for t in focus:
                types_for_t = tok_types_in_provision[t]
                # Prefer cross_ref attribution if token was recognised as a cross_ref in any language
                if "cross_ref" in types_for_t and "number" in types_for_t and len(types_for_t) == 2:
                    differing_type_set.add("cross_ref")
                else:
                    differing_type_set.update(types_for_t)
            differing_types = sorted(differing_type_set)
            for ft in differing_types:
                diffs_by_type[ft] += 1

            excerpts = {}
            for lang in LANGS:
                raw, clean = per_lang[lang][eid]
                excerpts[lang] = make_excerpt(clean, raw, toks[lang], focus, 200)

            rows.append({
                "actid": actid,
                "sr": sr,
                "eid": eid,
                "ctx": ctx,
                "diff_class": diff_class,
                "odd_lang": odd_lang,
                "diff_types": ";".join(differing_types),
                "figures_de": fmt_multiset(ms_de),
                "figures_fr": fmt_multiset(ms_fr),
                "figures_it": fmt_multiset(ms_it),
                "excerpt_de": excerpts["de"],
                "excerpt_fr": excerpts["fr"],
                "excerpt_it": excerpts["it"],
            })

        return {
            "ok": True,
            "actid": actid,
            "compared": len(common_eids),
            "with_figures": with_figures,
            "rows": rows,
            "ctx_counts": ctx_counts,
            "extracted_by_type": extracted_by_type,
            "diffs_by_type": diffs_by_type,
        }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "actid": actid, "sr": sr, "error": "%s: %s" % (type(exc).__name__, exc)}


# --------------------------------------------------------------------------------------
# I/O helpers and CLI driver
# --------------------------------------------------------------------------------------


def load_manifest():
    out = {}
    if MANIFEST.exists():
        with open(MANIFEST, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    x = json.loads(line)
                except ValueError:
                    continue
                out[(x["abs"], x["lang"])] = x
    return out


def write_gzip_deterministic(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buf, mtime=0, compresslevel=9) as g:
        g.write(text.encode("utf-8"))
    data = buf.getvalue()
    if path.exists() and path.read_bytes() == data:
        return
    tmp = path.with_name(path.name + ".tmp%d" % os.getpid())
    tmp.write_bytes(data)
    os.replace(tmp, path)


def write_json_atomic(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp%d" % os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, sort_keys=True, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


CSV_FIELDS = (
    "actid", "sr", "eid", "ctx", "diff_class", "odd_lang", "diff_types",
    "figures_de", "figures_fr", "figures_it",
    "excerpt_de", "excerpt_fr", "excerpt_it",
)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Tier B cross-language figure comparison")
    ap.add_argument("--sr", action="append", default=[], help="SR number to process (repeatable)")
    ap.add_argument("--pilot", action="store_true", help="process the three pilot acts (SR 101, 172.021, 220)")
    ap.add_argument("--all", action="store_true", help="process all downloaded acts (default when --sr/--pilot omitted)")
    ap.add_argument("--limit", type=int, default=0, help="process at most N acts (sorted by actid)")
    ap.add_argument("--jobs", type=int, default=4, help="worker processes (max 4)")
    ap.add_argument("--sample", type=int, default=0, help="write N random rows to council/precision/tierb_figures_sample.json")
    ap.add_argument("--seed", type=int, default=42, help="PRNG seed for --sample")
    ap.add_argument("--print-examples", type=int, default=0, help="print up to K example rows to stdout")
    ap.add_argument("--no-write", action="store_true", help="dry-run without writing results/")
    args = ap.parse_args(argv)

    t0 = time.time()
    jobs_n = max(1, min(4, args.jobs))

    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    manifest = load_manifest()
    wanted = set(args.sr)
    if args.pilot:
        wanted.update(("101", "172.021", "220"))
    use_all = args.all or not wanted
    selected_acts = [a for a in plan["planned"] if use_all or a["sr"] in wanted]

    jobs = []
    skipped_incomplete = 0
    for a in sorted(selected_acts, key=lambda x: actid_of(x["abs"])):
        paths = {}
        total_size = 0
        ok = True
        for lang in LANGS:
            m = manifest.get((a["abs"], lang))
            if m is None or not (ROOT / m["path"]).is_file():
                ok = False
                break
            if m["cons"] != a["cons"] or m["url"] != a.get("files", {}).get(lang, m["url"]):
                ok = False
                break
            paths[lang] = m["path"]
            total_size += m.get("bytes", 0)
        if not ok:
            skipped_incomplete += 1
            continue
        jobs.append({
            "actid": actid_of(a["abs"]),
            "sr": a["sr"],
            "abs": a["abs"],
            "paths": paths,
            "size": total_size,
        })

    if args.limit > 0:
        jobs = jobs[: args.limit]

    work_order = sorted(jobs, key=lambda j: (-j["size"], j["actid"]))
    results = []
    if work_order:
        if jobs_n > 1 and len(work_order) > 1:
            with Pool(min(jobs_n, len(work_order)), maxtasksperchild=50) as pool:
                for r in pool.imap_unordered(process_act, work_order, chunksize=2):
                    results.append(r)
        else:
            results = [process_act(j) for j in work_order]

    results.sort(key=lambda r: r["actid"])

    all_rows = []
    acts_processed = 0
    acts_errors = 0
    provisions_compared = 0
    provisions_with_figures = 0
    ctx_totals = {c: [0, 0] for c in CTXS}
    extracted_totals = {ft: {l: 0 for l in LANGS} for ft in FIG_TYPES}
    diffs_by_type = {ft: 0 for ft in FIG_TYPES}

    for r in results:
        if not r["ok"]:
            acts_errors += 1
            print("ERROR %s (SR %s): %s" % (r["actid"], r["sr"], r["error"]), file=sys.stderr)
            continue
        acts_processed += 1
        provisions_compared += r["compared"]
        provisions_with_figures += r["with_figures"]
        all_rows.extend(r["rows"])
        for c in CTXS:
            ctx_totals[c][0] += r["ctx_counts"][c][0]
            ctx_totals[c][1] += r["ctx_counts"][c][1]
        for ft in FIG_TYPES:
            diffs_by_type[ft] += r["diffs_by_type"][ft]
            for l in LANGS:
                extracted_totals[ft][l] += r["extracted_by_type"][ft][l]

    all_rows.sort(key=lambda row: (row["actid"], row["eid"]))

    by_class = {"odd_one_out": 0, "all_differ": 0}
    by_odd_lang = {"de": 0, "fr": 0, "it": 0}
    for row in all_rows:
        by_class[row["diff_class"]] += 1
        if row["odd_lang"]:
            by_odd_lang[row["odd_lang"]] += 1

    elapsed = round(time.time() - t0, 3)

    summary = {
        "acts_planned_selected": len(selected_acts),
        "acts_processed": acts_processed,
        "acts_skipped_incomplete": skipped_incomplete,
        "acts_errors": acts_errors,
        "provisions_compared": provisions_compared,
        "provisions_with_figures": provisions_with_figures,
        "provisions_with_differences": len(all_rows),
        "by_class": by_class,
        "by_odd_lang": by_odd_lang,
        "by_ctx": {
            c: {
                "provisions_compared": ctx_totals[c][0],
                "with_differences": ctx_totals[c][1],
            }
            for c in CTXS
        },
        "differences_by_ctx": {c: ctx_totals[c][1] for c in CTXS},
        "by_figure_type": {
            ft: {
                "extracted_de": extracted_totals[ft]["de"],
                "extracted_fr": extracted_totals[ft]["fr"],
                "extracted_it": extracted_totals[ft]["it"],
                "provisions_with_difference": diffs_by_type[ft],
            }
            for ft in FIG_TYPES
        },
        "differences_by_figure_type": diffs_by_type,
        "elapsed_seconds": elapsed,
    }

    if not args.no_write:
        sio = io.StringIO()
        writer = csv.DictWriter(sio, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in all_rows:
            writer.writerow(row)
        write_gzip_deterministic(RESULTS / "tierb_figures.csv.gz", sio.getvalue())
        write_json_atomic(RESULTS / "tierb_figures_summary.json", summary)

        if args.sample > 0:
            rng = random.Random(args.seed)
            k = min(args.sample, len(all_rows))
            sampled = rng.sample(all_rows, k) if k > 0 else []
            sample_doc = {
                "tier": "B",
                "task": "tierb_figures",
                "seed": args.seed,
                "requested_n": args.sample,
                "sample_size": len(sampled),
                "population": len(all_rows),
                "items": sampled,
            }
            write_json_atomic(PRECISION_OUT, sample_doc)

    print(
        "acts: %d processed (%d incomplete, %d errors); provisions: %d compared, %d diffs "
        "(odd_one_out=%d, all_differ=%d); body diffs=%d; elapsed=%.2fs"
        % (
            acts_processed,
            skipped_incomplete,
            acts_errors,
            provisions_compared,
            len(all_rows),
            by_class["odd_one_out"],
            by_class["all_differ"],
            ctx_totals["body"][1],
            elapsed,
        )
    )

    if args.print_examples > 0:
        # Spread examples across acts / contexts with body prioritized so we inspect representative rows
        rng = random.Random(args.seed)
        pool_rows = list(all_rows)
        picked = rng.sample(pool_rows, min(args.print_examples, len(pool_rows)))
        picked.sort(key=lambda r: (r["actid"], r["eid"]))
        for idx, row in enumerate(picked, 1):
            print(
                "\n[%d] SR %s | %s | ctx=%s | class=%s (odd=%s) | types=%s"
                % (idx, row["sr"], row["eid"], row["ctx"], row["diff_class"], row["odd_lang"] or "-", row["diff_types"])
            )
            print("  figures: DE=[%s] | FR=[%s] | IT=[%s]" % (row["figures_de"], row["figures_fr"], row["figures_it"]))
            print("  DE: %s" % row["excerpt_de"])
            print("  FR: %s" % row["excerpt_fr"])
            print("  IT: %s" % row["excerpt_it"])

    return 0 if acts_errors == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
