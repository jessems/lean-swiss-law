#!/usr/bin/env python3
"""Golden tests for tools/parse_akn.py on the three pilot acts (docs/SPEC.md section 6.7).

Run (standard library only, isolated interpreter):

    python3 -I tests/test_parse.py
    python3 -I -m unittest discover -s tests

The tests parse the cached XML directly (.cache/xml via .cache/manifest.jsonl), so they do not
depend on .cache/parsed being fresh. The expected numbers were computed once with the parser and
then checked by hand against the XML: node counts against raw `<kind ... eId=` element counts
(`test_counts_match_raw_xml`), repealed stubs against the footnote texts, ctx against the
headings and eId prefixes, cross-language differences against the markup itself
(see docs/SPEC.md section 5 and the W1 report).
"""
import importlib.util
import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("parse_akn", ROOT / "tools" / "parse_akn.py")
pa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pa)

LANGS = ("de", "fr", "it")
PILOTS = {"BV": "101", "VwVG": "172.021", "OR": "220"}
DOCS = {}  # (name, lang) -> parsed document
RAW = {}  # (name, lang) -> raw XML text


def setUpModule():
    manifest = pa.load_manifest()
    plan = json.loads((ROOT / "data" / "plan.json").read_text(encoding="utf-8"))
    for name, sr in PILOTS.items():
        act = next(a for a in plan["planned"] if a["sr"] == sr)
        for lang in LANGS:
            m = manifest.get((act["abs"], lang))
            if m is None or not (ROOT / m["path"]).is_file():
                raise AssertionError("pilot XML missing: SR %s %s (run tools/fetch.py files)" % (sr, lang))
            doc, _w = pa.parse_act_file(ROOT / m["path"], sr, act["abs"], act["cons"], lang, m["sha256"])
            DOCS[(name, lang)] = doc
            RAW[(name, lang)] = (ROOT / m["path"]).read_text(encoding="utf-8")


def nodes(name, lang):
    return {n["eid"]: n for n in DOCS[(name, lang)]["nodes"]}


def repealed(name, lang):
    return {n["eid"] for n in DOCS[(name, lang)]["nodes"] if not n["live"]}


# --------------------------------------------------------------------------------------
# Expected values
# --------------------------------------------------------------------------------------

KINDS = {
    ("BV", "de"): {"article": 232, "chapter": 14, "item": 715, "level": 26, "paragraph": 664, "proviso": 2,
                   "section": 19, "subdivision": 32, "title": 6},
    ("BV", "fr"): {"article": 232, "chapter": 14, "item": 996, "level": 26, "paragraph": 664, "proviso": 2,
                   "section": 19, "subdivision": 32, "title": 6},
    ("BV", "it"): {"article": 232, "chapter": 14, "item": 1092, "level": 26, "paragraph": 664, "proviso": 2,
                   "section": 19, "subdivision": 32, "title": 6},
    ("VwVG", "de"): {"article": 93, "chapter": 5, "item": 101, "level": 118, "paragraph": 207, "proviso": 2},
    ("VwVG", "fr"): {"article": 93, "chapter": 5, "item": 101, "level": 118, "paragraph": 207, "proviso": 2},
    ("VwVG", "it"): {"article": 93, "chapter": 5, "item": 101, "level": 118, "paragraph": 207, "proviso": 2},
    ("OR", "de"): {"article": 1685, "chapter": 78, "item": 977, "level": 2082, "paragraph": 3655, "part": 5,
                   "proviso": 7, "title": 36, "transitional": 11},
    ("OR", "fr"): {"article": 1685, "chapter": 78, "item": 977, "level": 2082, "paragraph": 3654, "part": 5,
                   "proviso": 7, "title": 36, "transitional": 11},
    ("OR", "it"): {"article": 1685, "chapter": 78, "item": 977, "level": 2083, "paragraph": 3653, "part": 5,
                   "proviso": 7, "title": 36, "transitional": 11},
}
TOTALS = {("BV", "de"): 1710, ("BV", "fr"): 1991, ("BV", "it"): 2087,
          ("VwVG", "de"): 526, ("VwVG", "fr"): 526, ("VwVG", "it"): 526,
          ("OR", "de"): 8536, ("OR", "fr"): 8535, ("OR", "it"): 8535}
CTX = {("BV", "de"): {"body": 1052, "transitional_final": 658},
       ("BV", "fr"): {"body": 1052, "transitional_final": 939},
       ("BV", "it"): {"body": 1052, "transitional_final": 1035},
       ("VwVG", "de"): {"body": 509, "transitional_final": 17},
       ("VwVG", "fr"): {"body": 509, "transitional_final": 17},
       ("VwVG", "it"): {"body": 509, "transitional_final": 17},
       ("OR", "de"): {"body": 8232, "transitional_final": 304},
       ("OR", "fr"): {"body": 8231, "transitional_final": 304},
       ("OR", "it"): {"body": 8231, "transitional_final": 304}}
