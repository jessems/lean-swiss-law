#!/usr/bin/env python3
"""Plain-text references from a cantonal act to acts of the same canton (Check 3).

    python3 -I tools/cantonal_canrefs.py pilot     3 acts per canton (fixed seed), every reference printed
    python3 -I tools/cantonal_canrefs.py all       every act of the checkable cantons -> Lean + results
    python3 -I tools/cantonal_canrefs.py only TI_it   redo these canton/language pairs and merge into the results
    python3 -I tools/cantonal_canrefs.py textonly  the text-only layer (results/cantons/textonly/acts.csv): modules
                                                   CRT_<CT>_<lang>, results/cantons/textonly/canrefs_*

Checked: the cantons whose official status source is readable with repealed acts and dates (the LexWork
portals, tools/cantonal_status.py), and Ticino. Ticino's official index (RLeggi "elenco atti") lists the acts in
force only; its archived states since 2013 (tools/ti_history.py) give the acts that left it, each with the window
in which it left (last listed, first missing). Ticino's index is therefore: the current index (in force), the acts
that left it since 2013 (status 1, class target_not_in_force, the window's end as the date: an upper bound, so
`recent_lt_1y` when it is less than a year before the snapshot), and the old numbers of before 2019 that continue
under one current number (with that act's status). A number never listed since 2013 is target_not_found (it may
also be an act that left the collection before 2013). Geneva, Vaud, Zurich and Jura give the status of their acts in
force only, Neuchâtel's portal publishes no status index and Schwyz is not crawled: for these six (`LEXFIND_INDEX`)
the index is the status table (results/cantons/status/<CT>.csv) completed by the acts LexFind lists with no version
in force, dated by the end of their last version (tools/lexfind.py versions CT --inactive); the reason of a reference
to such an act says the repeal comes from LexFind. Enactment dates come from each act's own heading (its title ends
with its date, or Neuchâtel's heading starts with it) and LexFind's version history; a reference by title must name
the kind of act the target's title names first ("loi" is not "décret"), and German titles are compared without
genitive endings ("des Polizeigesetzes" / "Polizeigesetz"). Geneva's numbers are also read without a prefix
("(LaCC; E 1 05)"), leaving out an act's own number in its heading.

What is a reference (decided here, not by the kernel):
  number     the canton's systematic collection and a number: "BSG 661.11", "SG 371.100",
             "SRL Nr. 2", "sGS 951.1", "GS IV G/5/10" (one list of prefixes per canton, `PREFIX`;
             chronological collections such as BL/AI "GS 2024.003" are not systematic and not read).
  title      a dated title of a cantonal act in the body ("Gesetz vom 18. Mai 2011 über ...",
             "loi du 21 novembre 2002 sur ..."): resolved by the act's enactment date in the
             rendering's front matter and the portal's records, and by the words of its title; a
             federal marker (Bundes-, fédéral, federale) excludes it (that is Check 2).
  abbreviation  an abbreviation of an act of the canton after "§ n" / "Art. n" ("§ 5 EG ZGB"); one
             that also names a federal act is left to Check 2.
Target status (kernel, the federal `linkStatus` on a per-canton index of the portal's acts):
0 = not in the canton's official index, 1 = repealed, 3 = in force. Classes (never merged):
target_repealed, target_not_found, target_not_in_force (Ticino: status 1, the act left the official index of acts in force), unresolved, recent_lt_1y (repealed less than a year before the
snapshot), in_repeal_amend_or_transition_clause (the citing provision repeals or amends the target: "Folgende
Erlasse werden aufgehoben", "wird wie folgt geändert", transitional rules keeping old law), in_preamble
(the act's ingress), note_* (the reference is in a footnote or
editorial note), citing_not_in_force (the citing act's official status is not in force).

Outputs: ChLaw/Refs/Cantons/IX_<CT>.lean (the canton's checked index), ChLaw/Refs/{D,C}/CR_<CT>_<lang>.lean,
results/cantons/canrefs/{refs.csv.gz, findings.csv, summary.json}.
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
import cantonal_status as S  # noqa: E402

LEAN = ROOT / "ChLaw" / "Refs"
RES = ROOT / "results" / "cantons" / "canrefs"
RES_T = ROOT / "results" / "cantons" / "textonly"
ARFA = ROOT / ".cache" / "swiss-law-arfa" / "ch"
SNAPSHOT = datetime.date.fromisoformat((ROOT / "SNAPSHOT").read_text().strip())
SEED = 20261211

PREFIX = {"AG": ["SAR"], "AI": ["GS"], "AR": ["bGS"], "BE": ["BSG", "RSB"], "BL": ["SGS"], "BS": ["SG"],
          "FR": ["SGF", "RSF"], "GL": ["GS"], "GR": ["BR", "CSC"], "LU": ["SRL Nr\\.", "SRL"], "NW": ["NG"],
          "OW": ["GDB"], "SG": ["sGS"], "SH": ["SHR"], "SO": ["BGS"], "TG": ["RB"], "UR": ["RB"], "ZG": ["BGS"],
          "VS": ["RS/VS", "SGS/VS", "RSVS"], "TI": ["RL"],
          "ZH": ["LS"], "JU": ["RSJU"], "NE": ["RSN"], "SZ": ["SRSZ"], "VD": ["BLV", "RSV"], "GE": ["rs/GE", "RSG"]}
IN_FORCE_ONLY = {"TI"}  # the official index lists acts in force only; the acts that left it come from its archived states
# Cantons whose official source lists the acts in force only (GE, VD, ZH, JU) or no index at all (NE; SZ is not crawled):
# the index of targets is the official status table (results/cantons/status/<CT>.csv) completed by LexFind's acts
# with no version in force, dated by LexFind's version history (tools/lexfind.py).
LEXFIND_INDEX = {"GE": "fr", "VD": "fr", "NE": "fr", "ZH": "de", "JU": "fr", "SZ": "de"}
NOT_CHECKABLE = {}
NUM = r"(\d{1,4}(?:\.\d+)*(?:[a-z])?|[IVX]+ [A-Z](?:/\d+)+)"
# numbers of another shape: Schwyz "SRSZ 140.110" (not "SRSZ 1.1.2015", the date of an edition), Geneva "E 1 05",
# "B 5 10.17", cited mostly without a prefix ("(LaCC; E 1 05)")
NUM_BY = {"SZ": r"(\d{3}\.\d{3}(?:\.\d+)?)", "GE": r"([A-L] \d{1,2} \d\d(?:\.\d\d)?)"}
BARE = {"GE"}  # numbers are also read without a prefix; a reference of an act to its own number is then left out
LAW = {"de": r"(?:\w*[Gg]esetz(?:es|buch(?:es)?)?|\w*[Vv]erordnung|\w*[Dd]ekret(?:s|es)?|\w*[Rr]eglement(?:s|es)?|\w*[Bb]eschluss(?:es)?|"
             r"\w*[Vv]erfassung|\w*[Oo]rdnung|\w*[Vv]ereinbarung|\w*[Kk]onkordat(?:s|es)?)",
       "fr": r"(?:loi|règlement|arrêté|ordonnance|décret|constitution|concordat|convention)",
       "it": r"(?:legge|regolamento|decreto|ordinanza|costituzione|concordato|convenzione)"}
PREP = {"de": r"vom", "fr": r"du", "it": r"del(?:l['’])?"}
STOP = {"gesetz", "gesetzes", "verordnung", "vom", "über", "betreffend", "loi", "règlement", "arrêté", "ordonnance", "legge",
        "regolamento", "decreto", "esecutivo", "legislativo", "ordinanza", "cantonale", "kantonale", "kantonalen", "kantons", "canton", "cantone"}
CLAUSE = T.CLAUSE
FEDERAL = re.compile(r"bundes|eidgen|schweizerisch|fédéral|federal|suisse|svizzer|interkantonal|intercantonal", re.I)


def enc(s):
    n = 0
    for ch in s:
        n = n * 1114112 + ord(ch)
    return n


def lean_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def ident(number):
    return "x_" + re.sub(r"[^A-Za-z0-9]", lambda m: "_" if m.group(0) == "." else f"_{ord(m.group(0)):x}_", number)


class Canton:
    """The canton's official index (portal) and what is needed to resolve titles and abbreviations."""

    def __init__(self, CT):
        self.CT = CT
        self.index = {}  # number -> (in force, abrogation date, title)
        self.dates = collections.defaultdict(set)  # (d, m, y) -> numbers
        self.abbr = collections.defaultdict(set)
        self.titles = collections.defaultdict(set)
        if CT == "TI":
            import official_reader as O
            import cantonal_dates as D
            self.plang = "it"
            import ti_history as TH
            self.window, self.alias = {}, {}
            titles = []
            for _, nr, title in O.ti_index():
                assert nr not in self.index
                self.index[nr] = (True, "", title)
                titles.append((nr, title))
            hist = ROOT / "results" / "cantons" / "ti_history"
            with open(hist / "history.csv", newline="") as f:
                for r in csv.DictReader(f):
                    if r["renumbered_to"] or r["number"] in self.index:
                        continue
                    self.index[r["number"]] = (False, r["gone_by"], r["title"])
                    self.window[r["number"]] = (r["last_seen"], r["gone_by"])
                    titles.append((r["number"], r["title"]))
            with open(hist / "oldnumbers.csv", newline="") as f:
                for r in csv.DictReader(f):
                    if r["number"] in self.index and r["old_number"] not in self.index:
                        # for an old number written in the text only: the act's title resolves to its current number
                        self.index[r["old_number"]] = self.index[r["number"]][:2] + (r["title"],)
                        self.alias[r["old_number"]] = r["number"]
            for nr, title in titles:
                d, _ = TH.title_key(title)
                if d:
                    self.dates[(d[2], d[1], d[0])].add(nr)
        elif CT in LEXFIND_INDEX:
            self.plang = LEXFIND_INDEX[CT]
            self.lexfind_index()
        else:
            host, self.plang = S.LEXWORK[CT.lower()]
            idx = S.portal_index(CT.lower(), table_fallback=True)
            st = {k[1]: v for k, v in S.load().items() if k[0] == CT}
            for nr, (title, ab) in sorted(idx.items()):
                r = st.get(nr, {})
                self.index[nr] = (not ab, r.get("abrogation_date", "") if ab else "", title)
        # enactment dates and abbreviations (rendering front matter of every language; portal records)
        import cantonal_dates as D
        heading_date = {}  # the rendering's copy of the portal's date line ("vom 02.11.2011 (Stand 01.03.2021)")
        for lang_dir in sorted((ARFA / CT.lower()).iterdir()) if (ARFA / CT.lower()).is_dir() else []:
            for p in lang_dir.rglob("*.md"):
                head = p.read_text(encoding="utf-8", errors="replace")[:3000]
                m = re.search(r"^systematic_number: '?([^'\n]+)'?", head, re.M)
                nr = m.group(1).strip() if m else str(p.relative_to(lang_dir).with_suffix(""))
                if lang_dir.name == self.plang:
                    m = re.search(r"^(?:vom|du|del) (\d{1,2})\.(\d{1,2})\.(\d{4}) \((?:Stand|état au|stato)", head, re.M | re.I)
                    if m:
                        heading_date[nr] = tuple(map(int, m.groups()))
                    elif self.plang == "de":  # a PDF's heading: "von der Regierung erlassen am 18. April 2006"
                        m = re.search(r"\b(?:erlassen|angenommen|beschlossen)\s+am\s+(\d{1,2})\.\s*([A-Za-zä]+)\s+(\d{4})", head)
                        mon = D.MONTHS_BY_LANG["de"].get(m.group(2).lower()) if m else None
                        if mon:
                            heading_date[nr] = (int(m.group(1)), mon, int(m.group(3)))
                m = re.search(r"^enactment_date: '?(\d{4})-(\d\d)-(\d\d)", head, re.M)
                if m:
                    self.dates[(int(m.group(3)), int(m.group(2)), int(m.group(1)))].add(nr)
                m = re.search(r"^abbreviation: '?([^'\n]+)'?", head, re.M)
                if m:
                    for piece in re.split(r"[;,]", m.group(1)):
                        if 2 <= len(piece.strip()) <= 20:
                            self.abbr[piece.strip()].add(nr)
                m = re.search(r"^title: (.*)$", head, re.M)
                if m:
                    self.titles[nr].add(m.group(1))
        for nr in self.index:
            p = S.raw_path(CT.lower(), self.plang, nr)
            if not p.exists() and nr in heading_date and CT.lower() in S.LEXWORK and not self.index[nr][0]:
                # the status table caches the portal record of each repealed act; where it is missing (BE, GR do not
                # answer this server), the same date line as the rendering prints it
                self.dates[heading_date[nr]].add(nr)
            if p.exists():
                try:
                    t = (json.loads(p.read_bytes()).get("text_of_law") or {})
                except ValueError:
                    t = {}
                m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", t.get("text_of_law_dates_str") or "")
                if m:
                    self.dates[(int(m.group(1)), int(m.group(2)), int(m.group(3)))].add(nr)
                if t.get("abbreviation"):
                    self.abbr[t["abbreviation"].strip()].add(nr)
            self.titles[nr].add(self.index[nr][2])
        self.rflag = {}
        for nr, (flag, rdate) in S.rendering_acts(CT.lower(), self.plang).items():
            self.rflag[nr] = ("repealed" + (f" {rdate}" if rdate else "")) if flag.lower() == "false" else "in force"
        pre = "|".join(PREFIX.get(CT, []))
        num = NUM_BY.get(CT, NUM)
        self.num_re = re.compile(r"(?<![\w/])(" + pre + r")" + ("?" if CT in BARE else "") + r"\s*" + num + r"(?![\w.]*\d)") \
            if pre else None
        self.build_abbr_re()

    def build_abbr_re(self):
        # abbreviations only (two capitals at least: "EG ZGB", "IVöB"); a short title in words ("Strafprozessordnung")
        # is often a federal act's name too
        good = sorted((a for a, ns in self.abbr.items() if a and sum(ch.isupper() for ch in a) >= 2 and len(a) <= 16),
                      key=len, reverse=True)
        self.abbr_re = re.compile(r"(?:§§?|Art\.|Artikel|art\.|article|articolo)\s*\d+[a-z]*[^.;§]{0,50}?(?<![\w-])(" +
                                  "|".join(re.escape(a) for a in good) + r")(?![\w-])") if good else None

    def lexfind_index(self):
        """The official status table, completed by LexFind's acts with no version in force (repealed, dated by the
        end of their last version when LexFind's version history is cached). Enactment dates: LexFind's
        `family_active_since` (cached act records) and dates in the titles; each act's own heading adds its date
        while the acts are read (`front`)."""
        import lexfind as LF
        CT = self.CT
        self.src = {}
        official = {nr: r for (ct, nr), r in S.load().items() if ct == CT}
        lf = collections.defaultdict(list)
        for r in LF.load_index(CT):
            if r["number"]:
                lf[LF.norm(r["number"])].append(r)
        for nr, r in official.items():
            st = r["official_status"]
            if st not in ("in_force", "abrogated") and nr in lf:  # unknown: LexFind decides
                st = "in_force" if any(x["is_active"] == "true" for x in lf[nr]) else "abrogated"
            # an act of the official collection with an unknown status counts as in force
            self.index[nr] = (st != "abrogated", r["abrogation_date"] if st == "abrogated" else "", r["title"])
            self.src[nr] = r["source"]
        for nr, rs in sorted(lf.items()):
            recs = [LF.CACHE / "tol" / f"{x['lexfind_id']}.json" for x in rs]
            recs = [json.loads(q.read_bytes()) for q in recs if q.exists()]
            # the earliest family start: later families may be amending acts ("loi du 19 décembre 2006 modifiant
            # le code de procédure civile" is not the code)
            starts = sorted(LF.dmy(v.get("family_active_since")) for rec in recs for fam in rec.get("families") or []
                            for grp in fam for v in grp if LF.dmy(v.get("family_active_since")))
            if starts:
                y, m, dd = map(int, starts[0].split("-"))
                self.dates[(dd, m, y)].add(nr)
            for x in rs:
                self.titles[nr].add(re.sub(r"\s*-->.*$", "", x["title"]))
            if nr in self.index:
                continue
            active = any(x["is_active"] == "true" for x in rs)
            ends = sorted(LF.summary(rec)["inactive_since"] for rec in recs) if not active else []
            self.index[nr] = (active, ends[-1] if ends else "", rs[0]["title"])
            self.src[nr] = "lexfind"
        for nr, (_, _, title) in self.index.items():
            self.titles[nr].add(title)
            self.title_facts(nr, title)

    # the act's own date ends its title ("... du 11 octobre 2012", "(vom 17. Oktober 1946)", "(LaCC) du 8 octobre 2025 (*)")
    # or, in Neuchâtel's headings, follows its number ("813.103 9 mai 2007 Arrêté ..."); a date inside the title is
    # another act's ("Loi d'introduction de la loi fédérale du 13 mars 1964 sur le travail")
    DATE_END = re.compile(r"(?:\b(?:vom|Vom|du|del)\s+|\()(\d{1,2})(?:\.|er|°)?\s*([A-Za-zäéèû]+)\.?\s+(\d{4})\)?"
                          r"(?:\s*\([^()]*\))*\s*[.,;:]?\s*$")
    DATE_START = re.compile(r"^\s*[\d.]*\s*(\d{1,2})(?:\.|er|°)?\s*([A-Za-zäéèû]+)\.?\s+(\d{4})\b")
    ABBR = re.compile(r"\(([^()]{2,40})\)")

    def title_facts(self, nr, title):
        """Enactment date and abbreviations written in a title ("... du 11 octobre 2012 (LaCC)")."""
        import cantonal_dates as D
        # a title naming a federal act ends with that act's date ("Loi d'introduction de la loi fédérale sur le
        # travail ..., du 13 mars 1964"): only a date opening the heading counts there
        m = self.DATE_START.match(title) if FEDERAL.search(title) else (self.DATE_END.search(title) or self.DATE_START.match(title))
        if m:
            mon = D.MONTHS_BY_LANG[self.plang].get(m.group(2).lower())
            if mon:
                self.dates[(int(m.group(1)), mon, int(m.group(3)))].add(nr)
        for m in self.ABBR.finditer(title):
            for piece in re.split(r"[;,]|\s[-–]\s", m.group(1)):
                piece = piece.strip()
                if 2 <= len(piece) <= 16 and " " not in piece.strip(".") and sum(ch.isupper() for ch in piece) >= 2 \
                        and self.act_abbr(piece):
                    self.abbr[piece].add(nr)

    def act_abbr(self, a):
        """Shaped like the abbreviation of an act, not of a term in its title ("EMS", "KKJPD"): French and Italian
        ones start with the kind of act (LaCC, RCEPF, ASUBEn), German ones end with it (PolG, KVV, UniO)."""
        a = re.sub(r"[-./]?\d+$", "", a.strip("."))
        if self.plang == "de":
            return bool(re.search(r"(?:G|V|VO|O|R|B|K|E)$", a))
        return a[:1] in "LRAODC"

    def front(self, nr, segs):
        """An act of the canton read in full: the title and date in its heading (before the first article)."""
        if nr not in self.index:
            return
        head = []
        for where, kind, text in segs[:12]:
            if where or kind != "body":
                break
            head.append(text)
        head = " ".join(" ".join(head).split())[:400]
        # the heading ends where the preamble or the state of the text begins: what follows cites other acts
        m = re.search(r"\b(?:vu|vus|gestützt|in Ausführung|Le Conseil|Le Grand Conseil|LE GRAND CONSEIL|LE CONSEIL|"
                      r"Der Regierungsrat|Der Kantonsrat|Der Grosse Rat|Der Landrat|Le Gouvernement|Le Département|"
                      r"Le Parlement|Das Volk|Le peuple|Die Kantone|Der Erziehungsrat|Etat au|État au|Stand)\b", head)
        head = head[:m.start()] if m else head
        # Geneva's heading starts with the state of the text ("Texte en vigueur Dernières modifications au 1er juillet 2025")
        head = re.sub(r"^Texte en vigueur\s*(?:Dernières modifications au \d{1,2}(?:er)? \w+ \d{4}\s*)?", "", head)
        if not head:
            return
        self.title_facts(nr, head)
        self.titles[nr].add(head[:200])

    def status(self, nr):
        """Python mirror of linkStatus on the canton's index: 0 not found, 1 repealed, 3 in force."""
        if nr not in self.index:
            return 0
        return 3 if self.index[nr][0] else 1

    def pick(self, nrs):
        nrs = sorted(nrs)
        if len(nrs) == 1:
            return nrs[0], ""
        live = [n for n in nrs if self.index.get(n, (False,))[0]]
        if len(live) == 1:
            return live[0], ""
        return None, "several acts of the canton match"


