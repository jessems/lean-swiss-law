#!/usr/bin/env python3
"""Tier B plain-text cross-reference finder (heuristic) for Fedlex AKN acts.

Usage (always run isolated, standard library only):

    python3 -I tools/tierb_refs.py --sr 101 --sr 172.021 --sr 220 --print-examples 20
    python3 -I tools/tierb_refs.py --all                         # German, writes results/
    python3 -I tools/tierb_refs.py --all --sample 60 --seed 42   # also writes the precision sample
    python3 -I tools/tierb_refs.py --all --lang fr               # French (Stretch)
    python3 -I tools/tierb_refs.py --all --lang it               # Italian (Stretch)

Tier B is heuristic and never mixed into Tier A numbers. Every row is an *unverified
candidate* until the council has measured precision. Writes only to:
  - results/tierb_refs_<lang>.csv.gz        (gzip, mtime=0)       only with --all (or --write)
  - results/tierb_refs_summary.json         (all languages run so far, merged)  same condition
  - council/precision/tierb_refs_<lang>_sample.json  only with --sample N

What it does
  1. Reads every planned act (data/plan.json + .cache/manifest.jsonl). Node sets, titles and
     short forms come from .cache/parsed/<actid>/<lang>.json when its sha256 matches the manifest,
     else the XML is parsed in memory with tools/parse_akn.py (same code, same result).
  2. Re-reads the XML for the text of every node (own text only: footnotes `authorialNote`,
     designations `num`, `heading` and nested nodes removed).
  3. Finds plain-text citations ("Art. 41 Abs. 1 Bst. a", "Artikel 292 des Strafgesetzbuches",
     "Absatz 2", ...), decides WHICH act is meant (host / named act / unresolved) with a strict
     policy (see `resolve_chain`), maps them to eIds and checks them against the target act.
  4. Output classes: ok | target_missing | target_repealed | target_act_not_in_corpus | unresolved.

Resolution policy (never guess; the Dutch sister project measured 0-15 % precision when it
defaulted to the host act):
  * a citation is attached to an act only by what follows it directly: a host marker ("dieses
    Gesetzes"), an act name or abbreviation from the corpus index ("des Strafgesetzbuches",
    "OR"), an SR number, or a generic "des Gesetzes"-type phrase (-> unresolved);
  * with nothing attached the citation is the host act's ONLY when the whole sentence has no
    other act marker (no abbreviation, name, SR number, "des/der <X>gesetz/-verordnung/..."),
    and only in contexts body/transitional_final; bare "Absatz 2"/"Buchstabe a" are relative
    to the citing article/paragraph;
  * everything else is `unresolved` with a reason.
"""
import argparse
import bisect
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
from multiprocessing import get_context
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import parse_akn as pa  # noqa: E402  (explicit path insert: `python3 -I` does not add the script dir)

ROOT = TOOLS.parent
PLAN = ROOT / "data" / "plan.json"
MANIFEST = ROOT / ".cache" / "manifest.jsonl"
PARSED = ROOT / ".cache" / "parsed"
RESULTS = ROOT / "results"
PRECISION_DIR = ROOT / "council" / "precision"
SUMMARY = RESULTS / "tierb_refs_summary.json"
LANGS = ("de", "fr", "it")
CTXS = ("body", "preamble", "transitional_final", "amending", "annex", "unknown")
CLASSES = ("ok", "target_missing", "target_repealed", "target_act_not_in_corpus", "unresolved")
TOOL_VERSION = "tierb_refs 1"
DEFAULT_CTXS = ("body", "transitional_final")  # contexts in which "no marker" may default to the host

sys.setrecursionlimit(10000)

# --------------------------------------------------------------------------------------
# Language configuration
# --------------------------------------------------------------------------------------

LATIN = ("undecies", "duodecies", "terdecies", "quaterdecies", "quindecies", "sexdecies",
         "quinquies", "quater", "sexies", "septies", "octies", "novies", "decies", "bis", "ter")
LATIN_ALT = "|".join(LATIN)
TAIL_RE = re.compile(r"^(?P<l>[a-zA-Z])?(?P<m>%s)?$" % LATIN_ALT)
WORDCH = r"\wäöüÄÖÜßéèêëàâçîïôùûÉÈÀÇ"

NUM_VAL = r"(?P<n>\d+(?:\.\d+)*)(?P<t>[A-Za-z]{1,16})?(?![%s])" % WORDCH
PARA_VAL = r"(?P<n>\d+)(?P<t>[A-Za-z]{1,16})?(?![%s])" % WORDCH
LET_VAL = r"(?P<l>[a-z])(?:(?P=l))?(?P<m>%s)?(?![%s'])" % (LATIN_ALT, WORDCH)


class Lang:
    """Per-language grammar pieces. Everything language specific lives here."""

    def __init__(self, code, kw, host, law_nouns, oblique, name_articles, and_words, range_words,
                 annex_words, sentence_ord, genitive, drop_tokens, manual_aliases, open_range):
        self.code = code
        # keyword regex: groups art / abs / bst / ziff / satz
        self.kw_re = re.compile(r"(?<![A-Za-zäöüÄÖÜß%s])(?:%s)(?![A-Za-zäöüÄÖÜß%s])" % (
            "", kw, ""), re.UNICODE)
        self.host_re = re.compile(host, re.IGNORECASE)
        self.law_noun_re = re.compile(law_nouns, re.IGNORECASE)
        self.oblique = frozenset(oblique)
        self.name_articles = tuple(name_articles)  # tuples of tokens (lower case), longest first
        self.and_words = and_words
        self.range_words = range_words
        self.annex_re = re.compile(annex_words, re.IGNORECASE)
        self.sentence_ord_re = re.compile(sentence_ord, re.IGNORECASE)
        self.genitive = genitive  # list of (suffix, replacement) on lower-case tokens
        self.drop_tokens = frozenset(drop_tokens)
        self.manual_aliases = manual_aliases  # sr -> list of names (lower case, canonical tokens)
        self.open_range_re = re.compile(open_range)
        self.type_abbr = {"de": {"v": "verordnung", "vo": "verordnung", "bg": "bundesgesetz", "bb": "bundesbeschluss"},
                          "fr": {"o": "ordonnance", "lf": "loi fédérale", "l": "loi"},
                          "it": {"o": "ordinanza", "lf": "legge federale"}}[code]
        self.type_abbr_next = {"de": "vom", "fr": "du", "it": "del"}[code]


GERMAN = Lang(
    "de",
    kw=(r"(?P<art>Art\.|Artikel[ns]?|Artikels)|(?P<abs>Abs\.|Absatz(?:es)?|Absätze[n]?)"
        r"|(?P<bst>Bst\.|Buchstabe[n]?|lit\.)|(?P<ziff>Ziff\.|Ziffer[n]?)|(?P<satz>Satz|Sätze[n]?)"),
    host=(r"(?:dieses|diesem|dieser|diesen)\s+(?:\w*gesetz(?:es|buch(?:es|s)?)?|\w*gesetzbuch(?:es|s)?|\w*erlass(?:es)?"
          r"|\w*verordnung|\w*ordnung|\w*beschluss(?:es)?|\w*abkommen(?:s)?|\w*übereinkommen(?:s)?|reglement(?:es|s)?"
          r"|statut(?:s)?|konkordat(?:s)?|\w*vertrag(?:s|es)?|satzung|vereinbarung|dekret(?:s)?|protokoll(?:s)?"
          r"|titels|abschnitts|kapitels|teils|buches|anhangs|bandes|\w*reglements|\w*verfassung)\b"
          r"|(?:des|der|dem)\s+vorliegenden\s+\w+"
          r"|\bhiervor\b|\bhiernach\b|\bvorstehend\w*|\bnachstehend\w*|\bobenstehend\w*"),
    law_nouns=(r"^(?:[\w-]*gesetz(?:es)?|[\w-]*gesetzbuch(?:es|s)?|[\w-]*verordnung(?:en)?|[\w-]*ordnung(?:en)?"
               r"|bundesbeschluss(?:es)?|bundesratsbeschluss(?:es)?|rahmenbeschluss(?:es)?|[\w-]*abkommen(?:s)?|[\w-]*übereinkommen(?:s)?"
               r"|vertrag(?:s|es)?|staatsvertrag(?:s|es)?|konkordat(?:s)?|[\w-]*richtlinie|[\w-]*konvention|charta|[\w-]*protokoll(?:s)?"
               r"|statut(?:s)?|[\w-]*reglement(?:es|s)?|erlass(?:es)?|[\w-]*verfassung(?:en)?)$"),
    oblique=("des", "der", "dem", "vom", "von", "im", "nach", "gemäss", "gemäß", "laut", "aufgrund", "zum", "zur",
             "mit", "in", "nach", "gestützt", "auf", "bundesgesetz", "bundesgesetzes"),
    name_articles=(("des",), ("der",), ("dem",), ("im",)),
    and_words=r"(?:(?:und|oder|sowie)(?:\s+(?:gegebenenfalls|allenfalls|ggf\.))?|bzw\.|beziehungsweise|respektive|resp\.)",
    range_words=r"(?:bis)",
    annex_words=r"(?:§§?\s*[\d.]+\w*|Anhäng\w*|Anhang|Anhangs|Anhänge|Anlage|Anlagen|Tabelle|Beilage|Anh\.|Formular|Figur|Randziffer|Rz\.|Titel|Kapitel|Abschnitt|Teil|Buch)(?:\s+[\w.]{1,12})?,?\s*$",
    sentence_ord=r"\s*(?:(?:erste[rn]?|zweite[rn]?|dritte[rn]?|vierte[rn]?|fünfte[rn]?|letzte[rn]?)\s+(?:Satz|Satzteil|Halbsatz|Teilsatz)"
                 r"|(?:Satz|Sätze|Halbsatz|Teilsatz)\s+\d+(?:\s*(?:[,–-]|und|bis)\s*\d+)*|Einleitungssatz|Einleitungsteil)",
    genitive=[("gesetzbuches", "gesetzbuch"), ("gesetzbuchs", "gesetzbuch"), ("gesetzes", "gesetz"),
              ("beschlusses", "beschluss"), ("erlasses", "erlass"), ("rechtes", "recht"), ("rechts", "recht"),
              ("vertrages", "vertrag"), ("vertrags", "vertrag"), ("abkommens", "abkommen"),
              ("übereinkommens", "übereinkommen"), ("konkordats", "konkordat"), ("reglements", "reglement"),
              ("statuts", "statut"), ("protokolls", "protokoll")],
    drop_tokens=("schweizerisches", "schweizerische", "schweizerischen", "schweizerischer", "schweiz."),
    manual_aliases={"101": ["bundesverfassung"]},
    open_range=r"\s*ff?\.",
)

