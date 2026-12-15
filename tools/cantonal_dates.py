#!/usr/bin/env python3
"""Impossible calendar dates in cantonal (and, separately, federal) act texts.

    python3 -I tools/cantonal_dates.py pilot     3 acts per canton (fixed seed): every date, with context
    python3 -I tools/cantonal_dates.py sample    fixed-seed sample of acts, all extracted dates listed
    python3 -I tools/cantonal_dates.py all       every act of the numbering check -> Lean + results
    python3 -I tools/cantonal_dates.py textonly  the text-only layer alone (results/cantons/textonly/acts.csv,
                                                 PDF text; modules T_<CT>_<lang>); `all` runs it too
    python3 -I tools/cantonal_dates.py only NE_fr ...  redo some cantons/languages, merge into the results
    python3 -I tools/cantonal_dates.py federal   the federal corpus (separate modules and results)
    python3 -I tools/cantonal_dates.py portal    check each cantonal finding against the official text

What it reads: the act versions of the numbering check (tools/cantonal_text.py: same sources, same
cache) and, for `federal`, the planned federal acts (data/plan.json, cached XML; footnotes
included). Which strings are dates is decided here: a day number (1–2 digits, optionally "1er",
"1°", "1o"), a month name or its usual abbreviation in German, French or Italian, and an optional
four-digit year. Every date found goes into the Lean data as `(where, cls, day, month, year)`
(year 0 = none); the kernel decides which dates do not exist (ChLaw/Dates/Basic.lean) and each
generated theorem states the exact list.

Classes (never merged):
  0 body    the act's own text
  1 note    footnotes and editorial matter (change tables, modification histories)
  2 title   a date inside the cited title of another act: "vom/du/del <date>" with a year, after a
            word naming an act (Gesetz, Verordnung, loi, règlement, legge, ...) in the same sentence.
            A wrong date there may be the cited act's real title.
Acts whose official status is not "in force" (results/cantons/status/, tools/cantonal_status.py)
are kept apart: their findings are listed with `act_status` and never counted in a headline.

Outputs (deterministic): ChLaw/Dates/{D,C}/<CT>_<lang>.lean, ChLaw/Dates/All.lean,
results/cantons/dates/{findings.csv, acts.csv.gz, summary.json}; federal: ChLaw/Dates/{D,C}/Fed_<lang>_<k>.lean,
results/dates_federal/{findings.csv, summary.json}.
"""
import csv
import gzip
import io
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import cantonal_text as T  # noqa: E402

LEAN = ROOT / "ChLaw" / "Dates"
RES = ROOT / "results" / "cantons" / "dates"
RES_T = ROOT / "results" / "cantons" / "textonly"
FED = ROOT / "results" / "dates_federal"
SEED = 20261211

MONTHS_BY_LANG = {"de": {}, "fr": {}, "it": {}}
MONTHS = {
    # German
    "januar": 1, "jänner": 1, "jan.": 1, "februar": 2, "feber": 2, "febr.": 2, "feb.": 2, "märz": 3, "maerz": 3,
    "april": 4, "apr.": 4, "mai": 5, "juni": 6, "juli": 7, "august": 8, "aug.": 8, "september": 9, "sept.": 9,
    "sep.": 9, "oktober": 10, "okt.": 10, "november": 11, "nov.": 11, "dezember": 12, "dez.": 12,
    # French
    "janvier": 1, "janv.": 1, "février": 2, "févr.": 2, "fév.": 2, "mars": 3, "avril": 4, "avr.": 4, "juin": 6,
    "juillet": 7, "juil.": 7, "août": 8, "septembre": 9, "octobre": 10, "oct.": 10, "novembre": 11,
    "décembre": 12, "déc.": 12,
    # Italian
    "gennaio": 1, "genn.": 1, "gen.": 1, "febbraio": 2, "febbr.": 2, "marzo": 3, "mar.": 3, "aprile": 4,
    "maggio": 5, "magg.": 5, "mag.": 5, "giugno": 6, "giu.": 6, "luglio": 7, "lug.": 7, "agosto": 8, "ago.": 8,
    "settembre": 9, "sett.": 9, "set.": 9, "ottobre": 10, "ott.": 10, "dicembre": 12, "dic.": 12,
}
_LANG_OF = {}
for _k in ("januar", "jänner", "jan.", "februar", "feber", "febr.", "feb.", "märz", "maerz", "april", "apr.", "mai", "juni",
           "juli", "august", "aug.", "september", "sept.", "sep.", "oktober", "okt.", "november", "nov.", "dezember", "dez."):
    MONTHS_BY_LANG["de"][_k] = MONTHS[_k]
