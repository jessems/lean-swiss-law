#!/usr/bin/env python3
"""Text of the cantonal acts checked by the numbering check, split into tagged segments.

    python3 -I tools/cantonal_text.py <CT> <lang> <number>     print the segments of one act

Used by the single-language text checks (tools/cantonal_dates.py, tools/cantonal_fedrefs.py).
The act list is the numbering check's (results/cantons/consistency/acts.csv): the same act
versions, read from the same source and the same cache, so no request is made here.

Sources (column `source` of acts.csv):
  arfa          benjamin-arfa/swiss-law Markdown (.cache/swiss-law-arfa/ch/<ct>/<lang>/<number>.md)
  ne-rendering  the same, for Neuchâtel (the portal did not answer)
  lexwork       official LexWork JSON (.cache/official/raw/<ct>/<lang>/<number>.json), `xhtml_tol`
  ti-html       official Ticino HTML (.cache/official/raw/ti/it/<number>.html)
  ge-html       official Geneva HTML (.cache/official/raw/ge/fr/<number>.htm, cp1252)
  vd-akn        official Vaud Akoma Ntoso HTML (.cache/official/raw/vd/fr/<number>.html)

Each act becomes a list of segments (where, kind, text):
  where  the provision the text belongs to, as printed ("§ 10", "Art. 9"; "" before the first
         article, i.e. title, date line, preamble; "[4]" for footnote 4)
  kind   "body"  the act's own text (title, preamble, articles, annexes as rendered)
         "note"  footnotes and editorial matter added by the publisher: footnotes, change
                 tables, modification histories, "in force since" notes
Text is plain: tags, Markdown emphasis, link targets and footnote calls ("[3]") are removed.
"""
import csv
import html as H
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARFA = ROOT / ".cache" / "swiss-law-arfa" / "ch"
OFF = ROOT / ".cache" / "official"
ACTS = ROOT / "results" / "cantons" / "consistency" / "acts.csv"

DESIG = re.compile(r"^(?:\*\*)?\s*(§§?|Art\.|Artikel|Article|Articolo|Art)\s*(\d+[a-z]?(?:\s?(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|decies))?)\b"
                   r"|^(?:\*\*)?\s*(Article premier|Erster Artikel)\b")
FN_CALL = re.compile(r"\[\d{1,3}\]")
MD_LINK = re.compile(r"\[([^\]]*)\]\(<?[^)>]*>?\)")
WS = re.compile(r"[ \t   ]+")


# A provision that repeals or amends other acts ("Folgende Erlasse werden aufgehoben", "est modifiée comme suit"), a
# transitional provision that keeps old law applicable ("bleibt das bisherige Recht anwendbar"), or a note that
# records a repeal: references to repealed acts are expected there.
CLAUSE = re.compile(r"aufgehoben|aufzuheben|Aufhebung|ausser Kraft|ausser\s+Kraft|wie folgt geändert|geändert\s*:|abrog|"
                    r"modifiée?s? comme suit|est modifiée?|sont modifiée?s|abolit|annullat|modificat[oaie] come segue|è modificat|sono modificat|"
                    r"Übergang|bisherige[sn]?\s+Recht|weiterhin\s+anwendbar|Besitzstand|transitoire|ancien\s+droit|reste(?:nt)?\s+applicable|"
                    r"transitori|diritto\s+(?:anteriore|previgente)|rimane\s+applicabile",
                    re.I)

# The ingress of an act ("gestützt auf ...", "vu ...", "visto ..."): it cites the acts the text was enacted under.
PREAMBLE = re.compile(r"^\s*(?:gestützt\s+auf|in\s+Ausführung|in\s+Anwendung|eingesehen|nach\s+Einsicht|vu|vus|vu\s+les|considérant|"
                      r"visto|visti|vista|viste|richiamat[oaie]|in\s+applicazione|in\s+esecuzione|der\s+\w+\s+des\s+Kantons|beschliesst|"
                      r"auf\s+Antrag)", re.I)


def safe(number):
    return re.sub(r"[^A-Za-z0-9._-]", "_", number)


def act_list():
    """[(CT, lang, number, source)] in the order of acts.csv (sorted)."""
    with open(ACTS, newline="") as f:
        return [(r["canton"], r["lang"], r["number"], r["source"]) for r in csv.DictReader(f)]


