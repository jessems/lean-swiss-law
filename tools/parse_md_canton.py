#!/usr/bin/env python3
"""Cantonal Markdown parser: swisslaw-git .md -> .cache/cantons/parsed/<ct>/<slug>/<lang>.json

Usage (standard library only, isolated interpreter):

    python3 -I tools/parse_md_canton.py --all [--canton BE] [--limit N] [--jobs N]
    python3 -I tools/parse_md_canton.py --act be/101.1 [--act fr/10.1 ...]

Reads data/cantons/second_plan.json (tools/canton_plan.py) and the Markdown files of the third-party
rendering in .cache/swisslaw-git/ (untrusted data: only read, never executed). Parses the acts of
class `html` and `pdf` (the first two classes are listed in the plan only). Writes one JSON file per
act and language (schema: docs/CANTONS_SPEC.md section 2, rules: section 5), plus
.cache/cantons/parsed/summary.json (counts) and .cache/cantons/parsed/errors.jsonl.

Design notes
* Keys (`eid`) come from designations only, never from position, so that the same provision has the
  same key in every language: `art_<n>`, `art_<n>/para_<n>`, `<parent>/let_<label>`, `hd_<n>`.
* Structure is read line by line: front matter, one-line notice, `# title`, preamble, `##`..`######`
  headings, `#### Art. ..` articles, optional bold article heading, `<sup>n</sup>` paragraphs, list
  items (indent = nesting), HTML tables (text only, never nodes), footnote calls `[^id]` and
  definitions `[^id]: text` (footnote text never counts as node text).
* A heading closes the current article: later loose text does not belong to it.
* Repeal rules, ctx rules and designation normalisers are the constants and functions below; the
  same text, with counts from a full run, is docs/CANTONS_SPEC.md section 5.
* Output is deterministic (sorted keys, no timestamps, atomic writes): byte-identical across runs
  and across --jobs.
"""
import argparse
import hashlib
import html
import json
import os
import re
import sys
import unicodedata
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "data" / "cantons" / "second_plan.json"
SWISSLAW = ROOT / ".cache" / "swisslaw-git"
PARSED = ROOT / ".cache" / "cantons" / "parsed"

# --------------------------------------------------------------------------------------
# Rules (documented in docs/CANTONS_SPEC.md section 5; keep both in sync)
# --------------------------------------------------------------------------------------

#: Heading level (number of `#`) that carries an article / paragraph designation.
ARTICLE_LEVEL = 4

#: Footnote call and definition, as rendered by swisslaw-git.
FNCALL_RE = re.compile(r"\[\^([^\]\s]+)\]")
FNDEF_RE = re.compile(r"^\[\^([^\]\s]+)\]:\s?(.*)$")

#: Article heading line text (after `#### `): `Art. 5`, `Art.5`, `Art 7`, `Artikel 57`, `Article premier`,
#: `§ 3`, `Art. Art. 56b` (the duplicated word is tolerated).
ARTICLE_RE = re.compile(r"^(?:(?:Art(?:ikel|icle|icolo)?\.?)\s*)+(?P<d>.*)$|^§\s*(?P<p>.*)$", re.IGNORECASE)
_FIRST_WORDS = {"premier": "1", "première": "1", "1er": "1", "1ère": "1", "unique": "1", "einziger": "1", "erster": "1"}
_SUFFIX_WORD = r"(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|decies)"
#: `3 à 5`, `3-5`, `3 – 5`, `3 bis 5` (only with a digit on the right of `bis`), `3a–3c`.
RANGE_SPLIT_RE = re.compile(r"\s*(?:–|—|−|‑|(?<=\d)\s(?:à|au|bis)\s(?=\d))\s*", re.IGNORECASE)
HYPHEN_RANGE_RE = re.compile(r"^(\d+\s?[a-z]{0,10})\s*-\s*(\d+\s?[a-z]{0,10})$")
RANGE_PART_RE = re.compile(r"^(?:[at]\d+[a-z]?-)?\d+[a-z0-9._ ]*$")
#: Annex / transitional article prefix: `T1-1`, `A1-1`, `A1-1.2`, `TNa-1`, `A1a-1`.
PREFIXED_RE = re.compile(r"^([at]\d+[a-z]?)-(\d+[a-z0-9._]*)$")
ARTICLE_TOKEN_RE = re.compile(r"^[a-z0-9_]+$")

#: Cantons whose `pdf` acts get the keyword heading keys (`hd_abs_1`, see norm_heading_number): only VS, where both
#: languages render `1. Abschnitt:` / `Section 1:` (missing keys in pdf acts 1,046 -> 538); in FR and GR the other
#: language has no such heading and the rule would add keys on one side only (FR 653 -> 737, GR 1,094 -> 1,120).
KEYWORD_HEADING_CANTONS = frozenset({"VS"})

#: Numbered headings (`##`..`######`): the leading designation, normalised to `hd_<n>`.
HEADING_NUM_RE = re.compile(
    r"^(?P<n>"
    r"[AT]\d+[a-z]?(?:[.-]\d+[a-z]?)*\.?"          # A1, A1.1, A1-1, T1, T10
    r"|\d+[a-z]?(?:\.\d+[a-z]?)*\.?"               # 1, 3.2., 4a.1, 1981
    r"|[IVXLC]+\."                                  # II.
    r"|[A-Z]\."                                     # A. (single capital letter with a dot)
    r")(?=\s|$)"
)