for _k in ("janvier", "janv.", "février", "févr.", "fév.", "mars", "avril", "avr.", "mai", "juin", "juillet", "juil.", "août",
           "septembre", "sept.", "octobre", "oct.", "novembre", "nov.", "décembre", "déc."):
    MONTHS_BY_LANG["fr"][_k] = MONTHS[_k]
for _k in ("gennaio", "genn.", "gen.", "febbraio", "febbr.", "feb.", "marzo", "mar.", "aprile", "apr.", "maggio", "magg.", "mag.",
           "giugno", "giu.", "luglio", "lug.", "agosto", "ago.", "settembre", "sett.", "set.", "ottobre", "ott.", "novembre",
           "nov.", "dicembre", "dic."):
    MONTHS_BY_LANG["it"][_k] = MONTHS[_k]


def _date_re(months):
    alt = "|".join(re.escape(k) for k in sorted(months, key=len, reverse=True))
    # day and month on the same line (no line break between them)
    return re.compile(r"(?<![\w.,/:–-])(\d{1,2})(?:\.|er|ᵉʳ|°|º|o(?=[ \u00a0]))?[ \t\u00a0]*(" + alt + r")(?![\wäöüéèàû])"
                      r"(?:[ \t\u00a0]*,?[ \t\u00a0]+(\d{4})(?!\d))?", re.I)


DATE_RE = {lang: _date_re(m) for lang, m in MONTHS_BY_LANG.items()}
NOT_DAY_BEFORE = re.compile(r"(?:Art\.|Artikel|§|Abs\.|Ziff\.|Ziffer|Nr\.|Bst\.|lit\.|al\.|cpv\.|ch\.|chiffre|let\.|n\.|numero|"
                            r"art\.|Fr\.|CHF|Rz\.)\s*$")
TITLE_PREP = re.compile(r"(?:\bvom|\bdu|\bdel|\bdell['’]|\bdal|\bdel\s+giorno)\s*$", re.I)
LAW_NOUN = re.compile(
    r"(gesetz|verordnung|beschluss|reglement|dekret|vereinbarung|konkordat|erlass|verfassung|ordnung|abkommen|vertrag"
    r"|statut|richtlinie|tarif|satzung|übereinkunft|übereinkommen|konvention|weisung|\bloi\b|\blois\b|règlement|arrêté"
    r"|ordonnance|décret|concordat|convention|accord|constitution|\bcode\b|statuts|directive|traité|\blegge\b|regolamento"
    r"|decreto|ordinanza|concordato|convenzione|accordo|costituzione|codice|statuto|direttiva|trattato|\(\w*[A-Z]{2,}\w*\))",
    re.I)
SENT_END = re.compile(r"[.;:!?]\s+(?=[A-ZÄÖÜÉÈÀ«\"(])")


def dates_in(text, lang):
    """[(start, end, day, month, year, matched text)] for every day-month(-year) date in text, with the
    month names of the text's language. An all-capitals abbreviation ("50 MAR.") is not a month."""
    out = []
    for m in DATE_RE[lang].finditer(text):
        if NOT_DAY_BEFORE.search(text[max(0, m.start() - 12):m.start()]):
            continue
        if m.group(2).isupper() and m.group(2).endswith("."):
            continue
        y = int(m.group(3)) if m.group(3) else 0
        if y and not 1000 <= y <= 2999:
            y = 0
        out.append((m.start(), m.end(), int(m.group(1)), MONTHS_BY_LANG[lang][m.group(2).lower()], y, m.group(0)))
    return out


def klass(kind, text, start, year):
    if kind == "note":
        return 1
    if year and TITLE_PREP.search(text[max(0, start - 16):start]):
        before = text[max(0, start - 200):start]
        ends = list(SENT_END.finditer(before))
        if ends:
            before = before[ends[-1].end():]
        if LAW_NOUN.search(before):
            return 2
    return 0


