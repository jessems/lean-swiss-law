#!/usr/bin/env python3
"""Official status (in force / abrogated, with date) of cantonal acts, per canton.

    python3 -I tools/cantonal_status.py fetch [--canton be ...] [--limit N]   download (cached, polite)
    python3 -I tools/cantonal_status.py table                                  -> results/cantons/status/
    python3 -I tools/cantonal_status.py ti                                     Ticino's table alone (merged)
    python3 -I tools/cantonal_status.py merge                                  ZH, JU, NE, SZ tables (merged)

Why: benjamin-arfa/swiss-law marks repealed acts with `is_active: false` for some acts only, rarely
with a date, and an act without the flag is treated as in force. The text checks (dates, federal
references, cantonal references) need the status of the citing act, and the cantonal-reference
check needs the status and abrogation date of every act a text can cite.

Sources, one per publication system:
  lexwork  the canton's LexWork portal. One request for the portal's own act index,
           `/api/<lang>/texts_of_law/lightweight_index?show_abrogated=true` (the list behind the
           portal's systematic register with "show abrogated texts" ticked: number, title,
           `abrogated`), then, for each act the index marks abrogated, the act's record
           `/api/<lang>/texts_of_law/<number>` (the JSON behind the public page), whose
           `abrogated_dates_str` gives the date ("aufgehoben am 19.01.2010 per 23.01.2010": the
           date the repeal takes effect, after "per"/"au"/"con effetto", is used). A number the
           rendering has and the index lacks is recorded as `not_on_portal` (older repeals are
           dropped from the index).
  ge-html / vd-akn  official material already cached by tools/official_reader.py for the
           acts the numbering check read: Geneva's page status line ("Texte en vigueur"), Vaud's
           repeal class in the act markup. No abrogation date and no list of repealed acts: enough
           for the status of a citing act, not for the targets of cantonal references.
  ti-index Ticino's official index of acts in force (RLeggi "elenco atti") and the acts that left it
           since 2013, from its archived copies (tools/ti_history.py, results/cantons/ti_history/):
           "abrogated" without a date, the note gives the window in which the act left the index.
  zh-page / ju-page  the official page of each act in Zurich's and Jura's catalogue (tools/act_pages.py):
           "Aufhebungsdatum" on zh.ch, the version selector on rsju.jura.ch.
  lexfind  LexFind (lexfind.ch, the cantons' joint index of their collections; tools/lexfind.py), for
           Neuchâtel (whose portal has no index with status) and Schwyz (whose site asks crawlers to
           stay away). LexFind agrees with the official registers on 99.6% of the acts of the
           cantons where both are read (results/cantons/lexfind/agreement.json).
  The tables of these three are written by their tools; `merge` adds the rendering's flag to them and
  their counts to summary.json (`table` does too).
Requests: GET only, generic User-Agent, robots.txt of each host read first and obeyed, at most 1
request per second per host (hosts in parallel), every request logged in
.cache/official/reqlog.txt, every response cached under .cache/official/raw/<ct>/<lang>/ (the
same cache as tools/official_reader.py; a cached act is never fetched again).

Outputs (deterministic): results/cantons/status/<CT>.csv (number, official status, abrogation date,
source, rendering flag, rendering repeal date) and results/cantons/status/summary.json (per canton:
acts, official in force / abrogated / scheduled / not on portal, and the disagreements with the
rendering's flag).
"""
import argparse
import csv
import json
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
import urllib.robotparser
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import cantonal_text as T  # noqa: E402