#: Sup label of a paragraph: `1`, `1a`, `1bis`, `1<sup>bis</sup>`, `1.`, `2–3`, `3 & 4`, `3'`, `1.1`.
SUP_RE = re.compile(r"^<sup>((?:[^<]|<sup>[^<]*</sup>)*)</sup>")
LABEL_ELLIPSIS_RE = re.compile(r"^(.*?\d[a-z]*)\s*(…|\.\.\.)$")
PARA_LABEL_RE = re.compile(r"^(\d+[a-z]{0,12})\.?$")
PARA_RANGE_RE = re.compile(r"^(\d+[a-z]{0,12})\s*(?:–|—|−|-|&|\+|à|au|bis)\s*(\d+[a-z]{0,12})$")
PARA_DOTTED_RE = re.compile(r"^(\d+)\.(\d+)$")
PARA_PRIME_RE = re.compile(r"^(\d+[a-z]{0,12})'$")
#: `<sup>d)</sup>` (VS/FR PDF-derived lists): a list item label, not a paragraph.
SUP_LETTER_RE = re.compile(r"^([a-z]{1,2})\)$")

#: List item (indent = nesting) and its label forms.
LIST_RE = re.compile(r"^(\s*)-\s+(.*)$")
_LIST_NUM = r"\d+(?:\\?\.\d+)*[a-z]{0,3}"
LIST_LABELS = (
    # numeric: `1\.`, `1\.1.`, `10\.`, `4\.<sup>bis</sup>`
    re.compile(r"^(?P<l>" + _LIST_NUM + r"(?:<sup>[a-z]+</sup>)?)\\?\.(?=[\s\[]|$)"),
    # numeric without final dot: `1\.1 Text` (needs an inner dot)
    re.compile(r"^(?P<l>\d+\\?\.\d+(?:\\?\.\d+)*[a-z]?)(?=\s)"),
    # letter + `)`: `a)`, `aa)`, `a1)`, `b<sup>bis</sup>)`, `c)<sup>bis</sup>`
    re.compile(r"^(?P<l>[a-z]{1,2}\d{0,2}(?:<sup>[a-z]+</sup>)?)\)(?:<sup>(?P<s>[a-z]+)</sup>)?(?=[\s\[<]|$)"),
    # letter / roman + `.`: `a.`, `ii.`, `a.1.`, and upper-case roman `I.`, `IV.` (key lower-cased)
    re.compile(r"^(?P<l>(?:[a-z]|[ivx]{2,4}|[IVX]{1,4})(?:\.\d+)*)\.(?=[\s\[]|$)"),
)
#: BE only: label without punctuation (`- a das Französische`, `- a1 ...`, `- 1 Basispaket`, `- b–d …`).
LIST_BARE_BE = re.compile(r"^(?P<l>[a-z]\d{0,2}|\d{1,3})(?=\s|$)")
LIST_BARE_BE_RANGE = re.compile(r"^(?P<l>[a-z]\d{0,2}\s*[–−-]\s*[a-z]\d{0,2})(?=\s|$)")

#: Repeal rules (live = false). Texts are compared after removing footnote calls, tags, markdown escapes.
DOTS_RE = re.compile(r"^[\s.…·;,:()\[\]*–—-]*$")
#: `… (gegenstandslos gewordenes Übergangsrecht)`: an ellipsis followed by a short remark in brackets.
ELLIPSIS_REMARK_RE = re.compile(r"^(?:…|\.\.\.)\s*\([^()]{1,80}\)\s*[.;]?$")
#: A repeal word as the whole text of a node (optionally in brackets, with a full stop).
REPEAL_WORDS = (
    r"aufgehoben(?:e[rsmn]?)?"             # de
    r"|abrogé(?:e|s|es)?"                  # fr
    r"|abrogat[oaie]"                      # it
    r"|abolì|abolida|abolids|abolidas"     # rm (abolì, abolida(s), abolids)
    r"|abrogà|abrogada|abrogads|abrogadas"  # rm (loan forms, not seen so far; harmless)
)
REPEAL_WORD_RE = re.compile(r"^[\[(]?\s*(?:" + REPEAL_WORDS + r")\s*[\])]?\s*[.;]?$", re.IGNORECASE)
#: PDF-derived texts keep footnote numbers glued to the word: `Aufgehoben.3`, `Abrogé2`, `Aufgehoben 1,3`.
REPEAL_WORD_FNNUM_RE = re.compile(
    r"^[\[(]?\s*(?:" + REPEAL_WORDS + r")\s*[\])]?\s*[.;]?\s*\d{1,3}(?:\s*,\s*\d{1,3})*\s*[.;]?$", re.IGNORECASE)
#: Footnote text of a repeal note (used only for blank nodes: rule `blank_note`).
REPEAL_NOTE_RE = re.compile(r"aufgehoben|abrogé|abrogée|abrogato|abrogata|abrogati|abrogate|abolì|abolid", re.IGNORECASE)

#: ctx rules (heading-based, anchored at the start of the heading text, first match wins).
#: The leading enumeration (`1.`, `II.`, `A.`, `3.2.`) is removed before matching; `T<n>`/`A<n>` tokens
#: of the heading are tested on the full text.
_PRE = r"^(?:[….]+\s*)?\(?"
TRANSITIONAL_RE = re.compile(
    _PRE + r"(?:"
    r"übergangs\w*|schluss(?:-|bestimm\w*|vorschrift\w*|titel\b|artikel\b|teil\b)|abschliessende\s+bestimmung\w*"
    r"|(?:dispositions?|droit|régime|règles?|mesures?)\s+(?:transitoires?|finales?)\b"
    r"|(?:disposizion[ei]|diritto|regime|norme?|misure)\s+(?:transitori[aeio]|finali|finale)\b"
    r"|(?:disposiziuns?|dretg|reglaziuns?|mesiras)\s+(?:transitoric(?:as?)?|finalas?|finala)\b"
    r"|(?:titolo|parte|capitolo)\s+finale\b|(?:titel|part|chapitel)\s+final(?:a|s)?\b"
    r")", re.IGNORECASE)
_AM_OBJ_DE = (r"(?:(?:des\s+|von\s+)?(?:bisherigen|geltenden|bestehenden)\s+rechts?|(?:eines\s+)?(?:anderen\s+)?erlass\w*"
              r"|von\s+erlassen|anderer\s+erlasse|weiterer\s+erlasse|bisheriger\s+erlasse)")
