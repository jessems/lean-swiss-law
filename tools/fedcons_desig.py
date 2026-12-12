#!/usr/bin/env python3
"""Designation grammar of the federal numbering layer (used by tools/fedcons_build.py).

A designation is read into tokens `(n, letter, latin)`: the number, an optional letter suffix
(position: a=1, b=2, ...) and an optional Latin ordinal suffix (bis=1, ter=2, quater=3, ...).
`Art. 66abis` -> [(66, 1, 1)]; `Art. 37–39` -> 37, 38, 39; `Art. 301a–301d` -> 301a..301d;
`Art. 275bis und 275ter` -> both. Connectors are written differently per language: ranges
`–`, `-`, `−`, `bis` (de), `à` (fr), `a` (it); lists `und`, `et`, `e`, `,`. A designation that
does not fit the grammar returns None; the caller keeps its context out of the checks.
"""
import re

LATIN = ["bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "novies", "decies",
         "undecies", "duodecies", "terdecies", "quaterdecies", "quinquiesdecies", "sexiesdecies",
         "septiesdecies", "octiesdecies", "noviesdecies", "vicies"]
LATIN_POS = {w: i + 1 for i, w in enumerate(LATIN)}
LATIN_POS["nonies"] = LATIN_POS["novies"]
LATIN_POS["tredecies"] = LATIN_POS["terdecies"]       # SR 951.311 Art. 126ztredecies
LAT = "|".join(sorted(LATIN_POS, key=len, reverse=True))
ALPHA = "abcdefghijklmnopqrstuvwxyz"
ALPHA_NO_J = "abcdefghiklmnopqrstuvwxyz"   # older acts skip j (a list with k and no j)
ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}

ART_PREFIX = re.compile(r"^\s*(?:Art(?:\.|icle|icolo|ikel)?|§)\s*[.:]?\s*", re.IGNORECASE)
NUMCHUNK = re.compile(r"\d+")
RANGE_CONN = {"–", "-", "−", "bis", "à", "a"}
LIST_CONN = {"und", "et", "e", ",", "sowie"}
MID = re.compile(rf"^\s*(?:([a-z]|[A-Z])(?=\s|$|{LAT}|und|et|e\b|à|a\b|[–\-−,])\s*)?(?:({LAT})\s*)?"
                 rf"(–|-|−|bis|à|a|und|et|e|,|sowie)\s*$")
LAST = re.compile(rf"^\s*(?:([a-z]{{1,2}}|[A-Z])\s*)?({LAT})?\s*[.:]?\s*$")


def roman(s):
    s = s.lower()
    if not s or any(c not in ROMAN for c in s):
        return None
    tot = 0
    for i, c in enumerate(s):
        v = ROMAN[c]
        tot += -v if i + 1 < len(s) and ROMAN[s[i + 1]] > v else v
    return tot


def letter_pos(l):
    """Position of an article or paragraph letter suffix: a=1 ... z=26, then aa=27, ab=28, ...
    (Art. 146z, 146aa, 146ab: SR 641.711)."""
    if not l:
        return 0
    l = l.lower()
    if len(l) == 1 and l in ALPHA:
        return ALPHA.index(l) + 1
    if len(l) == 2 and l[0] in ALPHA and l[1] in ALPHA:
        return 26 * (ALPHA.index(l[0]) + 1) + ALPHA.index(l[1]) + 1
    return None


def tokens(body):
    """Tokens and connectors of a designation without its 'Art.' prefix, or None."""
    starts = [m.start() for m in NUMCHUNK.finditer(body)]
    if not starts or body[:starts[0]].strip():
        return None
    toks, conns = [], []
    for k, s in enumerate(starts):
        e = starts[k + 1] if k + 1 < len(starts) else len(body)
        chunk = body[s:e]
        m = NUMCHUNK.match(chunk)
        n, rest = int(m.group(0)), chunk[m.end():]
        if k + 1 < len(starts):
            mm = MID.match(rest)
            if not mm:
                return None
            let, lat, conn = mm.group(1), mm.group(2), mm.group(3)
            conns.append("range" if conn in RANGE_CONN else "list")
        else:
            mm = LAST.match(rest)
            if not mm:
                return None
            let, lat = mm.group(1), mm.group(2)
        lp = letter_pos(let)
        if lp is None:
            return None
        toks.append((n, lp, LATIN_POS[lat] if lat else 0))
    return toks, conns