FRENCH = Lang(
    "fr",
    kw=(r"(?P<art>[Aa]rt\.|[Aa]rticles?)|(?P<abs>al\.?|alinéas?|paragraphes?)|(?P<bst>let\.|lettres?)"
        r"|(?P<ziff>ch\.|chiffres?)|(?P<satz>phrases?)"),
    host=(r"(?:de\s+la\s+présente|du\s+présent|de\s+l['’]\s*présent[e]?|des\s+présent[es]*|à\s+la\s+présente|au\s+présent)\s+"
          r"(?:loi(?:\s+fédérale)?|ordonnance|code|constitution|arrêté(?:\s+fédéral)?|convention|accord|règlement|statuts?|décret|"
          r"protocole|concordat|titre|chapitre|section|partie|livre|annexe|texte)\b"
          r"|\bci-dessus\b|\bci-après\b|\bci-dessous\b"),
    law_nouns=(r"^(?:loi|lois|ordonnance|ordonnances|arrêté|code|constitution|convention|accord|traité|règlement|directive|décret|"
               r"statut|statuts|protocole|charte|concordat|décision-cadre)$"),
    oblique=("de", "du", "des", "d'", "à", "au", "aux", "selon", "conformément", "vertu"),
    name_articles=(("de", "la"), ("de", "l'"), ("de", "l’"), ("du",), ("des",), ("à", "la"), ("à", "l'"), ("à", "l’"), ("au",)),
    and_words=r"(?:et|ou|ainsi\s+que|respectivement|resp\.)",
    range_words=r"(?:à|au)",
    annex_words=r"(?:§§?\s*[\d.]+\w*|annexe|annexes|tableau|appendice|formulaire|figure|titre|chapitre|section|partie|livre)(?:\s+[\w.]{1,12})?,?\s*$",
    sentence_ord=r"\s*(?:(?:1re|1ère|2e|2ème|3e|4e|5e|dernière|première|deuxième|troisième|quatrième)\s+phrase"
                 r"|phrases?\s+\d+(?:\s*(?:[,–-]|et|à)\s*\d+)*|phrase\s+introductive)",
    genitive=[],
    drop_tokens=("suisse",),
    manual_aliases={"101": ["constitution", "constitution fédérale", "cst."], "220": ["code des obligations"],
                    "210": ["code civil"], "311.0": ["code pénal"]},
    open_range=r"\s*ss\.?",
)

ITALIAN = Lang(
    "it",
    kw=(r"(?P<art>[Aa]rt\.|[Aa]rticol[oi]|[Aa]rticolo)|(?P<abs>cpv\.|capovers[oi]|paragraf[oi])|(?P<bst>lett\.|lettere?)"
        r"|(?P<ziff>n\.|numer[oi])|(?P<satz>periodo|periodi)"),
    host=(r"(?:della\s+presente|del\s+presente|dell['’]\s*presente|alla\s+presente|al\s+presente)\s+"
          r"(?:legge(?:\s+federale)?|ordinanza|codice|costituzione|decreto(?:\s+federale)?|convenzione|accordo|regolamento|statuto|"
          r"protocollo|concordato|titolo|capitolo|sezione|parte|libro|allegato|testo)\b"
          r"|\bsummenzionat\w*"),
    law_nouns=(r"^(?:legge|leggi|ordinanza|ordinanze|decreto|codice|costituzione|convenzione|accordo|trattato|regolamento|direttiva|"
               r"statuto|protocollo|carta|concordato)$"),
    oblique=("di", "del", "della", "dello", "dei", "delle", "degli", "dell'", "secondo", "conformemente", "alla", "al"),
    name_articles=(("della",), ("del",), ("dello",), ("dell'",), ("dell’",), ("alla",), ("al",), ("di",)),
    and_words=r"(?:e|ed|o|oppure|nonché|rispettivamente)",
    range_words=r"(?:a|fino\s+a)",
    annex_words=r"(?:§§?\s*[\d.]+\w*|allegato|allegati|tabella|appendice|modulo|figura|titolo|capitolo|sezione|parte|libro)(?:\s+[\w.]{1,12})?,?\s*$",
    sentence_ord=r"\s*(?:(?:primo|secondo|terzo|quarto|quinto|ultimo)\s+periodo|periodo\s+\d+(?:\s*(?:[,–-]|e|a)\s*\d+)*"
                 r"|\d+°?\s+periodo|periodo\s+introduttivo)",
    genitive=[],
    drop_tokens=("svizzero",),
    manual_aliases={"101": ["costituzione federale", "costituzione", "cost."], "220": ["codice delle obbligazioni"],
                    "210": ["codice civile"], "311.0": ["codice penale"]},
    open_range=r"\s*segg?\.",
)

LANG_CFG = {"de": GERMAN, "fr": FRENCH, "it": ITALIAN}

# --------------------------------------------------------------------------------------
# Text extraction (own text of every node, footnotes removed)
# --------------------------------------------------------------------------------------

NODE_KINDS = pa.NODE_KINDS
NONODE_PARENTS = pa.NONODE_PARENTS
DESIGNATION_TAGS = frozenset({"num", "heading"})
BLOCK_TAGS = frozenset({"p", "listIntroduction", "listWrapUp", "tr", "td", "th", "li", "block", "eol", "heading"})
_LEADING_SUP_RE = re.compile(r"^\s*\d+(?:[a-z]|%s)?\s*$" % LATIN_ALT, re.IGNORECASE)
_WS_RE = re.compile(r"[^\S\n]+")
_DASH_RE = re.compile(r"[‒–—−‑]")
_QUOTE_RE = re.compile(r"[’‘`´]")


def norm_text(raw):
    """NFC, Unicode dashes -> '–', quotes -> "'", horizontal whitespace -> ' ', newlines kept."""
    s = unicodedata.normalize("NFC", raw)
    s = s.replace("­", "").replace("​", "").replace("﻿", "")
    s = _DASH_RE.sub("–", s)
    s = _QUOTE_RE.sub("'", s)
    s = _WS_RE.sub(" ", s)
    s = re.sub(r" ?\n ?", "\n", s)
    s = re.sub(r"\n{2,}", "\n", s)
    return s.strip()


def own_text(el):
    """Own text of node element `el`: no authorialNote, num, heading, no nested nodes."""
    out = []

    def rec(x, is_root, nonode):
        t = pa.local(x.tag)
        if t in ("meta", "authorialNote"):
            return
        if not is_root:
            if t in DESIGNATION_TAGS:
                return
            if (not nonode) and t in NODE_KINDS and x.get("eId"):
                return
        blk = t in BLOCK_TAGS
        if blk:
            out.append("\n")
        if x.text:
            out.append(x.text)
        cnon = nonode or t in NONODE_PARENTS
        lead = bool(x.text and x.text.strip())
        for idx, c in enumerate(x):
            if (t == "p" and idx == 0 and not lead and pa.local(c.tag) == "sup" and len(c) == 0
                    and _LEADING_SUP_RE.match(c.text or "")):
                if c.tail:
                    out.append(c.tail)
                continue
            rec(c, False, cnon)
            if c.tail:
                out.append(c.tail)
        if blk:
            out.append("\n")

    rec(el, True, False)
    return norm_text("".join(out))


_SUBJECT_INDEX_RE = re.compile(
    r"^(?:Sachverzeichnis|Sachregister|Index\s+(?:des\s+mati[èe]res|alphab[ée]tique)|Indice\s+(?:delle\s+materie|alfabetico))\b",
    re.IGNORECASE)
PROVISION_KINDS = frozenset({"article", "paragraph", "item", "point", "subparagraph"})


def _heading_text(el):
    h = next((c for c in el if pa.local(c.tag) == "heading"), None)
    return pa.norm(pa.text_of(h)) if h is not None else ""


def extract_texts(data):
    """{eid: text} for the first occurrence of every node element (same node rule as parse_akn).
    Subject-index sections (Sachverzeichnis, ...) are skipped: their "103, 196 Ziff. 7" are page/article lists."""
    root = ET.fromstring(data)
    texts = {}

    def walk(el, nonode):
        t = pa.local(el.tag)
        if t in ("meta", "authorialNote"):
            return
        if t not in PROVISION_KINDS and t in NODE_KINDS:
            ht = _heading_text(el)
            if ht and _SUBJECT_INDEX_RE.match(ht):
                return
        eid = el.get("eId")
        if not nonode and t in NODE_KINDS and eid and eid not in texts:
            texts[eid] = own_text(el)
        cnon = nonode or t in NONODE_PARENTS
        for c in el:
            if isinstance(c.tag, str):
                walk(c, cnon)

    walk(root, False)
    return texts


# --------------------------------------------------------------------------------------
# Corpus index (node sets, names)
# --------------------------------------------------------------------------------------

_ANON_RE = re.compile(r"^(?:list|subdiv|lvl|bull)_u\d+$")


def skel_of(eid):
    """eId without anonymous container segments (list_uN, subdiv_uN, lvl_uN, bull_uN)."""
    return "/".join(s for s in eid.split("/") if not _ANON_RE.match(s))


def art_skel_of(eid):
    """Skeleton of the article that contains `eid` (None when the node is not inside an article)."""
    segs = eid.split("/")
    for i, s in enumerate(segs):
        if s.startswith("art_"):
            return skel_of("/".join(segs[: i + 1]))
    return None


def parse_tail(t):
    """('l', 'm') for a letter/latin-multiplier tail like 'a', 'bis', 'abis', or None if invalid."""
    if not t:
        return ("", "")
    m = TAIL_RE.match(t)
    if not m:
        return None
    return (m.group("l") or "", m.group("m") or "")


def des_tokens(des):
    """Designations (n, l, m) covered by an article/paragraph designation, for combined forms
    ('Art. 41 und 42', 'Art. 93–99', 'Art. 301a–301d', '4 und 5', '1bis und 1ter'); [] if unparseable."""
    s = des.strip()
    s = re.sub(r"^(?:Art\.?|§)\s*", "", s).rstrip(":. ")
    if not s:
        return []
    parts = re.split(r"\s*(?:und|et|e|,|–|-)\s*|(?<=[a-z0-9])und(?=\d)", s)
    # keep range structure: detect a single dash range
    rng = re.fullmatch(r"\s*(\S+?)\s*[–-]\s*(\S+?)\s*", s)

    def one(tok):
        m = re.fullmatch(r"(\d+(?:\.\d+)*)([A-Za-z]{0,16})", tok.strip())
        if not m:
            return None
        tl = parse_tail(m.group(2))
        if tl is None:
            return None
        return (m.group(1), tl[0], tl[1])

    if rng:
        a, b = one(rng.group(1)), one(rng.group(2))
        if a is None or b is None:
            return []
        out = [a, b]
        # expand simple ranges (same letter-free numbers; same number + consecutive letters)
        if a[1] == b[1] == a[2] == b[2] == "" and a[0].isdigit() and b[0].isdigit():
            lo, hi = int(a[0]), int(b[0])
            if 0 < hi - lo <= 40:
                out = [(str(k), "", "") for k in range(lo, hi + 1)]
        elif a[0] == b[0] and len(a[1]) == len(b[1]) == 1 and not a[2] and not b[2] and a[1] < b[1]:
            out = [(a[0], chr(c), "") for c in range(ord(a[1]), ord(b[1]) + 1)]
        return out
    toks = [one(p) for p in parts if p.strip()]
    return [t for t in toks if t is not None]