_AM_OBJ_FR = (r"(?:du\s+droit\s+(?:en\s+vigueur|actuel|existant|antérieur)"
              r"|d[’']\s*(?:un\s+|une\s+)?(?:autres?\s+)?(?:actes?|textes?)(?:\s+législatifs?)?"
              r"|d[’']autres\s+actes|des\s+autres\s+actes|de\s+(?:textes|actes)\s+législatifs)")
_AM_OBJ_IT = (r"(?:del\s+diritto\s+(?:vigente|previgente|in\s+vigore|finora\s+vigente)|di\s+altri\s+atti|degli\s+altri\s+atti"
              r"|di\s+un\s+altro\s+atto|di\s+atti\s+(?:normativi|legislativi)|dell['’]\s*atto\s+normativo)")
_AM_OBJ_RM = r"(?:dal\s+dretg\s+vertent|da\s+relaschs|dals\s+relaschs|d[’']in\s+relasch)"
AMENDING_RE = re.compile(
    r"^(?:"
    r"(?:aufhebung(?:en)?(?:\s+und\s+änderung)?|änderung(?:en)?(?:\s+und\s+aufhebung)?)\s+" + _AM_OBJ_DE +
    r"|(?:abrogations?(?:\s+et\s+modifications?)?|modifications?(?:\s+et\s+abrogations?)?)\s+" + _AM_OBJ_FR +
    r"|(?:abrogazion[ei](?:\s+e\s+modifica)?|modifica|modifiche)(?:\s+e\s+abrogazion[ei])?\s+" + _AM_OBJ_IT +
    r"|(?:aboliziun(?:\s+e\s+midadas?)?|midadas?(?:\s+e\s+aboliziun)?)\s+" + _AM_OBJ_RM +
    r")", re.IGNORECASE)
#: Bare forms (whole heading): French/Italian/Romansh versions say `Abrogation` where the German says
#: `Aufhebung bisherigen Rechts`; both are classified `amending` so the two sides agree.
AMENDING_BARE_RE = re.compile(
    r"^(?:aufhebung|änderung|aufhebungen|änderungen|abrogations?|modifications?|abrogazion[ei]|modific(?:a|he)"
    r"|aboliziun|midadas?)\s*(?:[–—-]\s.*)?$", re.IGNORECASE)
#: Leading structural keyword of a heading (`Abschnitt:`, `Chapitre 2:`, `Titre premier:`).
_KEYWORD_PREFIX_RE = re.compile(
    r"^(?:abschnitt|kapitel|titel|teil|section|chapitre|titre|partie|sezione|capitolo|titolo|parte|chapitel|secziun)\b"
    r"\s*(?:(?:\d+[a-z]?|[ivxlc]+|premier|première|erste[rn]?|primo|prima)\b)?\s*[:.–-]?\s*", re.IGNORECASE)
ANNEX_RE = re.compile(r"^(?:anh(?:ang|änge)\b|annexes?\b|allegat[oi]\b|agiunt(?:a|as)\b)", re.IGNORECASE)
#: `… (gegenstandslos gewordenes Übergangsrecht)`: a repealed transitional provision.
OBSOLETE_TRANSITIONAL_RE = re.compile(r"^(?:…|\.\.\.)\s*\([^)]*(?:übergang|transitoire|transitori|transitoric)[^)]*\)", re.IGNORECASE)
TOKEN_TRANSITIONAL_RE = re.compile(r"^T\d+(?=\s|$)")
TOKEN_ANNEX_RE = re.compile(r"^A\d+(?:[.-]\d+)*[a-z]?\.?(?=\s|$)")
_ENUM_RE = re.compile(r"^(?:\d+[a-z]?(?:\.\d+[a-z]?)*\.?|[IVXLC]+\.|[A-Z]\.|[a-z]\))\s+")
#: Contexts that nothing can leave once entered (as in the federal parser).
STICKY_CTX = frozenset({"annex", "preamble"})

CTX_CODE = {"body": 0, "preamble": 1, "transitional_final": 2, "amending": 3, "annex": 4}

# --------------------------------------------------------------------------------------
# Text helpers
# --------------------------------------------------------------------------------------

_ESC_RE = re.compile(r"\\([\\`*_{}\[\]()#+.!|<>~-])")
_TAG_RE = re.compile(r"</?(?:sup|sub|br|b|i|em|strong|span|a|u|p|div|table|thead|tbody|tr|th|td|caption)\b[^>]*>", re.IGNORECASE)
_LINK_RE = re.compile(r"\[([^\]]*)\]\((?:[^)\s]*)\)")
_WS_RE = re.compile(r"\s+")


def clean(s):
    """Visible text of a Markdown fragment: links reduced to their text, tags and footnote calls removed,
    escapes undone, NFC, whitespace collapsed. Footnote calls must be handled by the caller first."""
    s = FNCALL_RE.sub("", s)
    s = _LINK_RE.sub(r"\1", s)
    s = _TAG_RE.sub("", s)
    s = html.unescape(s)
    s = _ESC_RE.sub(r"\1", s)
    s = s.replace("**", "")
    s = unicodedata.normalize("NFC", s)
    return _WS_RE.sub(" ", s).strip()


def is_dots(text):
    """Rule `ellipsis`: the text is only dots / ellipsis characters (at least one `…` or `.`)."""
    return bool(DOTS_RE.match(text)) and ("…" in text or "." in text)


def repeal_rule(text):
    """Name of the repeal rule that makes `text` a repeal stub, or None. `text` is cleaned text."""
    t = text.strip()
    if is_dots(t):
        return "ellipsis"
    if REPEAL_WORD_RE.match(t):
        return "repeal_word"
    if REPEAL_WORD_FNNUM_RE.match(t):
        return "repeal_word_fnnum"
    if ELLIPSIS_REMARK_RE.match(t):
        return "ellipsis_remark"
    return None


