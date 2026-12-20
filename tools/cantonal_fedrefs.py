#!/usr/bin/env python3
"""Plain-text references from cantonal acts to federal acts (Check 2).

    python3 -I tools/cantonal_fedrefs.py pilot [--lang de]   3 acts per canton (fixed seed), every reference printed
    python3 -I tools/cantonal_fedrefs.py all                 every act of the numbering check -> Lean + results
    python3 -I tools/cantonal_fedrefs.py only NE_fr ...      redo some cantons/languages of `all` and merge them into
                                                             its results (for a machine with only these texts)
    python3 -I tools/cantonal_fedrefs.py textonly            the text-only layer (results/cantons/textonly/acts.csv):
                                                             modules T_<CT>_<lang>, results/cantons/textonly/fedrefs_*
    python3 -I tools/cantonal_fedrefs.py sample              fixed-seed council sample per language and class

Input: the act versions of the numbering check (tools/cantonal_text.py), the federal index
(ChLaw/Index.lean, read back so the expected statuses are exactly the kernel's), titles, short
titles and repeal dates of every federal act (tools/fedlex_meta.py), and the federal trees
(.cache/parsed, the data of ChLaw/D).

What is a reference (decided here, not by the kernel):
  article level  a citation chain found by the federal Tier B grammar (tools/tierb_refs.py
                 `find_chains`: "Art. 682 Abs. 3", "art. 41 al. 1 let. a", "art. 5 cpv. 2") that is
                 attached to a federal act by what directly follows it (`attach`: an abbreviation
                 "ZGB", a name "des Strafgesetzbuches", an SR number, a dated title) or precedes it
                 ("Bundesgesetz ...: Artikel 5", `pre_attach`). A chain with no act attached, or a
                 host marker ("dieses Gesetzes"), is the cantonal act's own and is not read.
  act level      "SR 832.10" / "RS 220" anywhere in the text (also in footnotes), and a dated
                 federal title in the body ("Bundesgesetz vom 6. Oktober 2000 über ...", "loi
                 fédérale du ...", "legge federale del ...").
Resolution against the Fedlex index covers acts in force and repealed. When a name, an
abbreviation or an SR number belongs to several federal acts (renamed or reused), a date written
after it decides; without a date the one act in force is taken (column `shared` = 1); otherwise
the reference is unresolved. An abbreviation that is also the abbreviation of an act of the citing
canton, and an SR number that is also a number of the citing canton's own collection, are
unresolved (never guessed). An abbreviation means what the citing act says it means
(`own_abbreviations`): it is unresolved when the act defines it for another act ("... vom
26. November 2003 (LG)", "LG = Bundesgesetz über die Luftfahrt") or, in German, when it points to an
act not in force that the act cites nowhere else while the act cites an act in force whose name the
two letters also fit ("Art. 28 LG" next to "Art. 48 des Luftfahrtgesetzes": not the lottery law).
Versioned citations ("in der Fassung vom ...") are not read.

Status (kernel, ChLaw/Refs/Basic.lean `refStatus`): act not in force; act outside the corpus
(treaty, no SR number, no XML); provision absent; provision a repealed stub; ok. Classes (never
merged): act_repealed (Fedlex: "no longer in force"), act_no_longer_in_sr ("no longer published in the
SR"), act_status_unknown (no Fedlex status), article_repealed, article_absent, act_outside_corpus,
unresolved, in_repeal_amend_or_transition_clause (the citing provision repeals or amends the target act),
in_preamble (the act's ingress, "gestützt auf ...": it cites the law the text was enacted under),
note_* (the reference is in a footnote or editorial note), and
recent_lt_1y (act or provision repealed less than a year before the snapshot: consolidation lag).
A finding in a citing act whose official status is not "in force" (results/cantons/status/) is
put in its own class (`citing_not_in_force`, `citing_status_unknown`), never in a headline.

Outputs (deterministic): ChLaw/Refs/{D,C}/<CT>_<lang>.lean, ChLaw/Refs/All.lean (with Check 3),
results/cantons/fedrefs/{refs.csv.gz, findings.csv, summary.json}.
"""
import collections
import csv
import datetime
import gzip
import io
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import cantonal_text as T  # noqa: E402
import tierb_refs as TR  # noqa: E402

LEAN = ROOT / "ChLaw" / "Refs"
RES = ROOT / "results" / "cantons" / "fedrefs"
RES_T = ROOT / "results" / "cantons" / "textonly"
META = ROOT / ".cache" / "index" / "abstracts_meta.csv"
SNAPSHOT = datetime.date.fromisoformat((ROOT / "SNAPSHOT").read_text().strip())
SEED = 20261211
ARFA = ROOT / ".cache" / "swiss-law-arfa" / "ch"


def enc(s):
    n = 0
    for ch in s:
        n = n * 1114112 + ord(ch)
    return n


# ------------------------------------------------------------------------------------ federal side

class Fed:
    """One federal act of the index, in one language."""
    __slots__ = ("actid", "id", "sr", "title", "short", "date", "in_index", "in_force", "in_corpus", "no_longer", "module", "fstatus")

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw.get(k))


def lean_index():
    """{eli id: (in_force, in_corpus)} read back from ChLaw/Index.lean (the kernel's index)."""
    out = {}
    pat = re.compile(r'⟨\d+, "([^"]+)", "[^"]*", (true|false), (true|false)⟩')
    for m in pat.finditer((ROOT / "ChLaw" / "Index.lean").read_text()):
        out[m.group(1)] = (m.group(2) == "true", m.group(3) == "true")
    return out


def load_federal(lang):
    idx = lean_index()
    fst = {}
    for fn in ("abstracts.csv", "abstracts_nosr.csv"):
        with open(ROOT / ".cache" / "index" / fn, newline="") as f:
            for r in csv.DictReader(f):
                fst[r["abs"].split("fedlex.data.admin.ch/", 1)[1].replace("/", "_")] = (r.get("status") or "").rsplit("/", 1)[-1] if r.get("status") else ""
    mods = {a["actid"]: a["module"] for a in json.loads((ROOT / "data" / "manifest.json").read_text())["acts"]}
    acts = {}
    with open(META, newline="") as f:
        for r in csv.DictReader(f):
            if r["lang"] != lang:
                continue
            eli = r["abs"].split("fedlex.data.admin.ch/", 1)[1]
            actid = eli.replace("/", "_")
            st = idx.get(eli)
            title = TR._TAG_RE.sub("", r["title"])
            acts[actid] = Fed(actid=actid, id=eli, sr=r["sr"], title=title, short=r["short"], date=TR.date_of(title),
                              in_index=st is not None, in_force=bool(st and st[0]), in_corpus=bool(st and st[1]),
                              no_longer=r["date_no_longer_in_force"], module=mods.get(actid))
    with open(ROOT / ".cache" / "index" / "abstracts.csv", newline="") as f:  # acts without title metadata: by SR number only
        for r in csv.DictReader(f):
            eli = r["abs"].split("fedlex.data.admin.ch/", 1)[1]
            actid = eli.replace("/", "_")
            if actid not in acts:
                st = idx.get(eli)
                acts[actid] = Fed(actid=actid, id=eli, sr=r["sr"], title="", short="", date=None, in_index=st is not None,
                                  in_force=bool(st and st[0]), in_corpus=bool(st and st[1]), no_longer="", module=mods.get(actid))
    for a in acts.values():
        a.fstatus = fst.get(a.actid, "")
    return acts


