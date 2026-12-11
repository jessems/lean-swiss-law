"""Lexer and literal reader for the Lean files that tools/generate.py writes (Python stdlib only).

Shared by tools/check_keys.py and tools/check_counts.py. Both run with `python3 -I`, which keeps
the script's own directory off sys.path, so they add it themselves before importing this file.

It reads only the shapes the generator emits (Node, Entry, Link literals, `theorem` statements
with lists, tuples and `some`) and raises LexError on anything else. It is not a Lean parser.
"""
import re


class LexError(ValueError):
    pass


def enc(s):
    """The key of an eId or ELI path: characters as digits in base 0x110000 (SPEC section 1).
    Same as `enc` in ChLaw/Basic.lean: `s.toList.foldl (fun n c => n * 1114112 + c.toNat) 0`."""
    n = 0
    for c in s:
        n = n * 1114112 + ord(c)
    return n


# groups: 1 whitespace, 2 line comment, 3 string, 4 number, 5 identifier (dotted), 6 any other char
_TOKEN = re.compile(r'(\s+)|(--[^\n]*)|("(?:[^"\\]|\\.)*")|(\d+)|([^\W\d]\w*(?:\.[^\W\d]\w*)*)|(\S)', re.S)
_SIMPLE_ESC = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "'": "'"}
_HEX2 = re.compile(r"[0-9a-fA-F]{2}")
_HEX4 = re.compile(r"[0-9a-fA-F]{4}")


def unescape(body, pos=0):
    """Decode the body of a Lean string literal (\\n \\t \\r \\\\ \\" \\' \\xHH \\uHHHH and string gaps)."""
    if "\\" not in body:
        return body
    out, i, n = [], 0, len(body)
    while i < n:
        c = body[i]
        if c != "\\":
            out.append(c)
            i += 1
            continue
        e = body[i + 1:i + 2]
        if e in _SIMPLE_ESC:
            out.append(_SIMPLE_ESC[e])
            i += 2
        elif e == "x" and _HEX2.fullmatch(body[i + 2:i + 4]):
            out.append(chr(int(body[i + 2:i + 4], 16)))
            i += 4
        elif e == "u" and _HEX4.fullmatch(body[i + 2:i + 6]):
            out.append(chr(int(body[i + 2:i + 6], 16)))
            i += 6
        elif e == "\n":  # string gap: the newline and the indentation after it are dropped
            i += 2
            while i < n and body[i] in " \t\r\n":
                i += 1
        else:
            raise LexError(f"unsupported escape `\\{e}` in string near offset {pos}")
    return "".join(out)


def lex(src):
    """Yield (kind, value, pos) for the Lean tokens of `src`. kind: 'str' (decoded), 'num' (int),
    'id' (dotted names allowed) or 'sym' (one character or one of the comment-free symbols).
    Whitespace, line comments and nested block comments are skipped."""
    i, n = 0, len(src)
    while i < n:
        if src.startswith("/-", i):
            depth, j = 1, i + 2
            while depth:
                if j >= n:
                    raise LexError(f"unterminated block comment at offset {i}")
                if src.startswith("/-", j):
                    depth, j = depth + 1, j + 2
                elif src.startswith("-/", j):
                    depth, j = depth - 1, j + 2
                else:
                    j += 1
            i = j
            continue
        m = _TOKEN.match(src, i)
        g, text = m.lastindex, m.group()
        if g in (1, 2):
            pass
        elif g == 3:
            yield "str", unescape(text[1:-1], i), i
        elif g == 4:
            yield "num", int(text), i
        elif g == 5:
            yield "id", text, i
        else:
            if text == '"':
                raise LexError(f"unterminated string literal at offset {i}")
            yield "sym", text, i
        i = m.end()


OPEN = {"⟨": "⟩", "(": ")", "[": "]", "{": "}"}
CLOSE = {v: k for k, v in OPEN.items()}


def _add(frame, tok):
    """Count a token toward the current top-level field of a frame; keep the first two."""
    field = frame[2][-1]
    field[0] += 1
    if field[0] == 1:
        field[1] = tok
    elif field[0] == 2:
        field[2] = tok