ARFA = ROOT / ".cache" / "swiss-law-arfa" / "ch"
OFF = ROOT / ".cache" / "official"
OUT = ROOT / "results" / "cantons" / "status"
UA = "lean-swiss-law research client (max 1 req/s)"
# LexWork portals: the four bilingual cantons and the single-language cantons of tools/portal_fetch.py,
# and the five read directly by tools/official_reader.py. One language per canton.
LEXWORK = {"be": ("https://www.belex.sites.be.ch", "de"), "fr": ("https://bdlf.fr.ch", "fr"),
           "vs": ("https://lex.vs.ch", "fr"), "gr": ("https://www.gr-lex.gr.ch", "de"),
           "sg": ("https://www.gesetzessammlung.sg.ch", "de"), "ag": ("https://gesetzessammlungen.ag.ch", "de"),
           "lu": ("https://srl.lu.ch", "de"), "bs": ("https://www.gesetzessammlung.bs.ch", "de"),
           "bl": ("https://bl.clex.ch", "de"), "zg": ("https://bgs.zg.ch", "de"),
           "tg": ("https://www.rechtsbuch.tg.ch", "de"), "so": ("https://bgs.so.ch", "de"),
           "gl": ("https://gesetze.gl.ch", "de"), "ar": ("https://ar.clex.ch", "de"),
           "ur": ("https://rechtsbuch.ur.ch", "de"), "ow": ("https://gdb.ow.ch", "de"),
           "nw": ("https://gesetze.nw.ch", "de"), "sh": ("https://rechtsbuch.sh.ch", "de"),
           "ai": ("https://ai.clex.ch", "de")}
PAGE_CANTONS = {"GE": "ge-html", "VD": "vd-akn"}
TI_HISTORY = ROOT / "results" / "cantons" / "ti_history"
# tables written by other tools (tools/act_pages.py, tools/lexfind.py): canton -> (source, language)
EXTERNAL = {"ZH": ("zh-page", "de"), "JU": ("ju-page", "fr"), "NE": ("lexfind", "fr"), "SZ": ("lexfind", "de")}
NOT_READABLE = {}
_log = threading.Lock()


def rendering_acts(ct, lang):
    """{number: (is_active flag as written or '', repealed_date or '')} for every rendering file."""
    out = {}
    d = ARFA / ct / lang
    for p in sorted(d.rglob("*.md")) if d.is_dir() else []:
        head = p.read_text(encoding="utf-8", errors="replace")[:4000]
        fm = head.split("\n---", 1)[0]
        m = re.search(r"^systematic_number: '?([^'\n]+)'?", fm, re.M)
        nr = m.group(1).strip() if m else str(p.relative_to(d).with_suffix(""))
        act = re.search(r"^is_active: (\w+)", fm, re.M)
        rep = re.search(r"^repealed_date: '?([0-9-]+)'?", fm, re.M)
        out[nr] = (act.group(1) if act else "", rep.group(1) if rep else "")
    return out


def raw_path(ct, lang, number):
    return OFF / "raw" / ct / lang / (re.sub(r"[^A-Za-z0-9._-]", "_", number) + ".json")


def log(line):
    with _log, open(OFF / "reqlog.txt", "a") as f:
        f.write(line + "\n")