class Tree:
    """Nodes of one corpus act in one language (from .cache/parsed), for the Python mirror."""

    def __init__(self, actid, lang):
        d = json.loads((ROOT / ".cache" / "parsed" / actid / f"{lang}.json").read_text())
        self.live = {}
        self.by_skel = collections.defaultdict(list)
        for n in d["nodes"]:
            self.live.setdefault(n["eid"], bool(n["live"]))
            self.by_skel[TR.skel_of(n["eid"])].append((n["eid"], bool(n["live"])))

    def eid_for(self, skel, want_live):
        cands = self.by_skel.get(skel) or []
        for e, lv in cands:
            if lv == want_live:
                return e
        return cands[0][0] if cands else skel


def status_of(fed, tree, eid):
    """Python mirror of ChLaw.Refs.refStatus."""
    if fed is None or not fed.in_index:
        return 0
    if not fed.in_force:
        return 1
    if not fed.in_corpus:
        return 2
    if eid == "":
        return 6
    if eid not in tree.live:
        return 4
    return 6 if tree.live[eid] else 5


# ------------------------------------------------------------------------------------ cantonal side

INTERCANTONAL = re.compile(r"interkantonal|intercantonal|Konkordat|concordat|Vereinbarung|accordo|convention|Übereinkunft", re.I)


def canton_abbrs():
    """{CT: set of abbreviations of the canton's own acts} (rendering front matter, the acts' title lines, portal
    index titles), plus the abbreviations of intercantonal agreements found in any canton (IVöB, HarmoS, ...)."""
    out = collections.defaultdict(set)
    inter = set()
    for d in sorted(p for p in ARFA.iterdir() if p.is_dir() and re.fullmatch("[a-z]{2}", p.name)):
        for p in d.rglob("*.md"):
            head = p.read_text(encoding="utf-8", errors="replace")[:3000]
            m = re.search(r"^abbreviation: '?([^'\n]+)'?", head, re.M)
            tm = re.search(r"^title: (.*)$", head, re.M)
            if m:
                for piece in re.split(r"[;,/]", m.group(1)):
                    if piece.strip():
                        out[d.name.upper()].add(piece.strip())
                        if tm and INTERCANTONAL.search(tm.group(1)):
                            inter.add(piece.strip())
            for t in re.findall(r"^title: (.*)$", head, re.M):
                for g in TR._PAREN_RE.findall(t):
                    for piece in re.split(r"[;,]", g):
                        piece = piece.strip()
                        if 2 <= len(piece) <= 16 and sum(ch.isupper() for ch in piece) >= 2:
                            out[d.name.upper()].add(piece)
        for p in d.rglob("*.md"):  # the act's own title lines ("##  (Steuergesetz, StG)")
            for line in p.read_text(encoding="utf-8", errors="replace").split("\n", 80)[:80]:
                if line.startswith("#"):
                    for g in TR._PAREN_RE.findall(line):
                        for piece in re.split(r"[;,]", g):
                            piece = piece.strip()
                            if 2 <= len(piece) <= 16 and sum(ch.isupper() for ch in piece) >= 2 and " " not in piece:
                                out[d.name.upper()].add(piece)
    for ct, lang, number, source in T.act_list():  # official sources: the title lines of the cached page
        if source in T.OFFICIAL:
            for w, k, t in (T.read_act(ct, lang, number, source) or [])[:12]:
                if (k == "body" and w == "" and len(t) < 160 and not FEDERAL_WORD.search(t)
                        and not re.match(r"\s*(?:vu|vus|gestützt|eingesehen|visti|visto|richiamat|in\s+Ausführung|considérant)", t, re.I)):
                    for g in TR._PAREN_RE.findall(t):
                        for piece in re.split(r"[;,]", g):
                            piece = piece.strip()
                            if 2 <= len(piece) <= 16 and sum(ch.isupper() for ch in piece) >= 2 and " " not in piece:
                                out[ct].add(piece)
    st = ROOT / "results" / "cantons" / "status"
    for p in sorted(st.glob("*.csv")) if st.is_dir() else []:
        with open(p, newline="") as f:
            for r in csv.DictReader(f):
                if r.get("source") == "ti-index" and FEDERAL_WORD.search(r.get("title") or ""):
                    continue  # the Ticino index lists decrees by full title: "DE concernente la legge federale ... (LPC)"
                    #           names the federal act in the bracket, not a cantonal abbreviation
                for g in TR._PAREN_RE.findall(r.get("title") or ""):
                    for piece in re.split(r"[;,]", g):
                        piece = piece.strip()
                        if 2 <= len(piece) <= 16 and sum(ch.isupper() for ch in piece) >= 2:
                            out[p.stem].add(piece)
                            if INTERCANTONAL.search(r.get("title") or ""):
                                inter.add(piece)
    for ct in list(out) + [c for c, *_ in T.act_list()]:
        out[ct] |= inter
    return out


def canton_names(cfg, lang):
    """{CT: canonical one-word names of the canton's own acts} ("Wasserbaugesetz" in "(Wasserbaugesetz, WBG)",
    or a title that is one word), from the rendering's titles in this language and the portal index titles."""
    out = collections.defaultdict(set)

    def add(CT, title):
        for g in [title] + TR._PAREN_RE.findall(title):
            for piece in re.split(r"[;,]", g):
                toks = piece.split()
                # "Energiegesetz", "Energiegesetz des Kantons Glarus": a compound law noun naming a cantonal act
                if toks and TR._NAME_NOUN_RE.search(toks[0]) and len(toks[0]) > 10 and (len(toks) == 1 or not toks[0].islower()):
                    out[CT].add(TR.canon_token(cfg, toks[0]))
    for d in sorted(p for p in ARFA.iterdir() if p.is_dir() and re.fullmatch("[a-z]{2}", p.name)):
        if (d / lang).is_dir():
            for p in (d / lang).rglob("*.md"):
                head = p.read_text(encoding="utf-8", errors="replace")[:3000]
                for t in re.findall(r"^(?:title|abbreviation): '?(.*?)'?$", head, re.M):
                    add(d.name.upper(), t)
    st = ROOT / "results" / "cantons" / "status"
    for p in sorted(st.glob("*.csv")) if st.is_dir() else []:
        with open(p, newline="") as f:
            for r in csv.DictReader(f):
                add(p.stem, r.get("title") or "")
    return out


def canton_numbers():
    """{CT: set of act numbers of the canton's own collection} (rendering and portal index)."""
    out = collections.defaultdict(set)
    for ct, lang, number, _ in T.act_list():
        out[ct].add(number)
    for d in sorted(p for p in ARFA.iterdir() if p.is_dir() and re.fullmatch("[a-z]{2}", p.name)):
        for lang in d.iterdir():
            for p in lang.rglob("*.md"):
                out[d.name.upper()].add(str(p.relative_to(lang).with_suffix("")))
    st = ROOT / "results" / "cantons" / "status"
    for p in sorted(st.glob("*.csv")) if st.is_dir() else []:
        with open(p, newline="") as f:
            for r in csv.DictReader(f):
                out[p.stem].add(r["number"])
    return out