def norm_designation_token(s):
    """Lower case, spaces removed, `.` -> `_`, `'` -> `prime`; `-` is kept between parts (`t1-1`).
    Returns None if characters outside [a-z0-9_-] remain."""
    s = s.lower().replace("\\", "").strip()
    s = s.replace("'", "prime").replace("’", "prime").replace(".", "_")
    s = re.sub(r"\s+", "", s)
    s = "-".join(p.strip("_") for p in s.split("-"))
    return s if s and re.fullmatch(r"[a-z0-9_]+(?:-[a-z0-9_]+)*", s) else None


def norm_article(line_text):
    """Heading text after `#### ` -> (des, key, id_kind) or None if it is not an article heading.

    key is the part after `art_`; id_kind `designation` or `range`. Returns (des, None, None) when the
    heading looks like an article but no key can be made (caller reports `unparseable_designation`)."""
    m = ARTICLE_RE.match(line_text.strip())
    if not m:
        return None
    raw = m.group("d") if m.group("d") is not None else m.group("p")
    des = clean(raw)
    s = re.sub(r"\s*\([^)]*\)\s*$", "", des)      # `(nouveau)`
    s = s.rstrip("*").strip().rstrip(".").strip()
    low = s.lower()
    if low in _FIRST_WORDS:
        return des, "1", "designation"
    # range: Art. 3–5, Art. 3 à 5, Art. 3 bis 5, Art. 3-5, Art. A1-1–A1-3 (prefixed T/A keys are single
    # provisions: `t1-1`)
    compact = low.replace(" ", "")
    if not PREFIXED_RE.match(compact):
        parts = RANGE_SPLIT_RE.split(low)
        if len(parts) != 2:
            m2 = HYPHEN_RANGE_RE.match(low)
            parts = [m2.group(1), m2.group(2)] if m2 else []
        if len(parts) == 2 and all(RANGE_PART_RE.match(p.strip()) for p in parts):
            a, b = (norm_designation_token(p) for p in parts)
            if a and b:
                return des, "%s-%s" % (a, b), "range"
    key = norm_designation_token(low)
    if key is None:
        return des, None, None
    return des, key, "designation"


_KW_CLASS = {"kapitel": "kap", "chapitre": "kap", "capitolo": "kap", "chapitel": "kap",
             "abschnitt": "abs", "section": "abs", "sezione": "abs", "secziun": "abs",
             "titel": "tit", "titre": "tit", "titolo": "tit",
             "teil": "teil", "partie": "teil", "parte": "teil", "part": "teil"}
_KW = "|".join(_KW_CLASS)
_NUM = r"(?-i:\d+[a-z]?|[IVXLC]+)"
#: `1. Abschnitt: ...`, `II. Kapitel: ...` and `Section 1: ...`, `Chapitre 2`, `Titre premier`: the same
#: structural unit in every language gets the key `hd_<class>_<n>` (kap, abs, tit, teil).
HEADING_KW_FIRST_RE = re.compile(r"^(?P<n>" + _NUM + r")\.?\s+(?P<k>" + _KW + r")\b", re.IGNORECASE)
HEADING_KW_LAST_RE = re.compile(
    r"^(?P<k>" + _KW + r")\s+(?P<n>" + _NUM + r"|premier|première|erste[rn]?|primo|prima)\b", re.IGNORECASE)


def norm_heading_number(text, keywords=False):
    """Heading text -> (des, key) when it starts with a number, else None. key without `hd_`.
    keywords=True (acts of class `pdf`, where the layout-inferred headings read `1. Abschnitt:` in one
    language and `Section 1:` in the other) maps the structural keyword forms first; html acts carry
    the same plain number in every language, so they use the number token only."""
    t = text.strip()
    for rx in ((HEADING_KW_FIRST_RE, HEADING_KW_LAST_RE) if keywords else ()):
        m = rx.match(t)
        if m:
            n = m.group("n").lower()
            n = "1" if n in ("premier", "première", "erster", "erste", "ersten", "primo", "prima") else n
            return m.group(0), "%s_%s" % (_KW_CLASS[m.group("k").lower()], n)
    m = HEADING_NUM_RE.match(text.strip())
    if not m:
        return None
    n = m.group("n")
    key = n.lower().rstrip(".")
    key = key.replace(".", "_") if False else key
    return n, key


def norm_para_label(label):
    """Inner text of a leading `<sup>..</sup>` -> (key, id_kind) | None (not a paragraph number)."""
    s = re.sub(r"\s+", "", re.sub(r"</?sup>", "", label)).lower()
    m = PARA_LABEL_RE.match(s)
    if m:
        return m.group(1), "designation"
    m = PARA_DOTTED_RE.match(s)
    if m:
        return "%s_%s" % m.groups(), "designation"
    m = PARA_PRIME_RE.match(s)
    if m:
        return m.group(1) + "prime", "designation"
    m = PARA_RANGE_RE.match(s)
    if m:
        return "%s-%s" % m.groups(), "range"
    return None


def split_list_label(rest, canton):
    """Text after `- ` -> (key, id_kind, text) for a labelled list item, or None for an unlabelled one."""
    for rx in LIST_LABELS:
        m = rx.match(rest)
        if m:
            lab = m.group("l")
            sfx = m.groupdict().get("s")
            lab = re.sub(r"</?sup>", "", lab).replace("\\", "").lower()
            if sfx:
                lab += sfx
            lab = lab.replace(".", "_")
            return lab, "designation", rest[m.end():].strip()
    if canton == "BE":
        m = LIST_BARE_BE_RANGE.match(rest)
        if m:
            a, b = re.split(r"\s*[–−-]\s*", m.group("l"))
            return "%s-%s" % (a, b), "range", rest[m.end():].strip()
        m = LIST_BARE_BE.match(rest)
        if m:
            return m.group("l"), "designation", rest[m.end():].strip()
    return None


