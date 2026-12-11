#!/usr/bin/env python3
"""Write the synthetic cantonal fixtures (tests/fixtures/cantons/): a plan and parsed JSON in the schema of
docs/CANTONS_SPEC.md section 2. Run: python3 -I tests/make_fixtures_cantons.py"""
import hashlib
import json
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "cantons")
LANG_NAMES = {"de", "fr", "it"}


def node(eid, kind="article", des="", parent="", live=True, ctx="body", id_kind="designation", order=0, text="x"):
    return {"eid": eid, "kind": kind, "des": des, "parent": parent, "live": live, "ctx": ctx, "order": order,
            "text": text, "heading": "", "fn": [], "line": order + 1, "id_kind": id_kind}


def act(actid, canton, number, lang, nodes, version="2026-01-01", text_source="html", anomalies=(), title=None):
    ns = []
    for i, n in enumerate(nodes):
        n = dict(n)
        n["order"] = i
        n["line"] = i + 1
        ns.append(n)
    return {"actid": actid, "canton": canton, "number": number, "lang": lang, "version": version,
            "text_source": text_source, "url": "https://example.invalid/%s/%s/%s" % (canton.lower(), lang, number),
            "title": title or "Fixture %s %s" % (actid, lang), "short": "FX",
            "sha256": hashlib.sha256((actid + lang).encode()).hexdigest(), "nodes": ns, "anomalies": list(anomalies)}


def plan_act(actid, canton, number, cls, langs, versions=None, text="html", expected=None):
    slug = number
    d = {}
    for l in langs:
        d[l] = {"file": "ch/%s/%s/%s.md" % (canton.lower(), l, number), "text": text,
                "version": (versions or {}).get(l, "2026-01-01"), "url": "https://example.invalid/%s/%s/%s" % (canton.lower(), l, number),
                "title": "Fixture %s %s" % (actid, l), "short": "FX"}
    return {"actid": actid, "slug": slug, "canton": canton, "number": number, "class": cls,
            "expected_langs": expected or (["de", "it"] if canton == "GR" else ["de", "fr"]), "langs": d}


acts, parsed = [], {}


def add(actid, canton, number, cls, per_lang, text="html", versions=None, dump=True, **kw):
    acts.append(plan_act(actid, canton, number, cls, list(per_lang), versions, text))
    if dump:
        for l, nodes in per_lang.items():
            parsed[(canton.lower(), number, l)] = act(actid, canton, number, l, nodes, text_source=text,
                                                      version=(versions or {}).get(l, "2026-01-01"), **kw)


# be/1.1: missing in both directions, a repealed stub, a transitional and an amending finding, a heading
base = [node("hd_1", "heading", "1"), node("art_1", des="Art. 1"), node("art_1/para_1", "paragraph", "1", "art_1"),
        node("art_1/para_2", "paragraph", "2", "art_1"), node("art_2", des="Art. 2"), node("art_3", des="Art. 3"),
        node("art_t1-1", des="Art. T1-1", ctx="transitional_final"), node("art_a1-1", des="Art. A1-1", ctx="amending")]
de = list(base)
fr = [dict(n) for n in base if n["eid"] not in ("art_2", "art_t1-1")] + [node("art_4", des="Art. 4")]
for n in fr:
    if n["eid"] == "art_1/para_2":
        n["live"] = False
    if n["eid"] == "art_3":
        n["live"] = False
de_ = [dict(n) for n in de]
for n in de_:
    if n["eid"] == "art_3":
        n["live"] = True
add("be/1.1", "BE", "1.1", "html", {"de": de_, "fr": fr})

# be/2.1: a range in de, singles in fr; one positional node; designations with quote, backslash, umlaut
de = [node("art_1", des='Art. 1 "ä" \\'), node("art_3-5", des="Art. 3–5", id_kind="range"), node("art_6", des="Art. 6"),
      node("art_pos1", des="", id_kind="positional"), node("art_7", des="Art. 7")]