FEDERAL_WORD = re.compile(r"bundes|eidgen|schweizerisch|fédéral|federal|confédération|confederazione|svizzer|suisse", re.I)
DATED_FED = {
    "de": re.compile(r"((?:Bundesgesetz(?:es)?|Bundesbeschlusse?s?|Bundesratsbeschlusse?s?|Verordnung(?:en)?\s+des\s+Bundesrates|"
                     r"(?:eidgenössische[nrs]?|bundesrätliche[nrs]?)\s+\w+|Bundesverfassung|Zivilgesetzbuch(?:e?s)?|Obligationenrecht(?:s)?|"
                     r"Strafgesetzbuch(?:e?s)?))\s+vom\s+(\d{1,2})\.\s*([A-Za-zäöüé]+\.?)\s+(\d{4})"),
    "fr": re.compile(r"((?:loi|ordonnance|arrêté)\s+fédérale?|code\s+civil\s+suisse|code\s+pénal\s+suisse|code\s+des\s+obligations|"
                     r"constitution\s+fédérale)\s*,?\s+du\s+(\d{1,2})(?:er)?\s+([a-zéû]+\.?)\s+(\d{4})", re.I),
    "it": re.compile(r"((?:legge|ordinanza|decreto)\s+federale|codice\s+civile\s+svizzero|codice\s+penale\s+svizzero|"
                     r"codice\s+delle\s+obbligazioni|costituzione\s+federale)\s*,?\s+del(?:l['’])?\s*(\d{1,2})(?:°|o)?\s+([a-z]+\.?)\s+(\d{4})", re.I),
}
EMBEDDED = re.compile(r"(?:\bzum|\bzur|\bzu\s+dem|\bd['’]application\s+de\s+la|\bd['’]exécution\s+de\s+la|\bd['’]application\s+du|"
                      r"\bd['’]exécution\s+du|\bdi\s+applicazione\s+della|\bd['’]applicazione\s+della|\bdi\s+applicazione\s+del|"
                      r"\bd['’]applicazione\s+del|\bconcernant\s+la|\bEinführungsgesetz\w*\s+(?:zum|zur)|\bschweizerischen)\s*$", re.I)
GENERIC = {"des", "der", "dem", "die", "das", "du", "de", "la", "le", "l'", "l’", "del", "della", "dell'", "dell’", "dello", "il",
           "lo", "gesetz", "bundesgesetz", "verordnung", "bundesrat", "bundesrates", "bundesbeschluss", "beschluss", "reglement",
           "eidgenössisch", "eidgenössische", "eidgenössischen", "loi", "fédérale", "fédéral", "ordonnance", "conseil", "arrêté",
           "règlement", "legge", "federale", "ordinanza", "consiglio", "decreto", "regolamento", "erlass", "acte", "atto"}
def gen_tok(t):
    """A canonical token without an elided article ("dell'ordinanza" -> "ordinanza")."""
    return re.sub(r"^\w{0,6}['’]", "", t)


CANTONAL_ADJ = re.compile(r"^\s*(?:cantonale?s?|kantonale?[nrs]?|du\s+canton|des\s+Kantons|del\s+Cantone|dello\s+Stato|de\s+l['’]Etat|cantonal|"
                          r"vaudoise?s?|genevoise?s?|valaisanne?s?|fribourgeoise?s?|neuchâteloise?s?|jurassienne?s?|bernoise?s?|"
                          r"ticinese|grigionese|bernische[nrs]?|zugerische[nrs]?|luzernische[nrs]?|aargauische[nrs]?|thurgauische[nrs]?|"
                          r"st\.\s*gallische[nrs]?|glarnerische[nrs]?|solothurnische[nrs]?|basellandschaftliche[nrs]?|baselstädtische[nrs]?|"
                          r"urnerische[nrs]?|schaffhauserische[nrs]?|bündnerische[nrs]?|walliser|freiburgische[nrs]?|des\s+Kantons)\b", re.I)
CANTONAL_NO = re.compile(r"^\s*[,;]?\s*\(?\s*(?:BSG|SG|SRL(?:\s+Nr\.)?|BGS|sGS|RB|BR|SAR|SHR|GDB|NG|GS|bGS|SGS|RSF|SGF|RSN|RSV|BLV|RSJU|RL|LS|SRSZ|CSC|RSB)\s*\d")
INTERCANTONAL_TITLE = re.compile(r"\s*(?:Interkantonale|Konkordat|Concordat|Accord\s+intercantonal|Convention\s+intercantonale|"
                                 r"Convenzione\s+intercantonale|Accordo\s+intercantonale|Concordato|Vereinbarung\s+zwischen\s+den\s+Kantonen)", re.I)
ABBR_TOK = re.compile(r"(?<![\w])(?=\w*[A-ZÄÖÜ]\w*[A-ZÄÖÜ])[A-ZÄÖÜ][\w-]{1,15}")
SR_ANY = re.compile(r"\b(SR|RS)\s*(\d{1,3}(?:\.\d+)*)\b")


CANTON_CODES = frozenset("ZH BE LU UR SZ OW NW GL ZG FR SO BS BL SH AR AI SG GR AG TG TI VD VS NE GE JU".split())


def last_tok(tail):
    toks = [t for t in re.split(r"\s+", tail.strip(" ,();.:")) if t]
    return toks[-1].strip(" ,();.:") if toks else ""


def month_no(lang, word):
    import cantonal_dates as D
    return D.MONTHS_BY_LANG[lang].get(word.lower())