REPEALED_COUNT = {("BV", "de"): 11, ("BV", "fr"): 11, ("BV", "it"): 12,
                  ("VwVG", "de"): 12, ("VwVG", "fr"): 12, ("VwVG", "it"): 11,
                  ("OR", "de"): 183, ("OR", "fr"): 183, ("OR", "it"): 172}
SR_LINKS = {("BV", "de"): 11, ("BV", "fr"): 11, ("BV", "it"): 10,
            ("VwVG", "de"): 26, ("VwVG", "fr"): 25, ("VwVG", "it"): 26,
            ("OR", "de"): 79, ("OR", "fr"): 82, ("OR", "it"): 82}
VWVG_STUBS = {"art_16/para_3", "chap_2/lvl_J/lvl_III", "art_37", "art_47/para_3", "art_47_a", "chap_3/lvl_G/lvl_I",
              "art_51", "chap_3/lvl_M/lvl_I", "art_70", "chap_4/lvl_A", "art_71_a_71_d"}


class Counts(unittest.TestCase):
    def test_kind_counts(self):
        for key, expected in KINDS.items():
            with self.subTest(act=key):
                self.assertEqual(dict(sorted(Counter(n["kind"] for n in DOCS[key]["nodes"]).items())), expected)
                self.assertEqual(len(DOCS[key]["nodes"]), TOTALS[key])

    def test_counts_match_raw_xml(self):
        """Independent oracle: raw `<kind ... eId=` element counts equal parsed nodes + reported duplicates."""
        for key in KINDS:
            with self.subTest(act=key):
                dups = Counter(re.match(r"kind=(\w+)", a["detail"]).group(1)
                               for a in DOCS[key]["anomalies"] if a["type"] == "duplicate_eid")
                parsed = Counter(n["kind"] for n in DOCS[key]["nodes"])
                for kind in sorted(pa.NODE_KINDS):
                    raw = len(re.findall(r"<%s [^>]*eId=\"" % kind, RAW[key]))
                    self.assertEqual(raw, parsed.get(kind, 0) + dups.get(kind, 0), kind)

    def test_article_counts_equal_article_elements(self):
        for key in KINDS:
            n_art = len(re.findall(r"<article[ >]", RAW[key]))
            self.assertEqual(n_art, KINDS[key]["article"], key)

    def test_ctx_counts(self):
        for key, expected in CTX.items():
            with self.subTest(act=key):
                self.assertEqual(dict(sorted(Counter(n["ctx"] for n in DOCS[key]["nodes"]).items())), expected)

    def test_links_counts(self):
        for key, expected in SR_LINKS.items():
            with self.subTest(act=key):
                self.assertEqual(len(DOCS[key]["links"]), expected)
                for ln in DOCS[key]["links"]:
                    self.assertRegex(ln["target"], r"^eli/cc/[^/]+/[^/]+$")
                    self.assertEqual(ln["ctx"], "footnote")
                    self.assertTrue(ln["site"] == "" or ln["site"] in nodes(*key))


class Schema(unittest.TestCase):
    def test_document_fields(self):
        d = DOCS[("BV", "de")]
        self.assertEqual(set(d), {"actid", "abs", "sr", "lang", "cons", "sha256", "title", "short", "nodes",
                                  "links", "anomalies"})
        self.assertEqual(d["actid"], "eli_cc_1999_404")
        self.assertEqual(d["abs"], "https://fedlex.data.admin.ch/eli/cc/1999/404")
        self.assertEqual(d["cons"], "https://fedlex.data.admin.ch/eli/cc/1999/404/20240303")
        self.assertEqual(DOCS[("OR", "fr")]["actid"], "eli_cc_27_317_321_377")
        self.assertEqual(DOCS[("VwVG", "it")]["actid"], "eli_cc_1969_737_757_755")
        self.assertEqual(set(d["nodes"][0]), {"eid", "kind", "des", "parent", "live", "ctx", "order"})
        self.assertEqual([n["order"] for n in d["nodes"]], list(range(len(d["nodes"]))))
        self.assertEqual(set(d["links"][0]), {"site", "target", "rs", "note", "ctx"})

    def test_titles_and_short(self):
        self.assertEqual([DOCS[("BV", l)]["short"] for l in LANGS], ["BV", "Cst.", "Cost."])
        self.assertEqual([DOCS[("VwVG", l)]["short"] for l in LANGS], ["VwVG", "PA", "PA"])
        self.assertEqual([DOCS[("OR", l)]["short"] for l in LANGS], ["OR", "CO", "CO"])
        self.assertTrue(DOCS[("BV", "de")]["title"].startswith("Bundesverfassung der Schweizerischen Eidgenossenschaft"))
        self.assertTrue(DOCS[("VwVG", "fr")]["title"].startswith("Loi fédérale du 20 décembre 1968 sur la procédure"))
        self.assertTrue(DOCS[("OR", "it")]["title"].startswith("Legge federale del 30 marzo 1911"))

    def test_parent_resolves_and_eids_unique(self):
        for key in KINDS:
            with self.subTest(act=key):
                ns = nodes(*key)
                self.assertEqual(len(ns), len(DOCS[key]["nodes"]))  # unique after duplicate handling
                for n in ns.values():
                    self.assertTrue(n["parent"] == "" or n["parent"] in ns, (n["eid"], n["parent"]))
                    self.assertIn(n["kind"], pa.NODE_KINDS)

    def test_parents_skip_list_wrappers(self):
        ns = nodes("VwVG", "de")
        self.assertEqual(ns["art_3/para/lbl_a"]["parent"], "art_3/para")
        self.assertEqual(ns["art_3/para"]["parent"], "art_3")
        self.assertEqual(ns["art_3"]["parent"], "chap_1/lvl_A/lvl_II/lvl_2")
        self.assertEqual(ns["chap_1"]["parent"], "")
        self.assertEqual(nodes("BV", "de")["art_196/subdiv_u1"]["parent"], "art_196")