def ti_ingress(segs):
    """Indexes of the ingress lines of an official Ticino act: from "visto"/"visti:" (or "richiamato") to
    "decreta:"/"ordina:"/"risolve:", before the first article. Its items start with a dash ("-il Regolamento ...")."""
    out, on = set(), False
    for i, (where, kind, text) in enumerate(segs):
        if kind != "body" or where:
            break
        if re.match(r"^\s*(?:decreta|ordina|risolve|emana|stabilisce)\b", text, re.I):
            break
        if T.PREAMBLE.match(re.sub(r"^[\s\-–—•]+", "", text)):
            on = True
        if on:
            out.add(i)
    return out


TYPES = {"de": ["gesetz", "verordnung", "dekret", "reglement", "beschluss", "verfassung", "ordnung", "vereinbarung", "konkordat"],
         "fr": ["loi", "règlement", "arrêté", "ordonnance", "décret", "constitution", "concordat", "convention"],
         "it": ["legge", "regolamento", "decreto", "ordinanza", "costituzione", "concordato", "convenzione"]}


def act_type(text, lang):
    """The first kind of act named in a title ("Règlement d'application de l'ordonnance ..." -> règlement;
    "Polizeigesetzes" -> gesetz), or None."""
    t = text.lower()
    best = None
    for w in TYPES[lang]:
        m = re.search((r"" if lang == "de" else r"\b") + re.escape(w), t)
        if m and (best is None or (m.start(), -len(w)) < best[0]):
            best = ((m.start(), -len(w)), w)
    return best[1] if best else None