class Resolver:
    def __init__(self, lang):
        self.lang = lang
        self.cfg = TR.LANG_CFG[lang]
        self.fed = load_federal(lang)
        self.names = TR.Names(self.cfg, list(self.fed.values()))
        for key in [k for k in self.names.name if all(gen_tok(t) in GENERIC for t in k)]:
            del self.names.name[key]  # "ordinanza" (stem of "Ordinanza del 22 giugno 1970 (OLO-PTT)") names no act
        self.names.name1 = frozenset(k[0] for k in self.names.name if len(k) == 1)
        self.corpus, _, _ = TR.load_corpus(lang)
        self.trees = {}
        self.host = Fed(actid="__cantonal__", id="", sr="", title="", short="", date=None)
        self.by_date = collections.defaultdict(list)
        for a in self.fed.values():
            if a.date:
                self.by_date[(a.date[0], month_no(lang, a.date[1]) or a.date[1], a.date[2])].append(a)

    def tree(self, actid):
        t = self.trees.get(actid)
        if t is None:
            t = self.trees[actid] = Tree(actid, self.lang)
        return t

    def choose(self, actids, text, end, start=None):
        """One act among several sharing a name/abbreviation/SR: by a date written after it (or, for an SR
        number or abbreviation in brackets, in the title just before it), else the one in force."""
        acts = [self.fed[a] for a in sorted(actids) if a in self.fed]
        dates = []
        dm = TR._DATE_AFTER.match(text, end)
        if dm:
            dates.append(dm)
        if start is not None:
            pre = text[max(0, start - 160):start]
            cut = max(pre.rfind(". "), pre.rfind("; "))
            dates += list(TR._DATE_IN_TITLE.finditer(pre[cut + 1:] if cut >= 0 else pre))
        for dm in dates:
            d = (int(dm.group(1)), dm.group(2).lower(), int(dm.group(3)))
            hit = [a for a in acts if a.date == d]
            if len(hit) == 1:
                return hit[0].actid, False, ""
        live = [a for a in acts if a.in_force]
        if len(live) == 1:
            return live[0].actid, True, ""
        return None, False, "several federal acts share this name, abbreviation or SR number"

    def _title_words(self, fed):
        """Words (4 letters or more) of a title without its date ("vom 22. Juni 1951", "du 22 juin 1951") and
        without bracketed abbreviations ("(AlVG)")."""
        t = re.sub(r"\([^()]*\)", " ", TR._DATE_IN_TITLE.sub(" ", fed.title or ""))
        return frozenset(w.lower() for w in re.findall(r"[^\W\d_]{4,}", t)) - {"vom", "dans"}

    def successor(self, aid, text, start, end):
        """A written-out name read as an act no longer in force is the act in force whose title has every word
        of the old title, when exactly one act in force has them all: a shortened title of the later act
        ("Bundesgesetz über die Arbeitslosenversicherung [und die Insolvenzentschädigung]" is the 1982 act, not
        the 1951 one; "loi fédérale sur l'assurance-chômage" the same). Dates decide first: a date in the
        citation or in the 80 characters after it that is the old act's date keeps the old act ("loi fédérale
        du 19 avril 1978 sur la formation professionnelle"); another date picks the act of that date among those
        in force whose title has every word ("... bei Katastrophen und Notlagen (KGSG) vom 20. Juni 2014"), else
        the old act stays (also when the old title carries no date). Abbreviations are not moved (an abbreviation names one act as defined)."""
        fed = self.fed.get(aid)
        if fed is None or fed.in_force or not fed.title:
            return aid
        cited = text[start:end].strip(" ,;.:()")
        if ABBR_TOK.fullmatch(gen_tok(cited.split()[-1].strip(" ,;.:()")) if cited.split() else ""):
            return aid  # "Art. 4 VEP", "article 36 de l'OESPA"
        dates = [(int(dm.group(1)), dm.group(2).lower(), int(dm.group(3))) for dm in TR._DATE_IN_TITLE.finditer(text[start:end + 80])]
        if fed.date in dates:
            return aid
        words = self._title_words(fed)
        if len(words) < 2:
            return aid
        if not hasattr(self, "_titled"):
            self._titled = [(a, self._title_words(a)) for a in self.fed.values() if a.title]
        kind = (fed.title.split() or [""])[0].lower()  # same type of act ("Bundesgesetz", "Loi"); no treaties (SR 0)
        wider = [a for a, w in self._titled if words <= w and a.actid != aid and not (a.sr or "").startswith("0.")
                 and (a.title.split() or [""])[0].lower() == kind]
        if dates and fed.date is None:
            return aid  # a date the old title does not carry cannot tell the acts apart
        if dates:
            hits = [a for a in wider if a.in_force and a.date in dates]
        else:
            hits = [a for a in wider if a.in_force]
        return hits[0].actid if len(hits) == 1 else aid

    def dated_title(self, kind_word, d, mon, y, after):
        """A federal act by type word and date in its title; several on one day: by the following words."""
        m = month_no(self.lang, mon)
        if m is None:
            return None, "month not read"
        cands = self.by_date.get((int(d), m, int(y)), [])
        kw = kind_word.lower().split()[0][:8]
        cands = [a for a in cands if a.title.lower().startswith(kw) or (kw.startswith("bundesge") and a.title.lower().startswith("bundesge"))]
        if len(cands) == 1:
            return cands[0].actid, ""
        if not cands:
            return None, "no federal act with this type and date"
        words = set(w.lower() for w in re.findall(r"\w{5,}", after[:80]))
        scored = sorted(((len(words & set(w.lower() for w in re.findall(r"\w{5,}", a.title))), a.actid) for a in cands), reverse=True)
        if scored[0][0] > 0 and (len(scored) == 1 or scored[0][0] > scored[1][0]):
            return scored[0][1], ""
        return None, "several federal acts with this type and date"


def chain_refs(R, text, abbrs, numbers, cnames=frozenset()):
    """[(start, end, actid or None, items or None, shared, reason)] for the citation chains of a text."""
    out = []
    for a, b, items in TR.find_chains(R.cfg, text):
        if items[0].path[0][0] != "art":
            continue  # relative reference ("Abs. 2"): the citing act's own
        if TR.POSSESSIVE_RE.search(text[max(0, a - 14):a]):
            continue
        kind, payload, end = TR.attach(R.cfg, R.names, R.host, R.fed, text, b, a, True)
        if kind == "none":
            pre = TR.pre_attach(R.cfg, R.names, R.fed, text, a)
            if pre is not None:
                kind, payload, end = pre[0], pre[1], b
        tail = text[b:end]
        if kind in ("none", "host", "other_type_host", "versioned", "genitive_noun"):
            continue
        if kind in ("named", "ambiguous"):
            if CANTONAL_ADJ.match(text[end:end + 40]):
                out.append((a, end, None, items, False, f"the act is named as cantonal: {text[end:end + 20].strip()}"))
                continue
            if CANTONAL_NO.match(text[end:end + 30]):
                out.append((a, end, None, items, False, f"a cantonal collection number follows: {text[end:end + 20].strip()}"))
                continue
            if last_tok(tail) in CANTON_CODES and re.match(r"\s+(?=\w*[A-ZÄÖÜ]\w*[A-ZÄÖÜ])[A-ZÄÖÜ][\w-]{1,15}\b", text[end:end + 18]):
                out.append((a, end, None, items, False, f"canton code before a cantonal abbreviation: {text[a:end + 18].split()[-2:]}"))
                continue
            if re.match(r"[-/][A-Za-zÄÖÜ]", text[end:end + 2]):
                out.append((a, end, None, items, False, f"the abbreviation continues: {text[a:end + 12].split()[-1]}"))
                continue
            toks = [t for t in re.split(r"\s+", tail.strip(" ,();.:")) if t]
            ctoks = [gen_tok(TR.canon_token(R.cfg, t)) for t in toks]
            if ctoks and all(t in GENERIC or not t for t in ctoks):
                out.append((a, end, None, items, False, f"generic name, no act determined: {tail.strip()}"))
                continue
            last = toks[-1].strip(" ,();.:") if toks else ""
            if last in abbrs:
                out.append((a, end, None, items, False, f"abbreviation also names a cantonal act: {last}"))
                continue
            word = TR.canon_token(R.cfg, last) if last else ""
            if word and word in cnames:
                out.append((a, end, None, items, False, f"name also names a cantonal act: {word}"))
                continue
        if kind == "named":
            aids = set(payload)
            srm = re.search(r"(\d[\d.]*\d)", tail)
            if srm and re.search(r"\b(?:SR|RS)\b", tail) and srm.group(1) in numbers and not FEDERAL_WORD.search(text[max(0, a - 80):end + 80]):
                out.append((a, end, None, items, False, f"number also in the canton's collection: {srm.group(1)}"))
                continue
            if R.lang in ("fr", "it") and not ABBR_TOK.search(tail) and not FEDERAL_WORD.search(tail) \
                    and not re.search(r"\b(?:code|codice)\b", tail, re.I):
                out.append((a, end, None, items, False, f"name without a federal marker (may be cantonal): {tail.strip()}"))
                continue
            if len(aids) == 1:
                out.append((a, end, R.successor(next(iter(aids)), text, a, end), items, False, ""))
            else:
                aid, shared, why = R.choose(aids, text, end, a)
                out.append((a, end, R.successor(aid, text, a, end) if aid else aid, items, shared, why))
            continue
        if kind == "ambiguous":
            how, _, key = payload.partition(":")
            if how == "abbr":
                aids = R.names.abbr.get(tuple(key.split()), set())
            elif how == "name":
                aids = R.names.name.get(tuple(key.split()), set())
            else:
                aids = R.names.sr_to_acts.get(key.split("(")[0], set())
            aid, shared, why = R.choose(aids, text, end, a)
            out.append((a, end, aid, items, shared, why or ""))
            continue
        if kind == "generic_dated":
            m = DATED_FED[R.lang].search(text, b, min(len(text), b + 200))
            if m and m.start() - b < 12:
                aid, why = R.dated_title(m.group(1), m.group(2), m.group(3), m.group(4), text[m.end():])
                out.append((a, m.end(), aid, items, False, why))
            elif FEDERAL_WORD.search(str(payload)):
                out.append((a, end, None, items, False, f"dated federal title not found: {payload}"))
            continue
        if kind in ("generic", "unknown_abbr", "external", "ambiguous"):
            if kind == "unknown_abbr" and str(payload) in abbrs:
                continue  # a cantonal act's abbreviation: a cantonal reference
            if kind == "external" or FEDERAL_WORD.search(text[b:end + 40]):
                out.append((a, end, None, items, False, f"{kind}: {payload}"))
    return out