def ctx_of_heading(text, container=True):
    """ctx a heading (or bold article heading) sets, or None. First match wins; anchored at the start."""
    t = text.strip()
    if TOKEN_TRANSITIONAL_RE.match(t):
        return "transitional_final"
    if container and TOKEN_ANNEX_RE.match(t):
        return "annex"
    if OBSOLETE_TRANSITIONAL_RE.match(t):
        return "transitional_final"
    t2 = _ENUM_RE.sub("", t, count=1)
    t3 = _KEYWORD_PREFIX_RE.sub("", t2, count=1)       # `Abschnitt: Schlussbestimmungen`, `Chapitre 2: ...`
    cands = (t, t2, t3) if t3 != t2 else (t, t2)
    for cand in cands:
        if TRANSITIONAL_RE.match(cand):
            return "transitional_final"
    for cand in cands:
        if AMENDING_RE.match(cand) or AMENDING_BARE_RE.match(cand):
            return "amending"
    if container:       # an article titled `Annexes à la minute` is not an annex
        for cand in cands:
            if ANNEX_RE.match(cand):
                return "annex"
    return None


# --------------------------------------------------------------------------------------
# Tree
# --------------------------------------------------------------------------------------

class Node:
    __slots__ = ("kind", "des", "key", "id_kind", "heading", "text_parts", "fn_ids", "children", "line",
                 "ctx", "live", "rule", "parent", "eid", "level", "n_art", "any_live")

    def __init__(self, kind, des, key, id_kind, line, ctx):
        self.kind = kind
        self.des = des
        self.key = key
        self.id_kind = id_kind
        self.heading = ""
        self.text_parts = []
        self.fn_ids = []
        self.children = []
        self.line = line
        self.ctx = ctx
        self.live = True
        self.rule = ""
        self.parent = None
        self.eid = ""
        self.level = 0          # headings: number of `#`
        self.n_art = 0          # headings: articles in the span
        self.any_live = False   # headings: some article in the span is live

    def own_text(self):
        return _WS_RE.sub(" ", " ".join(p for p in self.text_parts if p)).strip()


def parse_front_matter(lines):
    """Return (meta dict, index of first body line). Only flat `key: value` pairs are read."""
    meta = {}
    if not lines or lines[0].strip() != "---":
        return meta, 0
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return meta, i + 1
        m = re.match(r"^([A-Za-z_]+):\s*(.*)$", lines[i])
        if m:
            v = m.group(2).strip()
            if len(v) >= 2 and v[0] == v[-1] == '"':
                v = v[1:-1]
            meta[m.group(1)] = v
    return meta, 0