class ActIdx:
    """Everything the resolver needs to know about one act in one language."""

    __slots__ = ("actid", "sr", "title", "short", "lang", "skel", "alias", "nonbody_art", "ctx", "order", "nnodes",
                 "has_para", "has_lbl", "parent", "kind", "date")

    def __init__(self, actid, sr, title, short, lang, nodes):
        self.actid, self.sr, self.title, self.short, self.lang = actid, sr, title, short, lang
        self.skel = {}  # skeleton -> live (any node with that skeleton live)
        self.alias = {}  # (kind, parent_skel, (n,l,m)) -> skeleton, for combined designations
        self.nonbody_art = set()
        self.ctx = {}
        self.order = {}
        self.parent = {}
        self.kind = {}
        self.date = date_of(title)
        self.has_para = set()  # skeletons that have numbered paragraph children (para_N)
        self.has_lbl = set()  # skeletons that have list-item children (lbl_x / lvl_x), placeholders excluded
        for n in nodes:
            eid = n["eid"]
            sk = skel_of(eid)
            live = bool(n["live"])
            self.skel[sk] = self.skel.get(sk, False) or live
            if "/" in sk:
                par, lastseg = sk.rsplit("/", 1)
                if lastseg.startswith("para_"):
                    self.has_para.add(par)
                elif lastseg.startswith(("lbl_", "lvl_")) and lastseg != "lbl_tab":
                    self.has_lbl.add(par)
            self.ctx[eid] = n["ctx"]
            self.order[eid] = n["order"]
            self.parent[eid] = n["parent"]
            self.kind[eid] = n["kind"]
            if n["kind"] == "article":
                if not eid.startswith("art_"):
                    self.nonbody_art.add(sk.rsplit("/", 1)[-1])
                else:
                    for tok in des_tokens(n["des"]):
                        if len(des_tokens(n["des"])) > 1 or not _plain_art_eid(eid, tok):
                            self.alias.setdefault(("art", "", tok), sk)
            elif n["kind"] == "paragraph":
                last = eid.rsplit("/", 1)[-1]
                toks = des_tokens(n["des"])
                if len(toks) > 1 or (toks and last not in _para_segs(toks[0])):
                    parent = sk.rsplit("/", 1)[0] if "/" in sk else ""
                    for tok in toks:
                        self.alias.setdefault(("abs", parent, tok), sk)
        self.nnodes = len(nodes)


_DATE_PAT = r"(?:vom|du|del|dell')\s*(\d{1,2})\.?\s*(?:°|er|º)?\s*([A-Za-zäöüéèû]+)\s+(\d{4})"
_DATE_IN_TITLE = re.compile(_DATE_PAT)
_DATE_AFTER = re.compile(r"\s*" + _DATE_PAT)


def date_of(title):
    m = _DATE_IN_TITLE.search(title or "")
    return (int(m.group(1)), m.group(2).lower(), int(m.group(3))) if m else None


def _plain_art_eid(eid, tok):
    return eid in _art_segs(tok)


def _art_segs(tok):
    n, l, m = tok
    base = "art_" + n.replace(".", "_")
    out = [base + ("_" + l if l else "") + ("_" + m if m else "")]
    if l and m:
        out.append(base + "_" + l + m)
    return out


def _para_segs(tok):
    n, l, m = tok
    base = "para_" + n
    out = [base + ("_" + l if l else "") + ("_" + m if m else "")]
    if l and m:
        out.append(base + "_" + l + m)
    return out


# -- names ------------------------------------------------------------------------------

_PAREN_RE = re.compile(r"\(([^()]*)\)")
_DATE_RE_TXT = re.compile(r"\s+(?:vom|du|del|dell[’'])\s+\d{1,2}\.?\s*(?:1er|primo)?\s*[A-Za-zäöüéèû]+\s+\d{4}")
_ABBR_RE = re.compile(r"^[A-ZÄÖÜ][\w\-./ ]{0,24}$")
_NAME_NOUN_RE = re.compile(r"(?:gesetz|verordnung|ordnung|recht|buch|abkommen|beschluss|reglement|statut|konkordat|vertrag|"
                           r"übereinkommen|erlass|charta|konvention|satzung|vereinbarung|loi|ordonnance|code|droit|"
                           r"constitution|convention|accord|legge|ordinanza|codice|diritto|costituzione|convenzione|"
                           r"accordo|decreto|arrêté|règlement)", re.IGNORECASE)


def clean_tok(tok):
    """Strip brackets, commas and a sentence period (but keep the period of ordinals like '4.')."""
    t = tok
    while True:
        u = t.strip("()[]«»\"„“”,;:")
        if u.endswith(".") and not re.fullmatch(r"\d+\.", u):
            u = u[:-1]
        if u == t:
            return t
        t = u


def canon_token(cfg, tok):
    t = clean_tok(tok).lower()
    for suf, rep in cfg.genitive:
        if t.endswith(suf):
            t = t[: -len(suf)] + rep
            break
    return t


def canon_tokens(cfg, text):
    toks = [canon_token(cfg, t) for t in re.findall(r"[^\s']*'|[^\s']+", text)]
    return tuple(t for t in toks if t and t not in cfg.drop_tokens)


def title_aliases(cfg, title, short, sr):
    """(abbreviations: set of token tuples (case-sensitive), names: set of canonical token tuples)."""
    abbrs, names = set(), set()
    if short:
        abbrs.add(tuple(short.split()))
    paren = _PAREN_RE.findall(title)
    for grp in paren:
        for piece in re.split(r"[;,]", grp):
            piece = piece.strip()
            if not piece:
                continue
            if ":" in piece:
                piece = piece.split(":", 1)[1].strip()
            if _ABBR_RE.match(piece) and sum(1 for ch in piece if ch.isupper()) >= 2:
                abbrs.add(tuple(piece.split()))
            if _NAME_NOUN_RE.search(piece):
                names.add(canon_tokens(cfg, piece))
    stem = _PAREN_RE.sub(" ", title)
    stem = " ".join(stem.split()).strip(" ,")
    if stem:
        names.add(canon_tokens(cfg, stem))
        nodate = _DATE_RE_TXT.sub("", stem)
        nodate = " ".join(nodate.split()).strip(" ,")
        if nodate:
            names.add(canon_tokens(cfg, nodate))
    for extra in cfg.manual_aliases.get(sr, []):
        names.add(canon_tokens(cfg, extra))
    names.discard(())
    return abbrs, names


class Names:
    """Alias index over all acts: abbreviations (case-sensitive) and canonical names."""

    def __init__(self, cfg, acts):
        self.cfg = cfg
        self.abbr = collections.defaultdict(set)  # token tuple -> actids
        self.name = collections.defaultdict(set)
        for a in acts:
            abbrs, names = title_aliases(cfg, a.title, a.short, a.sr)
            for x in abbrs:
                self.abbr[x].add(a.actid)
            for x in names:
                self.name[x].add(a.actid)
        self.max_name = max((len(k) for k in self.name), default=1)
        self.max_abbr = max((len(k) for k in self.abbr), default=1)
        self.abbr1 = frozenset(k[0] for k in self.abbr if len(k) == 1)
        self.abbr_first = frozenset(k[0] for k in self.abbr)
        self.name1 = frozenset(k[0] for k in self.name if len(k) == 1)
        self.sr_to_acts = collections.defaultdict(set)
        for a in acts:
            self.sr_to_acts[a.sr].add(a.actid)


# --------------------------------------------------------------------------------------
# Chain grammar
# --------------------------------------------------------------------------------------

KIND_OF_GROUP = {"art": "art", "abs": "abs", "bst": "bst", "ziff": "ziff", "satz": "satz"}


def _val_re(kind):
    if kind == "art":
        return re.compile(NUM_VAL)
    if kind == "abs":
        return re.compile(PARA_VAL)
    if kind == "ziff":
        return re.compile(NUM_VAL)
    if kind == "bst":
        return re.compile(LET_VAL)
    return None


VAL_RE = {k: _val_re(k) for k in ("art", "abs", "ziff", "bst")}
WS = re.compile(r"\s*")
COMMA_WS = re.compile(r"\s*,?\s*")
SATZ_VAL_RE = re.compile(r"\d+(?:[a-z]{0,2})?")


def read_value(cfg, kind, text, pos):
    """Parse one designation of `kind` at `pos`. Returns ((n, l, m), end) or None."""
    m = VAL_RE[kind].match(text, pos)
    if not m:
        return None
    if kind == "bst":
        return (("", m.group("l"), m.group("m") or ""), m.end())
    tl = parse_tail(m.group("t") or "")
    if tl is None:
        return None
    end = m.end()
    if (m.group("t") or "") in ("e", "er", "re", "ère", "ème", "ª", "°") and re.match(
            r"\s+(?:phrase|partie|période|lemma|moitié|ligne|tiret|periodo|parte|trattino)\b", text[end:end + 14]):
        return None  # "2e partie de la phrase": an ordinal, not an article letter
    # "1. Satz", "2e phrase": an ordinal of a sentence is not a designation
    if cfg.sentence_ord_re.match(text, end) is not None and (m.group("t") or text[end:end + 1] == "."):
        return None
    if re.match(r"\.\s*(?:Satz|Halbsatz|phrase|periodo)\b", text[end:end + 12]) or (
            (m.group("t") or "") and re.match(r"\s+(?:Satz|Halbsatz|phrase|periodo)\b", text[end:end + 12])):
        return None  # "1. Satz", "2e phrase": ordinal of a sentence
    return ((m.group("n"), tl[0], tl[1]), end)


DEPTH = {"art": 0, "abs": 1, "bst": 2, "ziff": 2}
#: full-word singular keyword forms: a single value, no "1, 2 und 3" list directly after them
SINGULAR_KW = frozenset(["absatz", "buchstabe", "ziffer", "alinéa", "lettre", "chiffre", "capoverso", "lettera", "numero"])
MAX_PARA = 15  # a bare number above this after "Abs. 1 und 3" is an article, not a paragraph


class Item:
    __slots__ = ("path", "end_path", "partial", "alt")

    def __init__(self, path, end_path=None, partial=False, alt=None):
        self.path = list(path)
        self.end_path = list(end_path) if end_path else None
        self.partial = partial
        self.alt = list(alt) if alt else None  # alternative reading (value one level up), used only if path is missing


def apply_kw(path, kind, val, new_item):
    """Return the new path after keyword `kind` with value `val`. `new_item` tells whether the keyword
    starts a new list item (after a connector) instead of just extending the current one."""
    kinds = [k for k, _ in path]
    comp = (kind, val)
    if kind == "art":
        return [comp]
    if kind in kinds:
        i = kinds.index(kind)
        return path[:i] + [comp]
    if kind in ("bst", "ziff") and path and path[-1][0] in ("bst", "ziff") and new_item:
        return path[:-1] + [comp]
    if kind == "abs" and any(k in ("bst", "ziff") for k in kinds):
        i = min(j for j, k in enumerate(kinds) if k in ("bst", "ziff"))
        return path[:i] + [comp]
    return path + [comp]


def _num_of(val):
    return int(val[0].split(".")[0]) if val[0] else -1