def act_level_refs(R, text, kind, taken, numbers):
    """Act-level references not inside a chain: SR numbers, dated federal titles (body only)."""
    out = []
    for m in SR_ANY.finditer(text):
        if any(s <= m.start() < e for s, e in taken):
            continue
        sr = m.group(2)
        ctx = text[max(0, m.start() - 15):m.start()]
        if re.search(r"(?:BSG|SG|SRL|BGS|sGS|RB|BR|SAR|SHR|GDB|NG|GS|bGS|RSF|SGF|RSN|RSV|BLV|RSJU|RL|LS|SRSZ|RSGE|rsGE|/VS|VS)\s*$", ctx):
            continue
        aids = R.names.sr_to_acts.get(sr, set())
        if sr in numbers and not FEDERAL_WORD.search(text[max(0, m.start() - 120):m.end() + 40]):
            out.append((m.start(), m.end(), None, None, False, f"number also in the canton's collection: {sr}"))
            continue
        if not aids:
            out.append((m.start(), m.end(), None, None, False, f"SR number not in the federal index: {sr}"))
            continue
        if len(aids) == 1:
            out.append((m.start(), m.end(), next(iter(aids)), None, False, ""))
        else:
            aid, shared, why = R.choose(aids, text, m.end(), m.start())
            out.append((m.start(), m.end(), aid, None, shared, why))
    if kind == "body":
        for m in DATED_FED[R.lang].finditer(text):
            if any(s <= m.start() < e for s, e in taken):
                continue
            if EMBEDDED.search(text[max(0, m.start() - 40):m.start()]):
                continue  # "Einführungsgesetz zum Zivilgesetzbuch vom ...", "Verordnung zum Bundesgesetz vom ...": a cantonal title
            aid, why = R.dated_title(m.group(1), m.group(2), m.group(3), m.group(4), text[m.end():])
            out.append((m.start(), m.end(), aid, None, False, why))
    return out


def max_article(tree):
    nums = [int(m.group(1)) for e in tree.live for m in [re.match(r"art_(\d+)", e)] if m and "/" not in e]
    return max(nums) if nums else 0


def item_targets(R, fed, items):
    """[(eid, display)] for the provisions named by a chain in a corpus act; None for unmodelled ones;
    "beyond" when the article number is past the act's last article (another act with the same name)."""
    tgt = R.corpus.get(fed.actid)
    tree = R.tree(fed.actid)
    top = max_article(tree)
    out = []
    for it in items:
        for path in (it.path, it.end_path):
            if path is None:
                continue
            path = [(k, (v[0], (v[1] or "").lower(), v[2])) for k, v in path]  # "72A" -> art_72_a
            m = re.match(r"(\d+)", path[0][1][0] or "") if path and path[0][0] == "art" else None
            if m and top and int(m.group(1)) > top:
                out.append(("beyond", TR.fmt_path(path)))
                continue
            found, tstr, live, mk, detail, par = TR.locate(tgt, path, "")
            if not found and path[-1][0] == "abs" and path[-1][1][1] and not path[-1][1][2]:
                # "Absatz 1e" written for Abs. 1 Bst. e
                n_, l_, _ = path[-1][1]
                f2 = TR.locate(tgt, path[:-1] + [("abs", (n_, "", "")), ("bst", ("", l_, ""))], "")
                if f2[0]:
                    found, tstr, live, mk, detail, par = f2
            if not found and it.alt is not None:
                f2 = TR.locate(tgt, it.alt, "")
                if f2[0]:
                    found, tstr, live, mk, detail, par = f2
            disp = TR.fmt_path(path)
            if found:
                segs = tstr.split("/")
                eid = None
                for k in range(1, len(segs) + 1):  # the first repealed level on the path, else the target
                    pre = "/".join(segs[:k])
                    if not tgt.skel.get(pre, True):
                        eid = tree.eid_for(pre, False)
                        break
                out.append((eid or tree.eid_for(tstr, True), disp))
            else:
                unmodelled = ((mk == "abs" and par not in tgt.has_para) or (mk in ("bst", "ziff") and par not in tgt.has_lbl))
                out.append((None if unmodelled else tstr, disp))
    return out


def repeal_date_of_stub(fed, lang, eid, cache={}):
    """Date a repealed provision stopped applying, from its footnote ("mit Wirkung seit 1. Jan. 2013")."""
    key = (fed.actid, lang, eid)
    if key in cache:
        return cache[key]
    import xml.etree.ElementTree as ET
    import cantonal_dates as D
    man = TR.load_manifest() if "man" not in cache else cache["man"]
    cache["man"] = man
    res = ""
    m = man.get(("https://fedlex.data.admin.ch/" + fed.id, lang))
    if m:
        root = ET.fromstring((ROOT / m["path"]).read_bytes())
        for el in root.iter():
            if el.get("eId") == eid:
                txt = " ".join(" ".join(n.itertext()) for n in el.iter() if isinstance(n.tag, str) and TR.pa.local(n.tag) == "authorialNote")
                pat = {"de": r"(?:mit Wirkung (?:seit|ab|auf den)|in Kraft seit)\s+",
                       "fr": r"(?:avec effet (?:au|dès le|depuis le)|en vigueur depuis le)\s+",
                       "it": r"(?:con effetto (?:dal|a contare dal|al)|in vigore dal)\s+"}[lang]
                for mm in re.finditer(pat, txt):
                    ds = D.dates_in(txt[mm.end():mm.end() + 30], lang)
                    if ds and ds[0][0] == 0 and ds[0][4]:
                        res = f"{ds[0][4]:04d}-{ds[0][3]:02d}-{ds[0][2]:02d}"
                break
    cache[key] = res
    return res


CLASS_OF = {0: "not_in_index", 1: "act_repealed", 2: "act_outside_corpus", 4: "article_absent", 5: "article_repealed", 6: "ok"}
COLS = ["canton", "lang", "number", "citing_status", "where", "context", "level", "span", "target_sr", "target_id",
        "target_eid", "target_title", "shared", "status", "class", "repeal_date", "age_days", "reason", "source", "page", "excerpt"]