def stem(w):
    """A German genitive or plural ending dropped ("gesetzes" -> "gesetz", "verordnungen" -> "verordnung")."""
    return re.sub(r"(?:es|s|en|n)$", "", w) if len(w) > 6 else w


def refs_in(C, lang, where, kind, text, fed_abbrs):
    """[(start, end, number or None, how, reason)]"""
    import cantonal_dates as D
    out = []
    taken = []
    if C.num_re:
        for m in C.num_re.finditer(text):
            nr = m.group(2)
            out.append((m.start(), m.end(), nr, "number", ""))
            taken.append((m.start(), m.end()))
    if kind == "body":
        pat = re.compile(r"(?<![\w-])(" + LAW[lang] + r")\b(?:\s+[^.;:()]{0,120}?)?,?\s+" + PREP[lang] + r"\s*(\d{1,2})(?:\.|er|°)?\s*([A-Za-zäöüéèû]+\.?)\s+(\d{4})")
        for m in pat.finditer(text):
            if any(s <= m.start() < e for s, e in taken):
                continue
            if FEDERAL.search(text[max(0, m.start() - 30):m.end()]):
                continue
            mon = D.MONTHS_BY_LANG[lang].get(m.group(3).lower())
            if mon is None:
                continue
            nrs = C.dates.get((int(m.group(2)), mon, int(m.group(4))), set())
            if nrs and C.CT in LEXFIND_INDEX:  # the kind of act cited must be the kind the title names first
                kind_ = act_type(m.group(1), lang)
                def fits(n):
                    kinds = {act_type(t, lang) for t in C.titles[n] if t} - {None}
                    return not kinds or kind_ in kinds
                nrs = {n for n in nrs if fits(n)}
            if not nrs:
                out.append((m.start(), m.end(), None, "title", "no act of the canton with this enactment date"))
                continue
            # the words of the cited title must share a word with the act's title (also with one candidate)
            after = re.split(r"[;(:]|\.\s", text[m.end():m.end() + 110])[0]
            if C.CT in LEXFIND_INDEX and re.search(r"\b(?:modifiant|portant modification|ändernd|zur Änderung|che modifica)\b",
                                                   text[m.start():m.end()] + " " + after[:40]):
                out.append((m.start(), m.end(), None, "title", "an amending act (not in the systematic collection)"))
                continue
            if not re.match(r"\s*(?:über|betreffend|zur|zum|für|sur|concernant|relatif|relative|sul|sulla|sui|concernente|che|per)\b", after):
                after = ""
            words = set(w.lower() for w in re.findall(r"\w{5,}", text[m.start():m.start(3)] + " " + after)) - STOP
            if C.CT in LEXFIND_INDEX:  # a cited title is often in the genitive ("des Polizeigesetzes" / "Polizeigesetz")
                words = {stem(w) for w in words}
                tw = lambda t: {stem(w.lower()) for w in re.findall(r"\w{5,}", t)}
            else:
                tw = lambda t: set(w.lower() for w in re.findall(r"\w{5,}", t))
            sc = sorted(((max((len(words & tw(t)) for t in C.titles[n]), default=0), n) for n in nrs), reverse=True)
            if sc[0][0] == 0:
                out.append((m.start(), m.end(), None, "title", "an act of the canton has this date, but its title does not match"))
                continue
            if len(sc) > 1 and sc[0][0] == sc[1][0]:
                nr, why = C.pick({n for k, n in sc if k == sc[0][0]})
            else:
                nr, why = sc[0][1], ""
            out.append((m.start(), m.end(), nr, "title", why))
            taken.append((m.start(), m.end()))
        if C.abbr_re:
            for m in C.abbr_re.finditer(text):
                if any(s <= m.start(1) < e for s, e in taken):
                    continue
                ab = m.group(1)
                if ab in fed_abbrs:
                    continue
                nr, why = C.pick(C.abbr[ab])
                out.append((m.start(1), m.end(1), nr, "abbreviation", why))
    return out