def official_pages():
    """(CT, lang, number) -> official page URL, from the numbering check's official sequences."""
    out = {}
    d = OFF / "sequences"
    for p in sorted(d.glob("*.json")) if d.is_dir() else []:
        doc = json.loads(p.read_text())
        for a in doc["acts"]:
            out[(doc["canton"], doc["lang"], a["number"])] = a.get("page") or ""
    return out


def clean(s):
    s = MD_LINK.sub(r"\1", s)
    s = FN_CALL.sub("", s)
    s = s.replace("**", "").replace("__", "")
    s = s.replace("­", "")
    return WS.sub(" ", s).strip()


def where_of(line):
    m = DESIG.match(line)
    if not m:
        return None
    if m.group(3):
        return "Art. 1"
    sym = {"Artikel": "Art.", "Article": "Art.", "Articolo": "Art.", "Art": "Art.", "§§": "§"}.get(m.group(1), m.group(1))
    return f"{sym} {m.group(2).replace(' ', '')}"


def from_lines(lines, note_start=None):
    """Generic line walker. `note_start(line)` -> True when the notes region begins."""
    segs, where, notes = [], "", False
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if not notes and note_start and note_start(line):
            notes = True
        if notes:
            m = re.match(r"^(?:\d{1,3}\.\s*)?\[(\d{1,3})\]", line)
            w = f"[{m.group(1)}]" if m else "notes"
            t = clean(line)
            if t:
                segs.append((w, "note", t))
            continue
        w = where_of(line)
        if w is not None and len(line) < 120:
            where = w
        t = clean(line)
        if t:
            segs.append((where, "body", t))
    return segs


def md_segments(text):
    """benjamin-arfa/swiss-law Markdown: front matter, body, then footnotes ("  1. [1] ...") and,
    after a line '---', the change tables."""
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        try:
            end = lines.index("---", 1)
        except ValueError:
            end = 0
        lines = lines[end + 1:]
    fn = re.compile(r"^\s*\d{1,3}\.\s+\[\d{1,3}\]")
    # footnote lines are indented ("  1. [1] ..."): test before stripping
    out, where, notes = [], "", False
    for raw in lines:
        if not notes and (fn.match(raw) or raw.strip() == "---"):
            notes = True
        if notes:
            m = re.match(r"^\s*\d{1,3}\.\s+\[(\d{1,3})\]", raw)
            t = clean(raw.strip())
            if t and t != "---" and not re.fullmatch(r"[-|\s]+", t):
                out.append((f"[{m.group(1)}]" if m else "notes", "note", t))
            continue
        line = raw.strip()
        if not line:
            continue
        w = where_of(line)
        if w is not None and len(line) < 120:
            where = w
        t = clean(line)
        if t:
            out.append((where, "body", t))
    return out


BLOCK = re.compile(r"</?(?:p|div|br|tr|li|h[1-6]|table|ul|ol|section|article|td|th)\b[^>]*>", re.I)
TAG = re.compile(r"<[^>]+>")


def html_lines(x):
    x = re.sub(r"<(script|style|head)\b.*?</\1>", " ", x, flags=re.S | re.I)
    x = BLOCK.sub("\n", x)
    x = TAG.sub("", x)
    x = H.unescape(x)
    return [WS.sub(" ", s).strip() for s in x.split("\n")]


def lexwork_segments(x):
    x = re.sub(r"<span class='article_symbol'>\s*([^<]*?)\s*</span>\s*<span class='number'>\s*([^<]*?)\s*</span>",
               r"\1 \2 ", x)
    i = x.find("class='footnotes'")
    body, notes = (x, "") if i < 0 else (x[:i], x[i:])
    segs = from_lines(html_lines(body))
    for line in html_lines(notes):
        t = clean(line)
        if t:
            m = re.match(r"^\[?(\d{1,3})\]?\s", line)
            segs.append((f"[{m.group(1)}]" if m else "notes", "note", t))
    return segs