def excerpt(text, a, b, n=110):
    s, e = max(0, a - n), min(len(text), b + n)
    return ("…" if s else "") + " ".join(text[s:e].split()) + ("…" if e < len(text) else "")


PDF_TEXT = {"pdf-copy", "zh-pdf", "ju-pdf", "lexwork-pdf", "lexfind-pdf"}  # text extracted from a PDF (tools/cantonal_text.py)


def act_refs(R, segs, abbrs, numbers, cnames=frozenset(), pdf=False):
    """Rows (dicts) for all federal references in one act's segments. In text extracted from a PDF the
    provision heading runs into its title ("Art. 10 Rechtsschutz"); the designation that opens the
    provision (the segment's own `where`) is blanked so it is not read as a citation."""
    rows = []
    clause = {w for w, k, t in segs if k == "body" and w and T.CLAUSE.search(t)}
    for where, kind, text in segs:
        if not re.search(r"\d", text):
            continue
        if pdf and kind == "body" and where:
            m = T.DESIG.match(text)
            if m and T.where_of(text) == where:
                text = " " * m.end() + text[m.end():]
        in_clause = (where in clause) if kind == "body" else bool(T.CLAUSE.search(text))
        in_preamble = kind == "body" and where == "" and bool(T.PREAMBLE.match(text))
        refs = chain_refs(R, text, abbrs, numbers, cnames) if kind == "body" else []
        taken = [(a, e) for a, e, *_ in refs]
        refs += act_level_refs(R, text, kind, taken, numbers)
        for a, e, aid, items, shared, why in refs:
            base = {"where": where, "context": kind, "level": "article" if items else "act", "span": " ".join(text[a:e].split()),
                    "shared": int(bool(shared)), "excerpt": excerpt(text, a, e), "in_clause": in_clause,
                    "in_preamble": in_preamble}
            fed = R.fed.get(aid) if aid else None
            if fed is not None and INTERCANTONAL_TITLE.match(fed.title or ""):
                why, fed = f"intercantonal agreement published in the SR (not a federal act): SR {fed.sr}", None
            if fed is None:
                rows.append(dict(base, target_sr="", target_id="", target_eid="", target_title="", status="", cls="unresolved",
                                 reason=why or "act not determined"))
                continue
            targets = [("", "")]
            if items and fed.in_index and fed.in_force and fed.in_corpus:
                targets = item_targets(R, fed, items)
            for eid, disp in targets:
                if eid is None:
                    rows.append(dict(base, target_sr=fed.sr, target_id=fed.id, target_eid="", target_title=fed.title, status="",
                                     cls="unresolved", reason=f"provision level not modelled in the federal tree: {disp}"))
                    continue
                if eid == "beyond":
                    rows.append(dict(base, target_sr=fed.sr, target_id=fed.id, target_eid="", target_title=fed.title, status="",
                                     cls="unresolved", reason=f"article number beyond the federal act's last article (another act of that name?): {disp}"))
                    continue
                tree = R.tree(fed.actid) if (fed.in_corpus and eid) else None
                st = status_of(fed, tree, eid)
                cls = CLASS_OF[st]
                if st == 1:  # not in force: Fedlex says why (3 = no longer in force; 1 = no longer published in the SR; none)
                    cls = {"3": "act_repealed", "1": "act_no_longer_in_sr"}.get(fed.fstatus, "act_status_unknown")
                rows.append(dict(base, target_sr=fed.sr, target_id=fed.id, target_eid=eid, target_title=fed.title, status=st,
                                 cls=cls, reason=why, module=fed.module if fed.in_corpus else None))
    return own_abbreviations(R, segs, rows)


LAW_WORD = re.compile(r"gesetz|verordnung|reglement|beschluss|konkordat|vereinbarung|\bloi\b|ordonnance|\bcode\b|règlement|"
                      r"arrêté|concordat|convention|\blegge\b|ordinanza|codice|regolamento|decreto|concordato", re.I)
TITLE_STOP = re.compile(r"(?:bundes)?(?:gesetz|gesetzes|verordnung|beschluss|beschlusses)|reglement|ordonnance|ordinanza|règlement|"
                        r"regolamento|arrêtés?|decreto|fédérales?|federale|eidgenössisch\w*|schweiz\w*|suisse|svizzer\w*|bundesrat\w*|bundesbeschluss\w*|unter|"
                        r"betreffend|concernant|concernente|relativ\w*|januar|februar|märz|april|juni|juli|august|september|oktober|"
                        r"mars|juin|août|mai|"
                        r"november|dezember|janvier|février|avril|juillet|octobre|décembre|gennaio|febbraio|marzo|aprile|maggio|"
                        r"giugno|luglio|agosto|settembre|ottobre|dicembre|über|sowie|durch|leggi?|lois?|dans|pour|avec|entre|eine[mnrs]?|oder|sind|"
                        r"nach|gegen|sulla|sulle|sugli|della|delle|degli|dello|alla|alle|nella|nelle|codice|code|traité|accordo|dalla")


def title_words(fed):
    """Distinctive words (4 letters or more; stems of up to 6 letters) of a federal act's title and short title."""
    words = (re.sub(r"^bundes(?=\w{4})", "", w.lower()) for w in re.findall(r"[^\W\d_]{4,}", f"{fed.title} {fed.short or ''}")
             if not TITLE_STOP.fullmatch(w.lower()))
    return {w[:6] for w in words}  # "Bundesverfassung": "verfas" (every federal title has "Bundes...")


def names_act(definition, fed):
    """Does the text an act gives for an abbreviation name this federal act (a distinctive title word, or its date)?"""
    d = definition.lower()
    if any(w in d for w in title_words(fed)):
        return True
    return bool(fed.date and str(fed.date[2]) in d and re.search(rf"\b{fed.date[0]}\b", d))


def short_names(fed):
    """One-word names in the title's brackets ("Luftfahrtgesetz" in "(Luftfahrtgesetz, LFG)")."""
    return [p.strip() for g in TR._PAREN_RE.findall(fed.title or "") for p in re.split(r"[;,]", g)
            if re.fullmatch(r"[A-ZÄÖÜ][a-zäöüß]{6,}", p.strip())]


def abbr_fits(abbr, name):
    """German convention for two-letter abbreviations: the name's first letter and the initial of its head noun
    ("LG": Luftfahrtgesetz, "AG": Arbeitsgesetz). Longer abbreviations are not guessed from a name."""
    a, n = abbr.lower(), name.lower()
    head = "g" if n.endswith(("gesetz", "gesetzbuch")) else "v" if n.endswith("verordnung") else None
    return len(a) == 2 and head is not None and a == n[0] + head