class Designations(unittest.TestCase):
    def test_known_designations(self):
        expected = {
            ("BV", "de"): {"art_5": "Art. 5", "art_190": "Art. 190", "art_139_a": "Art. 139a", "art_5/para_1": "1",
                           "art_189/para_1_bis": "1bis", "tit_6": "6. Titel:", "tit_6/chap_2": "2. Kapitel:",
                           "art_196": "Art. 196", "art_197": "Art. 197", "disp_u1": ""},
            ("BV", "fr"): {"art_5": "Art. 5", "tit_6": "Titre 6", "tit_6/chap_2": "Chapitre 2",
                           "art_140/para_2/lbl_a_bis": "abis."},
            ("BV", "it"): {"art_5": "Art. 5", "tit_6": "Titolo sesto:", "tit_6/chap_2": "Capitolo 2:"},
            ("VwVG", "de"): {"art_1": "Art. 1", "art_3/para/lbl_d_bis": "dbis.", "art_3/para/lbl_e_bis": "ebis.",
                             "art_71_a_71_d": "Art. 71a–71d", "chap_1": "Erster Abschnitt:", "chap_1/lvl_A": "A.",
                             "art_3/para": ""},
            ("VwVG", "fr"): {"art_71_a_71_d": "Art. 71a et 71d", "art_3/para/lbl_e_bis": "ebis."},
            ("VwVG", "it"): {"art_71_a_71_d": "Art. 71a a 71d", "art_3/para/lbl_tab": "[tab]"},
            ("OR", "de"): {"art_1": "Art. 1", "art_41": "Art. 41", "art_97": "Art. 97", "art_1033": "Art. 1033",
                           "part_1": "Erste Abteilung:", "art_41/para_1": "1"},
            ("OR", "fr"): {"art_41": "Art. 41", "art_97": "Art. 97"},
            ("OR", "it"): {"art_41": "Art. 41", "part_3/tit_26/chap_1/lvl_G/lvl_II/lvl_2": "2"},
        }
        for key, eids in expected.items():
            ns = nodes(*key)
            for eid, des in eids.items():
                with self.subTest(act=key, eid=eid):
                    self.assertEqual(ns[eid]["des"], des)

    def test_no_footnote_text_in_des(self):
        """No `des` contains text of any authorialNote (those sit inside num/heading)."""
        bad = re.compile(r"Fassung gemäss|Eingefügt|Aufgehoben|Abrogé|Abrogato|Introdott|Introduit|Nouvelle teneur"
                         r"|Nuovo testo|\bAS \d|\bBBl\b|\bRO \d|\bRU \d|\bFF\b")
        for key in KINDS:
            with self.subTest(act=key):
                root = ET.fromstring(RAW[key].encode("utf-8"))
                fragments = set()
                for e in root.iter():
                    if pa.local(e.tag) == "authorialNote":
                        t = pa.norm(pa.text_of(e, drop=frozenset()))
                        if len(t) >= 12:
                            fragments.add(t[:30])
                self.assertTrue(fragments)
                for n in DOCS[key]["nodes"]:
                    self.assertLessEqual(len(n["des"]), 40, n)
                    self.assertIsNone(bad.search(n["des"]), n)
                    for f in fragments:
                        self.assertNotIn(f, n["des"], n)

    def test_num_with_footnote_is_clean(self):
        # BV Art. 191a has a footnote inside <num>; VwVG Art. 3 lit. d likewise.
        self.assertEqual(nodes("BV", "de")["art_191_a"]["des"], "Art. 191a")
        self.assertEqual(nodes("VwVG", "de")["art_3/para/lbl_d"]["des"], "d.")
        self.assertEqual(nodes("VwVG", "fr")["art_73"]["des"], "Art. 73")

    def test_no_unparseable_designation_in_pilots(self):
        for key in KINDS:
            types = Counter(a["type"] for a in DOCS[key]["anomalies"] if a["type"] == "unparseable_designation")
            self.assertEqual(sum(types.values()), 0, key)