def anon_literals(src):
    """Yield (pos, fields) for every anonymous-constructor literal ⟨a, b, ...⟩ in `src`, nested
    ones included. `fields` is a list with one [count, first_token, second_token] per top-level
    field; the tokens of a nested bracket count as one field's tokens, not as separate fields."""
    stack = []  # frames: [open symbol, position, fields]
    for kind, val, pos in lex(src):
        tok = (kind, val, pos)
        if kind == "sym" and val in OPEN:
            if stack:
                _add(stack[-1], tok)
            stack.append([val, pos, [[0, None, None]]])
        elif kind == "sym" and val in CLOSE:
            if not stack or stack[-1][0] != CLOSE[val]:
                raise LexError(f"unbalanced `{val}` at offset {pos}")
            frame = stack.pop()
            if frame[0] == "⟨":
                yield frame[1], [tuple(f) for f in frame[2]]
            if stack:
                _add(stack[-1], tok)
        elif kind == "sym" and val == "," and stack and stack[-1][0] == "⟨":
            stack[-1][2].append([0, None, None])
        elif stack:
            _add(stack[-1], tok)
    if stack:
        raise LexError(f"unclosed `{stack[-1][0]}` at offset {stack[-1][1]}")


def field_value(field):
    """Classify one field: ('str', s), ('num', n), ('bool', b), ('enc', n) for `enc "..."`, or
    ('other', None). `enc "..."` is Lean's own key function applied to a literal."""
    count, t0, t1 = field
    if count == 1 and t0 is not None:
        kind, val, _ = t0
        if kind == "str":
            return "str", val
        if kind == "num":
            return "num", val
        if kind == "id" and val in ("true", "false"):
            return "bool", val == "true"
    if count == 2 and t0 is not None and t0[0] == "id" and t0[1] == "enc" and t1[0] == "str":
        return "enc", enc(t1[1])
    return "other", None


# Shapes of the generated literals (ChLaw/Basic.lean): K = key (number or enc "..."), S = string,
# N = number, B = bool, O = anything else (for the Act literal, whose third field is a tree).
SHAPES = {
    "node": ("K", "S", "S", "S", "N", "B", "N"),  # Node: key, eid, kind, des, parent, live, ctx
    "entry": ("K", "S", "S", "B", "B"),           # Entry: key, id, sr, inForce, inCorpus
    "link": ("S", "S", "K"),                      # Link: site, id, key
    "act": ("S", "S", "O"),                       # Act: sr, lang, nodes (not checked by key)
}
_OK = {"K": {"num", "enc"}, "S": {"str"}, "N": {"num"}, "B": {"bool"}, "O": {"other", "str", "num", "bool", "enc"}}


def classify(fields):
    """Return (shape name, [(kind, value), ...]) for a literal, or (None, values) if unrecognised."""
    values = [field_value(f) for f in fields]
    for name, spec in SHAPES.items():
        if len(spec) == len(values) and all(kind in _OK[s] for s, (kind, _) in zip(spec, values)):
            return name, values
    return None, values


def key_like(values):
    """True for a literal that is meant to be a keyed record (Node, Entry or Link): its key field
    is a number or `enc "..."`. Such a literal must match a shape; the checker fails on it otherwise."""
    return bool(values) and (values[0][0] in ("num", "enc") or
                             (len(values) == 3 and values[2][0] in ("num", "enc")))


# ---- values in a theorem statement (the right-hand side of a claim) ----

def parse_value(toks, i=0):
    """Read one value from a token list (from lex()). Returns (value, next index).
    str/int/bool as Python values; [..] -> list; (a, b) -> tuple; ⟨a, b⟩ -> ('anon', list);
    `some x` -> ('some', x); `none` -> ('none',)."""
    if i >= len(toks):
        raise LexError("unexpected end of statement")
    kind, val, pos = toks[i]
    if kind in ("str", "num"):
        return val, i + 1
    if kind == "id" and val in ("true", "false"):
        return val == "true", i + 1
    if kind == "id" and val == "some":
        inner, j = parse_value(toks, i + 1)
        return ("some", inner), j
    if kind == "id" and val == "none":
        return ("none",), i + 1
    if kind == "sym" and val in OPEN:
        close = OPEN[val]
        items, j = [], i + 1
        while True:
            if j < len(toks) and toks[j][0] == "sym" and toks[j][1] == close:
                j += 1
                break
            item, j = parse_value(toks, j)
            items.append(item)
            if j < len(toks) and toks[j][0] == "sym" and toks[j][1] == ",":
                j += 1
            elif j < len(toks) and toks[j][0] == "sym" and toks[j][1] == close:
                continue
            else:
                raise LexError(f"expected `,` or `{close}` at offset {toks[j][2] if j < len(toks) else pos}")
        if val == "[":
            return items, j
        if val == "(":
            return ("tuple", items), j
        if val == "⟨":
            return ("anon", items), j
        raise LexError(f"unsupported bracket `{val}` in a claim at offset {pos}")
    raise LexError(f"unsupported token {val!r} in a claim at offset {pos}")