def robots(host):
    p = OFF / "robots" / (urllib.parse.urlparse(host).netloc + ".txt")
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(host + "/robots.txt", headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                p.write_bytes(r.read())
            log(f"{int(time.time())} GET {host}/robots.txt ok")
        except Exception as e:  # noqa: BLE001
            p.write_text("")
            log(f"{int(time.time())} GET {host}/robots.txt error {e}")
        time.sleep(1.05)
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(p.read_text(errors="replace").splitlines())
    return rp


def index_path(ct, lang):
    return OFF / "index" / f"{ct}_{lang}.json"


def get(url, last):
    """GET with the per-host pause; returns (bytes or None, status, time of request)."""
    wait = 1.05 - (time.time() - last)
    if wait > 0:
        time.sleep(wait)
    t = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            data, status = r.read(), "ok"
    except urllib.error.HTTPError as e:
        data, status = json.dumps({"http_status": e.code}).encode(), f"http {e.code}"
    except Exception as e:  # noqa: BLE001 - logged; not cached, so a later run retries
        data, status = None, f"error {e}"
    log(f"{int(t)} GET {url} {status}")
    return data, status, t


def put(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(p)


def portal_index(ct, table_fallback=False):
    """{number: (title, abrogated)} from the cached portal index. table_fallback: when the index is not cached (BE
    and GR do not answer this server), the status table written while it was (results/cantons/status/<CT>.csv),
    whose in-force and abrogated rows are the index's entries with their titles (the same for every canton whose
    index is cached)."""
    host, lang = LEXWORK[ct]
    p = index_path(ct, lang)
    if not p.exists():
        return table_index(ct) if table_fallback else None
    d = json.loads(p.read_bytes())
    out = {}
    for v in d.values() if isinstance(d, dict) else []:
        for e in v if isinstance(v, list) else []:
            nr = (e.get("systematic_number") or "").strip()
            if nr:
                out[nr] = (e.get("title") or "", bool(e.get("abrogated")))
    return out


def table_index(ct):
    """The portal index as the committed status table records it, or None without a table."""
    p = OUT / f"{ct.upper()}.csv"
    if not p.exists():
        return None
    with open(p, newline="") as f:
        return {r["number"]: (r["title"], r["official_status"] == "abrogated") for r in csv.DictReader(f)
                if r["source"] == "lexwork" and r["official_status"] in ("in_force", "abrogated")}


def fetch_canton(ct, limit=None):
    host, lang = LEXWORK[ct]
    rp = robots(host)
    last = 0.0
    url = f"{host}/api/{lang}/texts_of_law/lightweight_index?show_abrogated=true"
    if not index_path(ct, lang).exists():
        if not rp.can_fetch(UA, url):
            log(f"{int(time.time())} SKIP {url} robots.txt")
            return
        data, status, last = get(url, last)
        if data is None or status != "ok":
            return
        put(index_path(ct, lang), data)
    idx = portal_index(ct)
    todo = sorted(nr for nr, (_, ab) in idx.items() if ab and not raw_path(ct, lang, nr).exists())
    if limit is not None:
        todo = todo[:limit]
    print(ct, host, len(idx), "acts in the portal index,", sum(ab for _, ab in idx.values()), "abrogated,",
          len(todo), "records to fetch", flush=True)
    for nr in todo:
        url = f"{host}/api/{lang}/texts_of_law/{urllib.parse.quote(nr)}"
        if not rp.can_fetch(UA, url):
            log(f"{int(time.time())} SKIP {url} robots.txt")
            continue
        data, status, last = get(url, last)
        if data is not None:
            put(raw_path(ct, lang, nr), data)


def cmd_fetch(args):
    OFF.mkdir(parents=True, exist_ok=True)
    cts = args.canton or sorted(LEXWORK)
    ths = [threading.Thread(target=fetch_canton, args=(ct, args.limit)) for ct in cts]
    for t in ths:
        t.start()
    for t in ths:
        t.join()


DATE = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4})")
EFFECT = re.compile(r"(?:\bper|\bau|\bdès le|\bcon effetto (?:dal|al)|\bdal|\bmit Wirkung (?:ab|auf))\s+(\d{1,2}\.\d{1,2}\.\d{4})")


def iso(s):
    """The date the repeal takes effect: the date after "per"/"au"/..., else the last date given."""
    m = EFFECT.search(s or "")
    ds = DATE.findall(m.group(1) if m else (s or ""))
    if not ds:
        return ""
    d, mo, y = ds[-1]
    return f"{y}-{int(mo):02d}-{int(d):02d}"


def lexwork_status(ct, lang, nr, idx):
    """(status, abrogation date ISO or '', note). status: in_force | abrogated | not_on_portal."""
    if idx is None:
        return "not_fetched", "", ""
    if nr not in idx:
        return "not_on_portal", "", "number not in the portal's index"
    if not idx[nr][1]:
        return "in_force", "", ""
    p = raw_path(ct, lang, nr)
    if not p.exists():
        return "abrogated", "", "record not fetched"
    try:
        t = (json.loads(p.read_bytes()).get("text_of_law") or {})
    except ValueError:
        t = {}
    s = t.get("abrogated_dates_str") or ""
    return "abrogated", iso(s), s[:120]