def parse_chain(cfg, text, i, kw_m):
    """Parse one chain starting at the keyword match `kw_m`. Returns (items, end) or None."""
    kind = kw_m.lastgroup
    if kind == "satz":
        return None
    pos = WS.match(text, kw_m.end()).end()
    v = read_value(cfg, kind, text, pos)
    if v is None:
        return None
    val, pos = v
    path = [(kind, val)]
    # per-level state: singular keyword form, list elements added, list closed by and-word
    singular = {0: kw_m.group(0).lower() in SINGULAR_KW}
    listed = {0: False}
    closed = {0: False}
    items = []
    range_start = None
    last_end = pos
    conn_re = re.compile(r"\s*(?:(?P<comma>,)|(?P<colon>:)|(?P<range>–|(?<![\w])%s(?![\w])|-(?=\d))|(?P<and>(?<![\w])%s(?![\w])))\s*"
                         % (cfg.range_words, cfg.and_words), re.IGNORECASE)

    cur_alt = [None]

    def emit(p, e=None):
        items.append(Item(p, e, alt=cur_alt[0] if e is None else None))
        cur_alt[0] = None

    def reset_levels(n):
        for d in [d for d in singular if d >= n]:
            singular.pop(d, None)
            listed.pop(d, None)
            closed.pop(d, None)

    while True:
        cm = conn_re.match(text, pos)
        if cm is None:
            wm = WS.match(text, pos)
            k2 = cfg.kw_re.match(text, wm.end())
            if k2 and k2.lastgroup != "satz":
                kind2 = k2.lastgroup
                v2 = read_value(cfg, kind2, text, WS.match(text, k2.end()).end())
                if v2 is None:
                    break
                path = apply_kw(path, kind2, v2[0], False)
                reset_levels(len(path))
                singular[len(path) - 1] = k2.group(0).lower() in SINGULAR_KW
                listed[len(path) - 1] = False
                closed[len(path) - 1] = False
                pos = last_end = v2[1]
                continue
            sm = cfg.sentence_ord_re.match(text, pos)
            if sm:
                last_end = pos = sm.end()
                continue
            break
        which = cm.lastgroup
        npos = cm.end()
        k2 = cfg.kw_re.match(text, npos)
        if k2 and k2.lastgroup != "satz":
            kind2 = k2.lastgroup
            v2 = read_value(cfg, kind2, text, WS.match(text, k2.end()).end())
            if v2 is None:
                break
            deepest = max(DEPTH[k] for k, _ in path)
            nested = (which in ("comma", "colon") and kind2 not in [k for k, _ in path]
                      and (DEPTH[kind2] > deepest or (kind2 in ("bst", "ziff") and path[-1][0] in ("bst", "ziff"))))
            if which == "colon" and not nested:
                break
            if nested:
                path = apply_kw(path, kind2, v2[0], False)
            else:
                newp = apply_kw(path, kind2, v2[0], True)
                if which == "range":
                    range_start = path
                elif range_start is not None:
                    emit(range_start, path)
                    range_start = None
                else:
                    emit(path)
                path = newp
            reset_levels(len(path))
            singular[len(path) - 1] = k2.group(0).lower() in SINGULAR_KW
            listed[len(path) - 1] = False
            closed[len(path) - 1] = which == "and" and False
            pos = last_end = v2[1]
            continue
        if which == "colon":
            break
        # bare value: same level, or (list closed / singular keyword / implausible paragraph) one level up
        last = len(path) - 1
        choice = None
        for idx in range(last, -1, -1):
            kd = path[idx][0]
            v2 = read_value(cfg, kd, text, npos)
            if v2 is None:
                continue
            if kd == "abs" and _num_of(v2[0]) > MAX_PARA and last > 0:
                continue
            if kd == "ziff" and last > 0 and _num_of(v2[0]) > 40:
                continue  # "Ziff. 2 und 275": the next article, not item 275
            if kd == "abs" and last > 0:
                if idx < last and v2[0][1] and not v2[0][2]:
                    continue  # "Bst. a, 3f": a single-letter tail is an article letter (3f), not a paragraph
                if idx == last and which != "range" and _num_of(v2[0]) >= 8 and _num_of(v2[0]) - _num_of(path[idx][1]) > 3:
                    continue  # "Abs. 1, 11": paragraph lists run on; a jump is the next article
            if which == "comma" and closed.get(idx):
                continue
            if which != "range" and singular.get(idx) and not listed.get(idx):
                # full-word singular keyword ("Absatz 1"): no list at this level; "und 13" one level up
                if which == "comma" or (kd == "abs" and idx == last and _num_of(v2[0]) - _num_of(path[idx][1]) > 2):
                    continue
            # "12 Abs. 2": a value directly followed by a keyword of its own level or a higher one is a higher level
            nk = cfg.kw_re.match(text, COMMA_WS.match(text, v2[1]).end())
            if nk and nk.lastgroup != "satz" and DEPTH[nk.lastgroup] <= DEPTH[kd] and idx > 0:
                continue
            if idx != last and which == "range":
                break
            choice = (idx, v2)
            break
        if choice is None:
            break
        idx, v2 = choice
        newcomp = (path[idx][0], v2[0])
        newp = path[:idx] + [newcomp]
        if which == "range":
            range_start = path
        else:
            if range_start is not None:
                emit(range_start, path)
                range_start = None
            else:
                emit(path)
        path = newp
        # "Abs. 5 und 3ter": a value with a letter/latin tail at paragraph level might be an article
        if (idx >= 1 and path[idx][0] == "abs" and path[idx - 1][0] == "art"
                and ((idx == last and (v2[0][1] or v2[0][2])) or idx < last)
                and read_value(cfg, "art", text, npos) is not None):
            cur_alt[0] = path[:idx - 1] + [("art", v2[0])]
        reset_levels(idx + 1)
        singular.setdefault(idx, False)
        listed[idx] = True
        closed[idx] = which == "and"
        pos = last_end = v2[1]
    if range_start is not None:
        emit(range_start, path)
    else:
        emit(path)
    om = cfg.open_range_re.match(text, last_end)
    if om:
        last_end = om.end()
        items[-1].partial = True
    return items, last_end


# --------------------------------------------------------------------------------------
# Sentences
# --------------------------------------------------------------------------------------

_ABBREV = frozenset("""art abs bst ziff lit nr nrn vgl bzw ca evtl ggf inkl exkl usw usf ff f gem bd fr rp mio mia dr prof st kt
tit kap anh abschn anm rz sr as bbl bge atf abt dgl etc betr insb resp sog ev sec cf al let ch cpv lett segg ss
p pp no n° art. s v ss. éd hrsg aufl ders dies z b d h u a o m e g i k l r t w""".split())
_STARTERS = frozenset("""Die Der Das Dies Diese Dieser Dieses Diesem Diesen Es Er Sie Wer Wird Werden Ist Sind Für Im In Bei Ausgenommen
Vorbehalten Zudem Ferner Ebenso Soweit Sofern Wenn Ein Eine Jede Jeder Jedes Alle Nicht Kein Keine Auf Nach Von Zur Zum Dabei Davon Hierzu
Dafür Danach Andernfalls Allerdings Zusätzlich Ansonsten Sonst Gleiches Dasselbe Absatz Artikel Art Sämtliche Mit Ohne Sobald Solange
Le La Les Il Elle Ils Elles Ce Cette Ces En Dans Pour Si Sauf Lorsque Un Une Lo I Gli Se Per Nei Nel Ai Salvo Quando Chi Se Ove Qualora""".split())
_SPLIT_CAND = re.compile(r"(?<=[.!?])\s+(?=[A-ZÄÖÜÉÈÀ«„\"(])")
_MONTHS = re.compile(r"^(?:Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember|janvier|février|mars|avril|mai|juin|"
                     r"juillet|août|septembre|octobre|novembre|décembre|gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|"
                     r"ottobre|novembre|dicembre)", re.IGNORECASE)


def sentence_bounds(text):
    """Sorted list of sentence start offsets (always includes 0)."""
    starts = [0]
    for m in re.finditer(r"\n", text):
        starts.append(m.end())
    for m in _SPLIT_CAND.finditer(text):
        prev = text[: m.start()]
        wm = re.search(r"([\w°.]+)\.$", prev) or re.search(r"(\w+)[.!?]$", prev)
        tok = wm.group(1).lower() if wm else ""
        if tok.endswith("."):
            tok = tok.rstrip(".")
        if tok in _ABBREV or (len(tok) == 1 and tok.isalpha()):
            continue
        if tok.isdigit():
            # ordinal "1. Januar" / "4. Kapitel" does not end a sentence; "Artikel 5. Die ..." does
            nxt = re.match(r"[^\W\d_]+", text[m.end(): m.end() + 20])
            if _MONTHS.match(text[m.end(): m.end() + 12]) or not nxt or nxt.group(0) not in _STARTERS:
                continue
        starts.append(m.end())
    starts = sorted(set(starts))
    return starts


# --------------------------------------------------------------------------------------
# Marker scan: what act markers does a sentence contain?
# --------------------------------------------------------------------------------------

_TOKEN_RE = re.compile(r"[\wäöüÄÖÜßéèêëàâçîïôùûÉÈÀÇ\-./°]+'?")
_DATED_NOUN_RE = re.compile(r"([\w'-]+)\s+" + _DATE_PAT)
_SR_RE = re.compile(r"\b(?:SR|RS)\s*\d[\d.]*")
_EU_RE = re.compile(r"\((?:EU|EG|EWG|CE|UE|CEE)\)|\bNr\.\s*\d+/\d{2,4}\b|\bn\.\s*\d+/\d{2,4}\b", re.IGNORECASE)