def parse_text(text, canton, lang, actid="", sha="", kw_headings=False):
    """Parse the Markdown of one act/language. Returns (nodes, anomalies, stats, front_matter)."""
    lines = text.split("\n")
    meta, start = parse_front_matter(lines)
    anomalies = []   # dicts
    stats = Counter()
    fn_defs = {}
    fn_def_line = {}

    # --- state ---
    roots = []                       # top level nodes in document order (articles and headings)
    cur_article = None
    cur_para = None                  # current numbered paragraph (or None)
    list_stack = []                  # [(indent, Node)] list items open under the current container
    head_stack = []                  # [(level, ctx)]: ctx set by headings
    seen_title = False
    in_preamble = True
    last_target = None               # node that receives loose text / tables
    in_table = False
    table_buf = []
    expect_bold = False              # the next non-blank line may be the bold article heading
    i = start
    n = len(lines)

    def base_ctx():
        if in_preamble:
            return "preamble"
        return head_stack[-1][1] if head_stack else "body"

    def add_text(node, s, raw_for_fn):
        """Record footnote calls of `raw_for_fn` on node and the cleaned text on node."""
        for fid in FNCALL_RE.findall(raw_for_fn):
            stats["fn_calls"] += 1
            if fid not in node.fn_ids:
                node.fn_ids.append(fid)
        c = clean(s)
        if c:
            node.text_parts.append(c)

    def flush_table():
        nonlocal in_table, table_buf
        if table_buf and last_target is not None:
            raw = " ".join(table_buf)
            raw = re.sub(r"</t[dh]>|</tr>", " ", raw)
            add_text(last_target, raw, raw)
            stats["tables"] += 1
        table_buf = []
        in_table = False

    while i < n:
        line = lines[i]
        lineno = i + 1
        i += 1
        s = line.rstrip()
        if not s.strip():
            continue
        # ---- tables (HTML): text only ----
        if in_table or s.lstrip().startswith("<table"):
            if not in_table:
                in_table = True
            table_buf.append(s)
            if "</table>" in s:
                flush_table()
            continue
        # ---- footnote definitions ----
        m = FNDEF_RE.match(s)
        if m:
            fid, ftxt = m.group(1), m.group(2)
            while i < n and lines[i].startswith("    ") and lines[i].strip():
                ftxt += " " + lines[i].strip()
                i += 1
            if fid in fn_defs:
                anomalies.append({"type": "fn_duplicate_def", "eid": "", "detail": "id=%s line=%d" % (fid, lineno)})
            else:
                fn_defs[fid] = clean(ftxt)
                fn_def_line[fid] = lineno
            stats["fn_defs"] += 1
            continue
        # ---- notice ----
        if s.startswith("> "):
            if stats["notice"] == 0 and not seen_title:
                stats["notice"] += 1
            else:
                stats["blockquote_other"] += 1
                anomalies.append({"type": "blockquote_other", "eid": "", "detail": "line=%d" % lineno})
            continue
        # ---- headings ----
        m = re.match(r"^(#{1,6})(?:\s+(.*))?$", s)
        if m:
            level = len(m.group(1))
            htxt = (m.group(2) or "").strip()
            if level == 1:
                if not seen_title:
                    seen_title = True
                    stats["title"] = 1
                else:
                    stats["title_extra"] += 1
                    anomalies.append({"type": "title_extra", "eid": "", "detail": "line=%d" % lineno})
                continue
            in_preamble = False
            cur_para = None
            list_stack = []
            if level == ARTICLE_LEVEL:
                art = norm_article(htxt)
                if art is None:
                    anomalies.append({"type": "unparseable_designation", "eid": "",
                                      "detail": "level-4 heading is not an article: %r line=%d" % (htxt[:60], lineno)})
                    cur_article = None
                    last_target = None
                    expect_bold = False
                    head_stack = [(l, c) for (l, c) in head_stack if l < level]
                    mk = Node("_hd", "", "", "", lineno, "body")
                    mk.level = level
                    roots.append(mk)
                    continue
                des, key, idk = art
                if key is None:
                    anomalies.append({"type": "unparseable_designation", "eid": "",
                                      "detail": "no key for article %r line=%d" % (des[:60], lineno)})
                    cur_article = None
                    last_target = None
                    expect_bold = False
                    continue
                node = Node("article", ("§ " if htxt.startswith("§") else "Art. ") + des, "art_" + key, idk, lineno, base_ctx())
                for fid in FNCALL_RE.findall(htxt):
                    stats["fn_calls"] += 1
                    node.fn_ids.append(fid)
                roots.append(node)
                cur_article = node
                last_target = node
                expect_bold = True
                continue
            # numbered or unnumbered heading: closes the current article
            cur_article = None
            last_target = None
            expect_bold = False
            head_stack = [(l, c) for (l, c) in head_stack if l < level]
            hctx = ctx_of_heading(clean(htxt))
            parent_ctx = head_stack[-1][1] if head_stack else "body"
            if parent_ctx in STICKY_CTX or hctx is None:
                hctx = parent_ctx
            head_stack.append((level, hctx))
            num = norm_heading_number(clean(htxt), kw_headings)
            if num:
                des, key = num
                node = Node("heading", des, "hd_" + key, "designation", lineno, hctx)
                for fid in FNCALL_RE.findall(htxt):
                    stats["fn_calls"] += 1
                    node.fn_ids.append(fid)
                node.heading = clean(htxt)[len(des):].strip()
                node.heading = node.heading.lstrip(" :–-")
                node.level = level
                roots.append(node)
                last_target = None
            else:
                stats["headings_unnumbered"] += 1
                mk = Node("_hd", "", "", "", lineno, hctx)      # closes spans of numbered headings
                mk.level = level
                roots.append(mk)
            continue
        # ---- bold article heading ----
        if expect_bold:
            mb = re.match(r"^\*\*(.*)\*\*\s*$", s)
            expect_bold = False
            if mb and cur_article is not None:
                raw = mb.group(1)
                cur_article.heading = clean(raw)
                for fid in FNCALL_RE.findall(raw):
                    stats["fn_calls"] += 1
                    if fid not in cur_article.fn_ids:
                        cur_article.fn_ids.append(fid)
                hc = ctx_of_heading(cur_article.heading, container=False)
                if hc and cur_article.ctx not in STICKY_CTX:
                    cur_article.ctx = hc
                continue
        # ---- list items ----
        m = LIST_RE.match(s)
        if m and cur_article is not None:
            indent = len(m.group(1))
            rest = m.group(2)
            lab = split_list_label(rest, canton)
            container = cur_para if cur_para is not None else cur_article
            while list_stack and list_stack[-1][0] >= indent:
                list_stack.pop()
            parent = list_stack[-1][1] if list_stack else container
            if lab is None:
                stats["list_unlabelled"] += 1
                add_text(parent, rest, rest)
                continue
            key, idk, body = lab
            node = Node("item", key, "let_" + key, idk, lineno, parent.ctx)
            parent.children.append(node)
            add_text(node, body, rest)
            list_stack.append((indent, node))
            last_target = node
            continue
        if m and cur_article is None:
            stats["list_outside_article"] += 1
            continue
        # ---- numbered paragraph ----
        ms = SUP_RE.match(s)
        if ms and cur_article is not None:
            label = ms.group(1)
            rest = s[ms.end():].strip()
            ml = LABEL_ELLIPSIS_RE.match(label)
            if ml:                                  # `<sup>3 …</sup>`: the stub text sits inside the label
                label, rest = ml.group(1), ml.group(2) + (" " + rest if rest else "")
            np_ = norm_para_label(label)
            if np_ is not None:
                key, idk = np_
                node = Node("paragraph", re.sub(r"</?sup>", "", label).strip(), "para_" + key, idk, lineno, cur_article.ctx)
                cur_article.children.append(node)
                add_text(node, rest, rest)
                cur_para = node
                list_stack = []
                last_target = node
                continue
            sl = SUP_LETTER_RE.match(re.sub(r"</?sup>", "", label).strip().lower())
            if sl:
                container = cur_para if cur_para is not None else cur_article
                node = Node("item", sl.group(1), "let_" + sl.group(1), "designation", lineno, container.ctx)
                container.children.append(node)
                add_text(node, rest, rest)
                last_target = node
                stats["sup_letter_item"] += 1
                continue
            stats["sup_other"] += 1
            anomalies.append({"type": "sup_label_not_paragraph", "eid": "",
                              "detail": "label=%r line=%d" % (label[:30], lineno)})
            target = cur_para if cur_para is not None else cur_article
            add_text(target, s, s)
            continue
        # ---- loose text ----
        if cur_article is None:
            if in_preamble:
                stats["preamble_lines"] += 1
                for fid in FNCALL_RE.findall(s):
                    stats["fn_calls"] += 1
            else:
                stats["loose_lines"] += 1
                for fid in FNCALL_RE.findall(s):
                    stats["fn_calls"] += 1
            continue
        target = cur_para if cur_para is not None else cur_article
        # a bold-only line in the middle of an article is a sub-heading: text of the container
        add_text(target, s, s)
        list_stack = []
        last_target = target
    if in_table:
        flush_table()

    # ---- liveness (bottom-up) ----
    def node_fn_texts(node):
        return [fn_defs[f] for f in node.fn_ids if f in fn_defs]

    def settle(node):
        """Set node.live and node.rule from the repeal rules; returns node.live."""
        child_live = False
        for ch in node.children:
            if settle(ch):
                child_live = True
        own = node.own_text()
        if node.kind == "article" and not node.children and not own:
            own_c = node.heading          # an article with no content: its bold line is the content
        else:
            own_c = own
        rule = repeal_rule(own_c) if own_c else None
        if child_live:
            node.live, node.rule = True, ""
        elif node.children and not own_c:
            node.live, node.rule = False, "container_dead"
        elif rule:
            node.live, node.rule = False, rule
        elif own_c:
            node.live, node.rule = True, ""
        else:
            # blank node without children
            if any(REPEAL_NOTE_RE.search(t) for t in node_fn_texts(node)):
                node.live, node.rule = False, "blank_note"
            else:
                node.live, node.rule = False, "blank"
                anomalies.append({"type": "empty_node", "eid": "", "detail": "%s %s line=%d" % (node.kind, node.des, node.line)})
        if node.children and own_c and rule and not child_live:
            node.live, node.rule = False, "container_dead"
        return node.live

    open_h = []                 # numbered headings whose span is still open (container rule)
    for r in roots:
        if r.kind in ("heading", "_hd"):
            while open_h and open_h[-1].level >= r.level:
                open_h.pop()
            if r.kind == "heading":
                open_h.append(r)
            continue
        live = settle(r)
        if r.kind == "article":
            for h in open_h:
                h.n_art += 1
                h.any_live = h.any_live or live
    for r in roots:
        if r.kind != "heading":
            continue
        # container rule for headings: live iff some article of the span is live; an empty span is
        # repealed only if the title itself is a repeal form (`…`, `Aufgehoben`)
        if r.n_art:
            r.live, r.rule = r.any_live, ("" if r.any_live else "container_dead")
        else:
            rule = repeal_rule(r.heading) if r.heading else None
            if rule:
                r.live, r.rule = False, rule
            else:
                r.live, r.rule = True, ""

    # ---- flatten with eids; duplicates (first kept, subtree of a dropped duplicate dropped) ----
    out = []
    kept = {}
    order = [0]

    def emit(node, parent_eid, shadow):
        eid = (parent_eid + "/" + node.key) if parent_eid else node.key
        node.eid = eid
        rec = {
            "eid": eid, "kind": node.kind, "des": node.des, "parent": parent_eid,
            "live": node.live, "ctx": node.ctx, "order": 0,
            "text": node.own_text(), "heading": node.heading if node.kind != "heading" else node.heading,
            "fn": [fn_defs[f] for f in node.fn_ids if f in fn_defs], "line": node.line, "id_kind": node.id_kind,
            "rule": node.rule,
        }
        if node.kind == "heading":
            rec["text"] = ""
        for f in node.fn_ids:
            if f not in fn_defs:
                anomalies.append({"type": "fn_undefined", "eid": eid, "detail": "id=%s line=%d" % (f, node.line)})
        if shadow is not None:
            # inside a dropped duplicate: compare with the kept record of the same eid
            k = kept.get(eid)
            shadow["children"] += 1
            if k is None or (k["live"], k["ctx"], k["kind"], k["des"]) != (rec["live"], rec["ctx"], rec["kind"], rec["des"]):
                shadow["differs"] += 1
            for ch in node.children:
                emit(ch, eid, shadow)
            return
        if eid in kept:
            k = kept[eid]
            diff = [f for f in ("kind", "des", "live", "ctx") if k[f] != rec[f]]
            sh = {"children": 0, "differs": 0}
            for ch in node.children:
                emit(ch, eid, sh)
            agrees = not diff and sh["differs"] == 0
            anomalies.append({
                "type": "duplicate_eid", "eid": eid,
                "detail": "kind=%s repeats kind=%s; first kept; agrees=%s; differs=%s; dropped_children=%d; "
                          "children_differing=%d; line=%d" % (
                              rec["kind"], k["kind"], "true" if agrees else "false",
                              ",".join(diff) if diff else "-", sh["children"], sh["differs"], node.line)})
            return
        rec["order"] = order[0]
        order[0] += 1
        kept[eid] = rec
        out.append(rec)
        for ch in node.children:
            emit(ch, eid, None)

    for r in roots:
        if r.kind != "_hd":
            emit(r, "", None)

    # footnotes defined but never called
    called = set()
    for r in roots:
        stack = [r]
        while stack:
            x = stack.pop()
            called.update(x.fn_ids)
            stack.extend(x.children)
    unused = [f for f in fn_defs if f not in called]
    stats["fn_unused"] = len(unused)
    stats["fn_defs_distinct"] = len(fn_defs)
    return out, anomalies, stats, meta