def page_status(ct, number, source):
    """Status of a citing act read from official material already cached (GE, VD, TI):
    GE   the page's status line ("Texte en vigueur" / "Texte abrogé");
    VD   repealed acts carry the class `akn-abroge...` in the act's markup (not only in the style sheet);
    TI   the act is in the official index of acts in force (RLeggi "elenco atti")."""
    c = ct.lower()
    lang = {"GE": "fr", "VD": "fr", "TI": "it"}[ct]
    if source == "ti-html":
        import official_reader as R
        listed = {nr for _, nr, _ in R.ti_index()}
        return ("in_force", "", "in the official index of acts in force") if number in listed else ("not_on_portal", "", "")
    ext = {"ge-html": ".htm", "vd-akn": ".html"}[source]
    p = OFF / "raw" / c / lang / (re.sub(r"[^A-Za-z0-9._-]", "_", number) + ext)
    if not p.exists():
        return "not_fetched", "", ""
    raw = p.read_bytes().decode("cp1252" if source == "ge-html" else "utf-8", errors="replace")
    if source == "ge-html":
        if re.search(r"Texte\s+abrog", raw[:60000]):
            return "abrogated", "", "status line: Texte abrogé"
        if re.search(r"Texte\s+en\s+vigueur", raw[:60000]):
            return "in_force", "", "status line: Texte en vigueur"
        return "unreadable", "", "no status line"
    body = re.sub(r"<style\b.*?</style>", " ", raw, flags=re.S | re.I)
    if re.search(r"class=\"[^\"]*akn-abroge", body):
        return "abrogated", "", "act marked akn-abroge"
    return "in_force", "", "listed; no repeal mark in the act's markup"


def lexfind_active(CT):
    """{number: (lexfind_id, title)} of the acts LexFind lists with a version in force (results/cantons/lexfind/<CT>.csv)."""
    p = ROOT / "results" / "cantons" / "lexfind" / f"{CT}.csv"
    out = {}
    if p.exists():
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["is_active"] == "true":
                    out.setdefault(r["number"], (r["lexfind_id"], r["title"]))
    return out


def write_pages(summ):
    """The tables of PAGE_CANTONS (GE, VD): one row per act the numbering check read. An act read from a PDF
    (tools/pdf_layout.py supplement: the canton publishes it as PDF only, no page with a status line) takes its
    status from LexFind, which lists it in force (the supplement reads only such acts)."""
    pages = T.official_pages()
    for CT, src in sorted(PAGE_CANTONS.items()):
        rows, c = [], Counter()
        lexfind = lexfind_active(CT)
        flags = rendering_acts(CT.lower(), {"GE": "fr", "VD": "fr", "TI": "it"}[CT])
        for ct_, lang, nr, source in T.act_list():
            if ct_ != CT:
                continue
            page, title = pages.get((CT, lang, nr), ""), ""
            if source in ("ge-html", "vd-akn"):
                st, date, note = page_status(CT, nr, source)
                src_ = source
            else:
                assert nr in lexfind, (CT, nr, source)
                st, date, note, src_ = "in_force", "", "LexFind lists a version in force (PDF only)", "lexfind"
                page = f"https://www.lexfind.ch/fe/de/tol/{lexfind[nr][0]}"  # the title comes from the catalogue
            flag = flags.get(nr, ("", ""))
            rend = "repealed" if flag[0].lower() == "false" else ("in_force" if nr in flags else "not_in_rendering")
            rows.append([nr, st, date, src_, page, rend, flag[1], title, note])
            c["acts"] += 1
            c[f"official_{st}"] += 1
            if st in ("in_force", "abrogated") and rend != "not_in_rendering":
                c["compared"] += 1
                off = "repealed" if st == "abrogated" else "in_force"
                if off != rend:
                    c[f"disagree_rendering_{rend}_official_{off}"] += 1
        with open(OUT / f"{CT}.csv", "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["number", "official_status", "abrogation_date", "source", "page", "rendering_flag",
                        "rendering_repealed_date", "title", "note"])
            w.writerows(sorted(rows))
        summ["page_cantons"][CT] = dict(sorted(c.items()))