def scan_markers(cfg, names, host_act, text, a, b):
    """Markers in text[a:b]: list of (start, end, kind, label) with kind in host|foreign."""
    out = []
    seg = text[a:b]
    for m in cfg.host_re.finditer(seg):
        if host_marker_ok(cfg, host_act, m.group(0)):
            out.append((a + m.start(), a + m.end(), "host", m.group(0)))
        else:
            out.append((a + m.start(), a + m.end(), "foreign", "host_marker_other_type:" + m.group(0)))
    toks = [(m.start(), m.end(), m.group(0)) for m in _TOKEN_RE.finditer(seg)]
    n = len(toks)
    host_short = tuple(host_act.short.split()) if host_act.short else ()
    host_names = host_act_names(cfg, host_act)
    for i, (s, e, tok) in enumerate(toks):
        raw = tok.strip(".,;:()'")
        if not raw:
            continue
        # abbreviation tokens (case-sensitive)
        if raw in names.abbr_first:
            hit = None
            for k in range(min(names.max_abbr, n - i), 0, -1):
                cand = tuple(t[2].strip(".,;:()'") for t in toks[i:i + k])
                if cand in names.abbr:
                    hit = cand
                    break
            if hit is not None:
                if hit == host_short:
                    out.append((a + s, a + toks[i + len(hit) - 1][1], "host", " ".join(hit)))
                else:
                    out.append((a + s, a + toks[i + len(hit) - 1][1], "foreign", "abbr:" + " ".join(hit)))
                continue
        c = canon_token(cfg, raw)
        if c in names.name1 and c not in cfg.drop_tokens:
            tgt_acts = names.name.get((c,), ())
            if host_act.actid in tgt_acts and len(tgt_acts) == 1:
                out.append((a + s, a + e, "host", "name:" + c))
            else:
                out.append((a + s, a + e, "foreign", "name:" + c))
            continue
        if _ABBR_LIKE.match(raw) and 2 <= len(raw) <= 16 and raw not in names.abbr1 and canon_token(cfg, raw) not in names.name1:
            prev1 = toks[i - 1][2].lower().strip(".,;:()'") if i else ""
            if prev1 in cfg.oblique and prev1 not in ("in", "mit", "auf", "von", "im", "a"):
                out.append((a + s, a + e, "foreign", "unknown_abbr:" + raw))
                continue
        if cfg.law_noun_re.match(raw.lower()):
            # only in an oblique construction ("des Gesetzes", "nach der Verordnung") and not host-marked
            prev = [t[2].lower().strip(".,;:()'") for t in toks[max(0, i - 3):i]]
            if any(p in cfg.oblique for p in prev):
                if not any(h[0] <= a + s < h[1] for h in out if h[2] == "host"):
                    if raw.lower() in ("gesetz", "gesetzes") and False:
                        pass
                    out.append((a + s, a + e, "foreign", "noun:" + raw))
    for m in _DATED_NOUN_RE.finditer(seg):
        if cfg.law_noun_re.match(m.group(1).lower()):
            out.append((a + m.start(), a + m.end(), "foreign", "dated_act:" + m.group(0)[:50]))
    for m in _SR_RE.finditer(seg):
        out.append((a + m.start(), a + m.end(), "foreign", "sr:" + m.group(0)))
    for m in _EU_RE.finditer(seg):
        out.append((a + m.start(), a + m.end(), "foreign", "eu:" + m.group(0)))
    out.sort()
    return out


_CLASS_RULES = {
    "de": [(r"verfassung", {"constitution", "law"}), (r"gesetz|gesetzbuch|recht$", {"law"}), (r"verordnung|reglement", {"ordinance"}),
           (r"ordnung$", {"law", "ordinance"}), (r"beschluss", {"decree"}),
           (r"abkommen|übereinkommen|vertrag|vereinbarung|konkordat|protokoll|konvention|satzung|statut", {"treaty"})],
    "fr": [(r"constitution", {"constitution", "law"}), (r"^(?:loi|code)", {"law"}), (r"ordonnance|règlement", {"ordinance"}),
           (r"arrêté|décret", {"decree"}), (r"accord|convention|traité|protocole|concordat", {"treaty"})],
    "it": [(r"costituzione", {"constitution", "law"}), (r"^(?:legge|codice)", {"law"}), (r"ordinanza|regolamento", {"ordinance"}),
           (r"decreto", {"decree"}), (r"accordo|convenzione|trattato|protocollo|concordato", {"treaty"})],
}
_ACT_CLASS_CACHE = {}


def word_classes(lang, word):
    w = word.lower().strip(".,;:()'")
    for pat, cls in _CLASS_RULES[lang]:
        if re.search(pat, w):
            return cls
    return None


def act_classes(cfg, act):
    """Type of the act from the first noun of its title (Bundesgesetz, Verordnung, ...); None if unknown."""
    key = (cfg.code, act.actid)
    if key in _ACT_CLASS_CACHE:
        return _ACT_CLASS_CACHE[key]
    cls = None
    for tok in act.title.split():
        low = tok.lower().strip(",;:")
        if low in cfg.drop_tokens or low in ("bundesgesetz", "bundes"):
            if low == "bundesgesetz":
                cls = {"law"}
                break
            continue
        cls = word_classes(cfg.code, tok)
        break
    _ACT_CLASS_CACHE[key] = cls
    return cls


def host_marker_ok(cfg, act, marker_text):
    """False when an explicit host marker names another kind of act ("dieses Gesetzes" inside an ordinance)."""
    mc = word_classes(cfg.code, marker_text.split()[-1]) if marker_text and " " in marker_text else None
    ac = act_classes(cfg, act)
    return mc is None or ac is None or bool(mc & ac)


_HOST_NAMES_CACHE = {}


def host_act_names(cfg, act):
    key = (cfg.code, act.actid)
    r = _HOST_NAMES_CACHE.get(key)
    if r is None:
        r = title_aliases(cfg, act.title, act.short, act.sr)
        _HOST_NAMES_CACHE[key] = r
    return r


# --------------------------------------------------------------------------------------
# Attachment: what directly follows a chain?
# --------------------------------------------------------------------------------------

_SR_ATTACH = re.compile(r"\(?\s*(?:SR|RS)\s*(\d[\d.]*\d|\d)\s*\)?")
_ABBR_LIKE = re.compile(r"^(?=(?:[^A-ZÄÖÜ]*[A-ZÄÖÜ]){2})[A-ZÄÖÜ][A-Za-zÄÖÜäöüéè0-9\-]*$")
_VERSIONED = re.compile(r"\s*(?:,\s*)?(?:\([^)]{0,40}\)\s*)?(?:in\s+der\s+[^.;:]{0,60}?Fassung|dans\s+sa\s+teneur|nella\s+versione|nel\s+testo)",
                        re.IGNORECASE)
_MONTH_NORM = {"1er": "1"}


def _date_ok(act_ids, acts_by_id, text, end):
    """True unless the text gives a date after the name that differs from the act's title date."""
    m = _DATE_AFTER.match(text, end)
    if not m:
        return True
    d = (int(m.group(1)), m.group(2).lower(), int(m.group(3)))
    for aid in act_ids:
        td = acts_by_id[aid].date
        if td is None or td == d:
            return True
    return False


_PRE_SR = re.compile(r"(?:SR|RS)\s*(\d[\d.]*\d|\d)\s*$")


def attach(cfg, names, host_act, acts_by_id, text, end, start=-1, art_level=True):
    """What is attached directly after a chain ending at `end`.

    Returns (kind, payload, attach_end) with kind in
    host | named (payload = set of actids) | ambiguous | generic | generic_dated | external | unknown_abbr
    | versioned | none."""
    m = re.compile(r"\s*(?:,\s*)?").match(text, end)
    pos = m.end()
    if pos >= len(text):
        return ("none", None, end)
    hm = cfg.host_re.match(text, pos)
    if hm:
        if not host_marker_ok(cfg, host_act, hm.group(0)):
            return ("other_type_host", hm.group(0), hm.end())
        return ("host", hm.group(0), hm.end())

    def finish(kind, payload, e):
        if kind == "named":
            vm = _VERSIONED.match(text, e)
            if vm:
                return ("versioned", text[e: vm.end()].strip(), vm.end())
            if not _date_ok(payload, acts_by_id, text, e):
                dm = _DATE_AFTER.match(text, e)
                return ("generic_dated", "%s %s" % (text[pos:e].strip()[-40:], dm.group(0).strip()), dm.end())
        return (kind, payload, e)

    pm = _PRE_SR.search(text[max(0, start - 20): start]) if start >= 0 else None
    sm = _SR_ATTACH.match(text, pos) if pm is None else None
    if pm is not None:
        sr = pm.group(1)
        acts = names.sr_to_acts.get(sr)
        if acts is None:
            return ("external", "sr:" + sr, end)
        if len(acts) > 1:
            return ("ambiguous", "sr:%s(%d)" % (sr, len(acts)), end)
        return finish("named", set(acts), end)
    if sm:
        sr = sm.group(1)
        acts = names.sr_to_acts.get(sr)
        if acts is None:
            return ("external", "sr:" + sr, sm.end())
        if len(acts) > 1:
            return ("ambiguous", "sr:%s(%d)" % (sr, len(acts)), sm.end())
        return finish("named", set(acts), sm.end())
    # tokens after the chain
    toks = [(pos + t.start(), pos + t.end(), t.group(0)) for t in re.finditer(r"[^\s']*'|[^\s']+", text[pos: pos + 400])]
    low = [t.lower() for _, _, t in toks]
    skip = 0
    had_art = False
    for art in cfg.name_articles:
        if tuple(low[: len(art)]) == art:
            skip = len(art)
            had_art = True
            break
    if skip >= len(toks):
        return ("none", None, end)
    # abbreviation (also without article), case-sensitive
    for k in range(min(names.max_abbr, len(toks) - skip), 0, -1):
        cand = tuple(clean_tok(t[2]) for t in toks[skip:skip + k])
        if cand in names.abbr:
            acts = names.abbr[cand]
            e = toks[skip + k - 1][1]
            if len(acts) == 1:
                return finish("named", set(acts), e)
            return ("ambiguous", "abbr:" + " ".join(cand), e)
    # a single-word name directly after the chain ("Art. 37b CO2-Gesetz") or after an article
    first = canon_token(cfg, toks[skip][2])
    if not had_art and (first,) in names.name and not first.startswith("("):
        acts = names.name[(first,)]
        e = toks[skip][1]
        if len(acts) == 1:
            return finish("named", set(acts), e)
        return ("ambiguous", "name:" + first, e)
    if had_art:
        # names: longest canonical prefix (commas do not end a phrase: titles contain them)
        ctoks = []
        cend = []
        for s_, e_, t in toks[skip: skip + names.max_name + 6]:
            if t.startswith(("(", "[")):
                break
            c = canon_token(cfg, t)
            if not ctoks and c in cfg.type_abbr and len(toks) > skip + 1 and toks[skip + 1][2].lower() == cfg.type_abbr_next:
                c = cfg.type_abbr[c]
            if c and c not in cfg.drop_tokens:
                ctoks.append(c)
                cend.append(e_)
            if t.endswith((";", ")")) or (t.endswith(".") and not re.search(r"\d\.$", t)):
                break
        for k in range(min(len(ctoks), names.max_name), 0, -1):
            key = tuple(ctoks[:k])
            acts = names.name.get(key)
            if acts:
                if len(acts) == 1:
                    return finish("named", set(acts), cend[k - 1])
                return ("ambiguous", "name:" + " ".join(key), cend[k - 1])
        # a noun followed by a date is a dated act citation ("des Handelsvertrages vom 24. November 1953")
        for j in range(skip, min(len(toks), skip + 4)):
            raw = clean_tok(toks[j][2])
            if raw[:1].isupper() and len(raw) > 6 and _DATE_AFTER.match(text, toks[j][1]) and not cfg.law_noun_re.match(raw.lower()):
                return ("generic_dated", raw + " " + _DATE_AFTER.match(text, toks[j][1]).group(0).strip(), toks[j][1])
            if cfg.law_noun_re.match(raw.lower()):
                break
        # generic law noun phrase ("des Gesetzes", "der Verordnung vom 5. Mai 2000 über ...")
        for j in range(skip, min(len(toks), skip + 4)):
            raw = clean_tok(toks[j][2])
            if cfg.law_noun_re.match(raw.lower()):
                tail = text[toks[j][1]: toks[j][1] + 120]
                s2 = _SR_ATTACH.search(tail[:80])
                if s2 and not re.search(r"[.;]", tail[: s2.start()]):
                    sr = s2.group(1)
                    acts = names.sr_to_acts.get(sr)
                    if acts is None:
                        return ("external", "sr:" + sr, toks[j][1] + s2.end())
                    if len(acts) == 1:
                        return finish("named", set(acts), toks[j][1] + s2.end())
                    return ("ambiguous", "sr:%s(%d)" % (sr, len(acts)), toks[j][1] + s2.end())
                nxt = tail.strip()[:40]
                if re.match(r"\((?:EU|EG|EWG|CE|UE)", nxt):
                    return ("external", raw, toks[j][1])
                if re.match(_DATE_PAT, nxt):
                    return ("generic_dated", raw + " " + nxt[:30], toks[j][1])
                return ("generic", raw, toks[j][1])
    cand = clean_tok(toks[skip][2])
    if had_art and cand[:1].isupper() and len(cand) > 2 and not cfg.law_noun_re.match(cand.lower()):
        # "Art. 42b des Schengener Grenzkodex", "Art. 32 der Statuten ...": a citation of something named in the genitive
        return ("genitive_noun", cand, toks[skip][1])
    if not had_art and cfg.law_noun_re.match(cand.lower()) and (cfg.code != "de" or (cand[:1].isupper() and len(cand) > 8)):
        # "Artikel 5 Kernenergiehaftpflichtgesetz vom ...": a compound law name that is not in the index
        if _DATE_AFTER.match(text, toks[skip][1]):
            return ("generic_dated", cand, toks[skip][1])
        return ("generic", cand, toks[skip][1])
    if cand in cfg.type_abbr or cand.lower() in cfg.type_abbr and cand.isupper():
        return ("unknown_abbr", cand, toks[skip][1])
    # an abbreviation-looking word that is not in the corpus index: some other act ("Art. 5 AV", "des HKsÜ")
    if _ABBR_LIKE.match(cand) and 2 <= len(cand) <= 16:
        return ("unknown_abbr", cand, toks[skip][1])
    return ("none", None, end)


