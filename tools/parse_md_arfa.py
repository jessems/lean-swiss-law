#!/usr/bin/env python3
"""Primary cantonal reader: benjamin-arfa/swiss-law Markdown -> parsed JSON (docs/CANTONS_SPEC.md, sections 2 and 6).

    python3 -I tools/parse_md_arfa.py plan
    python3 -I tools/parse_md_arfa.py parse (--all | --act be/101.1 ...) [--canton BE] [--jobs N]

Input is untrusted third-party data: it is only read and matched against regular expressions, never executed.
Standard library only. Output: sort_keys=True, ensure_ascii=False, indent=0, atomic writes, no timestamps.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
import tempfile
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARFA = ROOT / ".cache" / "swiss-law-arfa"
GITSRC = ROOT / ".cache" / "swisslaw-git"
PLAN = ROOT / "data" / "cantons" / "primary_plan.json"
OUT = ROOT / ".cache" / "cantons" / "primary"

CANTONS = {"be": ("de", "fr"), "fr": ("de", "fr"), "vs": ("de", "fr"), "gr": ("de", "it")}
PORTAL = {
    "be": "https://www.belex.sites.be.ch/app/{lang}/texts_of_law/{number}",
    "fr": "https://bdlf.fr.ch/app/{lang}/texts_of_law/{number}",
    "vs": "https://lex.vs.ch/app/{lang}/texts_of_law/{number}",
    "gr": "https://www.gr-lex.gr.ch/app/{lang}/texts_of_law/{number}",
}
CTX_CODE = {"body": 0, "preamble": 1, "transitional_final": 2, "amending": 3, "annex": 4}

# ----------------------------------------------------------------------------------------------
# generic helpers
# ----------------------------------------------------------------------------------------------


def nfc(s):
    return unicodedata.normalize("NFC", s)


def write_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=path.suffix)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def dumps(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=0) + "\n"


def slug_of(number):
    return re.sub(r"[^A-Za-z0-9._-]", "_", number)


# ----------------------------------------------------------------------------------------------
# front matter (a small YAML subset: scalars, quoted scalars, lists of scalars)
# ----------------------------------------------------------------------------------------------


def _scalar(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == "'" and v[-1] == "'":
        return v[1:-1].replace("''", "'")
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        try:
            return json.loads(v)
        except ValueError:
            return v[1:-1]
    return v


def split_front_matter(text):
    """-> (dict, body_start_line_index(0-based), body_text) ; raises ValueError without front matter."""
    if not text.startswith("---\n"):
        raise ValueError("no front matter")
    end = text.find("\n---\n", 3)
    if end < 0:
        raise ValueError("unterminated front matter")
    fm_text = text[4:end]
    fm = {}
    key = None
    for raw in fm_text.split("\n"):
        if not raw.strip():
            continue
        if raw.startswith("- ") and key is not None and isinstance(fm.get(key), list):
            fm[key].append(_scalar(raw[2:]))
            continue
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$", raw)
        if m and not raw.startswith(" "):
            key = m.group(1)
            val = m.group(2)
            fm[key] = [] if val == "" else _scalar(val)
            continue
        if key is not None and isinstance(fm.get(key), str):
            fm[key] += " " + raw.strip()
    nlines = text.count("\n", 0, end + 5)
    return fm, nlines, text[end + 5:]


def read_file(path):
    raw = Path(path).read_bytes()
    text = raw.decode("utf-8")
    return text, hashlib.sha256(raw).hexdigest()


# ----------------------------------------------------------------------------------------------
# designation normalisers
# ----------------------------------------------------------------------------------------------

ART_WORD = r"(?:Articolo|Artikel|Article|Art\.?|§)"
ART_PREFIX = re.compile(r"^\s*" + ART_WORD + r"\s*", re.I)
PREMIER = re.compile(r"^(?:premier|première|primo|prima|erster|erste)$", re.I)
SUFFIX_WORDS = {"bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "novies", "decies", "semel"}


def norm_part(s):
    """One designation (no range): lower case, no spaces/dots/apostrophes; 1er/premier -> 1; '3 a' -> '3a'."""
    s = nfc(s).strip()
    s = re.sub(r"\([^)]*\)", "", s)  # '(nouveau)'
    s = s.replace("\\", "").rstrip("*:;,.").strip()
    s = ART_PREFIX.sub("", s)
    s = ART_PREFIX.sub("", s)  # 'Art. Art. 56b'
    if PREMIER.match(s):
        return "1"
    s = re.sub(r"(?<=\d)(?:er|re|ère|ier|o)\b", "", s)  # 1er, 1re, 1o
    s = re.sub(r"\s+", "", s).lower()
    s = re.sub(r"['’`´]", "prime", s)       # same as tools/parse_md_canton.py: 97a' -> 97aprime
    s = s.replace(".", "_")                 # 1.1 -> 1_1 (no collision with Art. 11), as tools/parse_md_canton.py
    s = re.sub(r"[*:;,()\[\]]", "", s)
    s = s.replace("–", "-").replace("—", "-")
    return s


RANGE_SEP = re.compile(r"\s*(?:–|—|\s-\s|\sà\s|\sbis\s|\sa\s)\s*|(?<=\d)-(?=\d)|(?<=[0-9a-z])–(?=\w)", re.I)


def norm_designation(raw):
    """Normalise a displayed article designation. -> (token, id_kind) ; token '' if unusable.

    'Art. 12bis' -> ('12bis','designation'); 'Art. 3 a' -> '3a'; 'Article premier' -> '1'; '§ 3' -> '3';
    'Art. T1-1' -> 't1-1'; 'Art. A1-1.1' -> 'a1-11'; 'Art. 3–5' -> ('3-5','range'); 'Art. 33-37' -> range.
    """
    s = nfc(raw).strip()
    s = re.sub(r"\([^)]*\)", "", s).strip().rstrip("*:;,. ").strip()
    s = ART_PREFIX.sub("", s)
    s = re.sub(r"^" + ART_WORD + r"\s*", "", s, flags=re.I)  # 'Art. 1 – Art. 10'
    if PREMIER.match(s.strip()):
        return "1", "designation"
    # T/A-prefixed designations carry their own hyphen: 'T1-1', 'A6a-1', 'T1 - 1'
    prefixed = re.match(r"^([TtAa]\d+[a-z]*)\s*-\s*(\d+[a-z]*(?:\.\d+)?)$", s)
    if prefixed:
        return norm_part(prefixed.group(1) + "-" + prefixed.group(2)), "designation"
    # a range of two prefixed designations 'A1-1–A1-4'
    m = re.match(r"^([TtAa]\d+[a-z]*\s*-\s*\d+[a-z]*)\s*(?:–|—)\s*(?:Art\.?\s*)?([TtAa]\d+[a-z]*\s*-\s*\d+[a-z]*)$", s)
    if m:
        a, b = norm_part(m.group(1)), norm_part(m.group(2))
        return a + "-" + b, "range"
    m = re.match(r"^(.+?)\s*(?:–|—|\s-\s|\sà\s|\sau\s|\sbis\s)\s*(?:Art\.?\s*)?(.+)$", s)
    if m and re.match(r"^\d", m.group(1).strip()) and re.match(r"^\d", m.group(2).strip()):
        a, b = norm_part(m.group(1)), norm_part(m.group(2))
        if a and b:
            return a + "-" + b, "range"
    m = re.match(r"^(\d+[a-z]*)-(\d+[a-z]*)$", s.replace(" ", ""))  # '33-37' (plain hyphen, digits both sides)
    if m:
        return norm_part(m.group(1)) + "-" + norm_part(m.group(2)), "range"
    tok = norm_part(s)
    return tok, "designation"


def norm_head_number(raw):
    """Number of a numbered heading: '3.2.' -> '3.2'; 'II.' -> 'ii'; 'T1' -> 't1'; inner dots are kept."""
    s = nfc(raw).strip().rstrip(".").lower()
    return re.sub(r"\s+", "", s)


def norm_para(raw):
    """Paragraph number: '1' -> '1', '1a' -> '1a', '2–3' -> ('2-3', range), '1 bis' -> '1bis'."""
    s = nfc(raw).strip().lower().replace("\\", "")
    s = re.sub(r"\s+", "", s)
    m = re.match(r"^(\d+[a-z]*)[–—-](\d+[a-z]*)$", s)
    if m:
        return m.group(1) + "-" + m.group(2), "range"
    return s, "designation"


def norm_label(raw):
    """List label: 'a)' 'a.' 'a' '1.' '1\\.' -> 'a' / '1'; 'a–c' -> ('a-c','range')."""
    s = nfc(raw).strip().replace("\\", "")
    s = s.rstrip(").").strip().lstrip("(").lower()
    s = re.sub(r"\s+", "", s)
    m = re.match(r"^([a-z0-9]+)[–—-]([a-z0-9]+)$", s)
    if m:
        return m.group(1) + "-" + m.group(2), "range"
    return s, "designation"


def label_kind(tok):
    """alpha | num | roman-like level kind for nesting decisions (a < 1 < i)."""
    if "-" in tok:
        tok = tok.split("-")[0]
    if re.match(r"^\d+[a-z]*$", tok):
        return "num"
    if re.match(r"^[a-z]{1,3}\d?$", tok):
        return "alpha"
    return "other"


# ----------------------------------------------------------------------------------------------
# repeal rule (section 6.3)
# ----------------------------------------------------------------------------------------------

DOTS = "…․‥."
ZW = "​‌‍﻿­"
CALL_RE = re.compile(r"\[\s*\d+\s*\]")
MARK_RE = re.compile(r"\*{5}")
STUB_DOTS = re.compile(r"^[\s*" + re.escape(DOTS) + re.escape(ZW) + r"\\\-–·]*$")
OBSOLETE = re.compile(
    r"^[\s" + re.escape(DOTS) + r"]*\(\s*(?:gegenstandslos\w*|obsolet\w*|(?:droit|dispositions?)\s+transitoires?\s+devenu\w*\s+sans\s+objet|"
    r"devenu\w*\s+sans\s+objet|(?:diritto|disposizion\w+)\s+transitori\w+\s+divenut\w+\s+priv\w+\s+di\s+oggetto)", re.I)
REPEAL_WORD = re.compile(
    r"^[\(\[\s]*(?:aufgehoben(?:e[nrsm]?)?|abrog(?:é|ée|és|ées)|abrogat[oaie])\b"
    r"(?:\s+(?:am|durch|par|dal|dalla|dai|con|per|le|el)\s[^:]{0,70})?[\)\]\s]*[.]?$", re.I)


def is_blank_text(s):
    """Only whitespace, dots/ellipsis, hyphen placeholders, zero-width characters."""
    return bool(STUB_DOTS.match(s))


def is_stub_text(s):
    """Repeal stub: blank (ellipsis), ellipsis + 'obsolete' remark, or a lone repeal word."""
    t = nfc(s).strip()
    if is_blank_text(t):
        return True
    if OBSOLETE.match(t):
        return True
    if len(t) <= 100 and not t.rstrip().endswith(":") and REPEAL_WORD.match(t):
        return True
    return False


# ----------------------------------------------------------------------------------------------
# ctx rules (section 6.4)
# ----------------------------------------------------------------------------------------------

_ENUM = re.compile(r"^\s*(?:[IVXLC]+[.)]|[A-Z][.)]|\d+(?:\.\d+)*[.)]?|[TA]\d+(?:\.\d+)*)\s+", re.U)
TRANS_RE = re.compile(
    r"^(?:Übergangs\w*|Schluss-|Schlussbestimmung\w*|Schlussvorschrift\w*|Schlusstitel\b|Schlussartikel\b|Schlussteil\b|"
    r"Dispositions?\s+(?:transitoires?|finales?)\b|"
    r"(?:Droit|Régime|Règles?|Mesures?)\s+transitoires?\b|(?:Droit|Régime|Règles?|Mesures?)\s+finales?\b|"
    r"Disposizion[ei]\s+(?:transitori[aeo]|finali|finale)\b|Abschliessende\s+Bestimmung\w*|"
    r"(?:Diritto|Regime|Normae?|Norme|Misure)\s+(?:transitori[oae]|finali)\b)", re.I)
_DE_CHG = r"(?:Aufhebung|Änderung|Änderungen)(?:\s+und\s+(?:Aufhebung|Änderung|Änderungen))?"
_FR_CHG = r"(?:Abrogation|Modifications?)(?:\s+et\s+(?:abrogation|modifications?))?"
_IT_CHG = r"(?:Abrogazione|Modifica|Modifiche)(?:\s+e\s+(?:abrogazione|modifica|modifiche))?"
AMEND_RE = re.compile(
    r"^(?:" + _DE_CHG + r"\s+(?:(?:des|von)\s+)?(?:bisherigen|bisherigem|geltenden|bestehenden)\s+Rechte?s?\b|"
    + _DE_CHG + r"\s+(?:(?:von|eines|der|des)\s+)?(?:anderen\s+|weiteren\s+|bisherigen\s+|gesetzlichen\s+)?Erlass(?:e|es|en)?\b|"
    + _FR_CHG + r"\s+(?:du\s+)?droit\s+(?:en\s+vigueur|actuel|existant|antérieur)\b|"
    + _FR_CHG + r"\s+(?:d['’]|des\s+|de\s+)?(?:autres?\s+)?(?:actes?|textes?)(?:\s+législatifs?)?\b|"
    + _FR_CHG + r"\s+d['’]un\s+(?:autre\s+)?(?:acte|texte)\b|"
    + _IT_CHG + r"\s+(?:del\s+)?diritto\s+(?:vigente|previgente|in\s+vigore|finora\s+vigente)\b|"
    + _IT_CHG + r"\s+(?:di\s+|degli\s+)?(?:altri\s+)?atti(?:\s+normativi|\s+legislativi)?\b|"
    + _IT_CHG + r"\s+di\s+un\s+(?:altro\s+)?atto\b)", re.I)
BARE_AMEND_RE = re.compile(
    r"^(?:Aufhebung(?:en)?|Änderung(?:en)?|Abänderung(?:en)?|Abrogations?|Modifications?|Abrogazion[ei]|Modifich?e|Modifica)\s*(?:[–-].*)?$", re.I)
ANNEX_RE = re.compile(r"^(?:Anhang|Anhänge|Annexes?|Allegat[oi]|Anlage|Beilage)\b", re.I)


def classify_marker(text):
    """ctx marker of a heading/article title (anchored at the start), or None."""
    t = nfc(text).strip()
    t = _ENUM.sub("", t, count=1) if _ENUM.match(t) else t
    t = t.lstrip("*[( ").strip()
    if TRANS_RE.match(t):
        return "transitional_final"
    if AMEND_RE.match(t) or BARE_AMEND_RE.match(t):
        return "amending"
    if ANNEX_RE.match(t):
        return "annex"
    return None


# ----------------------------------------------------------------------------------------------
# structured (LexWork) body parser
# ----------------------------------------------------------------------------------------------

TABLE_HEAD = re.compile(r"^#\s+(?:Änderungstabelle|Tableau des modifications|Tabella modifiche)\b")
FNDEF_RE = re.compile(r"^\s*(\d+)\.\s+\[(\d+)\]\s?(.*)$")
PNUM_RE = re.compile(r"^(\d{1,3}[a-z]{0,10}(?:\s?(?:bis|ter|quater))?)(?:\s*[–—]\s*(\d{1,3}[a-z]{0,10}))?((?:\s+(?:\*{5}|\[\d+\]))*)$")
PNUM_STUB_RE = re.compile(r"^(\d{1,3}[a-z]{0,10})(?:\s*[–—]\s*(\d{1,3}[a-z]{0,10}))?\s+(…|\.\.\.)\s*(?:\*{5})?$")
ART_BOLD_RE = re.compile(r"^\*\*\s*(" + ART_WORD + r"[^*|]*?)\s*(?:\*{5})?\*\*\s*(?:\*{5})?$")
ART_BOLD_OPEN_RE = re.compile(r"^\*\*\s*(" + ART_WORD + r"\s*\S[^*|]*?)\s*$")
DESTOK = r"[A-Za-z]{0,2}(?:\d+[A-Za-z]*)+(?:[.\-]\d+[A-Za-z]*)*"
ART_PLAIN_RE = re.compile(
    r"^((?:Articolo|Artikel|Article|Art\.)\s*" + DESTOK + r"(?:\s*[–—-]\s*(?:Art\.\s*)?" + DESTOK + r")?)"
    r"(?:\s+\((?:nouveau|neu|nuovo)\))?\s*(?:\*+\s*)?(?:\*{5})?$")
# A non-bold article line that ART_PLAIN_RE does not take: a suffix word (`Art. 10c bis`), an apostrophe (`Art. 97a'`),
# a doubled prefix (`Art. Art. 56b *****`), a trailing dot (`Art. 107.`), a `6 à 77` range. It starts an article only
# under the lookahead of nonbold_article_follow() (title + paragraph structure, or a repeal stub), never on its own.
SUFFIX_WORD = r"(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|decies)"
DESTOK_X = DESTOK + r"(?:['’])?(?:\s+" + SUFFIX_WORD + r")?"
ART_PLAIN_X_RE = re.compile(
    r"^((?:Articolo|Artikel|Article|Art\.|§)\s*(?:(?:Articolo|Artikel|Article|Art\.)\s*)?"
    + DESTOK_X + r"(?:\s*(?:[–—-]|à|au)\s*(?:Art\.\s*)?" + DESTOK_X + r")?)\s*\.?\s*(?:\*{5})?$", re.I)
BULLET_RE = re.compile(r"^(\s*)\*\s+(.*)$")
LABEL_RE = re.compile(
    r"^(\(?(?:[a-z]{1,3}\d?|\d{1,3}[a-z]{0,3}|[ivxlc]{1,6})(?:\s?[–—]\s?(?:[a-z]{1,3}|\d{1,3}))?(?:\)|\.|\\\.))(?:\s+|$)(.*)$")
TROW_LABEL_RE = re.compile(
    r"^\s*(\(?(?:[a-z]{1,2}\d?|\d{1,3}[a-z]{0,2})(?:\s?[–—]\s?(?:[a-z]{1,2}|\d{1,3}))?(?:\)|\.|\\\.)?"
    r"|\(?(?:[a-z]{3}|[ivxlc]{3,6})(?:\)|\.|\\\.))\s*$")
HEADING_RE = re.compile(
    r"^(?P<num>(?:[IVXLC]+\.?|[A-Z]\.|\d+[a-z]?(?:\.\d+[a-z]?)*\.?|[TA]\d+[a-z]?(?:\.\d+[a-z]?)*\.?))\s+(?P<txt>\S.*)$")
BARE_HEADING_RE = re.compile(r"^(?P<num>\d+[a-z]?(?:\.\d+[a-z]?)+\.?|[TA]\d+(?:\.\d+)*)(?P<txt>)$")
STRICT_LABEL_RE = re.compile(r"^\s*(\(?(?:[a-z]{1,3}|\d{1,3}[a-z]{0,2}|[ivxlc]{1,6})(?:\)|\\?\.))\s*$")
ANNEX_ALPHA_LABEL_RE = re.compile(r"^\s*(\(?[a-z]{1,3}\))\s*$")  # `a)` rows of annex tables are items, `1.` / `1.1.` rows are not
FNCALL_LINE = re.compile(r"^\s*(?:\[\d+\]\s*)+$")
MARK_LINE = re.compile(r"^\s*\*{5,}\s*$")


class Node(dict):
    pass


class Builder:
    def __init__(self, lang, fn_defs):
        self.lang = lang
        self.fn_defs = fn_defs
        self.nodes = []
        self.anomalies = []
        self.calls_seen = Counter()
        self.markers = []

    # -- text cleaning -------------------------------------------------------------------------
    def clean(self, s, node=None):
        """Remove footnote calls and amendment markers; record called footnotes on node."""
        def call(m):
            n = int(re.sub(r"\D", "", m.group(0)))
            if n in self.fn_defs:
                if node is not None and n not in node["_calls"]:
                    node["_calls"].append(n)
                self.calls_seen[n] += 1
                return ""
            self.anomalies.append({"type": "undefined_footnote_call", "eid": node["eid"] if node else "",
                                   "detail": "call [%d] has no definition; kept as text" % n})
            return m.group(0)
        if node is not None and MARK_RE.search(s):
            node["_marked"] = True
        s = MARK_RE.sub("", s)
        s = CALL_RE.sub(call, s)
        s = s.replace(" ", " ")
        s = re.sub(r"\s+", " ", s)
        return nfc(s).strip()


def find_footnotes(lines):
    """Footnote definition block at the end of the body: '  N. [N] text' lines (+ continuation lines).
    -> (index of first line of the block, {n: text})."""
    last = len(lines)
    i = last - 1
    while i >= 0 and not lines[i].strip():
        i -= 1
    start = None
    j = i
    cand = None
    while j >= 0:
        ln = lines[j]
        if not ln.strip():
            j -= 1
            continue
        m = FNDEF_RE.match(ln)
        if m:
            cand = j
            if m.group(1) == "1" and m.group(2) == "1":
                start = j
                break
            j -= 1
            continue
        if ln.startswith("  ") or ln.startswith("\t"):  # indented continuation of a definition
            j -= 1
            continue
        break
        j -= 1
    if start is None:
        start = cand
    if start is None:
        return last, {}
    defs = {}
    cur = None
    for ln in lines[start:last]:
        m = FNDEF_RE.match(ln)
        if m:
            cur = int(m.group(2))
            defs[cur] = m.group(3).strip()
        elif ln.strip() and cur is not None:
            defs[cur] += " " + ln.strip()
    return start, {k: nfc(re.sub(r"\s+", " ", v)).strip() for k, v in defs.items()}


def parse_structured(body, first_line, lang):
    """Parse the LexWork-derived Markdown body. -> (nodes, anomalies, stats)."""
    lines = body.split("\n")
    # end of the law text: the amendment table
    end = len(lines)
    for k, ln in enumerate(lines):
        if TABLE_HEAD.match(ln):
            end = k
            break
    lines = lines[:end]
    while lines and (not lines[-1].strip() or lines[-1].strip() == "---"):
        lines.pop()
    fn_start, fn_defs = find_footnotes(lines)
    lines = lines[:fn_start]
    while lines and not lines[-1].strip():
        lines.pop()
    B = Builder(lang, fn_defs)
    N = len(lines)

    def absline(i):
        return first_line + i + 1

    # block-level helpers ---------------------------------------------------------------------
    def next_nonblank(i):
        while i < N and not lines[i].strip():
            i += 1
        return i

    def is_art_start(ln):
        s = ln.rstrip()
        return bool(ART_BOLD_RE.match(s) or ART_BOLD_OPEN_RE.match(s) or ART_PLAIN_RE.match(s.strip()))

    def nonbold_article_follow(i):
        """Lines after a non-bold article designation at line i. -> (is_article, index of its title line or None).

        An article as a bold one would be: [blank lines] a short title line [blank lines] a paragraph-number line
        (`1`, `2 …`), or a lone repeal stub (`… [4]`). Anything else (a quotation inside amending text, a table cell,
        a sentence) is not."""
        j = next_nonblank(i + 1)
        if j >= N:
            return False, None
        t = lines[j].strip()
        ts = CALL_RE.sub("", MARK_RE.sub("", t)).strip()
        if ts and is_blank_text(ts) and re.search(r"[….]", ts):
            return True, None  # `Art. 6 à 77` + `… [4]`: a repealed article
        if not ts or len(ts) > 150 or t.startswith("#") or "|" in t or PNUM_RE.match(t) or PNUM_STUB_RE.match(t) \
                or BULLET_RE.match(lines[j]) or MARK_LINE.match(t) or FNCALL_LINE.match(t) or is_art_start(lines[j]):
            return False, None
        k = next_nonblank(j + 1)
        if k < N and (PNUM_RE.match(lines[k].strip()) or PNUM_STUB_RE.match(lines[k].strip())):
            return True, j
        return False, None

    def heading_like(ln):
        s = MARK_RE.sub("", ln).strip()
        s = CALL_RE.sub("", s).strip()
        mb = BARE_HEADING_RE.match(s)
        if mb:  # '2.4a' alone: a numbered heading whose text is missing in this rendering
            return mb
        m = HEADING_RE.match(s)
        if not m or len(s) > 600:
            return None
        txt = m.group("txt").strip()
        if txt and txt[-1:] in ";,:" and not is_blank_text(txt):
            return None
        if txt and txt[-1:] == "." and not is_blank_text(txt) and (len(txt) > 110 or re.search(r"\.\s+\S", txt)):
            return None  # a sentence, not a heading
        if m.group("num").rstrip(".").isdigit() and len(m.group("num").rstrip(".")) > 3:
            return None
        if txt[:1] in "=:-–" and not is_blank_text(txt):
            return None  # legends such as '1 = unbrauchbar'
        if re.match(r"^\d", txt) and not re.match(r"^\d+\.\d", m.group("num")):  # '1 10 Allgemeine Verwaltung' codes
            return None
        return m

    # state ------------------------------------------------------------------------------------
    nodes = B.nodes
    state = {"art": None, "para": None, "items": [], "target": None, "after_pnum": False, "title_ok": False,
             "in_head": True}
    hstack = []  # (depth, ctx)

    def cur_ctx():
        return hstack[-1][1] if hstack else ("preamble" if state["in_head"] else "body")

    def new_node(kind, eid, des, parent, ctx, line, id_kind, heading=""):
        n = Node(eid=eid, kind=kind, des=des, parent=parent, ctx=ctx, line=line, id_kind=id_kind,
                 heading=heading, _text=[], _calls=[], _heading_calls=[], _marked=False)
        nodes.append(n)
        return n

    def add_text(node, s):
        s = B.clean(s, node)
        if s:
            node["_text"].append(s)

    def start_article(des_raw, line, line_raw=""):
        tok, idk = norm_designation(des_raw)
        state["in_head"] = False  # the first article ends the preamble
        ctx_inh = cur_ctx()
        eid = "art_" + tok if tok else ""
        if not tok:
            B.anomalies.append({"type": "unparseable_designation", "eid": "", "detail": "article %r" % des_raw})
            eid = "art_pos%d" % len(nodes)
            idk = "positional"
        # T / A designations are transitional / annex by prefix when no heading says otherwise
        ctx = ctx_inh
        if ctx == "body":
            if re.match(r"^t\d", tok):
                ctx = "transitional_final"
            elif re.match(r"^a\d", tok):
                ctx = "annex"
        des = nfc(re.sub(r"\s+", " ", MARK_RE.sub("", des_raw))).strip()
        n = new_node("article", eid, des, "", ctx, line, idk)
        if "*****" in des_raw or "*****" in line_raw:
            n["_marked"] = True
        state.update(art=n, para=None, items=[], target=n, after_pnum=False, title_ok=True, in_head=False)
        return n

    def start_para(tok, idk, line):
        art = state["art"]
        parent = art["eid"] if art else ""
        eid = (parent + "/" if parent else "") + "para_" + tok
        ctx = art["ctx"] if art else cur_ctx()
        n = new_node("paragraph", eid, tok, parent, ctx, line, idk)
        state.update(para=n, items=[], target=n, after_pnum=True, title_ok=False)
        return n

    def start_item(label_raw, line):
        tok, idk = norm_label(label_raw)
        kind = label_kind(tok)
        stack = state["items"]
        # nesting: same kind -> sibling; kind already on the stack -> pop to it; else child
        kinds = [k for k, _ in stack]
        if kind in kinds:
            del stack[kinds.index(kind):]
        parent_node = stack[-1][1] if stack else (state["para"] or state["art"])
        parent = parent_node["eid"] if parent_node else ""
        eid = (parent + "/" if parent else "") + "let_" + tok
        ctx = parent_node["ctx"] if parent_node else cur_ctx()
        n = new_node("item", eid, nfc(label_raw).strip().replace("\\", ""), parent, ctx, line, idk)
        stack.append((kind, n))
        state.update(target=n, after_pnum=False, title_ok=False)
        return n

    def start_heading(m, line, raw_text):
        num = m.group("num")
        txt = B.clean(m.group("txt"))
        tok = norm_head_number(num)
        depth = len(re.findall(r"\d+", tok)) if re.match(r"^[ta]?\d", tok) else 1
        marker = classify_marker(num + " " + txt) or classify_marker(txt)
        if marker is None:
            if re.match(r"^t\d", tok):
                marker = "transitional_final"
            elif re.match(r"^a\d", tok):
                marker = "annex"
        inherited = hstack[-1][1] if hstack else "body"
        while hstack and hstack[-1][0] >= depth:
            hstack.pop()
        inherited = hstack[-1][1] if hstack else "body"
        ctx = inherited
        if inherited in ("annex", "preamble"):
            ctx = inherited
        elif marker:
            ctx = marker
        hstack.append((depth, ctx))
        eid = "hd_" + tok
        n = new_node("heading", eid, num.strip(), "", ctx, line, "designation", heading=txt)
        n["_depth"] = depth
        state.update(art=None, para=None, items=[], target=n, after_pnum=False, title_ok=False, in_head=False)
        return n

    def start_marker_heading(txt, line, force=None):
        """Unnumbered heading that carries a ctx marker (not a node)."""
        marker = force or classify_marker(txt)
        while hstack and hstack[-1][0] >= 1:
            hstack.pop()
        ctx = marker or "body"
        hstack.append((1, ctx))
        state.update(art=None, para=None, items=[], target=None, after_pnum=False, title_ok=False, in_head=False)

    # main loop --------------------------------------------------------------------------------
    i = 0
    prev_blank = True
    pending_open_bold = False
    while i < N:
        raw = lines[i]
        ln = raw.rstrip()
        s = ln.strip()
        ab = absline(i)
        if not s:
            prev_blank = True
            state["title_ok"] = False
            i += 1
            continue
        was_blank = prev_blank
        prev_blank = False

        if s.startswith("#"):  # title lines of the head; a later '##  Anhänge' opens the list of annex documents
            if not state["in_head"]:
                txt = s.lstrip("#").strip()
                start_marker_heading(txt, ab, force=classify_marker(txt) or "annex")
                B.markers.append({"line": ab, "text": txt[:60]})
            i += 1
            continue

        # article start --------------------------------------------------------------------
        m = ART_BOLD_RE.match(ln)
        if m is None:
            m2 = ART_BOLD_OPEN_RE.match(ln)
            if m2 and not ln.rstrip().endswith("**"):
                j = next_nonblank(i + 1)
                if j < N and MARK_LINE.match(lines[j]):
                    m = m2
                    i = j  # swallow the lone '*******' line
                elif j < N:
                    m = m2
        if m is None:
            mp = ART_PLAIN_RE.match(s)
            if mp and len(s) < 60:
                m = mp
        nb_title = None
        if m is None and was_blank and len(s) < 60:
            mx = ART_PLAIN_X_RE.match(s)
            if mx:
                ok, nb_title = nonbold_article_follow(i)
                if ok:
                    m = mx
        if m is not None:
            art = start_article(m.group(1), ab, ln)
            i += 1
            if nb_title is not None:  # `Art. 10c bis` / blank / `Urheberrechte`: the title under a non-bold header
                cleaned = B.clean(lines[nb_title].strip(), art)
                if cleaned and not is_stub_text(cleaned):
                    art["heading"] = cleaned
                    state["title_ok"] = False
                    mk = classify_marker(cleaned)
                    if mk and mk != "annex":
                        art["ctx"] = mk
                    i = nb_title + 1
            continue

        # paragraph number -------------------------------------------------------------------
        mp = PNUM_RE.match(s)
        if mp:
            tok, idk = norm_para(mp.group(1) + ("–" + mp.group(2) if mp.group(2) else ""))
            n = start_para(tok, idk, ab)
            if mp.group(3):  # '1 *****' / '2 [3]': a number carrying only an amendment marker or footnote call
                B.clean(mp.group(3), n)
                state["after_pnum"] = False
            i += 1
            continue
        mps = PNUM_STUB_RE.match(s)
        if mps:
            tok, idk = norm_para(mps.group(1) + ("–" + mps.group(2) if mps.group(2) else ""))
            n = start_para(tok, idk, ab)
            n["_text"].append("…")
            if "*****" in s:
                n["_marked"] = True
            state["after_pnum"] = False
            i += 1
            continue

        # standalone footnote call / amendment marker -----------------------------------------
        if FNCALL_LINE.match(s):
            tgt = state["target"]
            if tgt is not None:
                B.clean(s, tgt)
            i += 1
            continue
        if MARK_LINE.match(s):
            i += 1
            continue

        # bullet item --------------------------------------------------------------------------
        mb = BULLET_RE.match(ln)
        if mb:
            body_s = mb.group(2)
            ml = LABEL_RE.match(body_s)
            if ml and state["target"] is not None:
                it = start_item(ml.group(1), ab)
                add_text(it, ml.group(2))
            else:
                if state["target"] is not None:
                    add_text(state["target"], body_s)
                else:
                    state["pre_text"] = True
            i += 1
            continue

        # table rows ---------------------------------------------------------------------------
        if "|" in s:
            j = i
            block = []
            while j < N and "|" in lines[j] and lines[j].strip():
                block.append(j)
                j += 1

            def is_sep(row):
                return set(row.replace("|", "").replace(" ", "").replace(":", "")) <= {"-"}
            has_sep = any(is_sep(lines[k]) for k in block)
            # a data table has one header row (not starting with '|') whose '---|---' follows directly; the nested lists
            # of the source are rows '|  1\\.  |  text' each followed by its own '---|---|---', and a list `a ***** |  text`
            # whose nested rows bring separators later in the block is not a data table (be/661.11 art. 229)
            is_data = has_sep and not lines[block[0]].lstrip().startswith("|") and len(block) > 1 \
                and is_sep(lines[block[1]])
            for k in block:
                row = lines[k]
                if is_sep(row):
                    continue
                cells = [c.strip() for c in row.strip().split("|")]
                while cells and cells[-1] == "":
                    cells.pop()
                if cells and cells[0] == "" and len(cells) >= 2:
                    cells = cells[1:]
                if not cells:
                    continue
                first = MARK_RE.sub("", cells[0]).strip()
                in_annex = state["target"] is not None and state["target"]["ctx"] == "annex"
                lab = None
                if first:
                    if not is_data:
                        lab = TROW_LABEL_RE.match(first)
                    elif not in_annex:
                        lab = STRICT_LABEL_RE.match(first)
                    elif len(cells) == 2:  # rows of data tables in annexes are text (tariff rows `a) | text | Fr. 21` have a
                        lab = ANNEX_ALPHA_LABEL_RE.match(first)  # data cell), except `a)` + text only (vs/540.101 annex 1)
                if lab and len(cells) >= 2 and state["target"] is not None:
                    it = start_item(lab.group(1), absline(k))
                    for c in cells[1:]:
                        add_text(it, c)
                    B.clean(cells[0], it)
                elif state["target"] is not None:
                    for c in cells:
                        add_text(state["target"], c)
            i = j
            continue

        # article title directly under the article header --------------------------------------
        if state["title_ok"] and state["art"] is not None and not is_blank_text(MARK_RE.sub("", s)) \
                and not state["art"]["heading"]:
            cleaned = B.clean(s, state["art"])
            if cleaned and not is_stub_text(cleaned) and not state["after_pnum"]:
                state["art"]["heading"] = cleaned
                state["title_ok"] = False
                mk = classify_marker(cleaned)
                if mk and mk != "annex":  # the article's own title marks it (and its paragraphs), not the following ones
                    state["art"]["ctx"] = mk
                i += 1
                continue

        # unmarked heading ---------------------------------------------------------------------
        if not state["after_pnum"] and was_blank:
            mh = heading_like(ln)
            j = next_nonblank(i + 1)
            nxt_ok = j >= N or is_art_start(lines[j]) or (heading_like(lines[j]) is not None) or \
                bool(classify_marker(lines[j]))
            if mh and nxt_ok:
                start_heading(mh, ab, s)
                i += 1
                continue
            if classify_marker(MARK_RE.sub("", s)) and len(s) < 120 and not s.endswith((".", ";", ",")):
                if j >= N or is_art_start(lines[j]) or heading_like(lines[j]) is not None:
                    start_marker_heading(B.clean(s), ab)
                    i += 1
                    continue

        # plain text -----------------------------------------------------------------------------
        tgt = state["target"]
        if tgt is None:
            i += 1  # preamble text, or text under a heading before the next article: not a node
            continue
        if tgt["kind"] == "item" and was_blank and not state["after_pnum"]:
            # text after a list: closing words of the enclosing paragraph/article
            owner = state["para"] or state["art"]
            if owner is not None:
                tgt = owner
        add_text(tgt, s)
        state["after_pnum"] = False
        i += 1

    # post-process ---------------------------------------------------------------------------
    return B, nodes, fn_defs


# ----------------------------------------------------------------------------------------------
# post-processing: text, live, footnotes, duplicates
# ----------------------------------------------------------------------------------------------


def post_process(nodes, fn_defs, B):
    # attach object links (parent object) by eid at creation order: nodes are in document order; the parent is the
    # most recent node with the parent's eid
    last_by_eid = {}
    for n in nodes:
        n["_parent_obj"] = last_by_eid.get(n["parent"]) if n["parent"] else None
        last_by_eid[n["eid"]] = n
    kids = defaultdict(list)
    for n in nodes:
        p = n["_parent_obj"]
        if p is not None:
            kids[id(p)].append(n)
    for n in nodes:
        n["text"] = re.sub(r"\s+", " ", " ".join(n["_text"])).strip()
    # headings: span = following nodes until a heading of the same or smaller depth
    spans = {}
    for k, n in enumerate(nodes):
        if n["kind"] == "heading":
            j = k + 1
            while j < len(nodes) and not (nodes[j]["kind"] == "heading" and nodes[j]["_depth"] <= n["_depth"]):
                j += 1
            spans[id(n)] = nodes[k + 1:j]
    live = {}

    def leaf_live(n):
        t = n["text"]
        return not is_stub_text(t) if t else None

    def compute(n):
        if id(n) in live:
            return live[id(n)]
        if n["kind"] == "heading":
            res = any(compute(x) for x in spans[id(n)] if x["kind"] == "article") or \
                (n["text"] != "" and not is_stub_text(n["text"]))
        else:
            ks = kids.get(id(n), [])
            own = n["text"]
            if n["kind"] in ("paragraph", "item") and not ks:
                res = bool(own) and not is_stub_text(own)
            else:
                res = any(compute(c) for c in ks) or (bool(own) and not is_stub_text(own))
        live[id(n)] = res
        return res
    for n in nodes:
        compute(n)
    out = []
    seen = {}
    anomalies = list(B.anomalies)
    for n in nodes:
        n["live"] = live[id(n)]
        calls = n["_calls"]
        n["fn"] = [fn_defs[c] for c in calls if c in fn_defs]
    # empty-but-not-stub nodes (no text, no children, no stub marker): reported
    for n in nodes:
        if n["kind"] in ("article", "paragraph", "item") and not n["live"] and not n["text"] \
                and not kids.get(id(n)) and not n.get("_marked") and not n["_calls"]:
            anomalies.append({"type": "empty_not_stub", "eid": n["eid"],
                              "detail": "line %d: %s has no text and no children (title only or empty)" % (n["line"], n["kind"])})
    # duplicates
    order = 0
    for n in nodes:
        eid = n["eid"]
        if eid in seen:
            k0 = seen[eid]
            diffs = [f for f in ("kind", "des", "live", "ctx") if k0[f] != n[f]]
            anomalies.append({"type": "duplicate_eid", "eid": eid,
                              "detail": "kind=%s repeats kind=%s; first kept; agrees=%s; differs=%s; line %d repeats line %d"
                                        % (n["kind"], k0["kind"], "true" if not diffs else "false",
                                           ",".join(diffs) if diffs else "-", n["line"], k0["line"])})
            continue
        rec = {"eid": eid, "kind": n["kind"], "des": n["des"], "parent": n["parent"], "live": n["live"],
               "ctx": n["ctx"], "order": order, "text": n["text"], "heading": n["heading"], "fn": n["fn"],
               "line": n["line"], "id_kind": n["id_kind"]}
        order += 1
        seen[eid] = rec
        out.append(rec)
    # parents of kept nodes must exist
    kept = {r["eid"] for r in out}
    for r in out:
        if r["parent"] and r["parent"] not in kept:
            anomalies.append({"type": "parent_missing", "eid": r["eid"], "detail": "parent %s not kept" % r["parent"]})
            r["parent"] = ""
    anomalies.sort(key=lambda a: (a["type"], a["eid"], a["detail"]))
    return out, anomalies


# ----------------------------------------------------------------------------------------------
# plain (LexFind, PDF-derived) body parser: best effort, articles + sequence-validated paragraphs
# ----------------------------------------------------------------------------------------------

PL_ART = re.compile(r"^(?:Articolo|Artikel|Article|Art\.)\s*(" + DESTOK + r")(?:\s*[–—-]\s*(" + DESTOK + r"))?(?:\s{2,}(\S.*)|\s*)$")
PL_PARA = re.compile(r"^(\d{1,2}[a-z]?)\s+(\S.*)$")
PL_ITEM = re.compile(r"^\s{0,3}([a-z])\)?(?:\s{2,}|\s)(\S.*)$")


def parse_plain(body, first_line, lang):
    lines = body.split("\n")
    end = len(lines)
    for k, ln in enumerate(lines):
        if TABLE_HEAD.match(ln):
            end = k
            break
    lines = [ln.replace("\f", "") for ln in lines[:end]]
    B = Builder(lang, {})
    nodes = B.nodes
    hstack = []
    art = None
    para = None
    expect_p = 1
    expect_l = "a"
    ctx_now = "preamble"
    for i, ln in enumerate(lines):
        s = ln.strip()
        ab = first_line + i + 1
        if not s:
            continue
        m = PL_ART.match(s)
        if m and len(s) < 160:
            a = m.group(1) + ("–" + m.group(2) if m.group(2) else "")
            tok, idk = norm_designation("Art. " + a)
            ctx = "body" if ctx_now == "preamble" else ctx_now
            ctx_now = ctx
            n = Node(eid="art_" + tok, kind="article", des="Art. " + a, parent="", ctx=ctx, line=ab, id_kind=idk,
                     heading=m.group(3) or "", _text=[], _calls=[], _heading_calls=[])
            mk = classify_marker(n["heading"]) if n["heading"] else None
            if mk:
                n["ctx"] = mk
            nodes.append(n)
            art, para, expect_p, expect_l = n, None, 1, "a"
            continue
        if art is None:
            continue
        mk = classify_marker(s) if len(s) < 100 and not s.endswith(".") else None
        if mk:
            ctx_now = mk
        mp = PL_PARA.match(s)
        if mp and int(re.sub(r"\D", "", mp.group(1))) == expect_p and re.sub(r"\D", "", mp.group(1)) == mp.group(1):
            para = Node(eid=art["eid"] + "/para_" + mp.group(1), kind="paragraph", des=mp.group(1),
                        parent=art["eid"], ctx=art["ctx"], line=ab, id_kind="designation", heading="",
                        _text=[], _calls=[], _heading_calls=[])
            nodes.append(para)
            para["_text"].append(mp.group(2))
            expect_p += 1
            expect_l = "a"
            continue
        tgt = para or art
        tgt["_text"].append(s)
    for n in nodes:
        n["_text"] = [re.sub(r"\s+", " ", t) for t in n["_text"]]
    return B, nodes, {}


# ----------------------------------------------------------------------------------------------
# file level
# ----------------------------------------------------------------------------------------------


def parse_file(path, ct, lang, number, src_kind):
    text, sha = read_file(path)
    fm, nlines, body = split_front_matter(text)
    if src_kind == "plain":
        B, nodes, fn_defs = parse_plain(body, nlines, lang)
    else:
        B, nodes, fn_defs = parse_structured(body, nlines, lang)
    out, anomalies = post_process(nodes, fn_defs, B)
    if not out:
        anomalies.append({"type": "no_nodes", "eid": "", "detail": "no article, paragraph or heading recognised"})
    return fm, sha, out, anomalies


def source_kind(fm):
    return "plain" if fm.get("source") == "LexFind" else "structured"


def list_acts():
    """-> {(ct, number): {lang: path}}"""
    acts = defaultdict(dict)
    for ct, langs in CANTONS.items():
        for lang in langs:
            d = ARFA / "ch" / ct / lang
            if not d.is_dir():
                continue
            for p in sorted(d.iterdir()):
                if p.suffix == ".md":
                    acts[(ct, p.stem)][lang] = p
    return acts


def load_gitindex():
    path = GITSRC / "index.csv"
    idx = {}
    if not path.exists():
        return idx
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["jurisdiction"] in ("BE", "FR", "VS", "GR"):
                idx[(r["jurisdiction"].lower(), r["number"], r["language"])] = r
    return idx


# ----------------------------------------------------------------------------------------------
# plan
# ----------------------------------------------------------------------------------------------


def classify_act(ct, langs_present, info):
    """Act class, first match wins (docs/CANTONS_SPEC.md section 6.1)."""
    expected = CANTONS[ct]
    if any(info[l]["is_active"] is False or info[l]["repealed_date"] for l in langs_present):
        return "not_in_force"
    if any(l not in langs_present for l in expected):
        return "missing_language"
    if len({info[l]["version_date"] for l in expected}) > 1:
        return "version_mismatch"
    if any(info[l]["text"] == "pdf" for l in expected):
        return "pdf"
    return "html"


def cmd_plan(args):
    acts = list_acts()
    gitidx = load_gitindex()
    plan = []
    for (ct, number) in sorted(acts):
        info = {}
        for lang, p in sorted(acts[(ct, number)].items()):
            text, sha = read_file(p)
            fm, _, _ = split_front_matter(text)
            ia = fm.get("is_active")
            isact = None if ia is None else (str(ia).lower() == "true")
            g = gitidx.get((ct, number, lang))
            url, origin = None, None
            if g and g.get("url"):
                url, origin = g["url"], "swisslaw-git"
            else:
                url, origin = PORTAL[ct].format(lang=lang, number=number), "pattern"
            info[lang] = {
                "file": "ch/%s/%s/%s.md" % (ct, lang, p.stem),
                "source": fm.get("source"),
                "text": "pdf" if fm.get("source") == "LexFind" else "html",
                "version_date": fm.get("version_date"),
                "is_active": isact,
                "repealed_date": fm.get("repealed_date"),
                "status_source": fm.get("status_source"),
                "title": fm.get("title", ""),
                "short": fm.get("abbreviation", ""),
                "url": url,
                "url_origin": origin,
                "in_swisslaw_git": bool(g),
                "swisslaw_git_version": g["version"] if g else None,
                "swisslaw_git_text": g["text"] if g else None,
            }
        present = sorted(info)
        cls = classify_act(ct, present, info)
        git_all = all(info[l]["in_swisslaw_git"] for l in present)
        git_any = any(info[l]["in_swisslaw_git"] for l in present)
        arfa_inactive = any(info[l]["is_active"] is False or info[l]["repealed_date"] for l in present)
        plan.append({
            "actid": "%s/%s" % (ct, number), "slug": slug_of(number), "canton": ct.upper(), "number": number,
            "expected_langs": list(CANTONS[ct]), "langs": info, "class": cls,
            "in_force_conflict": bool(arfa_inactive and git_any) or bool((not arfa_inactive) and (not git_any)),
            "in_swisslaw_git": git_any,
        })
    write_atomic(PLAN, dumps({"acts": plan, "source": "benjamin-arfa/swiss-law"}))
    # report
    tot = defaultdict(Counter)
    for a in plan:
        tot[a["canton"]][a["class"]] += 1
    for ct in sorted(tot):
        print(ct, dict(sorted(tot[ct].items())), "acts", sum(tot[ct].values()))
    print("plan:", PLAN.relative_to(ROOT), len(plan), "acts")
    return 0


# ----------------------------------------------------------------------------------------------
# parse
# ----------------------------------------------------------------------------------------------


def stats_of(out, anomalies):
    kinds = Counter(n["kind"] for n in out)
    ctx = Counter(n["ctx"] for n in out)
    return {"nodes": len(out), "kinds": dict(sorted(kinds.items())), "ctx": dict(sorted(ctx.items())),
            "repealed": sum(1 for n in out if not n["live"]),
            "id_kind": dict(sorted(Counter(n["id_kind"] for n in out).items())),
            "anomalies": dict(sorted(Counter(a["type"] for a in anomalies).items()))}


def parse_one(job):
    ct, number, lang, rel, meta = job
    path = ARFA / rel
    try:
        fm, sha, out, anomalies = parse_file(path, ct, lang, number, "plain" if meta["text"] == "pdf" and meta["source"] == "LexFind" else "structured")
        doc = {"actid": "%s/%s" % (ct, number), "canton": ct.upper(), "number": number, "lang": lang,
               "version": fm.get("version_date"), "text_source": meta["text"], "source": meta["source"],
               "url": meta["url"], "title": meta["title"], "short": meta["short"], "sha256": sha,
               "nodes": out, "anomalies": anomalies}
        dest = OUT / ct / slug_of(number) / (lang + ".json")
        write_atomic(dest, dumps(doc))
        return ("ok", ct, number, lang, stats_of(out, anomalies), None)
    except Exception as e:  # noqa: BLE001 - every file is reported, the run continues
        return ("err", ct, number, lang, None, "%s: %s" % (type(e).__name__, e))


def cmd_parse(args):
    if not PLAN.exists():
        print("run `plan` first", file=sys.stderr)
        return 2
    plan = json.loads(PLAN.read_text(encoding="utf-8"))["acts"]
    sel = []
    wanted = set(args.act or [])
    for a in plan:
        if a["class"] not in ("html", "pdf"):
            continue
        if args.canton and a["canton"] != args.canton.upper():
            continue
        if wanted and a["actid"] not in wanted:
            continue
        sel.append(a)
    if not args.all and not wanted:
        print("give --all or --act", file=sys.stderr)
        return 2
    jobs = []
    for a in sorted(sel, key=lambda x: x["actid"]):
        for lang in a["expected_langs"]:
            jobs.append((a["canton"].lower(), a["number"], lang, a["langs"][lang]["file"], a["langs"][lang]))
    results = []
    if args.jobs and args.jobs > 1:
        with ProcessPoolExecutor(max_workers=args.jobs) as ex:
            results = list(ex.map(parse_one, jobs, chunksize=8))
    else:
        results = [parse_one(j) for j in jobs]
    results.sort(key=lambda r: (r[1], r[2], r[3]))
    summary = {"acts": {}, "totals": {}}
    errors = []
    tot = defaultdict(lambda: {"files": 0, "nodes": 0, "repealed": 0, "kinds": Counter(), "ctx": Counter(),
                               "anomalies": Counter(), "id_kind": Counter(), "errors": 0})
    for st, ct, number, lang, s, err in results:
        key = "%s/%s" % (ct, number)
        if st == "err":
            errors.append({"actid": key, "lang": lang, "error": err})
            tot[(ct.upper(), lang)]["errors"] += 1
            continue
        summary["acts"].setdefault(key, {})[lang] = s
        t = tot[(ct.upper(), lang)]
        t["files"] += 1
        t["nodes"] += s["nodes"]
        t["repealed"] += s["repealed"]
        t["kinds"].update(s["kinds"])
        t["ctx"].update(s["ctx"])
        t["anomalies"].update(s["anomalies"])
        t["id_kind"].update(s["id_kind"])
    for (ct, lang), t in sorted(tot.items()):
        summary["totals"]["%s/%s" % (ct, lang)] = {k: (dict(sorted(v.items())) if isinstance(v, Counter) else v)
                                                   for k, v in t.items()}
    if not wanted and not args.canton:
        write_atomic(OUT / "summary.json", dumps(summary))
        write_atomic(OUT / "errors.jsonl", "".join(json.dumps(e, sort_keys=True, ensure_ascii=False) + "\n"
                                                    for e in sorted(errors, key=lambda e: (e["actid"], e["lang"]))))
    else:
        write_atomic(OUT / "summary_partial.json", dumps(summary))
        write_atomic(OUT / "errors_partial.jsonl", "".join(json.dumps(e, sort_keys=True, ensure_ascii=False) + "\n"
                                                           for e in errors))
    for k, v in summary["totals"].items():
        print(k, "files", v["files"], "nodes", v["nodes"], "repealed", v["repealed"], "errors", v["errors"],
              "anomalies", v["anomalies"])
    print("errors:", len(errors))
    return 1 if errors else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan")
    p = sub.add_parser("parse")
    p.add_argument("--all", action="store_true")
    p.add_argument("--act", action="append")
    p.add_argument("--canton")
    p.add_argument("--jobs", type=int, default=1)
    args = ap.parse_args(argv)
    return cmd_plan(args) if args.cmd == "plan" else cmd_parse(args)


if __name__ == "__main__":
    sys.exit(main())
