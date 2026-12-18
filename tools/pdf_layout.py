#!/usr/bin/env python3
"""Structure of an act read from the layout of its PDF: articles, paragraphs, list items.

    python3 -I tools/pdf_layout.py keys FILE.pdf [--lang de]     print the keys of one PDF
    python3 -I tools/pdf_layout.py rows FILE.pdf [PAGES]          print the rows as the reader sees them
    python3 -I tools/pdf_layout.py read CT [--jobs 2] [--force]   -> .cache/official/sequences/<CT>_<lang>.json
    python3 -I tools/pdf_layout.py supplement [CT ...] [--jobs 2]  acts the other cantons publish as PDF only
                                                                  -> .cache/official/sequences/supplement/<CT>_<lang>.json
    python3 -I tools/pdf_layout.py calibrate [--sample JSON]      PDF reading vs official structured text
                                                                  -> results/cantons/pdf_layout/calibration.json

Why: Zurich and Jura publish their collections as PDF only, Schwyz's texts are read from LexFind's
copies of its PDFs, and several hundred acts of other cantons exist only as PDF. Plain text
extracted from a PDF loses what marks the structure: which "Art. 5" is a heading and which a
cross-reference, which digit is a paragraph number and which a footnote call. The layout keeps it.
`mutool draw -F stext` gives every character with its font, size and box, and Swiss collections
print structure the same way:

  article     a row that starts with "Art. 5", "§ 5.", "Article premier", "Articolo 5" (with "5a",
              "5bis", "§ 33 a.", a range "5 et 6", "§§ 6 und 7.", a bracketed list of repealed
              articles "[Art. 20, 21]") at the edge of the body column. Where the act prints its
              headings in bold, only bold ones count, and the leftmost bold heading of a page marks
              the column (quoted articles are indented). Without bold (Zurich), the heading's indent
              from the column is learnt from the act itself, and so is whether its headings end with
              a full stop ("§ 5." against the reference "§ 93 gilt sinngemäss").
  paragraph   a superscript number (at most 85 % of the body size, raised above the line) at the
              start of a row or right after the heading, followed by body text; "2–4" and "3 à 5"
              are ranges of repealed paragraphs, a number followed only by a footnote call is a
              repealed paragraph ("⁴ ⁽¹⁾").
  list item   a row near the column's edge that starts with "a)" or "a." at body size (numbered
              items are not read: a wrapped line may well start "1. Januar").

Not the act's own structure, and dropped: rows set smaller than the body (side headings, tables,
footnotes) or starting left of the column; footnote calls (a superscript that touches the glyph
before it, a bold one after a bold heading, or a number after the heading when the paragraphs
start at 1 below it); running heads and page numbers (text recurring at one height in the page
margins); text quoted by an amending provision ("… wird wie folgt geändert:", "… comme il suit :")
until the act's own next article. Reading stops at an annex or a change table ("Anhang", "Annexe",
"Allegato", "Änderungstabelle", ...) and where the numbering restarts at 1 (final and transitional
provisions numbered on their own, as in the Jura constitution).

`segments` gives the text for the text checks (tools/cantonal_text.py, sources `pdf-layout` and
`lexfind-pdf`): one segment per paragraph, list item or title under its article, lines joined
(words broken at a line's end mended), runs joined by the gaps the page shows, footnotes as notes.

`calibrate` measures the reader where the truth is known: for a sample of acts whose official
structured text we read (LexWork JSON, Ticino, Geneva, Vaud and Neuchâtel HTML), LexFind's copy of
the same act's PDF is read here and the numbering findings of both are compared. `read` never
replaces a sequences file read from an official structured text (unless --force).
"""
import argparse
import csv
import html
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
OFF = ROOT / ".cache" / "official"
SEQ = OFF / "sequences"
OUT = ROOT / "results" / "cantons" / "pdf_layout"

SUFFIX = r"(?:\s?(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|nonies|decies)|[a-z]{1,2}(?![a-z]))?"
# "Art. 5a", "§ 12.", "Article premier", "Art. 5 et 6", "§§ 6 und 7.", "[Art. 20, 21, 22]" (repealed)
ART = re.compile(r"^\[?(?:Art(?:\.|icle|icolo|ikel)?|§§?|Artt?\.)\s*(?P<n>\d+|premier|primo|erster)(?P<s>" + SUFFIX + r")(?P<d1> ?\.)?"
                 r"(?:(?:\s*,\s*\d+" + SUFFIX + r")*\s*(?:,|[–−-]|bis\s+zu|bis|à|a|et|und|e)\s*(?P<m>\d+)(?P<t>" + SUFFIX + r"))?(?P<d2> ?\.)?\]?"
                 r"(?=\s|$|[A-ZÄÖÜÉÈ*(\[])")
SPACED = re.compile(r"^(§§?\s*\d+)\s([a-z])(?=\.|\s*[–-]|\s+(?:und|bis)\s)")
SPACED2 = re.compile(r"^(§§?\s*\d+[a-z]?\s*(?:[–-]|und|bis)\s*\d+)\s([a-z])(?=\.)")


def art_match(text):
    """ART's match of a heading. Zurich writes "§ 33 a." and "§§ 39–40 a." for 33a and 39–40a
    (with "Art." a spaced letter is the title's own enumeration: "Art. 28 b. Gebühren")."""
    if text.startswith("§"):
        text = SPACED2.sub(r"\1\2", SPACED.sub(r"\1\2", text))
    return ART.match(text)


LET = re.compile(r"^(?:([a-z])\)|([a-z])\.|(\d{1,2})\.|(\d{1,2})\))(?=\s|$)")
STOP = re.compile(r"^(?:Anhang|Anhänge|Annexe|Annexes|Allegato|Allegati|Änderungstabelle|Tabelle der Änderungen|"
                  r"Tableau des modifications|Tabella delle modifiche|Modifications?\s*:?$|Änderungen\s*:?$)", re.I)
ANNEX_ROW = re.compile(r"(?:Anhang|Anhänge|Annexe|Annexes|Allegato|Allegati)(?:\s+[\dIVX]{1,4})?", re.I)
SUP = re.compile(r"(?:(?P<call>\d{1,3}\)?)\s+)?(?P<num>\d{1,3}[a-z]{0,6}(?:\s*(?:[–−-]|à|a|bis|e)\s*\d{1,3}[a-z]{0,6})?)")
# a provision that amends other acts introduces the quoted text with these words and a colon;
# the quoted articles, paragraphs and items are not the act's own
AMEND = re.compile(r"(?:wie folgt|folgendermassen|folgendermaßen)\s+(?:geändert|ergänzt|angepasst|neu gefasst)|"
                   r"(?:lautet|lauten)\s+(?:neu|wie folgt)|neue Fassung|comme (?:il )?suit|ainsi qu.il suit|"
                   r"nouvelle teneur|teneur suivante|come segue|seguente tenore|modificat[aoie] come", re.I)