def excerpt(text, a, b, n=90):
    s = max(0, a - n)
    e = min(len(text), b + n)
    return ("…" if s else "") + text[s:e] + ("…" if e < len(text) else "")


def act_dates(segs, lang):
    """(entries, occurrences): entries = distinct (where, cls, d, m, y) in order; occurrences =
    [(where, cls, d, m, y, written, excerpt)]."""
    entries, seen, occ = [], set(), []
    for where, kind, text in segs:
        for a, b, d, m, y, written in dates_in(text, lang):
            c = klass(kind, text, a, y)
            e = (where, c, d, m, y)
            occ.append(e + (written, excerpt(text, a, b)))
            if e not in seen:
                seen.add(e)
                entries.append(e)
    return entries, occ


def valid(d, m, y):
    """Python mirror of ChLaw.Dates.validDate (used only to write the expected claims)."""
    leap = (y % 4 == 0 and y % 100 != 0) or y % 400 == 0
    if m == 2:
        n = 29 if (y == 0 or leap) else 28
    elif m in (4, 6, 9, 11):
        n = 30
    elif 1 <= m <= 12:
        n = 31
    else:
        n = 0
    return 1 <= d <= n


def lean_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def lean_entry(e):
    return f"({lean_str(e[0])}, {e[1]}, {e[2]}, {e[3]}, {e[4]})"


def ident(number):
    return "x_" + re.sub(r"[^A-Za-z0-9]", lambda m: "_" if m.group(0) == "." else f"_{ord(m.group(0)):x}_", number)


CLS = {0: "body", 1: "note", 2: "title"}


def act_status(status, ct, number, source):
    """Official status of a citing act: in_force | abrogated | not_on_portal | unknown."""
    r = status.get((ct, number))
    if r is None:
        return "unknown"
    return r["official_status"]


def write_modules(mod, header, items):
    """items: [(ident, comment, entries, claim)]"""
    dl = [f"import ChLaw.Dates.Basic\n\n/-! GENERATED by `python3 -I tools/cantonal_dates.py` -- do not edit.\n{header} -/\n\n"
          f"set_option maxRecDepth 100000\n\nnamespace ChLaw.Dates.D.{mod}\nopen ChLaw.Dates\n"]
    cl = [f"import ChLaw.Dates.D.{mod}\n\n/-! GENERATED by `python3 -I tools/cantonal_dates.py` -- do not edit. -/\n\n"
          f"set_option maxRecDepth 100000\n\nnamespace ChLaw.Dates.C.{mod}\nopen ChLaw.Dates\n"]
    for nm, comment, entries, claim in items:
        dl.append(f"/-- {comment} -/\ndef {nm} : List DateRef := [" + ", ".join(lean_entry(e) for e in entries) + "]")
        cl.append(f"theorem {nm}_ok : invalid D.{mod}.{nm} = [" + ", ".join(lean_entry(e) for e in claim) + "] := by decide +kernel")
    dl.append(f"\nend ChLaw.Dates.D.{mod}\n")
    cl.append(f"\nend ChLaw.Dates.C.{mod}\n")
    (LEAN / "D").mkdir(parents=True, exist_ok=True)
    (LEAN / "C").mkdir(parents=True, exist_ok=True)
    (LEAN / "D" / f"{mod}.lean").write_text("\n".join(dl))
    (LEAN / "C" / f"{mod}.lean").write_text("\n".join(cl))


def write_all_lean(mods):
    (LEAN / "All.lean").write_text("-- GENERATED by `python3 -I tools/cantonal_dates.py` -- do not edit.\n"
                                   "import ChLaw.Dates.Basic\n" + "".join(f"import ChLaw.Dates.C.{m}\n" for m in mods))


FIND_COLS = ["canton", "lang", "number", "where", "class", "written", "day", "month", "year", "act_status",
             "source", "page", "excerpt"]