def ti_segments(x):
    i = x.find("-aw-footnote")
    j = x.rfind("<hr", 0, i) if i >= 0 else -1
    body, notes = (x, "") if j < 0 else (x[:j], x[j:])
    # the article designation is a bold span on the line of the article's first paragraph
    body = re.sub(r"(font-weight:bold\"?>\s*Art\.\s*\d+[^<]{0,20}</span>)", r"\1<br>", body)
    k = body.find("numeroLegge")
    if k >= 0:
        body = body[body.rfind("<", 0, k):]
    segs = from_lines(html_lines(body))
    for line in html_lines(notes):
        t = clean(line)
        if t:
            m = re.match(r"^\[(\d{1,3})\]", line)
            segs.append((f"[{m.group(1)}]" if m else "notes", "note", t))
    return segs


GE_NOTE = {"Tadopt", "Tteteadopt", "Tvigueur", "Ttexte", "Tmodifi", "Tteteintit", "TIntit", "sousnote", "vigueur",
           "retour1", "retour2"}


def ge_segments(x):
    segs, where = [], ""
    for cls, inner in re.findall(r"<p\s+class=\"?([A-Za-z0-9]+)\"?[^>]*>(.*?)</p>", x, re.S):
        t = clean(" ".join(html_lines(inner)))
        if not t:
            continue
        if cls in GE_NOTE:
            segs.append(("notes", "note", t))
            continue
        if cls == "article":
            w = where_of(t)
            if w:
                where = w
        segs.append((where, "body", t))
    return segs


def vd_segments(x):
    notes = []

    def cut(m):
        notes.append(m.group(0))
        return " "
    x = re.sub(r"<(script|style)\b.*?</\1>", " ", x, flags=re.S | re.I)
    x = re.sub(r"<div class=\"popper popper-commentaire\".*?</div>\s*</div>", cut, x, flags=re.S)
    x = re.sub(r"(<[^>]*class=\"akn-num[^\"]*\"[^>]*>)", r"\n\1", x)
    segs = from_lines(html_lines(x))
    for n in notes:
        for line in html_lines(n):
            t = clean(line)
            if t:
                segs.append(("notes", "note", t))
    return segs


def read_act(ct, lang, number, source):
    """Segments of one act, or None when the cached text is missing."""
    c = ct.lower()
    if source in ("arfa", "ne-rendering"):
        p = ARFA / c / lang / f"{number}.md"
        return md_segments(p.read_text(encoding="utf-8", errors="replace")) if p.exists() else None
    if source == "lexwork":
        p = OFF / "raw" / c / lang / f"{safe(number)}.json"
        if not p.exists():
            return None
        d = json.loads(p.read_bytes())
        x = re.sub(r"(<span class='number'>\s*\d+)\.(\d+)", r"\1_\2",
                   ((d.get("text_of_law") or {}).get("selected_version") or {}).get("xhtml_tol") or "")
        return lexwork_segments(x)
    if source == "ti-html":
        p = OFF / "raw" / "ti" / "it" / f"{safe(number)}.html"
        return ti_segments(p.read_text(encoding="utf-8", errors="replace")) if p.exists() else None
    if source == "ge-html":
        p = OFF / "raw" / "ge" / "fr" / f"{safe(number)}.htm"
        return ge_segments(p.read_bytes().decode("cp1252", errors="replace")) if p.exists() else None
    if source == "vd-akn":
        p = OFF / "raw" / "vd" / "fr" / f"{safe(number)}.html"
        return vd_segments(p.read_text(encoding="utf-8", errors="replace")) if p.exists() else None
    raise ValueError(source)


SOURCE_LABEL = {"arfa": "benjamin-arfa/swiss-law rendering", "ne-rendering": "benjamin-arfa/swiss-law rendering (portal unreachable)",
                "lexwork": "official portal (LexWork)", "ti-html": "official portal (Raccolta delle leggi)",
                "ge-html": "official portal (silgeneve.ch)", "vd-akn": "official portal (BLV)"}
OFFICIAL = {"lexwork", "ti-html", "ge-html", "vd-akn"}


def main():
    ct, lang, number = sys.argv[1:4]
    src = {(a, b, c): s for a, b, c, s in act_list()}.get((ct, lang, number))
    if src is None:
        raise SystemExit("not in the numbering check's act list")
    for w, k, t in read_act(ct, lang, number, src) or []:
        print(f"{k:4} {w:10} {t}")


if __name__ == "__main__":
    main()