COLS = ["canton", "lang", "number", "citing_status", "where", "context", "how", "span", "target", "target_title",
        "status", "class", "repeal_date", "age_days", "rendering_flag", "reason", "source", "page", "excerpt"]


def fed_abbreviations():
    out = set()
    p = ROOT / ".cache" / "index" / "abstracts_meta.csv"
    if p.exists():
        with open(p, newline="") as f:
            for r in csv.DictReader(f):
                if r["short"]:
                    out.add(r["short"])
    return out


def run(acts, write=True, show=False, prefix="", front_acts=()):
    """prefix "T": the text-only layer (modules CRT_<CT>_<lang>; the canton indexes are the main run's). front_acts:
    acts whose headings are read for enactment dates and abbreviations besides `acts` (LEXFIND_INDEX cantons)."""
    status = S.load()
    pages = T.official_pages()
    fed_abbrs = fed_abbreviations()
    rows_all, summ = [], {"cantons": {}, "not_checkable": NOT_CHECKABLE}
    by = collections.defaultdict(list)
    for a in acts:
        if a[0] in PREFIX and (a[0].lower() in S.LEXWORK or a[0] in IN_FORCE_ONLY or a[0] in LEXFIND_INDEX):
            by[(a[0], a[1])].append(a)
    cantons = {}
    for (CT, lang) in sorted(by):
        C = cantons.get(CT) or cantons.setdefault(CT, Canton(CT))
        c = collections.Counter()
        lean_acts = []
        texts = [(a, T.read_act(*a)) for a in by[(CT, lang)]]
        if CT in LEXFIND_INDEX:  # each act's heading gives its enactment date and abbreviation
            more = [(a, T.read_act(*a)) for a in front_acts if (a[0], a[1]) == (CT, lang)]
            for a, segs in more + texts:
                if segs:
                    C.front(a[2], segs)
            C.build_abbr_re()
        for (ct, lg, number, source), segs in texts:
            if segs is None:
                continue
            citing = (status.get((CT, number)) or {}).get("official_status", "unknown")
            page = pages.get((CT, lang, number)) or f"https://github.com/benjamin-arfa/swiss-law/blob/main/ch/{ct.lower()}/{lang}/{number}.md"
            rows = []
            clause = {w for w, k, t in segs if k == "body" and CLAUSE.search(t)}
            ingress = ti_ingress(segs) if source == "ti-html" else set()
            for i, (where, kind, text) in enumerate(segs):
                in_clause = (where in clause and where != "") if kind == "body" else bool(CLAUSE.search(text))
                in_preamble = kind == "body" and where == "" and (bool(T.PREAMBLE.match(text)) or i in ingress)
                for a, e, nr, how, why in refs_in(C, lang, where, kind, text, fed_abbrs):
                    if CT in BARE and nr == number:
                        continue  # the act's own number (its heading)
                    r = {"canton": CT, "lang": lang, "number": number, "citing_status": citing, "where": where, "context": kind,
                         "how": how, "span": " ".join(text[a:e].split()), "target": nr or "", "reason": why, "source": source,
                         "page": page, "excerpt": "… " + " ".join(text[max(0, a - 110):e + 110].split()) + " …"}
                    if nr is None:
                        r.update(status="", target_title="", repeal_date="", age_days="", **{"class": "unresolved"})
                    elif how in ("abbreviation", "title") and nr not in C.index:
                        # the number came from the rendering's metadata, not from the text: it proves nothing
                        r.update(status="", target_title="", repeal_date="", age_days="", **{"class": "unresolved"})
                        r["reason"] = (why + "; " if why else "") + f"resolved to {nr}, which is not in the official index"
                        r["target"] = ""
                    else:
                        st = C.status(nr)
                        info = C.index.get(nr, (False, "", ""))
                        r.update(status=st, target_title=info[2], repeal_date=info[1] if st == 1 else "")
                        r["age_days"] = (SNAPSHOT - datetime.date.fromisoformat(info[1])).days if (st == 1 and info[1]) else ""
                        cls = {0: "target_not_found", 1: "target_not_in_force" if CT in IN_FORCE_ONLY else "target_repealed", 3: "ok"}[st]
                        if cls in ("target_repealed", "target_not_in_force") and r["age_days"] != "" and r["age_days"] < 365:
                            cls = "recent_lt_1y"
                        cur = getattr(C, "alias", {}).get(nr)
                        if cur:
                            r["reason"] = (why + "; " if why else "") + f"number of before 2019, now {cur}"
                        w = getattr(C, "window", {}).get(cur or nr)
                        if st == 1 and w:
                            last, gone = w
                            r["reason"] = (r["reason"] + "; " if r["reason"] else "") + (f"listed in the official index of acts in force until "
                                                                         f"{last}, no longer listed on {gone}")
                        if st == 1 and getattr(C, "src", {}).get(nr) == "lexfind":
                            r["reason"] = (r["reason"] + "; " if r["reason"] else "") + (
                                "repealed according to LexFind (no version in force"
                                + (f"; last version until {info[1]})" if info[1] else ")"))
                        if cls != "ok" and in_clause:
                            cls = "in_repeal_amend_or_transition_clause"
                        elif cls != "ok" and in_preamble:
                            cls = "in_preamble"
                        if cls != "ok" and kind == "note":
                            cls = "note_" + cls
                        if cls != "ok" and citing != "in_force":
                            cls = "citing_not_in_force"
                        r["class"] = cls
                        r["rendering_flag"] = C.rflag.get(nr, "") if st == 0 else ""
                    rows.append(r)
                    c[f"class_{r['class']}"] += 1
                    c[f"how_{how}"] += 1
                    if show:
                        print(f"   {r['class']:20} {how:12} {where:9} {r['span'][:50]!r:52} -> {nr} ({r.get('target_title','')[:40]}) {why}  {r['excerpt'][:150]}")
            c["acts"] += 1
            if show:
                print(f"== {CT} {lang} {number} ({citing}): {len(rows)} references")
            lean_acts.append((number, rows))
            rows_all.extend(rows)
        if write:
            write_lean(C, lang, lean_acts, prefix)
        summ["cantons"][f"{CT}/{lang}"] = dict(sorted(c.items()))
        print(CT, lang, dict(sorted(c.items())), flush=True)
    if write and not prefix:
        for C in cantons.values():
            write_index(C)
    return rows_all, summ