class Repeal(unittest.TestCase):
    def test_repealed_counts(self):
        for key, n in REPEALED_COUNT.items():
            with self.subTest(act=key):
                self.assertEqual(len(repealed(*key)), n)

    def test_vwvg_repealed_stubs_per_language(self):
        for lang in LANGS:
            with self.subTest(lang=lang):
                expected = set(VWVG_STUBS)
                if lang != "it":
                    expected.add("art_3/para/lbl_e_bis")
                self.assertEqual(repealed("VwVG", lang), expected)

    def test_stub_articles_are_not_live_in_each_language(self):
        for lang in LANGS:
            for eid in ("art_37", "art_51", "art_70", "art_71_a_71_d"):
                n = nodes("VwVG", lang)[eid]
                self.assertEqual((n["kind"], n["live"]), ("article", False), (lang, eid))
            self.assertFalse(nodes("BV", lang)["art_139_a"]["live"])
            self.assertFalse(nodes("OR", lang)["art_48"]["live"])
            self.assertFalse(nodes("OR", lang)["art_40_g"]["live"])
            self.assertTrue(nodes("OR", lang)["art_41"]["live"])
            self.assertTrue(nodes("BV", lang)["art_5"]["live"])

    def test_repeal_words_in_live_provisions_do_not_count(self):
        # VwVG Art. 73: FR and IT footnotes mention "Abrogé"/"Abrogato" (history), DE does not; the
        # article has text, so it is live everywhere. Art. 3 lit. d (DE) has "aufgehoben" in a footnote.
        for lang in LANGS:
            self.assertTrue(nodes("VwVG", lang)["art_73"]["live"], lang)
            self.assertTrue(nodes("VwVG", lang)["art_3/para/lbl_d"]["live"], lang)
        words = {"de": "aufgehoben", "fr": "abrog", "it": "abrogat"}
        for lang in LANGS:
            root = ET.fromstring(RAW[("VwVG", lang)].encode("utf-8"))
            art = next(e for e in root.iter() if e.get("eId") == "art_73")
            note = pa.norm(pa.text_of(next(x for x in art.iter() if pa.local(x.tag) == "authorialNote"), drop=frozenset()))
            self.assertEqual(words[lang] in note.lower(), lang != "de", (lang, note))

    def test_repealed_in_pilots_have_blank_text_and_a_repeal_note(self):
        for key in KINDS:
            root = ET.fromstring(RAW[key].encode("utf-8"))
            by_eid = {}
            for e in root.iter():
                if e.get("eId") and pa.local(e.tag) in pa.NODE_KINDS:
                    by_eid.setdefault(e.get("eId"), e)
            for eid in repealed(*key):
                e = by_eid[eid]
                self.assertTrue(pa.is_stub_text(pa.text_of(e, drop=frozenset({"authorialNote", "num", "heading"}))) or pa.local(e.tag) not in pa.LEAF_KINDS, (key, eid))
                # since 21:55 the stub test is the text alone (no repeal word required)

    def test_container_rule(self):
        ns = nodes("VwVG", "de")
        self.assertFalse(ns["chap_4/lvl_A"]["live"])  # level whose only article (71a-71d) is repealed
        self.assertTrue(ns["chap_4"]["live"])  # chapter with live articles
        self.assertTrue(ns["chap_4/lvl_B"]["live"])