# --------------------------------------------------------------------------------------
# Target lookup
# --------------------------------------------------------------------------------------

def comp_segs(kind, val, cur):
    n, l, m = val
    if kind == "art":
        return _art_segs(val)
    if kind == "abs":
        segs = ["%s/%s" % (cur, s) for s in _para_segs(val)]
        if (n, l, m) == ("1", "", ""):
            segs.append(cur + "/para")
        return segs
    if kind == "bst":
        out = []
        for pre in ("lbl", "lvl"):
            base = "%s/%s_%s" % (cur, pre, l)
            out.append(base + ("_" + m if m else ""))
            if m:
                out.append(base + m)
        return out
    # ziff: numbers, possibly dotted, with tail
    base = "%s/lbl_%s" % (cur, n.replace(".", "_"))
    out = [base + ("_" + l if l else "") + ("_" + m if m else "")]
    if l and m:
        out.append(base + "_" + l + m)
    if not l and not m:
        out.append("%s/lvl_%s" % (cur, n.replace(".", "_")))
    return out


def desig_text(kind, val):
    n, l, m = val
    return n + l + m


def locate(idx, path, base, disp=""):
    """Walk `path` from skeleton `base` ('' for the root) through idx.skel.

    Returns (found, target_str, live, missing_kind, missing_detail, parent_skeleton_at_failure)."""
    cur = base
    live = True
    for kind, val in path:
        if kind == "art":
            cands = comp_segs("art", val, "")
        else:
            cands = comp_segs(kind, val, cur)
        hit = next((c for c in cands if c in idx.skel), None)
        if hit is None and kind == "art" and disp:
            # "Art. 8a dieses Titels" inside the Schlusstitel: the article sits in the same transitional block
            hit = next((disp + "/" + c for c in cands if disp + "/" + c in idx.skel), None)
        if hit is None:
            if kind in ("art", "abs"):
                key = ("art" if kind == "art" else "abs", "" if kind == "art" else cur, val)
                al = idx.alias.get(key)
                if al is not None:
                    hit = al
        if hit is None:
            detail = "level=%s" % kind
            if kind == "art" and cands and cands[0] in idx.nonbody_art:
                detail += ";only_in_transitional_or_annex"
            elif kind == "art" and cands and any(c.rsplit("/", 1)[-1] in idx.nonbody_art for c in cands):
                detail += ";only_in_transitional_or_annex"
            return (False, cands[0] if cands else cur, live, kind, detail, cur)
        live = live and idx.skel[hit]
        cur = hit
    return (True, cur, live, None, "", cur)


# --------------------------------------------------------------------------------------
# Resolution and classification of one chain
# --------------------------------------------------------------------------------------

class Ctx:
    """Per-act state used while resolving the chains of one node."""

    def __init__(self, cfg, names, acts, host):
        self.cfg, self.names, self.acts, self.host = cfg, names, acts, host


OLD_LAW_RE = {
    "de": re.compile(r"\b(?:alt|bisher|früher|vormalig|aufgehoben|ersetzt)\w*|\bin\s+Kraft|Inkraft\w*", re.IGNORECASE),
    "fr": re.compile(r"\b(?:ancien|précédent|abrogé|remplacé|anciennement)\w*|entr\w+\s+en\s+vigueur", re.IGNORECASE),
    "it": re.compile(r"\b(?:previgente|vecchi|precedente|abrogat|sostituit)\w*|entra\w*\s+in\s+vigore", re.IGNORECASE),
}


POSSESSIVE_RE = re.compile(r"(?:\bson|\bsa|\bses|\bleurs?|\bdessen|\bderen|\bseine[nrms]?|\bihre[nrms]?|\bsuo|\bsua|\bsuoi|\bloro)\s+$",
                           re.IGNORECASE)


def pre_attach(cfg, names, acts_by_id, text, c_start):
    """Act name directly before the chain: "Ausländer- und Integrationsgesetz vom 16. Dezember 2005: Artikel 116"."""
    before = text[:c_start].rstrip()
    if not before.endswith(":"):
        return None
    ph = " ".join(before[:-1].split()[-30:])
    if not ph:
        return None
    dm = re.search(r"\s+" + _DATE_PAT + r"\s*$", ph)
    date = (int(dm.group(1)), dm.group(2).lower(), int(dm.group(3))) if dm else None
    ph2 = ph[: dm.start()] if dm else ph
    ct = canon_tokens(cfg, ph2)
    full = canon_tokens(cfg, ph)
    for key_toks in (ct, full):
        for i in range(len(key_toks)):
            acts = names.name.get(key_toks[i:])
            if acts and len(acts) == 1:
                (aid,) = tuple(acts)
                td = acts_by_id[aid].date
                if date is not None and td is not None and td != date:
                    return ("generic_dated", ph[-60:], 0)
                return ("named", set(acts), 0)
    last = clean_tok(ph.split()[-1])
    acts = names.abbr.get((last,))
    if acts and len(acts) == 1:
        return ("named", set(acts), 0)
    return None


def resolve_chain(state, node_eid, ctx, text, items, c_start, c_end, sent_cache, sbounds, intro_foreign=""):
    """Return a list of dict rows (one per item) for the chain text[c_start:c_end]."""
    cfg, names, acts, host = state.cfg, state.names, state.acts, state.host
    rows = []
    # sentence
    si = bisect.bisect_right(sbounds, c_start) - 1
    s_a = sbounds[si]
    s_b = sbounds[si + 1] if si + 1 < len(sbounds) else len(text)
    if s_b - s_a < 70 or text[s_a: s_a + 1] == "(":
        s_a, s_b = 0, len(text)  # a fragment such as "(Art. 27 Abs. 5)": look at the whole node text
    markers = sent_cache.get((s_a, s_b))
    if markers is None:
        markers = scan_markers(cfg, names, host, text, s_a, s_b)
        sent_cache[(s_a, s_b)] = markers
    first_kind = items[0].path[0][0]
    relative = first_kind != "art"
    possessive = POSSESSIVE_RE.search(text[max(0, c_start - 14): c_start]) is not None
    kind, payload, att_end = attach(cfg, names, host, acts, text, c_end, c_start, not relative)
    if kind == "none" and not relative:
        pre = pre_attach(cfg, names, acts, text, c_start)
        if pre is not None:
            kind, payload, att_end = pre[0], pre[1], c_end
    resolution = "unresolved"
    reason = ""
    target_act = None
    external = False
    if possessive:
        reason = "possessive_reference"
    elif relative and cfg.annex_re.search(text[max(0, c_start - 40): c_start]):
        reason = "annex_or_table_or_paragraph_symbol_ref"
    elif kind == "host":
        resolution, target_act, reason = "host", host.actid, "attached_host_marker:%s" % payload
    elif kind == "named":
        (aid,) = tuple(payload)
        if aid == host.actid:
            resolution, target_act, reason = "host", host.actid, "named_self:%s" % text[c_end:att_end].strip()
        else:
            resolution, target_act, reason = "named:%s" % aid, aid, "attached_name:%s" % text[c_end:att_end].strip()
    elif kind == "ambiguous":
        reason = "ambiguous_name:%s" % payload
    elif kind == "generic":
        reason = "generic_other_act:%s" % payload
    elif kind == "generic_dated":
        reason = "dated_act_not_in_index:%s" % payload
    elif kind == "genitive_noun":
        reason = "genitive_noun_after_citation:%s" % payload
    elif kind == "other_type_host":
        reason = "host_marker_type_mismatch:%s" % payload
    elif kind == "unknown_abbr":
        reason = "unknown_act_abbreviation:%s" % payload
    elif kind == "versioned":
        reason = "version_pinned_citation:%s" % payload
    elif kind == "external":
        reason = "external_act:%s" % payload
        external = True
    else:
        # nothing attached: sentence-level policy
        mine = [m for m in markers if not (c_start <= m[0] < att_end)]
        foreign = [m for m in mine if m[2] == "foreign"]
        hosts = [m for m in mine if m[2] == "host"]
        if foreign:
            reason = "foreign_marker_in_sentence:%s" % foreign[0][3]
        elif intro_foreign:
            reason = "foreign_marker_in_list_intro:%s" % intro_foreign
        elif ctx == "transitional_final" and OLD_LAW_RE[cfg.code].search(text[s_a:s_b]):
            reason = "transitional_old_law_or_entry_into_force"
        elif hosts and ctx in DEFAULT_CTXS:
            resolution, target_act, reason = "host", host.actid, "sentence_host_marker:%s" % hosts[0][3]
        elif ctx in DEFAULT_CTXS:
            resolution, target_act, reason = "host", host.actid, "relative_in_article" if relative else "no_act_name_in_sentence"
        else:
            reason = "ctx_%s_without_marker" % ctx
        # a bare relative reference that directly follows a citation of another act stays unresolved
        if relative and resolution == "host" and reason.startswith(("relative", "no_act")):
            before = text[max(s_a, c_start - 60): c_start]
            if re.search(r"(?:\b(?:und|oder|sowie|et|ou|e|ed)\b|,)\s*$", before) and any(
                    m[1] <= c_start and c_start - m[1] < 60 and m[2] == "foreign" for m in markers):
                resolution, target_act, reason = "unresolved", None, "relative_after_foreign_ref"
    span = text[c_start:c_end]
    ex_a = max(0, c_start - 90)
    excerpt = " ".join(text[ex_a: ex_a + 200].split())
    # target checking
    for it in items:
        row = {"span": span, "start": c_start, "resolution": resolution, "reason": reason, "excerpt": excerpt,
               "target_actid": target_act or "", "partial": it.partial}
        if resolution == "unresolved":
            row["class"] = "target_act_not_in_corpus" if external else "unresolved"
            row["target"] = fmt_path(it.path, it.end_path)
            rows.append(row)
            continue
        tgt = acts.get(target_act)
        if tgt is None:
            row["class"] = "target_act_not_in_corpus"
            row["target"] = fmt_path(it.path, it.end_path)
            rows.append(row)
            continue
        base_list = [""]
        if relative:
            base_list = relative_bases(node_eid, tgt if tgt.actid == host.actid else None, it.path[0][0])
            if not base_list:
                row["class"] = "unresolved"
                row["resolution"] = "unresolved"
                row["reason"] = "relative_no_article_context"
                row["target"] = fmt_path(it.path, it.end_path)
                rows.append(row)
                continue
            if tgt.actid != host.actid:
                row["class"] = "unresolved"
                row["resolution"] = "unresolved"
                row["reason"] = "relative_with_foreign_marker"
                row["target"] = fmt_path(it.path, it.end_path)
                rows.append(row)
                continue
        disp = node_eid.split("/", 1)[0] if (node_eid.startswith("disp_") and tgt.actid == host.actid) else ""
        cls, target_str, detail = check_item(tgt, it, base_list, disp)
        row["class"] = cls
        row["target"] = target_str
        if detail:
            row["reason"] = (row["reason"] + ";" + detail) if row["reason"] else detail
        rows.append(row)
    return rows