def tree_term(entries, ind=0):
    if not entries:
        return ".leaf"
    m = len(entries) // 2
    nr, inf = entries[m]
    return (f"(.node {tree_term(entries[:m])} ⟨{enc(nr)}, {lean_str(nr)}, {lean_str(nr)}, {'true' if inf else 'false'}, true⟩ "
            f"{tree_term(entries[m + 1:])})")


def write_index(C):
    ents = sorted(((nr, v[0]) for nr, v in C.index.items()), key=lambda x: enc(x[0]))
    d = LEAN / "Cantons"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"IX_{C.CT}.lean").write_text(
        "import ChLaw.Basic\n\n/-! GENERATED by `python3 -I tools/cantonal_canrefs.py` -- do not edit.\n"
        + (f"The official index of {C.CT}'s acts (RLeggi \"elenco atti\", acts in force) with the acts that left it since 2013\n"
           "(its archived states, tools/ti_history.py: `inForce = false`) and the old numbers of before 2019 continued under one\n"
           "current number (that act's status); `inCorpus = true`. A number in none of them is status 0. -/"
           if C.CT in IN_FORCE_ONLY else
           f"The index of {C.CT}'s acts: the official status table (results/cantons/status/{C.CT}.csv) and the acts\n"
           "LexFind lists with no version in force (tools/lexfind.py): one entry per act number, `inForce` = not\n"
           "abrogated, `inCorpus = true`. -/"
           if C.CT in LEXFIND_INDEX else
           f"The official index of {C.CT}'s acts (LexWork portal, `show_abrogated=true`): one entry per act number,\n"
           "`inForce` = not abrogated, `inCorpus = true`. -/")
        + "\n\nset_option maxRecDepth 100000\nset_option maxHeartbeats 0\n\n"
        f"namespace ChLaw.Refs.Cantons.IX_{C.CT}\nopen ChLaw\n\n"
        f"noncomputable def tree : T Entry :=\n  {tree_term(ents)}\n\n"
        "theorem tree_ok : indexOk tree = true := by decide +kernel\n\n"
        "noncomputable def ix : Index := ⟨tree, tree_ok⟩\n\n"
        f"end ChLaw.Refs.Cantons.IX_{C.CT}\n")