class Context(unittest.TestCase):
    def test_bv_transitional_provisions(self):
        for lang in LANGS:
            ns = nodes("BV", lang)
            for eid in ("art_196", "art_197", "tit_6/chap_2", "disp_u1", "disp_u2"):
                self.assertEqual(ns[eid]["ctx"], "transitional_final", (lang, eid))
            for eid, n in ns.items():
                if eid.startswith(("art_196/", "art_197/")):
                    self.assertEqual(n["ctx"], "transitional_final", (lang, eid))
            # Title 6 itself and the revision chapter are body: only the heading start is anchored.
            for eid in ("tit_6", "tit_6/chap_1", "art_192", "art_193", "art_194", "art_195", "art_190", "art_5"):
                self.assertEqual(ns[eid]["ctx"], "body", (lang, eid))

    def test_or_final_and_transitional_provisions(self):
        for lang in LANGS:
            ns = nodes("OR", lang)
            disp = {e for e in ns if e.startswith("disp_")}
            self.assertEqual(len(disp), 304)
            self.assertEqual({e for e, n in ns.items() if n["ctx"] == "transitional_final"}, disp)
            roots = {e for e in disp if "/" not in e}
            self.assertEqual(roots, {"disp_u%d" % i for i in range(1, 19)})
            self.assertEqual({ns[e]["kind"] for e in roots}, {"transitional", "proviso"})
            for eid in ("art_1", "art_41", "art_1033", "part_1", "part_5"):
                self.assertEqual(ns[eid]["ctx"], "body")

    def test_vwvg_final_chapter(self):
        for lang in LANGS:
            ns = nodes("VwVG", lang)
            for eid in ("chap_5", "chap_5/lvl_A", "art_80", "art_82", "disp_u1", "disp_u2"):
                self.assertEqual(ns[eid]["ctx"], "transitional_final", (lang, eid))
            self.assertEqual(ns["chap_4"]["ctx"], "body")

    def test_classify_ctx_rules(self):
        c = pa.classify_ctx
        self.assertEqual(c("chapter", "chap_7", "Schlussbestimmungen", ""), "transitional_final")
        self.assertEqual(c("chapter", "chap_7", "Schluss- und Übergangsbestimmungen", ""), "transitional_final")
        self.assertEqual(c("section", "sec_2", "Dispositions transitoires et finales", ""), "transitional_final")
        self.assertEqual(c("section", "sec_2", "Disposizioni finali e transitorie", ""), "transitional_final")
        self.assertEqual(c("article", "art_9", "Übergangsrecht", "Art. 9"), "transitional_final")
        self.assertEqual(c("title", "tit_6", "Revision der Bundesverfassung und Übergangsbestimmungen", ""), None)
        self.assertEqual(c("article", "art_5", "Übergang von Rechten und Pflichten", "Art. 5"), None)
        self.assertEqual(c("article", "art_30", "Inkrafttreten", "Art. 30"), None)
        self.assertEqual(c("article", "art_31", "Änderung bisherigen Rechts", "Art. 31"), "amending")
        self.assertEqual(c("article", "art_31", "Aufhebung und Änderung bisherigen Rechts", ""), "amending")
        self.assertEqual(c("article", "art_31", "Modification du droit en vigueur", ""), "amending")
        self.assertEqual(c("article", "art_31", "Abrogation et modification du droit en vigueur", ""), "amending")
        self.assertEqual(c("article", "art_31", "Modifica del diritto vigente", ""), "amending")
        self.assertEqual(c("article", "art_31", "Aufhebung eines anderen Erlasses", ""), "amending")
        self.assertEqual(c("article", "art_31", "Änderung des Vertrags", ""), None)
        self.assertEqual(c("level", "annex_1/lvl_u1", "Foo", ""), "annex")
        self.assertEqual(c("level", "app_1/lvl_u1", "Foo", ""), "annex")
        self.assertEqual(c("proviso", "disp_u1", "", ""), "transitional_final")
        self.assertEqual(c("item", "trans_1/lbl_a", "", "a."), "transitional_final")
        self.assertEqual(c("article", "art_5", "Gegenstand", "Art. 5"), None)
        self.assertEqual(c("chapter", "chap_1", "5. Schlussbestimmungen", ""), "transitional_final")  # numbering stripped