def cantonal(acts, write=True, show=False, prefix=""):
    import cantonal_status as S
    status = S.load()
    pages = {**T.textonly_pages(), **T.official_pages()}
    by_mod = defaultdict(list)
    for a in acts:
        by_mod[(a[0], a[1])].append(a)
    finds, act_rows, summ, mods = [], [], {"cantons": {}}, []
    for (CT, lang) in sorted(by_mod):
        c = Counter()
        items = []
        for ct, lg, number, source in by_mod[(CT, lang)]:
            segs = T.read_act(ct, lg, number, source)
            if segs is None:
                c["text_missing"] += 1
                continue
            entries, occ = act_dates(segs, lang)
            bad = [e for e in entries if not valid(e[2], e[3], e[4])]
            st = act_status(status, CT, number, source)
            c["acts"] += 1
            c[f"acts_status_{st}"] += 1
            c["dates"] += len(occ)
            c["entries"] += len(entries)
            for e in entries:
                c[f"entries_{CLS[e[1]]}"] += 1
            page = pages.get((CT, lang, number)) or (f"https://github.com/benjamin-arfa/swiss-law/blob/main/ch/{ct.lower()}/{lang}/{number}.md"
                                                      if source in ("arfa", "ne-rendering") else "")
            for o in occ:
                if not valid(o[2], o[3], o[4]):
                    c[f"invalid_{CLS[o[1]]}" + ("" if st == "in_force" else f"_act_{st}")] += 1
                    finds.append([CT, lang, number, o[0], CLS[o[1]], o[5], o[2], o[3], o[4], st, source, page, o[6]])
            if show:
                print(f"== {CT} {lang} {number} ({source}, {st}) {len(occ)} dates")
                for o in occ:
                    print(f"   {CLS[o[1]]:5} {o[0]:10} {o[5]!r:28} -> {o[2]}.{o[3]}.{o[4]} {'INVALID' if not valid(o[2], o[3], o[4]) else ''}  {o[6][:160]}")
            items.append((ident(number), f"{CT} {number}", entries, bad))
            act_rows.append([CT, lang, number, len(occ), len(entries), len(bad), st, source])
        if write and items:
            mod = f"{prefix}{CT}_{lang}"
            mods.append(mod)
            what = "read for the text checks only (text extracted from PDFs)" if prefix else "read by the numbering check"
            write_modules(mod, f"Dates in the acts of {CT} ({lang}) {what}.", items)
        summ["cantons"][f"{CT}/{lang}"] = dict(sorted(c.items()))
    return finds, act_rows, summ, mods