# --------------------------------------------------------------------------------------
# Files and runs
# --------------------------------------------------------------------------------------

def dumps(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=0)


def write_atomic(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp%d" % os.getpid())
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def parse_file(act, lang):
    """Parse one act/language of the plan. Returns (doc, stats dict). Raises on I/O errors."""
    info = act["langs"][lang]
    raw = (SWISSLAW / info["file"]).read_bytes()
    text = raw.decode("utf-8")
    sha = hashlib.sha256(raw).hexdigest()
    nodes, anomalies, st, meta = parse_text(text, act["canton"], lang, act["actid"], sha,
                                           kw_headings=(act["class"] == "pdf" and act["canton"] in KEYWORD_HEADING_CANTONS))
    if meta.get("language") and meta["language"] != lang:
        anomalies.append({"type": "lang_mismatch", "eid": "", "detail": "front matter language %r" % meta["language"]})
    if not nodes:
        anomalies.append({"type": "no_nodes", "eid": "", "detail": "no article or numbered heading"})
    rules = Counter(n["rule"] for n in nodes if not n["live"])
    kinds = Counter(n["kind"] for n in nodes)
    ctxs = Counter(n["ctx"] for n in nodes)
    idk = Counter(n["id_kind"] for n in nodes)
    anomalies.sort(key=lambda a: (a["type"], a["eid"], a["detail"]))
    doc = {
        "actid": act["actid"], "canton": act["canton"], "number": act["number"], "lang": lang,
        "version": info["version"], "text_source": info["text"], "url": info["url"], "title": info["title"],
        "short": info["short"], "sha256": sha, "nodes": nodes, "anomalies": anomalies,
    }
    stats = {
        "nodes": len(nodes), "kinds": dict(sorted(kinds.items())), "ctx": dict(sorted(ctxs.items())),
        "repealed": sum(1 for n in nodes if not n["live"]), "repeal_rules": dict(sorted(rules.items())),
        "id_kind": dict(sorted(idk.items())),
        "anomalies": dict(sorted(Counter(a["type"] for a in anomalies).items())),
        "text_source": info["text"], "class": act["class"],
        "preamble_lines": st["preamble_lines"], "loose_lines": st["loose_lines"],
        "fn_defs": st["fn_defs"], "fn_calls": st["fn_calls"], "fn_unused": st["fn_unused"],
        "tables": st["tables"], "list_unlabelled": st["list_unlabelled"],
        "sup_letter_item": st["sup_letter_item"], "headings_unnumbered": st["headings_unnumbered"],
    }
    return doc, stats


def work(args):
    act, lang = args
    try:
        doc, stats = parse_file(act, lang)
        out = PARSED / act["canton"].lower() / act["slug"] / (lang + ".json")
        write_atomic(out, dumps(doc))
        return act["actid"], lang, stats, None
    except Exception as e:  # one file never stops the run
        return act["actid"], lang, None, "%s: %s" % (type(e).__name__, e)


def load_plan():
    return json.loads(PLAN.read_text(encoding="utf-8"))["acts"]


def select(plan, args):
    acts = [a for a in plan if a["class"] in ("html", "pdf")]
    if args.canton:
        acts = [a for a in acts if a["canton"] == args.canton.upper()]
    if args.act:
        want = set(args.act)
        acts = [a for a in acts if a["actid"] in want]
        missing = want - {a["actid"] for a in acts}
        if missing:
            raise SystemExit("not in plan (or class missing_language/version_mismatch): %s" % ", ".join(sorted(missing)))
    acts.sort(key=lambda a: a["actid"])
    if args.limit:
        acts = acts[: args.limit]
    return acts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--all", action="store_true", help="every html/pdf act of the plan")
    ap.add_argument("--act", action="append", help="actid such as be/101.1 (repeatable)")
    ap.add_argument("--canton", help="restrict to one canton (BE FR VS GR)")
    ap.add_argument("--limit", type=int, help="keep the first N acts (sorted by actid)")
    ap.add_argument("--jobs", type=int, default=1)
    args = ap.parse_args(argv)
    if not args.all and not args.act:
        ap.error("give --all or --act")
    plan = load_plan()
    acts = select(plan, args)
    tasks = [(a, l) for a in acts for l in a["expected_langs"]]
    if args.jobs > 1:
        with Pool(args.jobs) as p:
            results = p.map(work, tasks, chunksize=8)
    else:
        results = [work(t) for t in tasks]
    summary_path = PARSED / "summary.json"
    summary = {"acts": {}}
    if summary_path.exists() and not args.all:
        try:
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
        except Exception:
            summary = {"acts": {}}
    if args.all and not args.canton and not args.limit:
        summary = {"acts": {}}
    errors = []
    for actid, lang, stats, err in results:
        if err:
            errors.append({"actid": actid, "lang": lang, "error": err})
        else:
            summary["acts"].setdefault(actid, {})[lang] = stats
    summary["totals"] = totals(summary["acts"])
    write_atomic(summary_path, dumps(summary))
    errors.sort(key=lambda e: (e["actid"], e["lang"], e["error"]))
    write_atomic(PARSED / "errors.jsonl", "".join(json.dumps(e, sort_keys=True, ensure_ascii=False) + "\n" for e in errors))
    t = summary["totals"]
    print("parsed %d files (%d acts); errors: %d" % (len(results) - len(errors), len(acts), len(errors)))
    for key in sorted(t):
        v = t[key]
        print("  %-8s files=%d nodes=%d repealed=%d anomalies=%s" % (key, v["files"], v["nodes"], v["repealed"],
                                                                      json.dumps(v["anomalies"], sort_keys=True)))
    return 1 if errors else 0


def totals(acts):
    tot = {}
    for actid, langs in acts.items():
        ct = actid.split("/")[0].upper()
        for lang, st in langs.items():
            for key in ("%s/%s" % (ct, lang), "all"):
                t = tot.setdefault(key, {"files": 0, "acts": 0, "nodes": 0, "repealed": 0, "anomalies": {},
                                          "repeal_rules": {}, "kinds": {}, "ctx": {}, "id_kind": {}})
                t["files"] += 1
                t["nodes"] += st["nodes"]
                t["repealed"] += st["repealed"]
                for fld in ("anomalies", "repeal_rules", "kinds", "ctx", "id_kind"):
                    for k, v in st[fld].items():
                        t[fld][k] = t[fld].get(k, 0) + v
    for t in tot.values():
        for fld in ("anomalies", "repeal_rules", "kinds", "ctx", "id_kind"):
            t[fld] = dict(sorted(t[fld].items()))
    return dict(sorted(tot.items()))


if __name__ == "__main__":
    sys.exit(main())