def write_lean(C, lang, acts, prefix=""):
    mod = f"CR{prefix}_{C.CT}_{lang}"
    which = " read for the text checks only (results/cantons/textonly/acts.csv)" if prefix else ""
    dl = [f"import ChLaw.Basic\n\n/-! GENERATED by `python3 -I tools/cantonal_canrefs.py` -- do not edit.\n"
          f"Resolved references to acts of {C.CT} in the acts of {C.CT} ({lang}){which}. -/\n\n"
          f"set_option maxRecDepth 100000\n\nnamespace ChLaw.Refs.D.{mod}\nopen ChLaw\n"]
    cl = [f"import ChLaw.Refs.D.{mod}\nimport ChLaw.Refs.Cantons.IX_{C.CT}\n\n/-! GENERATED by `python3 -I tools/cantonal_canrefs.py` -- do not edit. -/\n\n"
          f"set_option maxRecDepth 100000\nset_option maxHeartbeats 0\n\nnamespace ChLaw.Refs.C.{mod}\nopen ChLaw\n"]
    for number, rows in acts:
        nm = ident(number)
        links, seen = [], set()
        for r in rows:
            if r["status"] == "":
                continue
            k = (r["where"], r["target"])
            if k in seen:
                continue
            seen.add(k)
            links.append(r)
        dl.append(f"/-- {C.CT} {number} -/\ndef {nm} : List Link := [" + ", ".join(
            f"⟨{lean_str(r['where'])}, {lean_str(r['target'])}, {enc(r['target'])}⟩" for r in links) + "]")
        bad = [r for r in links if r["status"] != 3]
        claim = "([" + ", ".join(f"({r['status']}, {lean_str(r['where'])}, {lean_str(r['target'])})" for r in bad) + f"], {len(links) - len(bad)})"
        cl.append(f"theorem {nm}_keys : linkKeysOk D.{mod}.{nm} = true := by decide +kernel")
        cl.append(f"theorem {nm}_ok : linkReport Cantons.IX_{C.CT}.ix D.{mod}.{nm} = {claim} := by decide +kernel")
    dl.append(f"\nend ChLaw.Refs.D.{mod}\n")
    cl.append(f"\nend ChLaw.Refs.C.{mod}\n")
    (LEAN / "D").mkdir(parents=True, exist_ok=True)
    (LEAN / "C").mkdir(parents=True, exist_ok=True)
    (LEAN / "D" / f"{mod}.lean").write_text("\n".join(dl))
    (LEAN / "C" / f"{mod}.lean").write_text("\n".join(cl))