def cmd_table(args):
    OUT.mkdir(parents=True, exist_ok=True)
    summ = {"cantons": {}, "not_readable": NOT_READABLE, "page_cantons": {}}
    for ct in sorted(LEXWORK):
        host, lang = LEXWORK[ct]
        acts = rendering_acts(ct, lang)
        idx = portal_index(ct)
        if idx is None and (OUT / f"{ct.upper()}.csv").exists():
            # the portal does not answer (BE, GR): the table of the last time it did stays as it is
            with open(OUT / f"{ct.upper()}.csv", newline="") as f:
                kept = list(csv.DictReader(f))
            old = json.loads((OUT / "summary.json").read_text()).get("cantons", {}).get(ct.upper(), {}) \
                if (OUT / "summary.json").exists() else {}
            summ["cantons"][ct.upper()] = {**old, "kept_portal_unreachable": len(kept)}
            continue
        rows, c = [], Counter()
        for nr in sorted(set(acts) | set(idx or {})):
            flag, rdate = acts.get(nr, ("", ""))
            st, date, note = lexwork_status(ct, lang, nr, idx)
            rend = ("repealed" if flag.lower() == "false" else "in_force") if nr in acts else "not_in_rendering"
            title = (idx or {}).get(nr, ("", False))[0]
            rows.append([nr, st, date, "lexwork", f"{host}/app/{lang}/texts_of_law/{nr}", rend, rdate, title, note])
            c["acts"] += 1
            c[f"official_{st}"] += 1
            if nr in acts:
                c["in_rendering"] += 1
            if st in ("in_force", "abrogated") and rend != "not_in_rendering":
                off = "repealed" if st == "abrogated" else "in_force"
                c["compared"] += 1
                if off != rend:
                    c[f"disagree_rendering_{rend}_official_{off}"] += 1
            if st == "not_on_portal" and rend == "in_force":
                c["rendering_in_force_not_on_portal"] += 1
            if st == "abrogated" and not date:
                c["abrogated_without_date"] += 1
        with open(OUT / f"{ct.upper()}.csv", "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["number", "official_status", "abrogation_date", "source", "page", "rendering_flag",
                        "rendering_repealed_date", "title", "note"])
            w.writerows(rows)
        summ["cantons"][ct.upper()] = dict(sorted(c.items()))
    write_pages(summ)
    write_ti(summ)
    merge_external(summ)
    (OUT / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(json.dumps(summ, indent=1))


def merge_external(summ):
    """Add the rendering's flag to the tables of EXTERNAL and their counts to `summ`."""
    head = ["number", "official_status", "abrogation_date", "source", "page", "rendering_flag",
            "rendering_repealed_date", "title", "note"]
    for CT, (source, lang) in sorted(EXTERNAL.items()):
        p = OUT / f"{CT}.csv"
        if not p.exists():
            continue
        flags = rendering_acts(CT.lower(), lang)
        with open(p, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        assert rows and all(r["source"] == source for r in rows), (CT, source)
        c = Counter()
        for r in rows:
            nr, st = r["number"], r["official_status"]
            flag, rdate = flags.get(nr, ("", ""))
            rend = ("repealed" if flag.lower() == "false" else "in_force") if nr in flags else "not_in_rendering"
            r["rendering_flag"], r["rendering_repealed_date"] = rend, rdate
            c["acts"] += 1
            c[f"official_{st}"] += 1
            if nr in flags:
                c["in_rendering"] += 1
            if st in ("in_force", "abrogated") and rend != "not_in_rendering":
                off = "repealed" if st == "abrogated" else "in_force"
                c["compared"] += 1
                if off != rend:
                    c[f"disagree_rendering_{rend}_official_{off}"] += 1
            if st == "abrogated" and not r["abrogation_date"]:
                c["abrogated_without_date"] += 1
        c["source"] = source
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, head, lineterminator="\n")
            w.writeheader()
            w.writerows(sorted(rows, key=lambda r: r["number"]))
        summ["cantons"][CT] = dict(sorted(c.items()))
    summ["cantons"] = dict(sorted(summ["cantons"].items()))
    summ["not_readable"] = {k: v for k, v in summ.get("not_readable", {}).items() if k not in summ["cantons"]}


def cmd_merge(args):
    """Redo the EXTERNAL cantons' entries alone and merge them into summary.json."""
    summ = json.loads((OUT / "summary.json").read_text())
    merge_external(summ)
    (OUT / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: summ["cantons"][k] for k in EXTERNAL if k in summ["cantons"]}, indent=1))