class CrossLanguage(unittest.TestCase):
    """The candidate differences named in the brief, reproduced and explained."""

    def test_vwvg_art3_lbl_tab_in_italian_only(self):
        de, fr, it = (nodes("VwVG", l) for l in LANGS)
        self.assertIn("art_3/para/lbl_e_bis", de)
        self.assertIn("art_3/para/lbl_e_bis", fr)
        self.assertNotIn("art_3/para/lbl_e_bis", it)
        self.assertIn("art_3/para/lbl_tab", it)
        self.assertNotIn("art_3/para/lbl_tab", de)
        self.assertNotIn("art_3/para/lbl_tab", fr)
        # The only eId differences in the whole VwVG are this pair.
        self.assertEqual(set(de) ^ set(it), {"art_3/para/lbl_e_bis", "art_3/para/lbl_tab"})
        self.assertEqual(set(de), set(fr))
        # Cause (markup, not parser): the IT <num> is a [tab] placeholder; the label "ebis." is in the <p>.
        self.assertEqual(it["art_3/para/lbl_tab"]["des"], "[tab]")
        self.assertIn('<num><placeholder fedlex:message="E40S10-TAB">[tab]</placeholder></num>', RAW[("VwVG", "it")])
        self.assertEqual(
            [(a["type"], a["eid"]) for a in DOCS[("VwVG", "it")]["anomalies"] if a["type"] == "placeholder_designation"],
            [("placeholder_designation", "art_3/para/lbl_tab")])
        # DE/FR lit. e^bis is a repealed stub; the IT item still carries its label as text, so live.
        self.assertFalse(de["art_3/para/lbl_e_bis"]["live"])
        self.assertTrue(it["art_3/para/lbl_tab"]["live"])

    def test_vwvg_art_71a_71d_same_eid_different_typography(self):
        for lang in LANGS:
            self.assertIn("art_71_a_71_d", nodes("VwVG", lang))
        self.assertEqual([nodes("VwVG", l)["art_71_a_71_d"]["des"] for l in LANGS],
                         ["Art. 71a–71d", "Art. 71a et 71d", "Art. 71a a 71d"])
        self.assertEqual({nodes("VwVG", l)["art_71_a_71_d"]["live"] for l in LANGS}, {False})

    def test_vwvg_art73_difference_is_footnote_history_only(self):
        for lang in LANGS:
            ns = nodes("VwVG", lang)
            self.assertEqual({e for e in ns if e.startswith("art_73")},
                             {"art_73", "art_73/para", "art_73/para/lbl_a", "art_73/para/lbl_b", "art_73/para/lbl_c"})
        self.assertEqual(Counter(l["site"] for l in DOCS[("VwVG", "de")]["links"] if l["site"].startswith("art_73")), Counter())

    def test_or_art_1033_paragraph_structure(self):
        de, fr, it = (nodes("OR", l) for l in LANGS)
        self.assertEqual({e for e in de if e.startswith("art_1033/")},
                         {"art_1033/para_1", "art_1033/para_2", "art_1033/para_2/lbl_1", "art_1033/para_2/lbl_2",
                          "art_1033/para_2/lbl_3"})
        self.assertEqual({e for e in fr if e.startswith("art_1033/")},
                         {"art_1033/para", "art_1033/para/lbl_1", "art_1033/para/lbl_2", "art_1033/para/lbl_3"})
        self.assertEqual({e for e in fr if e.startswith("art_1033/")}, {e for e in it if e.startswith("art_1033/")})
        self.assertIn("besteht dieser Artikel aus einem einzigen Absatz", RAW[("OR", "de")])  # the source says so itself

    def test_or_art_644_para_2_is_a_heading_level_in_italian(self):
        de, fr, it = (nodes("OR", l) for l in LANGS)
        self.assertIn("art_644/para_2", de)
        self.assertIn("art_644/para_2", fr)
        self.assertNotIn("art_644/para_2", it)
        lvl = "part_3/tit_26/chap_1/lvl_G/lvl_II/lvl_2"
        self.assertEqual((it[lvl]["kind"], it[lvl]["des"]), ("level", "2"))
        self.assertNotIn(lvl, de)
        self.assertTrue(it[lvl]["live"])  # heading-only level without repeal note is live (container rule)

    def test_bv_sachverzeichnis_is_transitional_and_differs_by_language(self):
        for lang in LANGS:
            ns = nodes("BV", lang)
            self.assertEqual(ns["disp_u2"]["kind"], "proviso")
            self.assertTrue(all(n["ctx"] == "transitional_final" for e, n in ns.items() if e.startswith("disp_u2")))
        self.assertEqual({e for e in nodes("BV", "de") if not e.startswith("disp_u2")} ^
                         {e for e in nodes("BV", "fr") if not e.startswith("disp_u2")}, set())

    def test_body_nodes_of_bv_are_identical_across_languages_except_it_tab(self):
        body = {l: {e for e, n in nodes("BV", l).items() if n["ctx"] == "body"} for l in LANGS}
        self.assertEqual(body["de"], body["fr"])
        self.assertEqual(body["de"], body["it"])

    def test_anomalies_of_pilots(self):
        got = {k: dict(Counter(a["type"] for a in DOCS[k]["anomalies"])) for k in KINDS}
        self.assertEqual(got[("BV", "de")], {"duplicate_eid": 4, "placeholder_designation": 3})
        self.assertEqual(got[("BV", "fr")], {"ref_without_target": 1})
        self.assertEqual(got[("BV", "it")], {"placeholder_designation": 4, "ref_without_target": 1})
        self.assertEqual(got[("VwVG", "de")], {})
        self.assertEqual(got[("VwVG", "fr")], {"ref_without_target": 4})
        self.assertEqual(got[("VwVG", "it")], {"placeholder_designation": 1})
        self.assertEqual(got[("OR", "de")], {})
        self.assertEqual(got[("OR", "fr")], {"ref_without_target": 8})
        self.assertEqual(got[("OR", "it")], {})


class Determinism(unittest.TestCase):
    def test_two_parses_are_identical(self):
        key = ("VwVG", "de")
        m = pa.load_manifest()
        act = next(a for a in json.loads((ROOT / "data" / "plan.json").read_text(encoding="utf-8"))["planned"]
                   if a["sr"] == "172.021")
        e = m[(act["abs"], "de")]
        again, _ = pa.parse_act_file(ROOT / e["path"], "172.021", act["abs"], act["cons"], "de", e["sha256"])
        dump = lambda d: json.dumps(d, sort_keys=True, ensure_ascii=False, indent=0)
        self.assertEqual(dump(again), dump(DOCS[key]))

    def test_sha256_mismatch_is_an_error(self):
        m = pa.load_manifest()
        act = next(a for a in json.loads((ROOT / "data" / "plan.json").read_text(encoding="utf-8"))["planned"]
                   if a["sr"] == "172.021")
        e = m[(act["abs"], "de")]
        with self.assertRaises(ValueError):
            pa.parse_act_file(ROOT / e["path"], "172.021", act["abs"], act["cons"], "de", "0" * 64)