def own_abbreviations(R, segs, rows):
    """An abbreviation means what the citing act says it means. Article-level references attached to a federal
    act by an abbreviation become unresolved (never re-attached elsewhere) when
      (1) the act defines the abbreviation itself ("... vom 26. November 2003 (LG)", "LG = Bundesgesetz über die
          Luftfahrt") and no definition names the matched act, or
      (2) (German) the matched act is not in force, the act cites it nowhere else, and it cites an act in force
          whose name the abbreviation also fits ("Art. 48 des Luftfahrtgesetzes" ... "Art. 28 LG").
    """
    text = "\n".join(t for _, _, t in segs)
    cited = collections.defaultdict(list)  # actid -> spans resolved to it
    for r in rows:
        if r["target_id"]:
            cited[r["target_id"].replace("/", "_")].append(r["span"])
    for r in rows:
        if r["level"] != "article" or not r["target_id"] or r["cls"] == "unresolved":
            continue
        toks = r["span"].strip(" ,();.:").split()
        ab = toks[-1].strip(" ,();.:") if toks else ""
        if not ab or (ab,) not in R.names.abbr:
            continue
        fed = R.fed[r["target_id"].replace("/", "_")]
        defs = []
        # "(LG)" or "(Landwirtschaftsgesetz, LG)" after a title (a bracket with a number is a citation, not a definition)
        for m in re.finditer(r"\((?:[^()\d]{0,60},\s*)?" + re.escape(ab) + r"\)", text):
            pre = text[max(0, m.start() - 200):m.end()]
            d = " ".join(pre[max(pre.rfind(";"), pre.rfind("\n\n")) + 1:].split())
            if LAW_WORD.search(d[-160:]):
                defs.append((d, d[-90:]))
        for m in re.finditer(r"(?<![\w(])" + re.escape(ab) + r"\s*=\s*([^\n;]{8,160})", text):  # "LG = Bundesgesetz über ..."
            d = " ".join(m.group(1).split())
            if LAW_WORD.search(d[:60]):
                defs.append((d, f"{ab} = {d[:80]}"))
        named = [d for d, _ in defs if names_act(d, fed)]
        if defs and not named:
            r.update(cls="unresolved", status="", reason=f"the act defines {ab} itself: {defs[0][1]}")
            continue
        if R.lang != "de" or fed.in_force or named:
            continue
        if any(not s.strip(" ,();.:").endswith(ab) for s in cited[fed.actid]):
            continue  # the act names the matched act also without the abbreviation
        other = [(nm, a) for a in sorted(cited) if a != fed.actid and a in R.fed and R.fed[a].in_force
                 for nm in short_names(R.fed[a]) if abbr_fits(ab, nm)]
        if other:
            nm, a = other[0]
            r.update(cls="unresolved", status="", reason=f"{ab} also fits {nm} (SR {R.fed[a].sr}), which this act cites")
    return rows


def age_of(R, row):
    if row["cls"] == "act_repealed":
        d = R.fed[row["target_id"].replace("/", "_")].no_longer
    elif row["cls"] == "article_repealed":
        d = repeal_date_of_stub(R.fed[row["target_id"].replace("/", "_")], R.lang, row["target_eid"])
    else:
        return "", ""
    if not d:
        return "", ""
    return d, (SNAPSHOT - datetime.date.fromisoformat(d)).days


def final_class(row, citing):
    c = row["cls"]
    if c in ("act_repealed", "article_repealed") and row["age_days"] != "" and row["age_days"] < 365:
        c = "recent_lt_1y"
    if c not in ("ok", "unresolved") and row["in_clause"]:
        c = "in_repeal_amend_or_transition_clause"
    elif c not in ("ok", "unresolved") and row["in_preamble"]:
        c = "in_preamble"
    if c not in ("ok", "unresolved") and row["context"] == "note":
        c = "note_" + c
    if c not in ("ok", "unresolved") and citing != "in_force":
        c = "citing_not_in_force" if citing in ("abrogated", "not_on_portal") else "citing_status_unknown"
    return c


def lean_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def ident(number):
    return "x_" + re.sub(r"[^A-Za-z0-9]", lambda m: "_" if m.group(0) == "." else f"_{ord(m.group(0)):x}_", number)


def write_lean(mod, CT, lang, acts, what="read by the numbering check"):
    """acts: [(number, [row])]; rows with a status go to the kernel."""
    imports = sorted({r["module"] for _, rows in acts for r in rows if r.get("module") and r["target_eid"]})
    dl = ["import ChLaw.Refs.Basic\n" + "".join(f"import ChLaw.D.{m}\n" for m in imports) +
          f"\n/-! GENERATED by `python3 -I tools/cantonal_fedrefs.py` -- do not edit.\n"
          f"Resolved references to federal acts in the acts of {CT} ({lang})"
          f"{'' if what == 'read by the numbering check' else ' ' + what}. -/\n\n"
          f"set_option maxRecDepth 100000\nset_option maxHeartbeats 0\n\nnamespace ChLaw.Refs.D.{mod}\nopen ChLaw ChLaw.Refs\n"]
    cl = [f"import ChLaw.Refs.D.{mod}\nimport ChLaw.Index\n\n/-! GENERATED by `python3 -I tools/cantonal_fedrefs.py` -- do not edit. -/\n\n"
          f"set_option maxRecDepth 100000\nset_option maxHeartbeats 0\n\nnamespace ChLaw.Refs.C.{mod}\nopen ChLaw ChLaw.Refs\n"]
    for number, rows in acts:
        nm = ident(number)
        refs, seen = [], set()
        for r in rows:
            if r["status"] == "":
                continue
            k = (r["where"], r["target_id"], r["target_eid"])
            if k in seen:
                continue
            seen.add(k)
            refs.append(r)
        act = lambda r: f"ChLaw.D.{r['module']}.{lang}" if (r.get("module") and r["target_eid"]) else "noAct"
        dl.append(f"/-- {CT} {number} -/\nnoncomputable def {nm} : List FRef := [" + ",\n  ".join(
            f"⟨{lean_str(r['where'])}, {lean_str(lang)}, {lean_str(r['target_id'])}, {enc(r['target_id'])}, "
            f"{lean_str(r['target_eid'])}, {enc(r['target_eid'])}, {act(r)}⟩" for r in refs) + "]")
        bad = [r for r in refs if r["status"] != 6]
        ok = len(refs) - len(bad)
        claim = "([" + ", ".join(f"({r['status']}, {lean_str(r['where'])}, {lean_str(r['target_id'])}, {lean_str(r['target_eid'])})" for r in bad) + f"], {ok})"
        cl.append(f"theorem {nm}_keys : fkeysOk D.{mod}.{nm} = true := by decide +kernel")
        cl.append(f"theorem {nm}_ok : refReport Index.ix D.{mod}.{nm} = {claim} := by decide +kernel")
    dl.append(f"\nend ChLaw.Refs.D.{mod}\n")
    cl.append(f"\nend ChLaw.Refs.C.{mod}\n")
    (LEAN / "D").mkdir(parents=True, exist_ok=True)
    (LEAN / "C").mkdir(parents=True, exist_ok=True)
    (LEAN / "D" / f"{mod}.lean").write_text("\n".join(dl))
    (LEAN / "C" / f"{mod}.lean").write_text("\n".join(cl))


def write_all():
    mods = sorted(p.stem for p in (LEAN / "C").glob("*.lean")) if (LEAN / "C").is_dir() else []
    (LEAN / "All.lean").write_text("-- GENERATED by `python3 -I tools/cantonal_fedrefs.py` / `tools/cantonal_canrefs.py` -- do not edit.\n"
                                   "import ChLaw.Refs.Basic\n" + "".join(f"import ChLaw.Refs.C.{m}\n" for m in mods))