fr = [node("art_1", des="Article premier"), node("art_3", des="Art. 3"), node("art_4", des="Art. 4"),
      node("art_5", des="Art. 5"), node("art_7", des="Art. 7")]
add("be/2.1", "BE", "2.1", "html", {"de": de, "fr": fr})

# fr/3.1: identical versions, no findings
same = [node("art_1"), node("art_1/para_1", "paragraph", "1", "art_1"), node("art_2")]
add("fr/3.1", "FR", "3.1", "html", {"de": [dict(n) for n in same], "fr": [dict(n) for n in same]})

# vs/4.1: pdf act with a difference
add("vs/4.1", "VS", "4.1", "pdf", {"de": [node("art_1"), node("art_2")], "fr": [node("art_1")]}, text="pdf")

# gr/5.1: de, it; annex and preamble contexts, repealed live
de = [node("art_1"), node("art_2", live=False), node("annex_1", "annex", "", ctx="annex"), node("pre_1", "preamble", ctx="preamble")]
it = [node("art_1"), node("art_2"), node("art_3")]
add("gr/5.1", "GR", "5.1", "html", {"de": de, "it": it})

# be/6.1: conflicting duplicate eid (kind differs) in de; parser reports one with agrees=false in fr
de = [node("art_1"), node("art_1", "paragraph"), node("art_2")]
fr = [node("art_1"), node("art_2"), node("art_3")]
add("be/6.1", "BE", "6.1", "html", {"de": de, "fr": fr},
    anomalies=[{"type": "duplicate_eid", "eid": "art_9", "detail": "kind=article repeats kind=article; first kept; agrees=false; differs=des"}])

# be/6.2: harmless duplicate (agrees=true)
add("be/6.2", "BE", "6.2", "html", {"de": [node("art_1"), node("art_2")], "fr": [node("art_1"), node("art_2")]},
    anomalies=[{"type": "duplicate_eid", "eid": "art_2", "detail": "kind=article repeats kind=article; first kept; agrees=true; differs=-"}])

# listed only
add("be/7.1", "BE", "7.1", "version_mismatch", {"de": [node("art_1")], "fr": [node("art_1")]}, versions={"de": "2026-01-01", "fr": "2025-01-01"}, dump=False)
add("be/8.1", "BE", "8.1", "missing_language", {"de": [node("art_1")]}, dump=False)
# html but no parsed output; and one with an empty tree
add("fr/9.1", "FR", "9.1", "html", {"de": [node("art_1")], "fr": [node("art_1")]}, dump=False)
add("vs/10.1", "VS", "10.1", "html", {"de": [node("art_1")], "fr": []})
# gr/11.1: three-level nesting, nested list items, identical
g = [node("art_1"), node("art_1/para_1", "paragraph", "1", "art_1"), node("art_1/para_1/let_a", "item", "a", "art_1/para_1"),
     node("art_1/para_1/let_b", "item", "b", "art_1/para_1")]
add("gr/11.1", "GR", "11.1", "html", {"de": g, "it": [dict(n) for n in g if n["eid"] != "art_1/para_1/let_b"]})

os.makedirs(OUT, exist_ok=True)
acts.sort(key=lambda a: a["actid"])
with open(os.path.join(OUT, "primary_plan.json"), "w", encoding="utf-8") as f:
    json.dump({"source": {"fixture": True}, "acts": acts}, f, sort_keys=True, ensure_ascii=False, indent=1)
    f.write("\n")
for (ct, num, lang), j in sorted(parsed.items()):
    d = os.path.join(OUT, "primary", ct, num)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, lang + ".json"), "w", encoding="utf-8") as f:
        json.dump(j, f, sort_keys=True, ensure_ascii=False, indent=0)
        f.write("\n")
print("wrote %d acts, %d parsed files" % (len(acts), len(parsed)))