def write_csv(path, cols, rows, gz=False):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(cols)
    w.writerows(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    if gz:
        with gzip.GzipFile(path, "wb", mtime=0) as f:
            f.write(buf.getvalue().encode())
    else:
        path.write_text(buf.getvalue())


def lean_mods(prefix):
    return sorted(p.stem for p in (LEAN / "D").glob(f"{prefix}*.lean")) if (LEAN / "D").is_dir() else []


def cmd_textonly():
    """The text-only layer (results/cantons/textonly/acts.csv): modules T_<CT>_<lang> and
    results/cantons/textonly/dates_{findings.csv, acts.csv.gz, summary.json}. Run by `all` too; on its own it
    leaves the numbering corpus's modules and results as they are."""
    for p in (LEAN / "D").glob("T_*.lean"):
        p.unlink()
        (LEAN / "C" / p.name).unlink(missing_ok=True)
    finds, act_rows, summ, mods = cantonal(T.textonly_list(), prefix="T_")
    finds.sort()
    act_rows.sort()
    write_csv(RES_T / "dates_findings.csv", FIND_COLS, finds)
    write_csv(RES_T / "dates_acts.csv.gz", ["canton", "lang", "number", "dates", "distinct", "invalid", "act_status", "source"],
              act_rows, gz=True)
    tot = Counter()
    for v in summ["cantons"].values():
        tot.update(v)
    summ["total"] = dict(sorted(tot.items()))
    summ["theorems"] = len(act_rows)
    (RES_T / "dates_summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print("textonly", json.dumps(summ["total"], indent=1))
    return mods


def cmd_all():
    acts = T.act_list()
    finds, act_rows, summ, mods = cantonal(acts)
    tmods = cmd_textonly()
    fed_mods = lean_mods("Fed_")
    write_all_lean(mods + tmods + fed_mods)
    finds.sort()
    act_rows.sort()
    write_csv(RES / "findings.csv", FIND_COLS, finds)
    write_csv(RES / "acts.csv.gz", ["canton", "lang", "number", "dates", "distinct", "invalid", "act_status", "source"], act_rows, gz=True)
    tot = Counter()
    for v in summ["cantons"].values():
        tot.update(v)
    summ["total"] = dict(sorted(tot.items()))
    summ["theorems"] = len(act_rows)
    (RES / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(json.dumps(summ["total"], indent=1))


def cmd_only(keys):
    """Redo the numbering corpus's dates for some cantons and languages (keys like NE_fr) and merge
    them into results/cantons/dates: for a machine that has the texts of these cantons only."""
    acts = [a for a in T.act_list() if f"{a[0]}_{a[1]}" in keys]
    finds, act_rows, summ, mods = cantonal(acts)
    done = {tuple(k.split("_")) for k in keys}
    with open(RES / "findings.csv", newline="") as f:
        old_f = [[int(v) if k in ("day", "month", "year") else v for k, v in r.items()]
                 for r in csv.DictReader(f) if (r["canton"], r["lang"]) not in done]
    with gzip.open(RES / "acts.csv.gz", "rt", newline="") as f:
        old_a = [[r["canton"], r["lang"], r["number"], int(r["dates"]), int(r["distinct"]), int(r["invalid"]), r["act_status"],
                  r["source"]] for r in csv.DictReader(f) if (r["canton"], r["lang"]) not in done]
    old_s = json.loads((RES / "summary.json").read_text())
    write_csv(RES / "findings.csv", FIND_COLS, sorted(old_f + finds))
    rows = sorted(old_a + act_rows)
    write_csv(RES / "acts.csv.gz", ["canton", "lang", "number", "dates", "distinct", "invalid", "act_status", "source"], rows, gz=True)
    cantons = {k: v for k, v in old_s["cantons"].items() if tuple(k.split("/")) not in done} | summ["cantons"]
    tot = Counter()
    for v in cantons.values():
        tot.update(v)
    out = {"cantons": dict(sorted(cantons.items())), "total": dict(sorted(tot.items())), "theorems": len(rows)}
    (RES / "summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    cant = sorted(p.stem for p in (LEAN / "D").glob("*.lean") if not p.stem.startswith(("Fed_", "T_")))
    write_all_lean(cant + lean_mods("T_") + lean_mods("Fed_"))
    print({k: summ["cantons"][k] for k in sorted(summ["cantons"])})


def cmd_pilot(per=3, label="pilot"):
    rng = random.Random(SEED)
    acts = T.act_list()
    by = defaultdict(list)
    for a in acts:
        by[(a[0], a[1])].append(a)
    pick = []
    for k in sorted(by):
        pick += sorted(rng.sample(by[k], min(per, len(by[k]))))
    finds, _, summ, _ = cantonal(pick, write=False, show=True)
    print(label, "acts:", len(pick), "invalid:", len(finds))


# ---------------------------------------------------------------------------------------------- federal

def federal_texts(data):
    """[(where, kind, text)] of one federal XML: node own texts (body) and footnotes (note)."""
    import tierb_refs as TR
    import xml.etree.ElementTree as ET
    segs = [(eid, "body", t) for eid, t in TR.extract_texts(data).items() if t]
    root = ET.fromstring(data)
    k = 0
    for el in root.iter():
        if isinstance(el.tag, str) and TR.pa.local(el.tag) == "authorialNote":
            k += 1
            t = TR.norm_text("".join(el.itertext()))
            if t:
                segs.append((f"fn {el.get('marker') or k}", "note", t))
    return segs


def cmd_federal():
    import tierb_refs as TR
    plan = json.load(open(ROOT / "data" / "plan.json", encoding="utf-8"))
    manifest = TR.load_manifest()
    finds, summ, mods = [], {"langs": {}}, []
    for lang in ("de", "fr", "it"):
        c = Counter()
        items = []
        for a in sorted(plan["planned"], key=lambda x: TR.pa.actid_of(x["abs"])):
            actid = TR.pa.actid_of(a["abs"])
            m = manifest.get((a["abs"], lang))
            if m is None or not (ROOT / m["path"]).is_file():
                c["missing"] += 1
                continue
            segs = federal_texts((ROOT / m["path"]).read_bytes())
            entries, occ = act_dates(segs, lang)
            bad = [e for e in entries if not valid(e[2], e[3], e[4])]
            c["acts"] += 1
            c["dates"] += len(occ)
            c["entries"] += len(entries)
            for o in occ:
                if not valid(o[2], o[3], o[4]):
                    c[f"invalid_{CLS[o[1]]}"] += 1
                    finds.append(["CH", lang, a["sr"], actid, o[0], CLS[o[1]], o[5], o[2], o[3], o[4],
                                  f"https://www.fedlex.admin.ch/{a['abs'].split('fedlex.data.admin.ch/')[-1]}/{lang}", o[6]])
            items.append((ident(actid), f"SR {a['sr']} ({actid})", entries, bad))
        for k in range(0, len(items), 150):
            mod = f"Fed_{lang}_{k // 150:02d}"
            mods.append(mod)
            write_modules(mod, f"Dates in the federal acts ({lang}), chunk {k // 150}.", items[k:k + 150])
        summ["langs"][lang] = dict(sorted(c.items()))
        print(lang, dict(sorted(c.items())), flush=True)
    finds.sort()
    write_csv(FED / "findings.csv", ["corpus", "lang", "sr", "actid", "where", "class", "written", "day", "month", "year", "page", "excerpt"], finds)
    summ["theorems"] = sum(v["acts"] for v in summ["langs"].values())
    (FED / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    cant = sorted(p.stem for p in (LEAN / "D").glob("*.lean") if not p.stem.startswith(("Fed_", "T_")))
    write_all_lean(cant + lean_mods("T_") + mods)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd == "pilot":
        cmd_pilot()
    elif cmd == "sample":
        cmd_pilot(per=12, label="sample")
    elif cmd == "all":
        cmd_all()
    elif cmd == "textonly":
        mods = cmd_textonly()
        cant = sorted(p.stem for p in (LEAN / "D").glob("*.lean") if not p.stem.startswith(("Fed_", "T_")))
        write_all_lean(cant + mods + lean_mods("Fed_"))
    elif cmd == "only":
        cmd_only(set(sys.argv[2:]))
    elif cmd == "federal":
        cmd_federal()
    elif cmd == "portal":
        cmd_portal()
    else:
        raise SystemExit(__doc__)



# ---------------------------------------------------------------------------------------------- portal check

def cmd_portal():
    """Check every cantonal finding read from the rendering against the canton's official text (LexWork
    record, same cache and request rules as tools/cantonal_status.py). Verdicts: `official` (the same date,
    as written, is in the official text), `rendering_only` (the official text does not have it),
    `official_source` (the act was read from the official portal itself), `no_portal_reader`."""
    import html as H
    import cantonal_status as S
    rows = list(csv.DictReader(open(RES / "findings.csv", newline="")))
    out = []
    lasts = {}
    for r in rows:
        v = dict(r)
        if r["source"] in T.OFFICIAL:
            v["verdict"] = "official_source"
        elif r["canton"].lower() not in S.LEXWORK:
            v["verdict"] = "no_portal_reader"
        else:
            ct = r["canton"].lower()
            host, _ = S.LEXWORK[ct]
            p = S.raw_path(ct, r["lang"], r["number"])
            if not p.exists():
                import urllib.parse
                data, status, lasts[host] = S.get(f"{host}/api/{r['lang']}/texts_of_law/{urllib.parse.quote(r['number'])}", lasts.get(host, 0.0))
                if data is not None:
                    S.put(p, data)
            x = ""
            if p.exists():
                d = json.loads(p.read_bytes())
                x = ((d.get("text_of_law") or {}).get("selected_version") or {}).get("xhtml_tol") or ""
            plain = " ".join(H.unescape(re.sub(r"<[^>]+>", " ", x)).split())
            want = " ".join(r["written"].split())
            v["official_page"] = f"{host}/app/{r['lang']}/texts_of_law/{r['number']}"
            if not plain:
                v["verdict"] = "unreadable"
            else:
                i = plain.find(want)
                v["verdict"] = "official" if i >= 0 else "rendering_only"
                v["official_excerpt"] = plain[max(0, i - 120):i + len(want) + 80] if i >= 0 else ""
        out.append(v)
    c = Counter(v["verdict"] for v in out)
    (RES / "portal_check.json").write_text(json.dumps({"items": out, "verdicts": dict(sorted(c.items()))},
                                                      ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(dict(c))
    for v in out:
        print(v["canton"], v["number"], v["where"], v["written"], "->", v["verdict"], v.get("official_excerpt", "")[:200])


if __name__ == "__main__":
    main()