PREV = {"i": ("h",), "v": ("u",), "x": ("w",)}
FN_LINE = re.compile(r"^\d+\)?\s")


def stext(pdf, pages=None):
    """mutool's structured text of `pdf` as XML."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "a.xml"
        subprocess.run(["mutool", "draw", "-q", "-F", "stext", "-o", str(out), str(pdf)] + ([pages] if pages else []),
                       check=True, stderr=subprocess.DEVNULL)
        return out.read_text(encoding="utf-8", errors="replace")


CHAR = re.compile(r'<char quad="([^"]+)" x="([^"]+)" y="([^"]+)"[^>]*c="([^"]*)"')


def pages_of(xml):
    """[[line]] per page; line = {top, bottom, runs: [{font, size, bold, x0, x1, base, text}]}."""
    out = []
    for page in re.findall(r"(?s)<page [^>]*>(.*?)</page>", xml):
        lines = []
        for bbox, body in re.findall(r'(?s)<line bbox="([^"]+)"[^>]*>(.*?)</line>', page):
            x0, y0, x1, y1 = (float(v) for v in bbox.split())
            runs = []
            for font, size, chars in re.findall(r'(?s)<font name="([^"]*)" size="([^"]*)">(.*?)</font>', body):
                cs = CHAR.findall(chars)
                if not cs:
                    continue
                text = html.unescape("".join(c for _, _, _, c in cs))
                # the box of a run is that of its visible characters (a space's box is a full line)
                vis = [q for q, _, _, c in cs if html.unescape(c).strip()] or [q for q, _, _, _ in cs]
                quads = [[float(v) for v in q.split()] for q in vis]
                runs.append({"font": font, "size": float(size), "bold": bool(re.search(r"bold|black|heavy|,b\b|-bd", font, re.I)),
                             "x0": min(q[0] for q in quads), "x1": max(q[2] for q in quads),
                             "top": min(q[1] for q in quads), "bottom": max(q[5] for q in quads),
                             "base": float(cs[0][2]), "text": text})
            if runs:
                # mutool's line box can be inflated by a space or an empty glyph; use the ink of
                # the line's visible characters instead
                # (and of its largest type: a margin note set in the same line may hang lower)
                vis = [r for r in runs if r["text"].strip()] or runs
                mx = max(r["size"] for r in vis)
                vis = [r for r in vis if r["size"] >= 0.88 * mx]
                lines.append({"top": min(r["top"] for r in vis), "bottom": max(r["bottom"] for r in vis), "runs": runs})
        out.append(lines)
    return out


def body_size(pages):
    c = Counter()
    for lines in pages:
        for ln in lines:
            for r in ln["runs"]:
                if r["text"].strip():
                    c[round(r["size"], 1)] += len(r["text"].strip())
    return c.most_common(1)[0][0] if c else 10.0


def rows_of(lines):
    """Group mutool lines into visual rows by vertical overlap; runs of a row sorted by x."""
    rows = []
    for ln in sorted(lines, key=lambda l: (l["top"], l["runs"][0]["x0"])):
        h = ln["bottom"] - ln["top"]
        for row in rows:
            ov = min(row["bottom"], ln["bottom"]) - max(row["top"], ln["top"])
            if ov >= 0.5 * min(h, row["bottom"] - row["top"]):
                row["runs"].extend(ln["runs"])
                row["top"], row["bottom"] = min(row["top"], ln["top"]), max(row["bottom"], ln["bottom"])
                break
        else:
            rows.append({"top": ln["top"], "bottom": ln["bottom"], "runs": list(ln["runs"])})
    for row in rows:
        row["runs"].sort(key=lambda r: r["x0"])
    rows.sort(key=lambda r: r["top"])
    return rows


def classify(rows, size):
    """Per row: the body-size runs and a leading superscript number, if any.
    Returns [(left_x, first_bold, text, sup)] for rows with body-size text."""
    out = []
    for row in rows:
        body = [r for r in row["runs"] if r["size"] >= 0.88 * size and r["text"].strip()]
        small = [r for r in row["runs"] if r["size"] < 0.88 * size and r["text"].strip()]
        sup = None
        if body:  # side headings sit in the margin, left or right of the body text
            lo, hi = min(r["x0"] for r in body) - 2 * size, max(r["x1"] for r in body) + size
            small = [r for r in small if lo <= r["x0"] <= hi]
        ordered = sorted(body + small, key=lambda r: r["x0"])
        ref = max(body, key=lambda r: len(r["text"])) if body else None
        heading = body and art_match(body[0]["text"].strip())
        for i, r in enumerate(ordered):
            # "1", "4a", "2–4" (a range of repealed paragraphs), or "11 1" (a footnote call and
            # the paragraph number set as one run: the number is the last)
            m = None if r["size"] > 0.85 * size else SUP.fullmatch(r["text"].strip())
            if not m:
                continue
            number = re.sub(r"\s*(?:[–−-]|à|a|bis|e)\s*(?=\d)", "-", m["num"])
            raised = ref is not None and r["bottom"] < ref["bottom"] - 0.15 * size
            nxt = ordered[i + 1] if i + 1 < len(ordered) else None
            prev = ordered[i - 1] if i else None
            # a paragraph number opens the row (or follows the article heading) and is followed by
            # body text; a footnote call follows a word or the heading and precedes something else
            # a footnote call touches the glyph before it; a paragraph number is set apart
            # (the glyph may belong to a margin note, so look at all the row's runs)
            # a bold superscript after a bold heading is the heading's footnote call ("§ 5 ⁴")
            if r["bold"] and heading and body[0]["bold"]:
                continue
            attached = not m["call"] and any(o is not r and o["text"].strip() and -0.5 < r["x0"] - o["x1"] < 0.15 * size
                                             for o in row["runs"])
            if raised and not attached and nxt is not None and nxt["size"] >= 0.88 * size and all(
                    (heading and o is body[0]) or o["size"] < 0.88 * size for o in ordered[:i]):
                sup = (r["x0"], number)
                break
        if body and max(r["size"] for r in body) < 0.95 * size:
            # text a little smaller than the body throughout: footnotes, tables, notes
            body, sup = [], None
            small = [r for r in row["runs"] if r["text"].strip()]
        if not body and len(small) >= 2:
            # "⁴ ⁽¹⁾": a repealed paragraph, its number followed only by a footnote call
            first, rest = small[0], small[1:]
            m = SUP.fullmatch(first["text"].strip())
            if m and not m["call"] and all(
                    re.fullmatch(r"\(\d{1,3}\)|\*|…", o["text"].strip()) and o["size"] <= first["size"] for o in rest):
                number = re.sub(r"\s*(?:[–−-]|à|a|bis|e)\s*(?=\d)", "-", m["num"])
                out.append({"left": first["x0"], "bold": False, "text": "", "sup": number, "sup_x": first["x0"],
                            "body_x": first["x1"], "lead": "", "lead_bold": False, "small": False,
                            "top": row["top"], "size": size})
                continue
        if not body and sup is None:
            if small:
                t = re.sub(r"\s+", " ", " ".join(r["text"] for r in sorted(small, key=lambda r: r["x0"]))).strip()
                out.append({"left": min(r["x0"] for r in small), "bold": False, "text": t, "sup": None, "sup_x": None,
                            "body_x": None, "lead": t, "lead_bold": False, "small": True, "top": row["top"]})
            continue
        text = " ".join(r["text"] for r in body).strip()
        plain = runs_text(body, size)
        text = re.sub(r"\s+", " ", text)
        bold = bool(body) and body[0]["bold"]
        left = min([r["x0"] for r in body] + ([sup[0]] if sup else []))
        out.append({"left": left, "bold": bold, "text": text, "sup": sup[1] if sup else None,
                    "sup_x": sup[0] if sup else None, "body_x": min((r["x0"] for r in body), default=None),
                    "lead": body[0]["text"].strip() if body else "", "lead_bold": bold, "small": False,
                    "top": row["top"], "size": max((r["size"] for r in body), default=size),
                    "plain": re.sub(r"\s+", " ", plain)})
    return out


def runs_text(runs, size):
    """The text of runs in reading order: a space between two runs only where the page shows a
    gap (a run boundary can fall inside a word or a number: "3" "0 juin")."""
    out = ""
    prev = None
    for r in sorted(runs, key=lambda r: r["x0"]):
        t = r["text"]
        if prev is not None and out and not out[-1].isspace() and not t[:1].isspace():
            if r["x0"] - prev["x1"] > 0.15 * size or r["x0"] < prev["x0"]:
                out += " "
        out += t
        prev = r
    return out.strip()


def column_edge(lefts):
    """The body column's left edge among row starts: the leftmost start shared by a tenth of the
    rows (paragraph and heading indents lie to its right; stray starts are ignored)."""
    c = Counter(round(x) for x in lefts)
    if not c:
        return None
    # merge starts within a point of each other
    merged = Counter()
    for x, n in sorted(c.items()):
        key = next((k for k in merged if abs(k - x) <= 1), x)
        merged[key] += n
    need = max(3, 0.1 * sum(c.values()))
    frequent = [x for x, n in merged.items() if n >= need]
    return min(frequent) if frequent else None


def page_edges(rows_by_page, size):
    """The body column's left edge per page, or that of all pages of its parity when the page
    has too few rows to tell (pages of one act may be set differently)."""
    # side and section titles (bold, no article number) may stand left of the column
    def text_row(r):
        # (footnotes, set a little smaller than the body, may also start further left)
        return (not r["small"] and abs(r.get("size", 0) - size) < 0.04 * size
                and not (r["lead_bold"] and not art_match(r["text"])))
    parity = {p: column_edge([r["left"] for i, rows in enumerate(rows_by_page) if i % 2 == p
                              for r in rows if text_row(r)]) or 0 for p in (0, 1)}
    out = []
    for i, rows in enumerate(rows_by_page):
        lefts = [r["left"] for r in rows if text_row(r)]
        e = column_edge(lefts) if len(lefts) >= 8 else None
        # a page of indented lines (a list, a table) still has the odd row at the column's edge
        if e is not None and parity[i % 2] < e - 1 and any(abs(x - parity[i % 2]) <= 1 for x in lefts):
            e = parity[i % 2]
        out.append(e if e is not None else parity[i % 2])
    return out


def running(rows_by_page, heights):
    """Drop running heads and page numbers: rows whose text, digits ignored, recurs at the same
    height (within 4 pt) on at least 3 pages and a quarter of them. An article heading is never one:
    with digits ignored, "§ 9" and "§ 18" at the top of three pages look alike."""
    if len(rows_by_page) < 3:
        return rows_by_page
    seen = defaultdict(set)
    for i, rows in enumerate(rows_by_page):
        for r in rows:
            seen[(re.sub(r"\d+", "#", r["text"]), round(r["top"] / 4))].add(i)
    need = max(3, len(rows_by_page) // 4)

    def is_running(i, r):
        k = re.sub(r"\d+", "#", r["text"])
        b = round(r["top"] / 4)
        pages = seen[(k, b)] | seen[(k, b - 1)] | seen[(k, b + 1)]
        # only in the top and bottom margins ("Art. 2" may recur at one height by chance)
        h = max(heights) or 1
        margin = r["top"] < 0.15 * h or r["top"] > 0.85 * h
        return margin and len(pages) >= need and len(r["text"]) <= 80 and not art_match(r["text"])

    return [[r for r in rows if not is_running(i, r)] for i, rows in enumerate(rows_by_page)]


def layout(pdf):
    """Rows per page (running heads dropped), body size, body column edges, page heights, and
    whether the act prints its article headings in bold."""
    pages = pages_of(stext(pdf))
    size = body_size(pages)
    heights = [max((ln["bottom"] for ln in lines), default=0) for lines in pages]
    rows_by_page = running([classify(rows_of(lines), size) for lines in pages], heights)
    has_bold = any(r["lead_bold"] and art_match(r["text"]) for rows in rows_by_page for r in rows if not r["small"])
    edges = page_edges(rows_by_page, size)
    heading = None
    if has_bold:
        # bold headings mark the column themselves: the leftmost on a page (quoted articles of
        # amended acts are indented further)
        for i, rows in enumerate(rows_by_page):
            xs = [r["left"] for r in rows if not r["small"] and r["lead_bold"] and art_match(r["text"])]
            if xs:
                edges[i] = min(xs)
    else:
        # without bold, a heading is told from a wrapped cross-reference ("§ 250 StGB" at the start
        # of a line) by its position: the headings of an act all start at one indent from the
        # body column ("§ 5." versus "§ 93 gilt sinngemäss"); if nearly all headings put a full
        # stop after the number, one without it is a reference; and the headings all use one word
        # ("Art. 1 Name" against a wrapped "Artikel 530 OR mit Sitz in Bern")
        offsets, dots, words = Counter(), Counter(), Counter()
        alone = 0  # headings set on a row of their own anywhere across the column (centred: "Art. 1")
        for i, rows in enumerate(rows_by_page):
            for r in rows:
                m = None if r["small"] else candidate(r, size, edges[i], False)
                if m:
                    offsets[round(r["left"] - edges[i])] += 1
                    dots[bool(m["d1"] or m["d2"])] += 1
                    words[head_word(r["text"])] += 1
                elif not r["small"] and standalone(r["text"]):
                    alone += 1
        if offsets:
            need_dot = dots[True] >= 0.9 * sum(dots.values()) and dots[True] >= 3
            word, n = words.most_common(1)[0]
            heading = (offsets.most_common(1)[0][0], need_dot, word if n >= 0.9 * sum(words.values()) and n >= 3 else None,
                       alone >= 3 and alone >= sum(offsets.values()))
        elif alone >= 3:
            heading = (None, False, None, True)
            # a page whose column edge was misjudged (nearly all its lines indented) is set right
            # by a heading at the learnt indent from a line that does start at the edge
            for i, rows in enumerate(rows_by_page):
                lefts = [r["left"] for r in rows if not r["small"]]
                cands = [r["left"] for r in rows if not r["small"] and candidate(r, size, edges[i], False)]
                if not cands or any(abs(x - edges[i] - heading[0]) <= 2.5 for x in cands):
                    continue
                fits = Counter(round(x - heading[0]) for x in cands
                               if any(abs(y - (x - heading[0])) <= 1.5 for y in lefts))
                if fits:
                    edges[i] = fits.most_common(1)[0][0]
    edges = [(e, heading) for e in edges]
    return rows_by_page, size, edges, heights, has_bold


def candidate(r, size, left_edge, bold, heading=None):
    """The row's ART match if the row can be an article heading. `heading` is the (indent,
    full stop required) learnt for acts without bold headings."""
    m = art_match(r["text"])
    if m and heading is not None and heading[3] and standalone(r["text"]) and not r["sup"]:
        return m  # the act sets its headings on rows of their own, centred
    if not m or abs(r["left"] - left_edge) > 2.5 * size:
        return None
    if r["sup"] and r["sup_x"] < r["body_x"]:  # "⁴ § 93 gilt sinngemäss": a paragraph, not a heading
        return None
    if bold:
        return m if r["lead_bold"] else None
    rest = m.string[m.end():].strip()
    if rest and not (rest[:1].isupper() or rest[:1] in "§«\"(" or r["sup"] or LET.match(rest)):
        return None
    if re.match(r"(?:Abs\.|Absatz|Ziff\.|Bst\.|lit\.|al\.|let\.|cpv\.|ch\.)", rest):
        return None  # a wrapped reference: "Art. 24 Abs. 2 JStG"
    if heading is not None and ((heading[0] is None or abs(r["left"] - left_edge - heading[0]) > 2.5)
                                or (heading[1] and not (m["d1"] or m["d2"]))
                                or (heading[2] and head_word(r["text"]) != heading[2])):
        return None
    return m


def standalone(text):
    """A row that is an article heading and nothing else ("Art. 12", "§ 3.")."""
    m = art_match(text)
    return bool(m) and not m.string[m.end():].strip(" .")


def head_word(text):
    """The word of a heading: "Art.", "Artikel", "Article", "Articolo", "§" ("§§" and "Artt." count as one)."""
    w = re.match(r"\[?(Art(?:\.|icle|icolo|ikel)?|§§?|Artt?\.)", text).group(1)
    return {"§§": "§", "Artt.": "Art."}.get(w, w)


def art_key(m):
    a = ("1" if m["n"] in ("premier", "primo", "erster") else m["n"]) + (m["s"] or "").strip()
    if m["m"]:
        a += "-" + m["m"] + (m["t"] or "").strip()
    return "art_" + a


def read_pdf(pdf, lang="de"):
    """(keys in document order, info) for one PDF."""
    rows_by_page, size, edges, _, has_bold_heading = layout(pdf)
    keys, art, para, stopped = [], None, None, False
    last_let = {}
    ptext, quoting, pending, tentative = "", False, False, None
    for i, rows in enumerate(rows_by_page):
        left_edge, heading_left = edges[i]
        for r in rows:
            # rows starting left of the column (footnotes, margin notes) are not the act's text
            if r["small"] or r["left"] < left_edge - 0.5 * size:
                continue
            text = r["text"]
            if pending:  # the quotation starts after the row that announces it
                quoting, pending = True, False
            if r["sup"] is not None or art_match(text):
                ptext = ""
            ptext += " " + text
            if not quoting and ptext.rstrip().endswith(":") and AMEND.search(ptext):
                pending = True
            # an annex title: in bold where the headings are, or on a row of its own ("ANNEXE")
            if art is not None and STOP.match(text) and (r["lead_bold"] or not has_bold_heading or ANNEX_ROW.fullmatch(text)):
                stopped = True
                break
            # a heading starts a row near the body column's left edge (tables and quoted
            # amendments are indented); without bold headings in the act, it is followed by a
            # capitalised word, a paragraph number or nothing, at the act's heading indent
            m = candidate(r, size, left_edge, has_bold_heading, heading_left)
            if m is not None and quoting:
                # inside quoted text only the act's own next article ends the quotation
                if not follows(art, art_key(m)):
                    continue
                quoting = False
            if m is not None:
                if art is not None and art_key(m) in ("art_1", "art_1er") and int(re.match(r"art_(\d+)", art).group(1)) > 1:
                    stopped = True  # numbering restarts (final or transitional provisions): end of the body
                    break
                art = art_key(m)
                keys.append(art)
                para, tentative = None, None
                if r["sup"]:
                    para = f"{art}/para_{r['sup']}"
                    keys.append(para)
                    if not re.match(r"1(?!\d)", r["sup"]):
                        tentative = len(keys) - 1  # perhaps the heading's footnote call ("§ 2 ⁶ Antrag")
                continue
            if art is None or quoting:
                continue
            if r["sup"] is not None:
                if tentative is not None and re.match(r"1(?!\d)", r["sup"]):
                    del keys[tentative]  # the article's paragraphs start below: that was a call
                tentative = None
                para = f"{art}/para_{r['sup']}"
                keys.append(para)
                continue
            lm = LET.match(text)
            # letters only: a wrapped line may well start "1. Januar" or "31. Dezember"
            # (and items stand near the column's edge: a centred "a) Geltendmachung" is a title)
            if lm and not r["lead_bold"] and (lm.group(1) or lm.group(2)) and r["left"] - left_edge <= 2.5 * size:
                label = next(g for g in lm.groups() if g)
                parent = para or art
                # "i)", "v)", "x)" open a roman list unless they continue a letter list
                if label in "ivx" and len(label) == 1 and last_let.get(parent) not in PREV.get(label, ()):
                    continue
                last_let[parent] = label
                keys.append(f"{parent}/let_{label}")
        if stopped:
            break
    return keys, {"body_size": size, "pages": len(rows_by_page), "bold": has_bold_heading, "stopped_at_annex": stopped}


ZIFF = re.compile(r"^(?P<n>\d{1,2}|[IVX]{1,6})\.(?:\d{1,2}\.?)?(?=\s|$)\s*(?P<w>\S*)")  # "2.1." shows item 2
BARE = re.compile(r"^(?P<n>\d{1,2})\s+[A-ZÄÖÜÉÈÀ]")  # "1 Bemessungsgrundlage": an item heading without a full stop
ROMAN = {r: i for i, r in enumerate("I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX".split(), 1)}


def read_ziffern(pdf):
    """An act without article headings (a decision, an agreement, a tariff) numbered by items ("1.", "2." or "I.",
    "II." at the start of a row; "1. Januar" is a date): the numbers of its top-level items, read like article
    numbers (consecutive repeats are one item: a heading repeated on the next page; "2.1." shows item 2), or
    (None, why) when it has none or the layout is not readable.

    Roman items, where there are two or more, are the top level, else the arabic items. The items stand at one or
    two positions (odd and even pages) at the column's edge or hanging left of it ("1. Zweck" in bold at the
    margin). The top level is the first list: it ends where the numbering starts again at 1 or goes down (a
    second agreement in the file, the text in another language, a table). A list with more than one jump is a
    table or a two-column page read across, as is one that does not start at 1 or jumps over more than two items: the
    act is not read (`ziffern_unreadable`)."""
    import cantonal_dates as D
    months = {m for lang in ("de", "fr", "it") for m in D.MONTHS_BY_LANG[lang]}
    rows_by_page, size, edges, heights, _ = layout(pdf)
    # a page with too few rows to tell its column edge (and none of its parity) has edge 0: take the other pages'
    known = [e for e, _ in edges if e]
    edges = [(e or (min(known) if known else 0), h) for e, h in edges]
    rows = [(i, r) for i, page in enumerate(rows_by_page) for r in page if not r["small"]]
    # Geneva's PDFs end with the act's history, its rows numbered "1. n.t. : intitulé ...": not the act's items
    end = next((j for j, (i, r) in enumerate(rows) if re.match(r"Modifications\s*:\s*$", r["text"])), len(rows))
    rows = rows[:end]
    cands = [(i, r, m) for i, r in rows for m in [ZIFF.match(r["text"])]
             if m and m["w"].strip(",.;:").lower() not in months]
    spots = Counter(round(r["left"] / 3) for i, r, m in cands)
    keep = {k for k, n in spots.items() if n >= 2}
    items = []
    for i, r, m in cands:
        k = round(r["left"] / 3)
        if not ({k - 1, k, k + 1} & keep or abs(r["left"] - edges[i][0]) <= 2.5 * size):
            continue
        if r["left"] - edges[i][0] > 2.5 * size:
            continue
        n = m["n"]
        kind = "roman" if n in ROMAN else "arabic" if n.isdigit() else None
        if not kind:
            continue
        v = ROMAN[n] if kind == "roman" else int(n)
        items.append((kind, v))
        # "I. und II." / "1. et 2.": two items on one row
        m2 = re.match(r"(?:und|et|e|bis|à|–|-)\s+(\d{1,2}|[IVX]{1,6})\.", m.string[m.end("n") + 1:].strip())
        if m2 and (m2.group(1) in ROMAN if kind == "roman" else m2.group(1).isdigit()):
            w = ROMAN[m2.group(1)] if kind == "roman" else int(m2.group(1))
            items.extend((kind, x) for x in range(v + 1, w + 1) if w - v <= 5)
    top = "roman" if sum(k == "roman" for k, _ in items) >= 2 else "arabic"
    seq = []
    for k, v in items:
        if k != top or (seq and v == seq[-1]):
            continue
        if seq and (v == 1 or v < seq[-1]):
            break  # another list
        seq.append(v)
    if top == "arabic" and any(b == a + 2 for a, b in zip(seq, seq[1:])):
        # a number set in a smaller size than its heading ("5." scanned at 8.6 pt before "FOLGEN" at 12 pt) is not
        # body text and drops out of the rows: an item skipped once is looked for among the page's raw runs, set
        # apart at the items' column
        col = [r["left"] for i, r, m in cands if ZIFF.match(r["text"])]
        runs = [r for lines in pages_of(stext(pdf)) for ln in lines for r in ln["runs"]]
        for j in range(len(seq) - 1, 0, -1):
            a, b = seq[j - 1], seq[j]
            if b == a + 2 and any(r["text"].strip() == f"{a + 1}." and any(abs(r["x0"] - x) <= 1.5 for x in col)
                                  for r in runs):
                seq.insert(j, a + 1)
    if len(seq) < 2:
        # no "1." items: numbers without a full stop, read only where they are unmistakable and run 1, 2, 3, ...
        # with no gap: item headings in bold at the column's edge ("1      Bemessungsgrundlage") or, in an act of a
        # single unheaded article (no item and no heading anywhere), its paragraph numbers ("¹ Il y a pénurie ...":
        # at most nine, none at the foot of a page, where footnotes set at the body's size look the same)
        single = not cands and not any(art_match(r["text"]) for i, r in rows)
        for pick, most in ((lambda i, r: r["lead_bold"] and not r["sup"] and BARE.match(r["text"])
                            and abs(r["left"] - edges[i][0]) <= 1.5 * size, 99),
                           (lambda i, r: single and r["sup"] and re.fullmatch(r"\d", r["sup"]) and not r["lead_bold"]
                            and abs(r["sup_x"] - edges[i][0]) <= 1.5 * size and r["top"] < 0.85 * heights[i], 9)):
            nums = []
            for i, r in rows:
                if pick(i, r):
                    v = int(r["sup"] or BARE.match(r["text"])["n"])
                    if not nums or v != nums[-1]:
                        nums.append(v)
            if 2 <= len(nums) <= most and nums == list(range(1, len(nums) + 1)):
                return nums, None
        return None, "no_articles"
    if seq[0] != 1 or sum(b != a + 1 for a, b in zip(seq, seq[1:])) > 1 or any(b > a + 3 for a, b in zip(seq, seq[1:])):
        return None, "ziffern_unreadable"  # its start not read, or a row of a table or a footnote read as an item
    return seq, None


def follows(prev, key):
    """Can article `key` come right after `prev` in an act (same number with a letter, or the
    next few numbers)?"""
    p = re.match(r"art_(\d+)", prev or "art_0")
    k = re.match(r"art_(\d+)", key)
    return bool(p and k) and int(p.group(1)) <= int(k.group(1)) <= int(p.group(1)) + 2


def printed(m):
    """The provision as printed: "Art. 5a", "§ 12", "Art. 1" for "Article premier"."""
    sym = "§" if m.group(0).startswith("§") else "Art."
    n = "1" if m["n"] in ("premier", "primo", "erster") else m["n"]
    return f"{sym} {n}{(m['s'] or '').strip()}"


def join(a, b):
    """Two lines of one paragraph: a word broken at the line's end is mended ("Bür-" + "ger"),
    a dash before a conjunction is kept ("Kantons- und")."""
    if a.endswith("-") and len(a) > 1 and a[-2].isalpha() and b[:1].islower() and not re.match(
            r"(?:und|oder|bzw|sowie|et|ou|e|o)\b", b):
        return a[:-1] + b
    return a + " " + b


def segments(pdf):
    """[(where, kind, text)] in the shape of tools/cantonal_text.py: one body segment per paragraph,
    list item or title under the provision it belongs to ("" before the first article), its lines
    joined; footnotes (smaller rows, or rows left of the column, that start with a number in the
    lower part of a page) as notes "[n]". Superscript paragraph numbers and footnote calls are not
    part of the text."""
    rows_by_page, size, edges, heights, has_bold_heading = layout(pdf)
    segs, where, open_ = [], "", False
    for i, rows in enumerate(rows_by_page):
        left_edge, heading_left = edges[i]
        low = 0.55 * heights[i] if heights[i] else None
        for r in rows:
            text = r.get("plain") or r["text"]  # the words as the page shows them (runs joined by their gaps)
            if not r["text"]:
                open_ = False
                continue
            if r["small"] or r["left"] < left_edge - 0.5 * size:
                fm = re.match(r"^(\d{1,3})\)?\s+\S", text)
                # a footnote: in the lower part of the page, or unmistakable anywhere ("4) RS 837.171",
                # "12 SRSZ 1.1", on a short last page right below the text)
                sure = fm and (re.match(r"^\d{1,3}\)\s", text) or re.match(
                    r"^\d{1,3}\s+(?:RS|SR|AS|RO|FF|BBl|LS|OS|GS|RSJU|SRSZ|RSN|RL|BO|BU)\b", text))
                if fm and ((low and r["top"] > low) or sure):
                    segs.append((f"[{fm.group(1)}]", "note", text))
                elif segs and segs[-1][1] == "note" and low and r["top"] > low:
                    segs[-1] = (segs[-1][0], "note", join(segs[-1][2], text))
                else:
                    segs.append((where, "body", text))
                open_ = False
                continue
            m = candidate(r, size, left_edge, has_bold_heading, heading_left)
            if m:
                where = printed(m)
            # a heading, a paragraph number, a list item or bold type opens a segment
            new = m or r["sup"] is not None or LET.match(r["text"]) or r["lead_bold"]
            if open_ and not new and segs and segs[-1][0] == where and segs[-1][1] == "body":
                segs[-1] = (where, "body", join(segs[-1][2], text))
            else:
                segs.append((where, "body", text))
            open_ = not r["lead_bold"] or bool(m)
    return segs


# ------------------------------------------------------------------------------------------------ cli

LEXFIND = ROOT / ".cache" / "lexfind" / "pdf"
STATUS_DIR = ROOT / "results" / "cantons" / "status"
LANGS = {"ZH": "de", "JU": "fr", "SZ": "de"}


def safe(number):
    return re.sub(r"[^A-Za-z0-9._-]", "_", number)


def pdf_acts(ct):
    """[(number, lang, pdf path, page, reader)] of the acts in force whose PDF we hold.
    Zurich and Jura: the official PDF fetched by tools/act_pages.py (status from the act's page).
    Otherwise: LexFind's copy (tools/lexfind.py pdf), for acts LexFind lists in force."""
    out = []
    res = OFF / "raw" / ct.lower() / "pages" / "_results.csv"
    if ct in ("ZH", "JU") and res.exists():
        with open(res, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                p = OFF / "pdf" / ct.lower() / LANGS[ct] / f"{safe(r['number'])}.pdf"
                if r["status"] == "in_force" and p.exists():
                    out.append((r["number"], LANGS[ct], p, r["pdf_page"] or r["page"], "pdf-layout"))
        return sorted(out)
    idx = ROOT / "results" / "cantons" / "lexfind" / f"{ct}.csv"
    with open(idx, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["is_active"] != "true":
                continue
            for d in sorted((LEXFIND / ct.lower()).glob("*")) if (LEXFIND / ct.lower()).is_dir() else []:
                p = d / f"{safe(r['number'])}.pdf"
                if p.exists():
                    out.append((r["number"], d.name, p, f"https://www.lexfind.ch/fe/de/tol/{r['lexfind_id']}/{d.name}",
                                "lexfind-pdf"))
    return sorted(set(out))


def _read_one(item):
    number, lang, path, page, reader = item
    if reader == "lexwork":  # the portal's structured text (a record the main source lacks)
        import official_reader as OR
        keys = OR.lexwork_keys(json.loads(path.read_bytes()).get("text_of_law") or {})
        return number, lang, page, reader, keys or [], {"bold": None}
    if reader == "ne-html":  # rsn.ne.ch page of an act the main reader's list lacks
        import official_reader as OR
        keys = OR.ne_html_keys(path.read_bytes().decode("cp1252", errors="replace"))
        return number, lang, page, reader, keys or [], {"bold": None}
    try:
        keys, info = read_pdf(path, lang)
    except Exception as e:  # noqa: BLE001 - recorded as skipped
        return number, lang, page, reader, None, {"error": str(e)}
    return number, lang, page, reader, keys, info


def cmd_read(args):
    from multiprocessing import Pool
    import official_reader as OR
    ct = args.canton.upper()
    items = pdf_acts(ct)
    with Pool(args.jobs) as pool:
        results = pool.map(_read_one, items, chunksize=4)
    by_lang = defaultdict(lambda: {"acts": [], "skipped": Counter(), "readers": Counter()})
    for number, lang, page, reader, keys, info in results:
        d = by_lang[lang]
        d["readers"][reader] += 1
        if keys is None:
            d["skipped"]["read_error"] += 1
            continue
        if not any(k.startswith("art_") and "/" not in k for k in keys):
            d["skipped"]["no_articles"] += 1
            continue
        arts, paras, lets = OR.sequences_from_keys(keys, lang)
        d["acts"].append({"number": number, "version": None, "page": page, "arts": arts, "paras": paras,
                          "lets": lets, "bold": info["bold"]})
    SEQ.mkdir(parents=True, exist_ok=True)
    for lang, d in sorted(by_lang.items()):
        reader = d["readers"].most_common(1)[0][0]
        out = SEQ / f"{ct}_{lang}.json"
        if out.exists() and json.loads(out.read_text()).get("reader") not in ("pdf-layout", "lexfind-pdf") and not args.force:
            # the official structured text, where there is one, is better than any PDF
            print(ct, lang, "kept", out.name, "(read from the official structured text; --force to replace)")
            continue
        doc = {"canton": ct, "lang": lang, "reader": reader,
               "host": "https://www.lexfind.ch" if reader == "lexfind-pdf" else "",
               "note": "structure read from the PDF's layout (tools/pdf_layout.py)",
               "acts": sorted(d["acts"], key=lambda a: a["number"]), "skipped": dict(sorted(d["skipped"].items()))}
        out.write_text(json.dumps(doc, ensure_ascii=False, sort_keys=True) + "\n")
        print(ct, lang, reader, len(d["acts"]), "acts read;", dict(d["skipped"]), flush=True)


def supplement_acts(cantons=None):
    """[(number, lang, path, page, reader, canton)] of the text-only acts (results/cantons/textonly/acts.csv: in
    force, no structured text in the canton's main source) whose text we hold in a form that shows their
    structure: the portal's structured record (reader `lexwork`: acts the snapshot lacks or marks repealed while
    the portal lists them in force), the canton's official PDF for Zurich and Jura, LexFind's copy of the PDF
    otherwise. Only acts the canton's status table lists in force, and only in cantons whose checks can run again
    with them: a LexWork canton needs its portal index (cached, or as its status table records it)."""
    import cantonal_status as S
    out = []
    official = S.load()
    waiting = {ct.upper() for ct in S.LEXWORK if S.portal_index(ct, table_fallback=True) is None}
    pages = {}
    # the text-only list as it is without any supplement (acts an earlier supplement added stay candidates)
    import io
    import textonly_acts
    cands = [r for r in csv.DictReader(io.StringIO(textonly_acts.build(main_only=True))) if r["status"] == "read"]
    import gzip
    with gzip.open(ROOT / "data" / "coverage" / "coverage_catalogues.csv.gz", "rt", newline="", encoding="utf8") as f:
        catalogue = {(r["canton"], r["number"]) for r in csv.DictReader(f)}
    idx = {}
    for ct in {r["canton"] for r in cands}:
        p = ROOT / "results" / "cantons" / "lexfind" / f"{ct}.csv"
        if p.exists():
            with open(p, newline="", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    if r["is_active"] == "true":
                        idx[(ct, r["number"])] = r["lexfind_id"]
    if True:
        for r in cands:
            ct, lang, number = r["canton"], r["lang"], r["number"]
            if r["status"] != "read" or (cantons and ct not in cantons) or ct in waiting:
                continue
            st = official.get((ct, number))
            if ct in S.PAGE_CANTONS and (st or {}).get("source") == "lexfind":
                st = None  # a row the last supplement added (cantonal_status.py pages): decided again here
            if st is None and ct in S.PAGE_CANTONS:
                pass  # Geneva's and Vaud's tables list the acts with an official page; a PDF-only act: LexFind's flag
            elif (STATUS_DIR / f"{ct}.csv").exists() and (st or {}).get("official_status") != "in_force":
                continue
            off = OFF / "pdf" / ct.lower() / lang / f"{safe(number)}.pdf"
            lf = LEXFIND / ct.lower() / lang / f"{safe(number)}.pdf"
            raw = OFF / "raw" / ct.lower() / lang / f"{safe(number)}.json"
            htm = OFF / "raw" / "ne" / "fr" / f"{safe(number)}.htm"
            if r["source"] == "lexwork" and raw.exists():
                out.append((number, lang, raw, r["page"], "lexwork", ct))
            elif r["source"] == "ne-html" and htm.exists():  # Neuchâtel's official page, the main reader's source
                out.append((number, lang, htm, r["page"], "ne-html", ct))
            elif st is None and ct in S.PAGE_CANTONS and ((ct, number) not in idx or (ct, number) not in catalogue):
                continue  # PDF-only Geneva/Vaud act: LexFind lists it in force and the official catalogue lists it
            elif ct in ("ZH", "JU") and off.exists():
                out.append((number, lang, off, r["page"] or pages.get((ct, lang, number), ""), "pdf-layout", ct))
            elif lf.exists() and (ct, number) in idx:
                out.append((number, lang, lf, f"https://www.lexfind.ch/fe/de/tol/{idx[(ct, number)]}/{lang}", "lexfind-pdf", ct))
    return sorted(out, key=lambda x: (x[5], x[1], x[0]))


STRUCTURED = ("lexwork", "ne-html")  # supplement readers of an official structured text, not of a PDF


def _read_supp(item):
    *rest, ct = item
    number, lang, page, reader, keys, info = _read_one(tuple(rest))
    heads = [k for k in keys or [] if k.startswith("art_") and "/" not in k]
    if reader not in STRUCTURED and 0 < len(heads) < 3 and not re.match(r"art_1(?!\d)", heads[0]):
        keys = []  # one or two wrapped references ("Art. 41 Baureglement") in a plan or a report: no headings
    if keys is not None and reader not in STRUCTURED and not any(k.startswith("art_") and "/" not in k for k in keys):
        try:
            info["ziffern"], info["why"] = read_ziffern(rest[2])
        except Exception as e:  # noqa: BLE001 - recorded as skipped
            info["ziffern"], info["why"] = None, "read_error"
    return ct, number, lang, page, reader, keys, info


def cmd_supplement(args):
    """The acts a canton publishes only as PDF while its other acts come from a structured source: their
    structure read from the PDF's layout, one supplement file per canton and language. The numbering check
    (tools/consistency_build.py) adds them to that canton's module, each act with its own source."""
    from multiprocessing import Pool
    import official_reader as OR
    items = supplement_acts({c.upper() for c in args.canton} or None)
    with Pool(args.jobs) as pool:
        results = pool.map(_read_supp, items, chunksize=4)
    by = defaultdict(lambda: {"acts": [], "skipped": Counter(), "readers": Counter(), "ziffern": 0, "skipped_acts": []})
    for ct, number, lang, page, reader, keys, info in results:
        d = by[(ct, lang)]
        if keys is None:
            d["skipped"]["read_error"] += 1
            d["skipped_acts"].append([number, "read_error", reader])
            continue
        if not any(k.startswith("art_") and "/" not in k for k in keys):
            if info.get("ziffern"):  # no article headings: its numbered items
                d["readers"][reader] += 1
                d["ziffern"] += 1
                d["acts"].append({"number": number, "page": page, "reader": reader, "arts": info["ziffern"], "paras": [],
                                  "lets": [], "units": "ziffern", "bold": info["bold"]})
            else:
                d["skipped"][info.get("why") or "no_articles"] += 1
                d["skipped_acts"].append([number, info.get("why") or "no_articles", reader])
            continue
        arts, paras, lets = OR.sequences_from_keys(keys, lang)
        d["readers"][reader] += 1
        d["acts"].append({"number": number, "page": page, "reader": reader, "arts": arts, "paras": paras, "lets": lets,
                          "bold": info["bold"]})
    out_dir = SEQ / "supplement"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.json"):  # a canton left out this time must not keep an earlier supplement
        if not args.canton or old.stem.split("_")[0] in {c.upper() for c in args.canton}:
            old.unlink()
    for (ct, lang), d in sorted(by.items()):
        doc = {"canton": ct, "lang": lang, "note": "acts published as PDF only; structure read from the PDF's layout "
               "(tools/pdf_layout.py supplement); acts without article headings by their numbered items (units: "
               "ziffern)", "acts": sorted(d["acts"], key=lambda a: a["number"]),
               "skipped": dict(sorted(d["skipped"].items())), "ziffern": d["ziffern"],
               "skipped_acts": sorted(d["skipped_acts"])}
        (out_dir / f"{ct}_{lang}.json").write_text(json.dumps(doc, ensure_ascii=False, sort_keys=True) + "\n")
        print(ct, lang, len(d["acts"]), "acts read;", dict(d["readers"]), dict(d["skipped"]), flush=True)


def cmd_keys(args):
    keys, info = read_pdf(args.pdf, args.lang)
    print(json.dumps(info))
    for k in keys:
        print(k)


def cmd_rows(args):
    pages = pages_of(stext(args.pdf, args.pages))
    size = body_size(pages)
    print("body size", size)
    for i, lines in enumerate(pages, 1):
        for r in classify(rows_of(lines), size):
            print(i, f"{r['left']:6.1f}", "B" if r["lead_bold"] else " ", f"^{r['sup']}" if r["sup"] else "  ", r["text"][:100])


def sequences(keys, lang):
    import official_reader as OR
    return OR.sequences_from_keys(keys, lang)


def compare(seq_pdf, seq_off):
    """Per sequence kind: equal or not, and the findings each yields."""
    import consistency_build as CB
    arts_p, paras_p, lets_p = seq_pdf
    arts_o, paras_o, lets_o = seq_off
    f_p = CB.findings(arts_p, [tuple(x) for x in paras_p], [tuple(x) for x in lets_p])
    f_o = CB.findings(arts_o, [tuple(x) for x in paras_o], [tuple(x) for x in lets_o])
    return {"arts": arts_p == arts_o,
            "paras": dict((a, list(n)) for a, n in paras_p) == dict((a, list(n)) for a, n in paras_o),
            "lets": dict((a, list(n)) for a, n in lets_p) == dict((a, list(n)) for a, n in lets_o),
            "findings_pdf": [list(x) for x in f_p], "findings_official": [list(x) for x in f_o]}


def cmd_calibrate(args):
    sample = json.loads(Path(args.sample).read_text()) if args.sample else None
    result = {"note": "LexFind's PDF of an act read by tools/pdf_layout.py vs the official structured text of "
                      "the same act (.cache/official/sequences); per canton: acts compared, sequences equal, "
                      "findings equal", "cantons": {}, "acts": []}
    tot = Counter()
    for f in sorted(SEQ.glob("*.json")):
        d = json.loads(f.read_text())
        ct, lang = d["canton"], d["lang"]
        if d.get("reader") in ("pdf-layout", "lexfind-pdf"):
            continue  # read from a PDF itself: nothing to calibrate against
        off = {a["number"]: a for a in d["acts"]}
        pdfdir = ROOT / ".cache" / "lexfind" / "pdf" / ct.lower() / lang
        c = Counter()
        nums = sample.get(ct, []) if sample else sorted(off)
        for n in nums:
            p = pdfdir / (re.sub(r"[^A-Za-z0-9._-]", "_", n) + ".pdf")
            if n not in off or not p.exists():
                continue
            try:
                keys, info = read_pdf(p, lang)
            except Exception as e:  # noqa: BLE001
                c["error"] += 1
                result["acts"].append({"canton": ct, "number": n, "error": str(e)})
                continue
            a = off[n]
            cmp = compare(sequences(keys, lang), (a["arts"], a["paras"], a["lets"]))
            c["acts"] += 1
            for k in ("arts", "paras", "lets"):
                c[f"{k}_equal"] += cmp[k]
            same_findings = cmp["findings_pdf"] == cmp["findings_official"]
            c["findings_equal"] += same_findings
            c["all_equal"] += cmp["arts"] and cmp["paras"] and cmp["lets"]
            c["findings_pdf"] += len(cmp["findings_pdf"])
            c["findings_official"] += len(cmp["findings_official"])
            c["findings_pdf_also_official"] += len([x for x in cmp["findings_pdf"] if x in cmp["findings_official"]])
            if not same_findings or not (cmp["arts"] and cmp["paras"] and cmp["lets"]):
                result["acts"].append({"canton": ct, "number": n, "bold": info["bold"], **cmp})
        if c["acts"]:
            result["cantons"][ct] = dict(sorted(c.items()))
            tot.update(c)
            print(ct, dict(sorted(c.items())), flush=True)
    result["total"] = dict(sorted(tot.items()))
    if tot["findings_pdf"]:
        result["total"]["precision"] = round(tot["findings_pdf_also_official"] / tot["findings_pdf"], 4)
    if tot["findings_official"]:
        result["total"]["recall"] = round(tot["findings_pdf_also_official"] / tot["findings_official"], 4)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "calibration.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print("total", result["total"])


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("keys")
    s.add_argument("pdf")
    s.add_argument("--lang", default="de")
    s = sub.add_parser("rows")
    s.add_argument("pdf")
    s.add_argument("pages", nargs="?")
    s = sub.add_parser("read")
    s.add_argument("canton")
    s.add_argument("--jobs", type=int, default=2)
    s.add_argument("--force", action="store_true", help="replace a sequences file read from official structured text")
    s = sub.add_parser("supplement")
    s.add_argument("canton", nargs="*")
    s.add_argument("--jobs", type=int, default=2)
    s = sub.add_parser("calibrate")
    s.add_argument("--sample")
    args = ap.parse_args()
    {"keys": cmd_keys, "rows": cmd_rows, "read": cmd_read, "supplement": cmd_supplement, "calibrate": cmd_calibrate}[args.cmd](args)


if __name__ == "__main__":
    main()
