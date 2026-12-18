#!/usr/bin/env python3
"""Text of the cantonal acts checked by the numbering check, split into tagged segments.

    python3 -I tools/cantonal_text.py <CT> <lang> <number>     print the segments of one act

Used by the single-language text checks (tools/cantonal_dates.py, tools/cantonal_fedrefs.py).
The act list is the numbering check's (results/cantons/consistency/acts.csv): the same act
versions, read from the same source and the same cache, so no request is made here.

Sources (column `source` of acts.csv):
  arfa          benjamin-arfa/swiss-law Markdown (.cache/swiss-law-arfa/ch/<ct>/<lang>/<number>.md)
  ne-rendering  the same, for Neuchâtel (earlier runs, while rsn.ne.ch did not answer; now ne-html)
  lexwork       official LexWork JSON (.cache/official/raw/<ct>/<lang>/<number>.json), `xhtml_tol`
  ti-html       official Ticino HTML (.cache/official/raw/ti/it/<number>.html)
  ge-html       official Geneva HTML (.cache/official/raw/ge/fr/<number>.htm, cp1252)
  vd-akn        official Vaud Akoma Ntoso HTML (.cache/official/raw/vd/fr/<number>.html)
  pdf-copy      benjamin-arfa/swiss-law text extracted from a PDF (LexFind), for acts without a structured
                rendering: Jura, Schwyz and the PDF-only acts of the other cantons (text checks only,
                results/cantons/textonly/acts.csv)
  zh-pdf        official Zurich PDF, as text (.cache/official/raw/zh/de/<number>.txt, tools/zh_pdf.py)
  ju-pdf        official Jura PDF, as text (.cache/official/raw/ju/fr/<number>.txt, pdftotext -layout;
                catalogue-only acts, tools/missing_official.py)
  lexwork-pdf   official LexWork PDF of an act published without text, as text (.cache/official/raw/
                <ct>/<lang>/<number>.txt, pdftotext -layout; tools/missing_official.py)
  pdf-layout    official PDF read through its layout (.cache/official/pdf/<ct>/<lang>/<number>.pdf,
                tools/act_pages.py; tools/pdf_layout.py): Zurich and Jura, the numbering check's acts
  lexfind-pdf   LexFind's copy of the official PDF, read the same way (.cache/lexfind/pdf/..., tools/lexfind.py):
                Schwyz, whose website is never requested
  ne-html       official Neuchâtel HTML (.cache/official/raw/ne/fr/<number>.htm, cp1252; the numbering
                check's Neuchâtel acts, and catalogue-only acts from tools/missing_official.py)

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


TEXTONLY = ROOT / "results" / "cantons" / "textonly" / "acts.csv"
TEXTONLY_SOURCES = {"pdf-copy", "zh-pdf", "ju-pdf", "ne-html", "lexwork", "lexwork-pdf", "lexfind-pdf"}


def textonly_list():
    """[(CT, lang, number, source)] read for the text checks only (tools/textonly_acts.py)."""
    if not TEXTONLY.exists():
        return []
    with open(TEXTONLY, newline="") as f:
        return [(r["canton"], r["lang"], r["number"], r["source"]) for r in csv.DictReader(f) if r["status"] == "read"]


def textonly_pages():
    if not TEXTONLY.exists():
        return {}
    with open(TEXTONLY, newline="") as f:
        return {(r["canton"], r["lang"], r["number"]): r["page"] for r in csv.DictReader(f)}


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
    # ... or split over spans at the start of a paragraph ("Art." + " " + "2"), bold or not
    body = re.sub(r"(<p\b[^>]*>\s*<span[^>]*>\s*Art\.\s*</span>(?:<span[^>]*>\s*</span>)?<span[^>]*>\s*\d+[a-z]*\s*</span>)",
                  r"\1<br>", body)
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


def ne_segments(x):
    """Official Neuchâtel HTML (rsn.ne.ch, Word export): footnotes in MsoFootnote* paragraphs, article
    headings bold or anchored LVMPART_n at the start of a paragraph ("<b>Art</b><b>. 4</b>" joined)."""
    segs, where = [], ""
    for cls, inner in re.findall(r"<p\s+class=\"?([A-Za-z0-9]+)\"?[^>]*>(.*?)</p>", x, re.S):
        t = clean(" ".join(html_lines(inner)))
        if not t:
            continue
        if cls.startswith("MsoFootnote"):
            segs.append(("notes", "note", t))
            continue
        if re.match(r"\s*(?:<a[^>]*>\s*)?<b\b", inner) or 'name="LVMPART_' in inner:
            # as official_reader.ne_html_keys: no footnote calls, "</b>" ends a word ("<b>Art. 11</b><b>1</b>")
            h = re.sub(r"<a href=\"?#_ftn\d+[^>]*>.*?</a>", "", inner, flags=re.S)
            h = clean(" ".join(html_lines(re.sub(r"</b>", " ", h))))
            w = where_of(re.sub(r"^Art\s+\.", "Art.", re.sub(r"^Art\s*(?=\d)", "Art. ", h)))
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


# Text extracted from a PDF (pdf-copy, zh-pdf): page headers and footers, a left margin of side headings
# (Jura), footnote calls printed as "1)" glued to the word or year before them, "1 er" for "1er", words
# hyphenated across lines, and endnotes after the last provision.
# page furniture: Schwyz footer, Zurich footer "1. 7. 25 - 129 3" (version date, issue, page), page numbers
PDF_PAGE = re.compile(r"^(?:SRSZ\s+\d{1,2}\.\d{1,2}\.\d{4}\s+\d{1,4}|(?:\d{1,2}\.\s?){0,2}\d{2}\s+-\s+\d{1,4}(?:\s+\d{1,4})?|\d{1,4}|[0-9][0-9A-Za-z.\-]{0,24}(?:\s+\d{1,4})?|"
                      r"(?:Seite|Page|Pagina)\s+\d+(?:\s*(?:von|de|di|/)\s*\d+)?)$")
PDF_MARGIN = re.compile(r"^(\S[^\n]{0,38}?)\s{3,}(\S.*)$")
PDF_NOTE = re.compile(r"^(\d{1,3})(?:\)|\s)\s*\S")
PDF_YEAR_CALL = re.compile(r"\b((?:1[89]|20)\d\d)\d{1,3}\)")
PDF_CALL = re.compile(r"(?<=[A-Za-zÀ-ÿ’'».,;:])\d{1,3}\)")
PDF_ER = re.compile(r"\b(1)\s+(er|re)\b")


def pdf_clean(s):
    s = PDF_YEAR_CALL.sub(r"\1", s)
    s = PDF_CALL.sub("", s)
    s = PDF_ER.sub(r"\1\2", s)
    return clean(s)


def pdf_where(t, prev):
    """where_of for a PDF line: "Art. 419)" is article 4 with footnote call 19 (the split that
    continues the article sequence is taken)."""
    m = re.match(r"^(§§?|Art\.|Article)\s*(\d+)\)", t)
    if m:
        digits, last = m.group(2), int(re.sub(r"\D", "", prev) or 0)
        cands = [int(digits[:k]) for k in range(1, len(digits))]
        best = min(cands, key=lambda n: (n < last, abs(n - last - 1)), default=None)
        if best is not None:
            return f"{'Art.' if m.group(1) != '§' else '§'} {best}"
    return where_of(pdf_clean(t))


def pdf_segments(text, number="", margin_headings=False):
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        try:
            lines = lines[lines.index("---", 1) + 1:]
        except ValueError:
            pass
    rows = []  # (indent, text) without page furniture
    for raw in lines:
        line = raw.rstrip().replace("\f", "")
        t = line.strip()
        if not t:
            rows.append((0, ""))
        elif t != number and not PDF_PAGE.match(t):
            rows.append((len(line) - len(line.lstrip()), t))
    filled = [(i, t) for i, t in rows if t]
    # Jura (most acts): side headings at the left edge, body in a column indented by 15 to 30,
    # footnotes per page. Other collections can have as many indented lines (tables, centred titles)
    # with the body at the left edge, so the layout is only looked for where it is known to occur.
    column = margin_headings and sum(15 <= i <= 30 and len(t) >= 40 for i, t in filled) >= 0.15 * max(len(filled), 1)
    if not column:  # running heads and page numbers far to the right
        rows = [(i, t) for i, t in rows if not (t and i >= 40 and len(t) <= 45)]
    note_at = None
    if not column:  # endnotes (Zurich, Schwyz): footnote 1 after the last provision heading
        last = max((k for k, (_, t) in enumerate(rows) if t and DESIG.match(t)), default=-1)
        for k in range(last + 1, len(rows)):
            if rows[k][0] <= 6 and re.match(r"^1\s+\S", rows[k][1]):
                note_at = k
                break
    segs, where, buf, state = [], "", [], ["body", ""]

    def flush():
        if buf:
            t = pdf_clean(" ".join(buf))
            if t:
                segs.append((state[1] if state[0] == "note" else where, state[0], t))
        buf.clear()

    def add(t):
        if buf and buf[-1].endswith("-") and t[:1].islower():
            buf[-1] = buf[-1][:-1] + t  # hyphenated across lines
        else:
            buf.append(t)

    for k, (indent, t) in enumerate(rows):
        if not t:
            if state[0] == "body":
                flush()
            continue
        if column:
            m = PDF_NOTE.match(t) if indent < 15 and re.match(r"^\d{1,3}\)", t) else None
            if m:
                flush()
                state[:] = ["note", f"[{m.group(1)}]"]
                add(t)
                continue
            if indent < 15:
                if state[0] == "note":
                    add(t)
                    continue
                mm = PDF_MARGIN.match(t)
                if not mm or DESIG.match(t):
                    if DESIG.match(t):
                        mm = None
                    else:
                        continue  # a side heading alone on its line
                t = mm.group(2) if mm else t
            if state[0] == "note":
                flush()
                state[:] = ["body", ""]
        elif note_at is None or k < note_at:
            # footnotes printed per page as "1) ..." (continuation lines indented)
            m = re.match(r"^(\d{1,3})\)\s", t) if indent <= 6 else None
            if m:
                flush()
                state[:] = ["note", f"[{m.group(1)}]"]
                add(t)
                continue
            if state[0] == "note":
                if 1 <= indent <= 8:
                    add(t)
                    continue
                flush()
                state[:] = ["body", ""]
        if not column and note_at is not None and k >= note_at:
            m = PDF_NOTE.match(t) if indent <= 6 else None
            if m or state[0] != "note":
                flush()
                state[:] = ["note", f"[{m.group(1)}]" if m else "notes"]
            add(t)
            continue
        # "§§ 3 und 7 der ..." at a line start continues a sentence that cites paragraphs
        w = pdf_where(t, where) if len(t) < 400 and not t.startswith("§§") else None
        if w is not None:
            flush()
            where = w
        add(t)
    flush()
    return segs


def read_act(ct, lang, number, source):
    """Segments of one act, or None when the cached text is missing."""
    c = ct.lower()
    if source == "pdf-copy":
        p = ARFA / c / lang / f"{number}.md"
        return pdf_segments(p.read_text(encoding="utf-8", errors="replace"), number, margin_headings=c == "ju") if p.exists() else None
    if source == "zh-pdf":
        p = OFF / "raw" / "zh" / "de" / f"{safe(number)}.txt"
        return pdf_segments(p.read_text(encoding="utf-8", errors="replace"), number) if p.exists() else None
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
    if source == "ju-pdf":
        p = OFF / "raw" / "ju" / "fr" / f"{safe(number)}.txt"
        return pdf_segments(p.read_text(encoding="utf-8", errors="replace"), number, margin_headings=True) if p.exists() else None
    if source == "lexwork-pdf":
        p = OFF / "raw" / c / lang / f"{safe(number)}.txt"
        return pdf_segments(p.read_text(encoding="utf-8", errors="replace"), number) if p.exists() else None
    if source == "ne-html":
        p = OFF / "raw" / "ne" / "fr" / f"{safe(number)}.htm"
        return ne_segments(p.read_bytes().decode("cp1252", errors="replace")) if p.exists() else None
    if source == "ge-html":
        p = OFF / "raw" / "ge" / "fr" / f"{safe(number)}.htm"
        return ge_segments(p.read_bytes().decode("cp1252", errors="replace")) if p.exists() else None
    if source == "vd-akn":
        p = OFF / "raw" / "vd" / "fr" / f"{safe(number)}.html"
        return vd_segments(p.read_text(encoding="utf-8", errors="replace")) if p.exists() else None
    if source in ("pdf-layout", "lexfind-pdf"):
        import pdf_layout
        base = OFF / "pdf" if source == "pdf-layout" else ROOT / ".cache" / "lexfind" / "pdf"
        p = base / c / lang / f"{safe(number)}.pdf"
        return [(w, k, clean(t)) for w, k, t in pdf_layout.segments(p) if clean(t)] if p.exists() else None
    raise ValueError(source)


SOURCE_LABEL = {"arfa": "benjamin-arfa/swiss-law rendering", "ne-rendering": "benjamin-arfa/swiss-law rendering (portal unreachable)",
                "pdf-copy": "benjamin-arfa/swiss-law text extracted from a PDF (LexFind copy)",
                "zh-pdf": "official portal (ZHLex PDF)", "ju-pdf": "official portal (RSJU PDF)",
                "ne-html": "official portal (rsn.ne.ch)", "lexwork-pdf": "official portal (LexWork PDF)",
                "lexwork": "official portal (LexWork)", "ti-html": "official portal (Raccolta delle leggi)",
                "ge-html": "official portal (silgeneve.ch)", "vd-akn": "official portal (BLV)",
                "pdf-layout": "official portal (PDF, layout read)", "lexfind-pdf": "LexFind copy of the official PDF (layout read)"}
OFFICIAL = {"lexwork", "ti-html", "ge-html", "vd-akn", "zh-pdf", "ju-pdf", "ne-html", "lexwork-pdf", "pdf-layout"}


def main():
    ct, lang, number = sys.argv[1:4]
    src = {(a, b, c): s for a, b, c, s in act_list()}.get((ct, lang, number))
    if src is None:
        raise SystemExit("not in the numbering check's act list")
    for w, k, t in read_act(ct, lang, number, src) or []:
        print(f"{k:4} {w:10} {t}")


if __name__ == "__main__":
    main()