def intercantonal(CT, lang, number, status):
    """Whether the act is an intercantonal agreement (official title, else the rendering's category). In one,
    "IKV" is the agreement itself ("Anhang gemäss Art. 12ter Abs. 1 IKV" in the 1993 diploma agreement), not
    the federal Instruktionskorps ordinance of 1990."""
    if INTERCANTONAL_TITLE.match((status.get((CT, number)) or {}).get("title") or ""):
        return True
    p = ARFA / CT.lower() / lang / f"{number}.md"
    head = p.read_text(encoding="utf-8", errors="replace")[:1500] if p.exists() else ""
    title = re.search(r"^title: '?(.*)$", head, re.M)
    return bool(re.search(r"^category_type: '?Interkantonal", head, re.M) or (title and INTERCANTONAL_TITLE.match(title.group(1))))


def run(acts, langs=("de", "fr", "it"), write=True, show=False, prefix=""):
    import cantonal_status as S
    status = S.load()
    abbrs, numbers = canton_abbrs(), canton_numbers()
    cnames = {}
    pages = {**T.textonly_pages(), **T.official_pages()}
    all_rows, summ = [], {"cantons": {}}
    for lang in langs:
        R = Resolver(lang)
        for CT, names in canton_names(R.cfg, lang).items():
            cnames[(CT, lang)] = names
        by_mod = collections.defaultdict(list)
        for a in acts:
            if a[1] == lang:
                by_mod[a[0]].append(a)
        for CT in sorted(by_mod):
            c = collections.Counter()
            lean_acts = []
            for ct, lg, number, source in by_mod[CT]:
                segs = T.read_act(ct, lg, number, source)
                if segs is None:
                    c["text_missing"] += 1
                    continue
                own = abbrs[CT] | ({"IKV"} if intercantonal(CT, lang, number, status) else set())
                rows = act_refs(R, segs, own, numbers[CT], cnames.get((CT, lang), frozenset()), pdf=source in PDF_TEXT)
                citing = (status.get((CT, number)) or {}).get("official_status", "unknown")
                page = pages.get((CT, lang, number)) or (f"https://github.com/benjamin-arfa/swiss-law/blob/main/ch/{ct.lower()}/{lang}/{number}.md"
                                                          if source in ("arfa", "ne-rendering") else "")
                c["acts"] += 1
                for r in rows:
                    r["repeal_date"], r["age_days"] = age_of(R, r)
                    r["class"] = final_class(r, citing)
                    r.update(canton=CT, lang=lang, number=number, citing_status=citing, source=source, page=page)
                    c[f"refs_{r['level']}"] += 1
                    c[f"class_{r['class']}"] += 1
                    if show:
                        print(f"   {r['class']:22} {r['where']:9} {r['span'][:60]!r:62} -> {r['target_sr']} {r['target_eid']} [{r['reason'][:60]}]  {r['excerpt'][:140]}")
                if show:
                    print(f"== {CT} {lang} {number} ({source}, {citing}): {len(rows)} references")
                lean_acts.append((number, rows))
                all_rows.extend(rows)
            if write and lean_acts:
                write_lean(f"{prefix}{CT}_{lang}", CT, lang, lean_acts,
                           "read for the text checks only (text extracted from PDFs)" if prefix else "read by the numbering check")
            summ["cantons"][f"{CT}/{lang}"] = dict(sorted(c.items()))
            print(CT, lang, dict(sorted(c.items())), flush=True)
    return all_rows, summ


def write_results(rows, summ, res=RES, stem=""):
    """refs.csv.gz, findings.csv and summary.json (or <stem>refs.csv.gz, ... in `res`)."""
    res.mkdir(parents=True, exist_ok=True)
    rows.sort(key=lambda r: (r["canton"], r["lang"], r["number"], r["where"], r["span"], r["target_id"], r["target_eid"]))
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLS)
    for r in rows:
        w.writerow([r.get(k if k != "class" else "class", "") for k in COLS])
    with gzip.GzipFile(res / f"{stem}refs.csv.gz", "wb", mtime=0) as f:
        f.write(buf.getvalue().encode())
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLS)
    for r in rows:
        if r["class"] not in ("ok", "unresolved"):
            w.writerow([r.get(k, "") for k in COLS])
    (res / f"{stem}findings.csv").write_text(buf.getvalue())
    tot = collections.Counter()
    for v in summ["cantons"].values():
        tot.update(v)
    summ["total"] = dict(sorted(tot.items()))
    ages = sorted(int(r["age_days"]) for r in rows if r["age_days"] != "")  # set for repealed acts and articles only (age_of)
    if ages:
        q = lambda p: ages[min(len(ages) - 1, int(p * len(ages)))]
        summ["age_days"] = {"n": len(ages), "median": ages[len(ages) // 2], "p10": q(0.1), "p25": q(0.25), "p75": q(0.75), "p90": q(0.9),
                            "lt_1y": sum(a < 365 for a in ages), "1_5y": sum(365 <= a < 5 * 365 for a in ages),
                            "5_10y": sum(5 * 365 <= a < 10 * 365 for a in ages), "ge_10y": sum(a >= 10 * 365 for a in ages)}
    summ["snapshot"] = SNAPSHOT.isoformat()
    (res / f"{stem}summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


def cmd_only(keys):
    """Redo some cantons/languages (keys like NE_fr) and merge them into the results of `all`."""
    done = {tuple(k.split("_")) for k in keys}
    rows, summ = run([a for a in T.act_list() if (a[0], a[1]) in done], tuple(sorted({k[1] for k in done})))
    with gzip.open(RES / "refs.csv.gz", "rt", newline="") as f:
        old = [r for r in csv.DictReader(f) if (r["canton"], r["lang"]) not in done]
    old_s = json.loads((RES / "summary.json").read_text())
    summ["cantons"] = dict(sorted(({k: v for k, v in old_s["cantons"].items() if tuple(k.split("/")) not in done}
                                   | summ["cantons"]).items()))
    write_results(old + rows, summ)
    write_all()
    print(json.dumps(summ["total"], indent=1))


def cmd_textonly():
    for p in (LEAN / "D").glob("T_*.lean"):
        p.unlink()
        (LEAN / "C" / p.name).unlink(missing_ok=True)
    rows, summ = run(T.textonly_list(), prefix="T_")
    write_results(rows, summ, RES_T, "fedrefs_")
    write_all()
    print("textonly", json.dumps(summ["total"], indent=1))


def pick(per, langs):
    rng = random.Random(SEED)
    by = collections.defaultdict(list)
    for a in T.act_list():
        if a[1] in langs:
            by[(a[0], a[1])].append(a)
    out = []
    for k in sorted(by):
        out += sorted(rng.sample(by[k], min(per, len(by[k]))))
    return out


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    langs = tuple(sys.argv[sys.argv.index("--lang") + 1].split(",")) if "--lang" in sys.argv else ("de", "fr", "it")
    if cmd == "pilot":
        rows, summ = run(pick(3, langs), langs, write=False, show=True)
        print(json.dumps(collections.Counter(r["class"] for r in rows), indent=1))
    elif cmd == "all":
        rows, summ = run(T.act_list(), langs)
        write_results(rows, summ)
        cmd_textonly()
        print(json.dumps(summ["total"], indent=1))
    elif cmd == "only":
        cmd_only([k for k in sys.argv[2:] if not k.startswith("--")])
    elif cmd == "textonly":
        cmd_textonly()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