def relative_bases(node_eid, idx, first_kind):
    """Skeleton bases a bare reference is relative to (innermost first). Abs: the article.
    Bst/Ziff: the citing node's own enclosing paragraph/item chain, then the article."""
    art = art_skel_of(node_eid)
    if art is None:
        return []
    if first_kind == "abs":
        return [art]
    sk = skel_of(node_eid)
    segs = sk.split("/")
    out = []
    for k in range(len(segs), 0, -1):
        pre = "/".join(segs[:k])
        if len(pre) >= len(art) and pre.startswith(art):
            out.append(pre)
    return out or [art]


def fmt_path(path, end_path=None):
    def one(p):
        return "/".join("%s:%s" % (k, desig_text(k, v)) for k, v in p)
    return one(path) + (".." + one(end_path) if end_path else "")


def check_item(tgt, it, base_list, disp=""):
    """(class, parsed target string, detail) for an item (range: both ends).

    A missing paragraph/list level in an article that has no numbered paragraphs / list nodes at all is
    `unresolved` (the structure is not modelled as nodes, e.g. paragraphs written as plain text),
    not `target_missing`. If the primary reading is missing but the alternative reading (a value with a
    letter/latin tail one level up, "Abs. 5 und 3ter" = Art. 3ter) exists, the alternative is used and
    flagged."""
    cls, tstr, detail = _check_paths(tgt, it.path, it.end_path, base_list, disp)
    if cls in ("target_missing", "unresolved") and it.alt is not None:
        c2, t2, d2 = _check_paths(tgt, it.alt, None, base_list, disp)
        if c2 in ("ok", "target_repealed"):
            return c2, t2, "level_ambiguous_alt_used"
    return cls, tstr, detail


def _check_paths(tgt, path0, end_path, base_list, disp=""):
    worst = "ok"
    parts = []
    details = []
    for path in (path0, end_path):
        if path is None:
            continue
        best = None
        for base in base_list:
            r = locate(tgt, path, base, disp)
            if best is None or (r[0] and not best[0]):
                best = r
            if r[0]:
                break
        found, tstr, live, mk, detail, par = best
        parts.append(tstr)
        if not found:
            unmodelled = ((mk == "abs" and not any(_has(tgt.has_para, b2, par) for b2 in base_list + [par]))
                          or (mk in ("bst", "ziff") and not any(_has(tgt.has_lbl, b2, par) for b2 in base_list + [par])))
            if unmodelled:
                if worst in ("ok", "target_repealed"):
                    worst = "unresolved"
                details.append("unmodelled_%s" % detail)
            else:
                worst = "target_missing"
                details.append("missing_" + detail)
        elif not live and worst == "ok":
            worst = "target_repealed"
    return worst, "..".join(parts), ";".join(details)


def _has(sset, base, par):
    return par in sset


# --------------------------------------------------------------------------------------
# Per node / per act
# --------------------------------------------------------------------------------------

def find_chains(cfg, text):
    """All chains in text: list of (start, end, items)."""
    out = []
    pos = 0
    n = len(text)
    while pos < n:
        m = cfg.kw_re.search(text, pos)
        if not m:
            break
        if m.lastgroup == "satz":
            pos = m.end()
            continue
        # "Absatz" may follow "Artikel"-less words; ignore keywords inside quotes of numbers
        r = parse_chain(cfg, text, m.start(), m)
        if r is None:
            pos = m.end()
            continue
        items, end = r
        out.append((m.start(), end, items))
        pos = max(end, m.end())
    return out


def process_text(state, eid, ctx, text, order, intro_foreign=""):
    rows = []
    chains = find_chains(state.cfg, text)
    if not chains:
        return rows
    sb = sentence_bounds(text)
    cache = {}
    for ci, (a, b, items) in enumerate(chains):
        for r in resolve_chain(state, eid, ctx, text, items, a, b, cache, sb, intro_foreign):
            r["eid"] = eid
            r["ctx"] = ctx
            r["order"] = order
            r["ci"] = ci
            rows.append(r)
    return rows


G = {}  # worker globals (set before fork)
LIST_KINDS = frozenset({"paragraph", "item", "point", "subparagraph"})


def intro_foreign_of(state, act, texts, eid, cache):
    """Foreign act marker in the introduction a list item continues (nearest ancestor text that does not
    end its sentence), '' if none. Items often cite "Art. 71a" while the intro names the act."""
    if act.kind.get(eid) not in ("item", "point", "subparagraph", "paragraph"):
        return ""
    p = act.parent.get(eid)
    steps = 0
    while p and steps < 6:
        steps += 1
        if p in cache:
            lab = cache[p]
        else:
            t = texts.get(p, "")
            lab = ""
            if t and not re.search(r"[.;!?]\s*$", t):
                sb = sentence_bounds(t)
                ms = scan_markers(state.cfg, state.names, state.host, t, sb[-1], len(t))
                fm = [m for m in ms if m[2] == "foreign"]
                lab = fm[0][3] if fm else ""
            cache[p] = lab
        if lab:
            return lab
        if act.kind.get(p) not in LIST_KINDS:
            break
        p = act.parent.get(p)
    return ""


def work_act(actid):
    state = G["state"]
    act = state.acts[actid]
    t0 = time.time()
    try:
        data = (ROOT / G["paths"][actid]).read_bytes()
        texts = extract_texts(data)
    except Exception as exc:  # noqa: BLE001
        return actid, [], {"error": "%s: %s" % (type(exc).__name__, exc)}
    rows = []
    state.host = act
    nref_nodes = 0
    icache = {}
    for eid, txt in texts.items():
        if eid not in act.order or not txt:
            continue
        intro = intro_foreign_of(state, act, texts, eid, icache) if re.search(r"\d", txt) else ""
        rs = process_text(state, eid, act.ctx[eid], txt, act.order[eid], intro)
        if rs:
            nref_nodes += 1
        for r in rs:
            r["actid"] = actid
            r["sr"] = act.sr
        rows.extend(rs)
    rows.sort(key=lambda r: (r["order"], r["start"], r["ci"], r["target"]))
    return actid, rows, {"nodes_with_refs": nref_nodes, "texts": len(texts), "sec": round(time.time() - t0, 3)}


# --------------------------------------------------------------------------------------
# Corpus loading
# --------------------------------------------------------------------------------------

_TAG_RE = re.compile(r"</?(?:sub|sup|b|i|u)>")