def ti_rows():
    """Ticino's status table: the official index of acts in force (results/cantons/ti_history/index.csv, the copy
    of the RLeggi "elenco atti" read for the snapshot) and the acts that left it since 2013 (history.csv, from its
    archived copies, tools/ti_history.py), as "abrogated" without a date: the note gives the window in which the act
    left the index (last listed, first missing). Renumbered acts are not repeated under their old number."""
    flags = rendering_acts("ti", "it")
    rows, c = [], Counter()

    def add(nr, st, page, title, note):
        flag, rdate = flags.get(nr, ("", ""))
        rend = ("repealed" if flag.lower() == "false" else "in_force") if nr in flags else "not_in_rendering"
        rows.append([nr, st, "", "ti-index", page, rend, rdate, title, note])
        c["acts"] += 1
        c[f"official_{st}"] += 1
        if nr in flags:
            c["in_rendering"] += 1
            c["compared"] += 1
            off = "repealed" if st == "abrogated" else "in_force"
            if off != rend:
                c[f"disagree_rendering_{rend}_official_{off}"] += 1
        if st == "abrogated":
            c["abrogated_without_date"] += 1
    with open(TI_HISTORY / "index.csv", newline="") as f:
        for r in csv.DictReader(f):
            add(r["number"], "in_force", r["page"], r["title"],
                f"in the official index of acts in force (Bollettino of {r['bollettino']})")
    listed = {r[0] for r in rows}
    with open(TI_HISTORY / "history.csv", newline="") as f:
        for r in csv.DictReader(f):
            if r["renumbered_to"] or r["number"] in listed:
                continue
            add(r["number"], "abrogated", "", r["title"],
                f"left the official index of acts in force: listed until {r['last_seen']}, no longer on {r['gone_by']}")
    c["source"] = "ti-index"
    return sorted(rows), dict(sorted(c.items()))


def write_ti(summ):
    rows, c = ti_rows()
    with open(OUT / "TI.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["number", "official_status", "abrogation_date", "source", "page", "rendering_flag",
                    "rendering_repealed_date", "title", "note"])
        w.writerows(rows)
    summ["cantons"]["TI"] = c
    summ["page_cantons"].pop("TI", None)


def cmd_ti(args):
    """Redo Ticino's status table alone and merge it into summary.json."""
    summ = json.loads((OUT / "summary.json").read_text())
    write_ti(summ)
    summ["cantons"] = dict(sorted(summ["cantons"].items()))
    (OUT / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(json.dumps(summ["cantons"]["TI"], indent=1))


def load():
    """{(CT, number): row dict} from results/cantons/status/*.csv."""
    out = {}
    for p in sorted(OUT.glob("*.csv")):
        with open(p, newline="") as f:
            for r in csv.DictReader(f):
                out[(p.stem, r["number"])] = r
    return out


def cmd_pages(args):
    """Rewrite only the tables of GE and VD (after the numbering check's act list changed)."""
    summ = json.loads((OUT / "summary.json").read_text())
    write_pages(summ)
    (OUT / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(json.dumps(summ["page_cantons"], indent=1))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--canton", nargs="+")
    f.add_argument("--limit", type=int)
    sub.add_parser("table")
    sub.add_parser("ti")
    sub.add_parser("merge")
    sub.add_parser("pages")
    args = ap.parse_args()
    {"fetch": cmd_fetch, "table": cmd_table, "ti": cmd_ti, "merge": cmd_merge, "pages": cmd_pages}[args.cmd](args)


if __name__ == "__main__":
    main()
