#!/usr/bin/env python3
"""Portal confirmation of cantonal findings against the official LexWork structured text.

    python3 -I tools/portal_check.py parse <ct> <lang> <number>        print the official keys
    python3 -I tools/portal_check.py confirm <sample.json> <out.json>   check findings

The official record (`tools/portal_fetch.py`) holds `xhtml_tol`, the canton's structured text:
`div.article` (article number in `span.number`), `div.paragraph` (paragraph number in
`span.number`), `table.enumeration_item` (list item label in `td.number`; leading empty cells give
the nesting depth), and repealed stubs as `span.abrogation_ellip` (an ellipsis) or a text that is
only a repeal word. This script turns that into keys in the scheme of docs/CANTONS_SPEC.md
(`art_<n>`, `art_<n>/para_<m>`, `.../let_<x>`) with live/stub, and decides per finding:
`confirmed` (the difference is visible in the official structure), `not_confirmed` (it is not:
e.g. the provision exists in both languages), or `not_found` (the provision is absent from the
official text of the source language, so the official text cannot show this difference).
"""
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portal_fetch as pf  # noqa: E402

REPEAL_ONLY = re.compile(r"^(aufgehoben|abrog[ée]e?s?|abrogat[oaie]|abolì|abolid[ae]s?)\.?$", re.I)
TAG = re.compile(r"<[^>]+>")


def clean(s):
    s = html.unescape(TAG.sub(" ", s)).replace(" ", " ")
    s = unicodedata.normalize("NFC", s)
    return re.sub(r"\s+", " ", s).replace("*", "").strip()


def norm_art(s):
    s = clean(s).lower()
    s = re.sub(r"^(art\.?|article|artikel|articolo|artitgel|§)\s*", "", s)
    if s.startswith("premier") or s == "1er":
        return "1"
    return re.sub(r"[\s.]", "", s).replace("–", "-")


def norm_label(s):
    return re.sub(r"[\s.)\\(]", "", clean(s).lower()).replace("–", "-")


def blank_or_repeal(text):
    t = re.sub(r"[\s.…·]", "", text)
    return t == "" or bool(REPEAL_ONLY.match(text.strip()))


TOKEN = re.compile(r"<div class='article'>|<div class='paragraph'>|<table class='enumeration_item'>")


def parse_xhtml(x):
    """Official keys -> live (True) / stub (False), in document order."""
    keys = {}
    art_stub, art_text = set(), set()
    art = para = None
    items = []  # stack of labels by depth
    pos = [m.start() for m in TOKEN.finditer(x)] + [len(x)]
    for a, b in zip(pos, pos[1:]):
        chunk = x[a:b]
        if chunk.startswith("<div class='article'>"):
            m = re.search(r"<span class='number'>(.*?)</span>", chunk, re.S)
            art = "art_" + norm_art(m.group(1)) if m else None
            para, items = None, []
            if art:
                keys.setdefault(art, True)
                t = re.search(r"<div class='article_title'>(.*?)</div>", chunk, re.S)
                if t and blank_or_repeal(clean(t.group(1))):
                    art_stub.add(art)  # repealed article: its title is an ellipsis
        elif chunk.startswith("<div class='paragraph'>") and art:
            m = re.search(r"<span class='number'>(.*?)</span>", chunk, re.S)
            items = []
            if not m:
                para = None
                body = chunk.split("</div>")[0]
                if "abrogation_ellip" in body or blank_or_repeal(clean(body)):
                    art_stub.add(art)
                else:
                    art_text.add(art)
                continue
            para = f"{art}/para_{norm_label(m.group(1))}"
            stub = "abrogation_ellip" in chunk.split("</div>")[0] or blank_or_repeal(
                clean(chunk.split("</div>")[0].split("</span>", 1)[1]))
            keys[para] = not stub
        elif chunk.startswith("<table class='enumeration_item'>") and art:
            row = chunk.split("</table>")[0]
            cells = re.findall(r"<td([^>]*)>(.*?)</td>", row, re.S)
            depth = 0
            label = None
            text = ""
            for attrs, body in cells:
                if "number" in attrs and label is None:
                    label = norm_label(body)
                elif label is None and clean(body) == "":
                    depth += 1
                elif label is not None:
                    text += " " + body
            if not label:
                continue
            items = items[:depth] + [label]
            parent = para or art
            key = parent + "".join(f"/let_{l}" for l in items)
            stub = "abrogation_ellip" in row or blank_or_repeal(clean(text))
            keys[key] = not stub
    # containers (as the parsers): a node with descendants is live iff its own text is
    # non-blank or some descendant is live
    for a in art_stub - art_text:
        if not any(kk.startswith(a + "/") for kk in keys):
            keys[a] = False
    for k in list(keys):
        if not keys[k]:
            pre = k + "/"
            if any(v for kk, v in keys.items() if kk.startswith(pre)):
                keys[k] = True
    return keys


def official(ct, lang, number):
    data = pf.fetch(ct, lang, number)
    if not data:
        return None
    d = json.loads(data)
    tol = d.get("text_of_law") or {}
    sv = tol.get("selected_version") or {}
    return {"keys": parse_xhtml(sv.get("xhtml_tol") or ""), "abrogated": tol.get("abrogated"),
            "version": tol.get("publication_enactment"), "page": pf.page_url(ct, lang, number)}


def judge(f, src, dst):
    k = f["eid"]
    if src is None or dst is None:
        return "not_fetched"
    if f["class"] == "missing":
        if k in dst["keys"]:
            return "not_confirmed"
        return "confirmed" if k in src["keys"] else "not_found"
    # repealed_live: stub in src, live in dst
    if k not in src["keys"] or k not in dst["keys"]:
        return "not_found"
    return "confirmed" if (src["keys"][k] is False and dst["keys"][k] is True) else "not_confirmed"


def main():
    if sys.argv[1] == "parse":
        o = official(sys.argv[2].upper(), sys.argv[3], sys.argv[4])
        for k, v in o["keys"].items():
            print(k, "live" if v else "STUB")
        return
    sample = json.loads(Path(sys.argv[2]).read_text())
    out = []
    for f in sample["items"]:
        ct, number = f["canton"].upper(), f["number"]
        src = official(ct, f["src"], number)
        dst = official(ct, f["dst"], number)
        r = dict(f)
        r["portal"] = judge(f, src, dst)
        r["portal_version_src"] = src and src["version"]
        r["portal_version_dst"] = dst and dst["version"]
        r["portal_page_src"] = pf.page_url(ct, f["src"], number)
        r["portal_page_dst"] = pf.page_url(ct, f["dst"], number)
        out.append(r)
    Path(sys.argv[3]).write_text(json.dumps({"seed": sample.get("seed"), "items": out},
                                            ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    from collections import Counter
    print(Counter(r["portal"] for r in out), "requests used:", pf.used())


if __name__ == "__main__":
    main()