def load_manifest():
    out = {}
    if MANIFEST.exists():
        with open(MANIFEST, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    x = json.loads(line)
                    out[(x["abs"], x["lang"])] = x
    return out


def load_corpus(lang, srs=None):
    """({actid: ActIdx}, {actid: xml path}, stats) for every planned act with a downloaded file.
    The name index is always built over the whole corpus; `srs` only limits which acts are scanned later."""
    plan = json.load(open(PLAN, encoding="utf-8"))
    manifest = load_manifest()
    acts, paths = {}, {}
    stats = {"parsed_cache": 0, "parsed_in_memory": 0, "missing": 0}
    for a in sorted(plan["planned"], key=lambda x: pa.actid_of(x["abs"])):
        actid = pa.actid_of(a["abs"])
        m = manifest.get((a["abs"], lang))
        if m is None or not (ROOT / m["path"]).is_file():
            stats["missing"] += 1
            continue
        doc = None
        pj = PARSED / actid / (lang + ".json")
        if pj.exists():
            try:
                with open(pj, encoding="utf-8") as f:
                    d = json.load(f)
                if d.get("sha256") == m["sha256"]:
                    doc = d
                    stats["parsed_cache"] += 1
            except (OSError, ValueError):
                doc = None
        if doc is None:
            w, title, short = pa.parse_bytes((ROOT / m["path"]).read_bytes(), lang)
            doc = {"title": title, "short": short, "nodes": w.nodes}
            stats["parsed_in_memory"] += 1
        acts[actid] = ActIdx(actid, a["sr"], _TAG_RE.sub("", doc["title"] or ""), _TAG_RE.sub("", doc["short"] or ""),
                             lang, doc["nodes"])
        paths[actid] = m["path"]
    return acts, paths, stats


# --------------------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------------------

COLS = ("actid", "sr", "eid", "ctx", "span", "target", "resolution", "target_actid", "reason", "class", "excerpt")


def write_csv_gz(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp%d" % os.getpid())
    with open(tmp, "wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9) as gz:
            with io.TextIOWrapper(gz, encoding="utf-8", newline="") as tw:
                w = csv.writer(tw, lineterminator="\n")
                w.writerow(COLS)
                for r in rows:
                    w.writerow([r[c] for c in COLS])
    os.replace(tmp, path)


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp%d" % os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, sort_keys=True, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, path)


def summarize(rows, lang, nacts, elapsed, load_stats, errors):
    by_class = collections.Counter(r["class"] for r in rows)
    by_ctx_class = {c: collections.Counter() for c in CTXS}
    by_res = collections.Counter()
    reasons = collections.Counter()
    for r in rows:
        by_ctx_class.setdefault(r["ctx"], collections.Counter())[r["class"]] += 1
        res = "host" if r["resolution"] == "host" else ("named" if r["resolution"].startswith("named:") else "unresolved")
        by_res[res] += 1
        reasons[(r["resolution"] if r["resolution"] == "host" else res) + ":" + r["reason"].split(":")[0].split(";")[0]] += 1
    body = by_ctx_class.get("body", collections.Counter())
    missing_levels = collections.Counter()
    for r in rows:
        if r["class"] == "target_missing":
            for part in r["reason"].split(";"):
                if part.startswith("missing_level="):
                    missing_levels[part[len("missing_"):]] += 1
    return {
        "lang": lang,
        "tool": TOOL_VERSION,
        "note": "Tier B heuristic; every row is an unverified candidate until the council measures precision. Never mixed into Tier A.",
        "acts": nacts,
        "refs": len(rows),
        "by_class": {c: by_class.get(c, 0) for c in CLASSES},
        "by_resolution": dict(sorted(by_res.items())),
        "by_ctx": {c: {k: by_ctx_class[c].get(k, 0) for k in CLASSES} for c in sorted(by_ctx_class)},
        "headline_eligible_body": {k: body.get(k, 0) for k in CLASSES},
        "target_missing_by_level": dict(sorted(missing_levels.items())),
        "reasons": dict(sorted(reasons.items(), key=lambda kv: (-kv[1], kv[0]))),
        "errors": errors,
        "load": load_stats,
    }


def merge_summary(new):
    old = {}
    if SUMMARY.exists():
        try:
            old = json.load(open(SUMMARY, encoding="utf-8"))
        except ValueError:
            old = {}
    langs = old.get("languages", {})
    langs[new["lang"]] = new
    return {"languages": {k: langs[k] for k in sorted(langs)}}


def print_examples(rows, n, seed, label, cls="target_missing"):
    pool = [r for r in rows if r["class"] == cls]
    rnd = random.Random(seed)
    pick = rnd.sample(pool, min(n, len(pool)))
    print("\n=== %d %s examples (of %d) %s ===" % (len(pick), cls, len(pool), label))
    for i, r in enumerate(pick, 1):
        print("%2d. %s %s [%s] %s -> %s (%s)\n    span=%r reason=%s\n    %s" % (
            i, r["sr"], r["eid"], r["ctx"], r["resolution"], r["target"], r["target_actid"][-24:],
            r["span"], r["reason"], r["excerpt"]))


SELFTEST = [
    ("de", "gemäss Art. 41", ["art:41"]),
    ("de", "Artikel 41 Absatz 1 Buchstabe a", ["art:41/abs:1/bst:a"]),
    ("de", "nach Art. 41bis Abs. 1ter Bst. a", ["art:41bis/abs:1ter/bst:a"]),
    ("de", "Art. 41a und Art. 43b", ["art:41a", "art:43b"]),
    ("de", "Art. 40abis", ["art:40abis"]),
    ("de", "Art. 41–45", ["art:41..art:45"]),
    ("de", "Art. 41 bis 45 gelten", ["art:41..art:45"]),
    ("de", "Art. 41 und 43", ["art:41", "art:43"]),
    ("de", "Art. 41, 43 und 45.", ["art:41", "art:43", "art:45"]),
    ("de", "Art. 41 Abs. 1 Bst. a Ziff. 2", ["art:41/abs:1/bst:a/ziff:2"]),
    ("de", "Art. 41 Abs. 1 und 2", ["art:41/abs:1", "art:41/abs:2"]),
    ("de", "Art. 41 Abs. 2 Bst. a und b", ["art:41/abs:2/bst:a", "art:41/abs:2/bst:b"]),
    ("de", "Art. 41 Abs. 2 und Art. 43 Abs. 1", ["art:41/abs:2", "art:43/abs:1"]),
    ("de", "Artikel 660 Absatz 1 und 3, 661, 671–674, 675 Absatz 2", ["art:660/abs:1", "art:660/abs:3", "art:661", "art:671..art:674", "art:675/abs:2"]),
    ("de", "(Art. 9 Abs. 1, 11, 13 Abs. 1 und 15 BGA)", ["art:9/abs:1", "art:11", "art:13/abs:1", "art:15"]),
    ("de", "Art. 3 Abs. 5 und 3ter BankG", ["art:3/abs:5", "art:3/abs:3ter"]),
    ("de", "Art. 12 Abs. 1 erster Satz, 2 zweiter Satz", ["art:12/abs:1", "art:12/abs:2"]),
    ("de", "Artikel 5 Absatz 1 Satz 2 gilt", ["art:5/abs:1"]),
    ("de", "Artikel 323: Absatz 4 (Vorschuss)", ["art:323/abs:4"]),
    ("de", "nach Absatz 2 und Buchstabe a", ["abs:2", "abs:2/bst:a"]),
    ("de", "Absatz 1 erster Satz und 3", ["abs:1", "abs:3"]),
    ("de", "gemäss Ziffer 3.1", ["ziff:3.1"]),
    ("de", "des Gesetzes vom 5. Mai 1999. Art. 7 gilt", ["art:7"]),
    ("fr", "l'art. 41, al. 1, let. a, ch. 4, est", ["art:41/abs:1/bst:a/ziff:4"]),
    ("fr", "les art. 41 et 43, al. 2", ["art:41", "art:43/abs:2"]),
    ("fr", "art. 41 à 45", ["art:41..art:45"]),
    ("fr", "au sens de l'al. 1, let. b, l'autorité", ["abs:1/bst:b"]),
    ("it", "art. 41 cpv. 1 lett. a", ["art:41/abs:1/bst:a"]),
    ("it", "gli articoli 23, 24 capoverso 1, 25 e 26", ["art:23", "art:24/abs:1", "art:25", "art:26"]),
]


def selftest():
    bad = 0
    for lang, text, want in SELFTEST:
        cfg = LANG_CFG[lang]
        got = []
        for a, b, items in find_chains(cfg, norm_text(text)):
            got.extend(fmt_path(it.path, it.end_path) for it in items)
        if got != want:
            bad += 1
            print("FAIL [%s] %r\n   want %s\n   got  %s" % (lang, text, want, got))
    print("selftest: %d cases, %d failed" % (len(SELFTEST), bad))
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Tier B plain-text reference finder (heuristic)")
    ap.add_argument("--lang", default="de", choices=LANGS)
    ap.add_argument("--sr", action="append", default=[], help="scan only this SR number (repeatable); implies --no-write")
    ap.add_argument("--all", action="store_true", help="scan every planned act and write results/")
    ap.add_argument("--limit", type=int, default=0, help="scan at most N acts (sorted by actid)")
    ap.add_argument("--jobs", type=int, default=4, help="processes (max 4)")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--write", action="store_true", help="write results even with --sr")
    ap.add_argument("--print-examples", type=int, default=0, help="print N random target_missing examples")
    ap.add_argument("--print-class", default="target_missing")
    ap.add_argument("--print-seed", type=int, default=1)
    ap.add_argument("--print-summary", action="store_true", help="print the reason counts")
    ap.add_argument("--print-reason", default="", help="restrict printed examples to rows whose reason starts with this")
    ap.add_argument("--sample", type=int, default=0, help="write council/precision/tierb_refs_<lang>_sample.json with N rows")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--sample-any-ctx", action="store_true", help="sample from every ctx (default: ctx body only)")
    ap.add_argument("--selftest", action="store_true", help="run the grammar self-test (no corpus needed) and exit")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.all and not args.sr:
        ap.error("give --all or at least one --sr")
    cfg = LANG_CFG[args.lang]
    t0 = time.time()
    acts, paths, lstats = load_corpus(args.lang)
    names = Names(cfg, list(acts.values()))
    todo = sorted(acts)
    if args.sr:
        want = set(args.sr)
        todo = [a for a in todo if acts[a].sr in want]
    if args.limit > 0:
        todo = todo[: args.limit]
    print("lang=%s acts in corpus: %d (parsed cache %d, in memory %d, missing files %d); scanning %d; names: %d abbreviations, %d names"
          % (args.lang, len(acts), lstats["parsed_cache"], lstats["parsed_in_memory"], lstats["missing"], len(todo),
             len(names.abbr), len(names.name)))
    G["state"] = Ctx(cfg, names, acts, None)
    G["paths"] = paths
    jobs = max(1, min(4, args.jobs))
    results = {}
    errors = []
    if jobs > 1 and len(todo) > 8:
        order = sorted(todo, key=lambda a: -(acts[a].nnodes))
        with get_context("fork").Pool(jobs, maxtasksperchild=200) as pool:
            for actid, rows, st in pool.imap_unordered(work_act, order, chunksize=4):
                results[actid] = rows
                if "error" in st:
                    errors.append({"actid": actid, "error": st["error"]})
    else:
        for actid in todo:
            _, rows, st = work_act(actid)
            results[actid] = rows
            if "error" in st:
                errors.append({"actid": actid, "error": st["error"]})
    rows = []
    for actid in sorted(results):
        rows.extend(results[actid])
    errors.sort(key=lambda e: e["actid"])
    elapsed = time.time() - t0
    summ = summarize(rows, args.lang, len(todo), elapsed, lstats, errors)
    print("refs: %d  classes: %s" % (len(rows), summ["by_class"]))
    print("body-only (headline-eligible): %s" % summ["headline_eligible_body"])
    print("resolution: %s  elapsed %.1fs  errors %d" % (summ["by_resolution"], elapsed, len(errors)))
    if args.print_summary:
        for k, v in list(summ["reasons"].items())[:45]:
            print("  %7d  %s" % (v, k))
        print("  by_ctx:", json.dumps(summ["by_ctx"]))
    if args.print_examples:
        sel = [r for r in rows if r["reason"].startswith(args.print_reason)] if args.print_reason else rows
        print_examples(sel, args.print_examples, args.print_seed, "(%s)" % ",".join(args.sr) if args.sr else "", args.print_class)
    write = (args.all and not args.no_write) or args.write
    if write:
        out = RESULTS / ("tierb_refs_%s.csv.gz" % args.lang)
        write_csv_gz(out, rows)
        write_json(SUMMARY, merge_summary(summ))
        print("wrote %s (%d rows) and %s" % (out.relative_to(ROOT), len(rows), SUMMARY.relative_to(ROOT)))
    if args.sample:
        pool = [r for r in rows if r["class"] in ("target_missing", "target_repealed")
                and (args.sample_any_ctx or r["ctx"] == "body")]
        rnd = random.Random(args.seed)
        pick = rnd.sample(pool, min(args.sample, len(pool)))
        sample = {"lang": args.lang, "seed": args.seed, "n": len(pick), "pool": len(pool),
                  "pool_rule": "class in (target_missing, target_repealed)" + ("" if args.sample_any_ctx else " and ctx == body"),
                  "note": "Tier B heuristic rows; judge each: is the span a real citation, is the resolved act right, is the target eId right?",
                  "rows": [{"actid": r["actid"], "sr": r["sr"], "eid": r["eid"], "ctx": r["ctx"], "span": r["span"],
                            "resolution": r["resolution"], "target_actid": r["target_actid"], "target": r["target"],
                            "class": r["class"], "reason": r["reason"], "excerpt": r["excerpt"]} for r in pick]}
        outp = PRECISION_DIR / ("tierb_refs_%s_sample.json" % args.lang)
        write_json(outp, sample)
        print("wrote %s (%d rows from pool %d)" % (outp.relative_to(ROOT), len(pick), len(pool)))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