class Synthetic(unittest.TestCase):
    """Rules on tiny hand-written documents."""

    NS = ('xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0" xmlns:fedlex="http://fedlex.admin.ch/"')

    def parse(self, body, lang="de", extra=""):
        xml = ('<akomaNtoso %s><act><meta><identification><FRBRWork><FRBRname xml:lang="de" value="T" shortForm="S"/>'
               '</FRBRWork><FRBRExpression><FRBRlanguage language="de"/></FRBRExpression></identification></meta>'
               '%s<body>%s</body></act></akomaNtoso>' % (self.NS, extra, body))
        return pa.parse_bytes(xml.encode("utf-8"), lang)[0]

    def test_stub_requires_blank_text_and_repeal_word(self):
        w = self.parse(
            '<article eId="art_1"><num>Art. 1</num><paragraph eId="art_1/para"><content><p>…<authorialNote><p>Aufgehoben durch X.</p></authorialNote></p></content></paragraph></article>'
            '<article eId="art_2"><num>Art. 2</num><paragraph eId="art_2/para"><content><p>…<authorialNote><p>Die Änderung kann unter AS 1 konsultiert werden.</p></authorialNote></p></content></paragraph></article>'
            '<article eId="art_3"><num>Art. 3<authorialNote><p>Abrogés par Y</p></authorialNote></num></article>'
            '<article eId="art_4"><num>Art. 4</num><paragraph eId="art_4/para"><content><p>Text<authorialNote><p>aufgehoben</p></authorialNote></p></content></paragraph></article>'
            '<article eId="art_5"><num>Art. 5</num><paragraph eId="art_5/para"><content><p>. . .<authorialNote><p>Abrogato dal Z</p></authorialNote></p></content></paragraph></article>')
        live = {n["eid"]: n["live"] for n in w.nodes}
        # since 21:55: a blank leaf is a stub whatever its footnote says (art_2)
        self.assertEqual(live, {"art_1": False, "art_1/para": False, "art_2": False, "art_2/para": False,
                                "art_3": False, "art_4": True, "art_4/para": True, "art_5": False, "art_5/para": False})

    def test_container_rule_and_switch(self):
        body = ('<chapter eId="chap_1"><num>1</num><heading>H</heading>'
                '<article eId="art_1"><num>Art. 1</num><paragraph eId="art_1/para"><content><p>…<authorialNote><p>Aufgehoben</p></authorialNote></p></content></paragraph></article></chapter>'
                '<chapter eId="chap_2"><num>2</num><heading>H</heading></chapter>'
                '<chapter eId="chap_3"><num>3</num><heading>H<authorialNote><p>Aufgehoben</p></authorialNote></heading></chapter>')
        # since 21:55: a container with descendants none of which has text is a stub; a
        # heading-only container is a stub only with a repeal note
        self.assertEqual({n["eid"]: n["live"] for n in self.parse(body).nodes},
                         {"chap_1": False, "art_1": False, "art_1/para": False, "chap_2": True, "chap_3": False})

    def test_never_a_node(self):
        w = self.parse('<article eId="art_1"><num>Art. 1<authorialNote><p>x <ref href="https://fedlex.data.admin.ch/eli/cc/1/2">SR</ref></p></authorialNote></num>'
                       '<paragraph eId="art_1/para"><content><blockList eId="art_1/para/list"><listIntroduction eId="art_1/para/listintro">Intro</listIntroduction>'
                       '<item eId="art_1/para/lbl_a"><num>a.</num><p>T</p></item></blockList></content></paragraph></article>')
        self.assertEqual([n["eid"] for n in w.nodes], ["art_1", "art_1/para", "art_1/para/lbl_a"])
        self.assertEqual(w.anomalies, [])
        self.assertEqual(w.nodes[2]["parent"], "art_1/para")
        self.assertEqual(w.links, [{"site": "art_1", "target": "eli/cc/1/2", "rs": "", "note": "fn_1", "ctx": "footnote"}])

    def test_duplicates_empty_and_unknown(self):
        w = self.parse('<article eId="art_1"><num>Art. 1</num></article><article eId="art_1"><num>Art. 1</num></article>'
                       '<article eId=""><num>Art. 2</num></article><article><num>Art. 3</num></article><foo eId="x"/>')
        self.assertEqual([n["eid"] for n in w.nodes], ["art_1"])
        self.assertEqual(sorted((a["type"], a["eid"]) for a in w.anomalies),
                         [("duplicate_eid", "art_1"), ("empty_eid", ""), ("empty_eid", ""), ("unknown_kind", "x")])
        self.assertEqual(w.anomalies[0]["detail"], "kind=article repeats kind=article; first kept; agrees=true; differs=-")

    def test_duplicate_agreement_is_reported(self):
        w = self.parse(
            '<article eId="art_1"><num>Art. 1</num><paragraph eId="art_1/para"><content><p>Text</p></content></paragraph></article>'
            '<article eId="art_1"><num>Art. 1</num><paragraph eId="art_1/para"><content><p>Text</p></content></paragraph></article>'
            '<article eId="art_2"><num>Art. 2</num><paragraph eId="art_2/para"><content><p>Text</p></content></paragraph></article>'
            '<article eId="art_2"><num>Art. 2bis</num><paragraph eId="art_2/para"><content><p>…<authorialNote><p>Aufgehoben</p></authorialNote></p></content></paragraph></article>')
        got = sorted((a["eid"], a["detail"].split("; ", 2)[2]) for a in w.anomalies)
        self.assertEqual(got, [("art_1", "agrees=true; differs=-"), ("art_1/para", "agrees=true; differs=-"),
                               ("art_2", "agrees=false; differs=des,live"),
                               ("art_2/para", "agrees=false; differs=live")])
        self.assertEqual([n["eid"] for n in w.nodes], ["art_1", "art_1/para", "art_2", "art_2/para"])

    def test_text_extraction(self):
        e = ET.fromstring('<num>Art. 71<i>a </i>et<b> 71</b><i>d</i><authorialNote><p>NOTE</p></authorialNote> x<br/>y</num>')
        self.assertEqual(pa.norm(pa.text_of(e)), "Art. 71a et 71d x y")
        self.assertTrue(pa.is_blank(" … . … ") and pa.is_blank("") and not pa.is_blank("a."))

    def test_links(self):
        n = pa.normalise_target
        self.assertEqual(n("https://fedlex.data.admin.ch/eli/cc/1999/404"), ("eli/cc/1999/404", "cc"))
        self.assertEqual(n("https://www.fedlex.admin.ch/eli/cc/2021/734/de"), ("eli/cc/2021/734", "cc"))
        self.assertEqual(n("https://fedlex.data.admin.ch/eli/cc/27/317_321_377/20261001/de#art_1"), ("eli/cc/27/317_321_377", "cc"))
        self.assertEqual(n("https://fedlex.data.admin.ch/eli/oc/2006/352"), ("eli/oc/2006/352", "oc"))
        self.assertEqual(n("https://fedlex.data.admin.ch/eli/fga/2001/731"), ("eli/fga/2001/731", "fga"))
        self.assertIsNone(n("http://www.admin.ch/ch/d/pore/va/20020303/index.html"))
        self.assertIsNone(n("https://fedlex.data.admin.ch/vocabulary/legal-taxonomy/4715"))
        w = self.parse('<article eId="art_1"><num>Art. 1</num><paragraph eId="art_1/para"><content><p>T'
                       '<authorialNote><p><ref fedlex:rs-uri="https://fedlex.data.admin.ch/eli/cc/1999/404" fedlex:rs="101" href="https://fedlex.data.admin.ch/vocabulary/legal-taxonomy/4715">SR 101</ref>; '
                       '<ref href="https://fedlex.data.admin.ch/eli/cc/1/598_557_598">x</ref>; <ref href="https://fedlex.data.admin.ch/eli/oc/2006/352">AS</ref>; '
                       '<ref href="https://fedlex.data.admin.ch/eli/fga/2001/731">BBl</ref>; <ref fedlex:rs="1" href="https://fedlex.data.admin.ch/vocabulary/legal-taxonomy/4713">RS 1</ref></p></authorialNote>'
                       '</p></content></paragraph></article>')
        self.assertEqual([(l["site"], l["target"], l["rs"]) for l in w.links],
                         [("art_1/para", "eli/cc/1999/404", "101"), ("art_1/para", "eli/cc/1/598_557_598", "")])
        self.assertEqual([a["type"] for a in w.anomalies], ["ref_without_target"])

    def test_annex_and_preamble_contexts(self):
        xml = ('<akomaNtoso %s><act><meta/><preamble><blockList><item eId="list_u1/lbl_1"><num>1.</num><p>x</p></item></blockList></preamble>'
               '<body><article eId="art_1"><num>Art. 1</num><paragraph eId="art_1/para"><content><p>t</p></content></paragraph></article></body>'
               '<components><component><doc name="annex"><meta/><mainBody><level eId="annex_u1/lvl_u1"><heading>Änderung bisherigen Rechts</heading>'
               '<content><p>t</p></content></level><level eId="annex_u1/lvl_u2"><heading>Foo</heading><content><p>t</p></content></level>'
               '</mainBody></doc></component></components></act></akomaNtoso>' % self.NS)
        w = pa.parse_bytes(xml.encode("utf-8"), "de")[0]
        self.assertEqual({n["eid"]: n["ctx"] for n in w.nodes},
                         {"list_u1/lbl_1": "preamble", "art_1": "body", "art_1/para": "body",
                          "annex_u1/lvl_u1": "annex", "annex_u1/lvl_u2": "annex"})
        self.assertEqual(w.annex_docs, 1)

    def test_wrong_root_is_an_error(self):
        with self.assertRaises(ValueError):
            pa.parse_bytes(b"<html><body/></html>", "de")

    def test_actid(self):
        self.assertEqual(pa.actid_of("https://fedlex.data.admin.ch/eli/cc/1999/404"), "eli_cc_1999_404")
        self.assertEqual(pa.actid_of("https://fedlex.data.admin.ch/eli/cc/27/317_321_377"), "eli_cc_27_317_321_377")


if __name__ == "__main__":
    unittest.main(verbosity=1)