def write_results(rows, summ, res=RES, stem=""):
    res.mkdir(parents=True, exist_ok=True)
    rows.sort(key=lambda r: (r["canton"], r["lang"], r["number"], r["where"], r["span"], r["target"]))

    def dump(rs):
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(COLS)
        for r in rs:
            w.writerow([r.get(k, "") for k in COLS])
        return buf.getvalue()
    with gzip.GzipFile(res / f"{stem}refs.csv.gz", "wb", mtime=0) as f:
        f.write(dump(rows).encode())
    (res / f"{stem}findings.csv").write_text(dump([r for r in rows if r["class"] not in ("ok", "unresolved")]))
    tot = collections.Counter()
    for v in summ["cantons"].values():
        tot.update(v)
    summ["total"] = dict(sorted(tot.items()))
    ages = sorted(int(r["age_days"]) for r in rows if str(r["status"]) == "1" and r["age_days"] != "")
    if ages:
        q = lambda p: ages[min(len(ages) - 1, int(p * len(ages)))]
        summ["age_days"] = {"n": len(ages), "median": ages[len(ages) // 2], "p10": q(0.1), "p25": q(0.25), "p75": q(0.75),
                            "p90": q(0.9), "lt_1y": sum(a < 365 for a in ages), "1_5y": sum(365 <= a < 1825 for a in ages),
                            "5_10y": sum(1825 <= a < 3650 for a in ages), "ge_10y": sum(a >= 3650 for a in ages)}
    summ["snapshot"] = SNAPSHOT.isoformat()
    (res / f"{stem}summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


def cmd_textonly():
    """The acts read for the text checks only (PDF text, official pages): the same check, its own modules and results;
    the headings of the numbering corpus still give enactment dates and abbreviations."""
    for p in (LEAN / "D").glob("CRT_*.lean"):
        p.unlink()
        (LEAN / "C" / p.name).unlink(missing_ok=True)
    rows, summ = run(T.textonly_list(), prefix="T", front_acts=T.act_list())
    write_results(rows, summ, RES_T, "canrefs_")
    import cantonal_fedrefs as F
    F.write_all()
    print("textonly", json.dumps(summ["total"], indent=1))


def cmd_only(keys):
    """Redo some cantons/languages (keys like TI_it) and merge them into the results of `all`."""
    done = {tuple(k.split("_")) for k in keys}
    rows, summ = run([a for a in T.act_list() if (a[0], a[1]) in done])
    with gzip.open(RES / "refs.csv.gz", "rt", newline="") as f:
        old = [r for r in csv.DictReader(f) if (r["canton"], r["lang"]) not in done]
    old_s = json.loads((RES / "summary.json").read_text())
    summ["cantons"] = dict(sorted(({k: v for k, v in old_s["cantons"].items() if tuple(k.split("/")) not in done}
                                   | summ["cantons"]).items()))
    write_results(old + rows, summ)
    import cantonal_fedrefs as F
    F.write_all()
    print(json.dumps(summ["total"], indent=1))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd == "pilot":
        rng = random.Random(SEED)
        by = collections.defaultdict(list)
        for a in T.act_list():
            by[(a[0], a[1])].append(a)
        acts = []
        for k in sorted(by):
            acts += sorted(rng.sample(by[k], min(3, len(by[k]))))
        rows, _ = run(acts, write=False, show=True)
        print(collections.Counter(r["class"] for r in rows))
    elif cmd == "all":
        rows, summ = run(T.act_list())
        write_results(rows, summ)
        cmd_textonly()
        print(json.dumps(summ["total"], indent=1))
    elif cmd == "only":
        cmd_only(sys.argv[2:])
    elif cmd == "textonly":
        cmd_textonly()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