def expand(toks, conns):
    """Expand ranges: (n1, l1, t1)–(n2, l2, t2). Every designation covered, in order."""
    out = [toks[0]]
    for (a, b), c in zip(zip(toks, toks[1:]), conns):
        if c == "range":
            n1, l1, t1 = a
            n2, l2, t2 = b
            if (n1, l1, t1) >= (n2, l2, t2):
                return None
            if n1 == n2:
                if t1 == 0 and t2 == 0:                     # 301a–301d, 28–28c
                    out += [(n1, x, 0) for x in range(l1 + 1, l2 + 1)]
                elif l1 == l2:                              # 23ter–23sexies
                    out += [(n1, l1, x) for x in range(t1 + 1, t2 + 1)]
                else:
                    return None
            else:
                out += [(x, 0, 0) for x in range(n1 + 1, n2 + 1)]
                if l2:
                    out += [(n2, x, 0) for x in range(1, l2 + 1)]
                elif t2:
                    out += [(n2, 0, x) for x in range(1, t2 + 1)]
        else:
            out.append(b)
    return out


def article(des):
    """Expanded tokens of an article designation, or None. Roman numerals (Art. IV) are read as
    numbers; dotted numbers (Art. 13.11a) are not designations of a plain sequence (None)."""
    m = ART_PREFIX.match(des)
    if not m:
        return None
    body = des[m.end():].strip().rstrip(".:").strip()
    if re.fullmatch(r"[IVXLC]+", body):
        r = roman(body)
        return [(r, 0, 0)] if r else None
    if body.lower() in ("premier", "1er"):
        return [(1, 0, 0)]
    if "." in body:
        return None
    t = tokens(body)
    return expand(*t) if t else None


def paragraph(des):
    """Expanded tokens of a paragraph number ("1", "1bis", "2a", "4 und 5", "3–6"), [] for an
    unnumbered paragraph, None if not a number."""
    d = des.strip().rstrip(".").strip()
    if not d:
        return []
    if not d[0].isdigit():
        return None
    t = tokens(d)
    if t and any(l > 26 for _, l, _ in t[0]):   # "3te", "4et": a paragraph has at most one letter
        return None
    return expand(*t) if t else None


def label(des):
    """A list label: ("let", pos, latin) for a. / abis. / a), ("num", n, suffix) for 1. / 2bis. /
    1a., ("rom", n, 0) candidate for i. / iv., None otherwise (bullets, [tab], 1.1, A1, ...)."""
    d = des.strip()
    d = re.sub(r"[.)]$", "", d).strip()
    m = re.fullmatch(rf"([a-z]{{1,2}})\s?({LAT})?", d)
    if m and (len(m.group(1)) == 1 or m.group(1)[0] == m.group(1)[1]):
        return ("let", m.group(1), LATIN_POS[m.group(2)] if m.group(2) else 0)
    m = re.fullmatch(rf"(\d+)\s?(?:({LAT})|([a-z]))?", d)
    if m:
        suf = LATIN_POS[m.group(2)] if m.group(2) else 0
        return ("num", int(m.group(1)), suf, letter_pos(m.group(3)) if m.group(3) else 0)
    if re.fullmatch(r"[ivxlc]+", d) and roman(d):
        return ("rom", d, 0)
    return None


def letters(pos):
    """Inverse of letter_pos."""
    if not pos:
        return ""
    if pos <= 26:
        return ALPHA[pos - 1]
    return ALPHA[(pos - 1) // 26 - 1] + ALPHA[(pos - 1) % 26]


def canon(tok):
    """Canonical text of one token: 28a, 66abis, 12ter, 146ab."""
    n, l, t = tok
    return f"{n}{letters(l)}{LATIN[t - 1] if t else ''}"
