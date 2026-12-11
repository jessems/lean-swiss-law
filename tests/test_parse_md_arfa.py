#!/usr/bin/env python3
"""Golden tests for tools/parse_md_arfa.py (docs/CANTONS_SPEC.md sections 2 and 6).

Run from the worktree root (standard library only, isolated interpreter):

    python3 -I tests/test_parse_md_arfa.py
    python3 -I -m unittest discover -s tests -p test_parse_md_arfa.py
    python3 -m unittest tests.test_parse_md_arfa          # the form `-I -m unittest tests.<name>` cannot import
                                                          # `tests` on Python >= 3.11 (-I implies -P: no cwd on sys.path)

Two groups:
* unit tests on literal strings: designation normalisers, paragraph/label normalisers, the repeal rule, the ctx
  markers, and `parse_structured` on small Markdown snippets (no corpus needed);
* golden acts parsed straight from `.cache/swiss-law-arfa` (BE, FR, VS, GR de+it, one PDF-derived act per FR/GR):
  exact node counts per kind, ctx counts, repealed counts, specific keys with live/ctx/id_kind, and the key-set
  differences between the language versions (each difference was checked against the source line, see the
  comments). The sha256 of every golden file is pinned, so a changed snapshot fails loudly instead of shifting
  the numbers. Counts are also tied to the raw Markdown (`test_counts_match_raw_markdown`).
"""
import hashlib
import importlib.util
import re
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("parse_md_arfa", ROOT / "tools" / "parse_md_arfa.py")
pm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pm)

SHA256 = {
    ("be/101.1", "de"): "c5895840b2305776f2cbebf42e29919bc09919bd3c69263e3f63867cf2b459b9",
    ("be/101.1", "fr"): "e3d7155c4b83bc5236c4c6d95bd7bb73c09819414ba286a49190ce6bd3f82216",
    ("be/721.0", "de"): "c53ca1b8845fbdaeedbf68c797ae37c9b6b9bd073dbb922a0d04a997b7dca85b",
    ("be/721.0", "fr"): "46016c1e6afe28351196136df63c164dad2210c546d9f4326ac97e46eda9a316",
    ("be/945.1-1", "de"): "95ad6cc8895bced4694fdc8c6dec7162f7048f136287bf853b806c54bafcd98b",
    ("be/945.1-1", "fr"): "4abbfd29632e24d5d48c84310a3b9a6663646872ce7dec57bf34dc9d7e0cc43e",
    ("be/661.521.1", "de"): "9b5fb4bc2e0ade3f94dcf862a2dfcba4cc6cc309abb5ca162ab29194095c5cf8",
    ("be/661.521.1", "fr"): "5200801e45c020bf5273487884a6bb45bdf08b93c3d7f86f7370ee919f3d60e2",
    ("fr/10.1", "de"): "d7cdb01670703029d325f5bcd831dab9b74b9d80c53d9fdf15c75bfbae777382",
    ("fr/10.1", "fr"): "4220d21e7250dbacc3e7c24dafe26e867535dc390b7126f58646bcf2fa445452",
    ("fr/137.12", "de"): "7879b6ddb76273fe3498e7c864d136f0b2463ff7b22da733c4e8cc0f6007b069",
    ("fr/137.12", "fr"): "35a07f7312bc81fc91dddc1cf71b6521861f61518508989fc47bbbfc7a2c9392",
    ("fr/121.4", "de"): "f92c449f3364269a3aa2a3481d927fac2069ae6d7a049e78e3d6052cf6ce9b70",
    ("fr/121.4", "fr"): "0b2ac8148c2720ba472091caf3eb564faa083dc51bb0cac5615b4f034faf8e49",
    ("vs/101.1", "de"): "76341f31fcb362cd4fa4ccc3b062b9625778cafd11106f59cf0b59f0715df928",
    ("vs/101.1", "fr"): "27d87ee250ba9936058be69d457776190336ab4e74ecc9e067a556a3aada6f62",
    ("vs/172.230", "de"): "df1fe9d3316b6f707b29cf1eeb0e23385a83310439b40b3ecc9a3b4881de1037",
    ("vs/172.230", "fr"): "a85299693b1484557d973747c3fe05f08171cb1d6a6240b3e393012e70e0611a",
    ("gr/110.100", "de"): "89454f88a2de139489fc8fdc46bba78241302f2eed36795fda9388f6ec626464",
    ("gr/110.100", "it"): "de63355aae50bacb76cd545abfb892fbe8aa14bf862e4114549f1c3f2f01de37",
    ("gr/820.100", "de"): "8357097f432b53d56d890409cbf1ea3c0a89b12f3efdeb14e12be92e550db44b",
    ("gr/820.100", "it"): "ea0d5b77f61fca608963a624d914944e44d83e02d9529c397482aa8cbab9a827",
    ("gr/219.140", "de"): "c128b978da43d2f07cddbc82d5d960a8ab2540f2bee977a60ed121f168fca99a",
    ("gr/219.140", "it"): "6b72f7eb1d86966ec2e7d3e0649f13029e70d995d02340d25bb60718ebcaa732",
    # added with the rung-2 parser fixes (non-bold article lines, `a ***** |` item rows, annex `a)` rows, GR annex documents)
    ("be/661.11", "de"): "2745b3c769f0df35dc506ffa942bd8268aab317561cb800446d66a64905dc23d",
    ("be/661.11", "fr"): "700df9eb75e44b7dc9af00c074a2a84fbc4f9e7ac74121838d1ddb02a4ac9e0d",
    ("fr/431.0.1", "de"): "842f00711b7ab8d96b978636799936afd5a7e68345cd4549385138ef4377ffca",
    ("fr/431.0.1", "fr"): "681a11164df3dd2446a2973716c32447fae9f896b006e6fedf056909d39e2c4d",
    ("gr/210.100", "de"): "9fa6025542add24aa0015b18089614a023604671551181c6981abf98f0ea0ad2",
    ("gr/210.100", "it"): "f8a1abf51681ebe117941ef73f4e7b31c33827392a422ec3a30479468e761144",
    ("vs/540.101", "de"): "f4eb1706fa1bbc796a179b239c685d32d6226de89406ed3d2059bd5725dc9aab",
    ("vs/540.101", "fr"): "90816f18ec1cb28ff1f08dd4d2ff3c35efd6b53896f921f9381f7c50d443b043",
    ("gr/430.300", "de"): "211c3e100d2b672281b10b5224127f8296d8d813c5f29b8a786a8dd71c07f974",
    ("gr/430.300", "it"): "f3eb31abb199798b042533ae0c476142badbe94769c91c0f4c7c82d4274851d2",
    ("fr/122.0.4", "de"): "8ffc80f845956f36a531e20be622ba2e68d5792f8cefdcb03e485ce59327452a",
    ("fr/122.0.4", "fr"): "6a399fcc5e24e2061a29ec8a26f0ceee705f8475e332c43b6bbb929404badfc7",
}
DOCS = {}  # (act, lang) -> {"nodes": {eid: node}, "list": [...], "anomalies": [...], "text": raw markdown}


def setUpModule():
    for (act, lang), sha in SHA256.items():
        ct, number = act.split("/", 1)
        path = pm.ARFA / "ch" / ct / lang / (number + ".md")
        if not path.exists():
            raise unittest.SkipTest("benjamin-arfa/swiss-law snapshot not in .cache/swiss-law-arfa")
        fm, sha_file, nodes, anomalies = pm.parse_file(path, ct, lang, number, "structured")
        # PDF-derived acts (source LexFind) use the plain parser
        if fm.get("source") == "LexFind":
            fm, sha_file, nodes, anomalies = pm.parse_file(path, ct, lang, number, "plain")
        DOCS[(act, lang)] = {"fm": fm, "sha": sha_file, "list": nodes, "nodes": {n["eid"]: n for n in nodes},
                             "anomalies": anomalies, "text": path.read_text(encoding="utf-8")}


def snippet(body, lang="de", fn_tail=""):
    """Parse a Markdown body snippet (structured reader) -> (nodes by eid, anomalies)."""
    B, nodes, fn_defs = pm.parse_structured(body + fn_tail, 0, lang)
    out, anomalies = pm.post_process(nodes, fn_defs, B)
    return {n["eid"]: n for n in out}, anomalies


class Normalisers(unittest.TestCase):
    def test_article_designations(self):
        cases = {
            "Art. 12bis": ("12bis", "designation"), "Art. 3 a": ("3a", "designation"),
            "Article premier": ("1", "designation"), "Art. 1er": ("1", "designation"),
            "Art. premier": ("1", "designation"), "§ 3": ("3", "designation"), "Artikel 7": ("7", "designation"),
            "Articolo 12": ("12", "designation"), "Article 3 bis": ("3bis", "designation"),
            "Art. 63a bis": ("63abis", "designation"), "Art. 60a1": ("60a1", "designation"),
            "Art. T1-1": ("t1-1", "designation"), "Art. A1-1": ("a1-1", "designation"),
            "Art. T1 - 1": ("t1-1", "designation"), "Art. T5-2 (nouveau)": ("t5-2", "designation"),
            "Art. A1-1.1": ("a1-1_1", "designation"), "Art. 1.1": ("1_1", "designation"),
            "Art. 97a'": ("97aprime", "designation"),
            "Art. 107.": ("107", "designation"), "Art. Art. 56b": ("56b", "designation"),
            "Art. 10c bis": ("10cbis", "designation"), "Art. 63a ter": ("63ater", "designation"),
            "Art. 3–5": ("3-5", "range"), "Art. 33-37": ("33-37", "range"), "Art. 30 - 35": ("30-35", "range"),
            "Art. 6 à 77": ("6-77", "range"), "Art. 58a–58c": ("58a-58c", "range"),
            "Art. 8–8c": ("8-8c", "range"), "Art. 1 – Art. 10": ("1-10", "range"),
            "Art. A1-1–A1-4": ("a1-1-a1-4", "range"),
        }
        for raw, want in cases.items():
            self.assertEqual(pm.norm_designation(raw), want, raw)

    def test_paragraph_and_label_normalisers(self):
        self.assertEqual(pm.norm_para("1"), ("1", "designation"))
        self.assertEqual(pm.norm_para("1a"), ("1a", "designation"))
        self.assertEqual(pm.norm_para("1 bis"), ("1bis", "designation"))
        self.assertEqual(pm.norm_para("2–3"), ("2-3", "range"))
        for raw, tok in {"a)": "a", "a.": "a", "(a)": "a", "1\\.": "1", "1)": "1", "aa)": "aa", "b)": "b"}.items():
            self.assertEqual(pm.norm_label(raw), (tok, "designation"), raw)
        self.assertEqual(pm.norm_label("b–d"), ("b-d", "range"))
        self.assertEqual(pm.label_kind("a"), "alpha")
        self.assertEqual(pm.label_kind("1"), "num")
        self.assertEqual(pm.label_kind("b-d"), "alpha")

    def test_heading_number(self):
        self.assertEqual(pm.norm_head_number("3.2."), "3.2")
        self.assertEqual(pm.norm_head_number("II."), "ii")
        self.assertEqual(pm.norm_head_number("T1"), "t1")
        self.assertEqual(pm.norm_head_number("2.4a"), "2.4a")


class RepealRule(unittest.TestCase):
    def test_stubs(self):
        for t in ["…", "...", "", " … ", "……", "… *****", "\\-", "(gegenstandslos)",
                  "... (gegenstandslos gewordenes Übergangsrecht)", "… (gegenstandslos gewordenes Übergangsrecht)",
                  "... (droit transitoire devenu sans objet)", "Aufgehoben", "aufgehoben.", "(aufgehoben)",
                  "[Aufgehoben am 1. 1. 2000]", "Abrogé", "Abrogée", "Abrogés.", "Abrogata", "Abrogati",
                  "Aufgehoben durch Beschluss vom 1. Januar 2000", "Abrogé par la loi du 1er janvier 2000"]:
            self.assertTrue(pm.is_stub_text(t), repr(t))

    def test_not_stubs(self):
        for t in ["Aufgehoben werden:", "Sont abrogés:", "Abrogation", "Abrogazione", "Die Gemeinde erlässt", "und 3 …",
                  "Folgende Erlasse werden aufgehoben:", "1 …", "Art. 5 aufgehoben und ersetzt durch Artikel 7"]:
            self.assertFalse(pm.is_stub_text(t), repr(t))

    def test_snippet_stub_forms(self):
        body = ("**Art. 1**\nTitel\n\n1 *****\n\n2\n\nText zwei.\n\n3 …\n\n4\n\n…\n\n**Art. 2 *******\n…\n\n**Art. 3**\nT\n\n"
                "1\n\nAlle Art:\n\n  * a) eins\n\nb ***** |  …\nc ***** |  drei\n\n**Art. 4**\nNur Titel\n\n**Art. 5 *******\n")
        nodes, anomalies = snippet(body)
        live = {k: v["live"] for k, v in nodes.items()}
        self.assertEqual(live["art_1/para_1"], False)   # '1 *****': number + marker only
        self.assertEqual(live["art_1/para_2"], True)
        self.assertEqual(live["art_1/para_3"], False)   # '3 …'
        self.assertEqual(live["art_1/para_4"], False)   # '…' on its own line
        self.assertEqual(live["art_1"], True)           # a live paragraph keeps the article live
        self.assertEqual(live["art_2"], False)          # article with '…' only
        self.assertEqual(live["art_3/para_1/let_a"], True)
        self.assertEqual(live["art_3/para_1/let_b"], False)   # table row 'b ***** |  …'
        self.assertEqual(live["art_3/para_1/let_c"], True)
        self.assertEqual(live["art_5"], False)          # header marker only
        self.assertEqual(live["art_4"], False)          # title only: literal rule, reported as empty_not_stub
        kinds = {(a["type"], a["eid"]) for a in anomalies}
        self.assertIn(("empty_not_stub", "art_4"), kinds)
        self.assertNotIn(("empty_not_stub", "art_5"), kinds)       # marker present: explicit stub
        self.assertNotIn(("empty_not_stub", "art_1/para_1"), kinds)

    def test_range_stub_and_ellipsis_variants(self):
        nodes, _ = snippet("**Art. 1**\n\n1\n\nText\n\n2–3\n\n… *****\n\n**Art. 2–3 *******\n")
        self.assertEqual(nodes["art_1/para_2-3"]["id_kind"], "range")
        self.assertFalse(nodes["art_1/para_2-3"]["live"])

    def test_footnotes_and_markers_are_not_text(self):
        body = "**Art. 1**\n[1]\n\n1\n\nDas Gesetz[2] bleibt *****\n\n"
        nodes, _ = snippet(body, fn_tail="  1. [1] SR 700\n  2. [2] BSG 704.1\n")
        self.assertEqual(nodes["art_1"]["fn"], ["SR 700"])
        self.assertEqual(nodes["art_1/para_1"]["text"], "Das Gesetz bleibt")
        self.assertEqual(nodes["art_1/para_1"]["fn"], ["BSG 704.1"])


class CtxRules(unittest.TestCase):
    def test_markers(self):
        trans = ["9 Übergangsbestimmungen", "Schlussbestimmungen", "Schluss- und Übergangsbestimmungen",
                 "T1 Übergangsbestimmung der Änderung vom 03.03.2002", "Dispositions finales", "Dispositions transitoires",
                 "Droit transitoire", "Disposizioni transitorie", "Disposizioni finali"]
        amend = ["Änderung bisherigen Rechts", "Aufhebung bisherigen Rechts", "Aufhebung eines Erlasses",
                 "Änderung von Erlassen", "Modification du droit en vigueur", "Abrogation d'un acte législatif",
                 "Modifica del diritto vigente", "Abrogazione di altri atti"]
        annex = ["Anhang 1", "Annexe", "Allegato 2", "A1 Anhang 1 (Art. 2 Abs. 2)"]
        amend += ["Abrogation", "Aufhebung", "Modification", "Änderung", "Aufhebung von Erlassen",
                  "Modification de textes législatifs", "Aufhebung von gesetzlichen Erlassen"]  # bare words: the French
        # headings say 'Abrogation' where the German says 'Aufhebung bisherigen Rechts'
        none = ["Revision der Bundesverfassung und Übergangsbestimmungen", "Inkrafttreten", "Allgemeine Grundsätze",
                "Entrée en vigueur", "Abrogation du règlement", "Aufhebung der Frist"]
        for t in trans:
            self.assertEqual(pm.classify_marker(t), "transitional_final", t)
        for t in amend:
            self.assertEqual(pm.classify_marker(t), "amending", t)
        for t in annex:
            self.assertEqual(pm.classify_marker(t), "annex", t)
        for t in none:
            self.assertIsNone(pm.classify_marker(t), t)

    def test_snippet_ctx_inheritance(self):
        body = ("Präambel Zeile\n\n1 Allgemeines\n\n**Art. 1**\nA\n\n1\n\nx\n\n2 Übergangsbestimmungen\n\n**Art. 2**\nB\n\n1\n\ny\n\n"
                "2.1 Unterabschnitt\n\n**Art. 3**\nC\n\n1\n\nz\n\n3 Weiteres\n\n**Art. 4**\nD\n\n1\n\nw\n\n"
                "T1 Übergangsbestimmung der Änderung vom 01.01.2000\n\nArt. T1-1\n\n1\n\nv\n\n")
        nodes, _ = snippet(body)
        ctx = {k: v["ctx"] for k, v in nodes.items()}
        self.assertEqual(ctx["art_1"], "body")
        self.assertEqual(ctx["art_2"], "transitional_final")
        self.assertEqual(ctx["art_2/para_1"], "transitional_final")
        self.assertEqual(ctx["hd_2.1"], "transitional_final")      # deeper heading inherits
        self.assertEqual(ctx["art_3"], "transitional_final")
        self.assertEqual(ctx["art_4"], "body")                     # same-level heading resets
        self.assertEqual(ctx["art_t1-1"], "transitional_final")
        self.assertEqual(ctx["hd_t1"], "transitional_final")

    def test_unnumbered_marker_heading_and_annex_designation(self):
        nodes, _ = snippet("**Art. 1**\nA\n\n1\n\nx\n\nÄnderung bisherigen Rechts\n\n**Art. 2**\nB\n\n1\n\ny\n\n"
                           "A1 Anhang 1\n\nArt. A1-1\n\n1\n\nz\n\n")
        self.assertEqual(nodes["art_1"]["ctx"], "body")
        self.assertEqual(nodes["art_2"]["ctx"], "amending")
        self.assertEqual(nodes["art_a1-1"]["ctx"], "annex")
        self.assertNotIn("hd_änderung", nodes)                     # unnumbered headings are not nodes


class Snippets(unittest.TestCase):
    def test_keys_and_nesting(self):
        body = ("**Art. 1**\nT\n\n1\n\nIntro\n\n  * a) eins\n\n  * 1) sub eins\n\n  * 2) sub zwei\n\n  * b) zwei\n\n"
                "1a\n\nzusatz\n\n**Art. 1bis**\n\n1\n\nx\n\n")
        nodes, anomalies = snippet(body)
        self.assertEqual(list(nodes), ["art_1", "art_1/para_1", "art_1/para_1/let_a", "art_1/para_1/let_a/let_1",
                                       "art_1/para_1/let_a/let_2", "art_1/para_1/let_b", "art_1/para_1a", "art_1bis",
                                       "art_1bis/para_1"])
        self.assertEqual(nodes["art_1/para_1/let_a/let_2"]["parent"], "art_1/para_1/let_a")
        self.assertEqual(nodes["art_1/para_1/let_b"]["parent"], "art_1/para_1")
        self.assertEqual([n["order"] for n in nodes.values()], list(range(len(nodes))))

    def test_duplicate_eid_reported(self):
        nodes, anomalies = snippet("**Art. 1**\n\n1\n\nx\n\n**Art. 1**\n\n1\n\n…\n\n")
        d = [a for a in anomalies if a["type"] == "duplicate_eid"]
        self.assertEqual(sorted(a["eid"] for a in d), ["art_1", "art_1/para_1"])
        self.assertTrue(all("first kept" in a["detail"] for a in d))
        self.assertIn("agrees=false", [a for a in d if a["eid"] == "art_1/para_1"][0]["detail"])
        self.assertTrue(nodes["art_1/para_1"]["live"])             # the first one is kept

    def test_table_forms(self):
        # nested list rows '|  1\\.  |  text' each followed by its own separator; data table with one header
        body = ("**Art. 1**\n\n1\n\nEinleitung\n\n  * a) als Erstes:\n\n|  1\\.  |  eins,\n---|---|---\n|  2\\.  |  zwei\n---|---|---\n\n"
                "**Art. 2**\n\n1\n\nTabelle\n\nName  |  Wert\n---|---\nx  |  1\ny  |  2\n\n")
        nodes, _ = snippet(body)
        self.assertIn("art_1/para_1/let_a/let_1", nodes)
        self.assertIn("art_1/para_1/let_a/let_2", nodes)
        self.assertEqual([k for k in nodes if k.startswith("art_2/")], ["art_2/para_1"])
        self.assertIn("x", nodes["art_2/para_1"]["text"])


class Rung2Fixes(unittest.TestCase):
    """The three gaps found by rung 2 of the scale ladder (docs/CANTONS_SPEC.md 6.4, 6.5)."""

    def test_non_bold_article_with_suffix_word_and_title_after_blank(self):
        # fr/431.0.1: `**Art. 10c**` is bold, `Art. 10c bis` + blank + title is not
        body = ("**Art. 10c**\nVerwertung\n\n1\n\nEins\n\nArt. 10c bis\n\nUrheberrechte\n\n1\n\nZwei\n\n2\n\nDrei\n\n"
                "**Art. 10d**\nWeiteres\n\n1\n\nVier\n")
        nodes, anomalies = snippet(body)
        self.assertEqual(list(nodes), ["art_10c", "art_10c/para_1", "art_10cbis", "art_10cbis/para_1",
                                       "art_10cbis/para_2", "art_10d", "art_10d/para_1"])
        self.assertEqual((nodes["art_10cbis"]["kind"], nodes["art_10cbis"]["des"], nodes["art_10cbis"]["heading"],
                          nodes["art_10cbis"]["text"]), ("article", "Art. 10c bis", "Urheberrechte", ""))
        self.assertEqual(nodes["art_10cbis/para_1"]["text"], "Zwei")
        self.assertEqual(nodes["art_10c/para_1"]["text"], "Eins")
        self.assertEqual([a for a in anomalies if a["type"] == "duplicate_eid"], [])

    def test_non_bold_article_variants(self):
        body = ("**Art. 1**\nT\n\n1\n\nx\n\nArt. 63a bis *****\n\nc) Titel\n\n1\n\na\n\nArt. 63a ter *****\n\nd) Titel\n\n1\n\nb\n\n"
                "Art. 97a' *****\n\nIII. Zuteilung\n\n1\n\nc\n\nArt. Art. 56b *****\n\nVollzug\n\n1\n\nd\n\n"
                "Art. 107.\n\nInkraft\n\n1\n\ne\n\nArt. 6 à 77\n\n... [4]\n\n**Art. 8**\nT\n\n1\n\nf\n")
        nodes, anomalies = snippet(body, fn_tail="  1. [1] a\n  2. [2] b\n  3. [3] c\n  4. [4] Abrogé\n")
        self.assertEqual([k for k, v in nodes.items() if v["kind"] == "article"],
                         ["art_1", "art_63abis", "art_63ater", "art_97aprime", "art_56b", "art_107", "art_6-77", "art_8"])
        self.assertEqual(nodes["art_63abis"]["heading"], "c) Titel")
        self.assertEqual(nodes["art_97aprime"]["heading"], "III. Zuteilung")
        self.assertEqual(nodes["art_56b"]["des"], "Art. Art. 56b")
        self.assertEqual(nodes["art_107"]["des"], "Art. 107")
        for k in ("art_63abis/para_1", "art_63ater/para_1", "art_97aprime/para_1", "art_56b/para_1", "art_107/para_1"):
            self.assertEqual(nodes[k]["parent"], k.split("/")[0], k)
        # a repealed range: no title, the lone stub line
        self.assertEqual((nodes["art_6-77"]["id_kind"], nodes["art_6-77"]["live"], nodes["art_6-77"]["text"]),
                         ("range", False, "..."))
        self.assertEqual(nodes["art_1"]["live"], True)
        self.assertEqual([a for a in anomalies if a["type"] == "duplicate_eid"], [])

    def test_non_bold_article_lookalikes_are_not_articles(self):
        # a quotation / sentence / title without paragraph structure / a line glued to the text above is no article
        body = ("**Art. 1**\nT\n\n1\n\nEs gilt:\nArt. 13 bis\n\nTitel\n\n2\n\nZwei\n\nArt. 12 bis\n\nDies ist eine Zeile.\n\n"
                "Noch eine Zeile.\n\nArt. 862:\n\nWortlaut des Artikels.\n\nArtikel 66 gilt sinngemäss.\n\n3\n\nDrei\n")
        nodes, anomalies = snippet(body)
        self.assertEqual(list(nodes), ["art_1", "art_1/para_1", "art_1/para_2", "art_1/para_3"])
        self.assertIn("Art. 13 bis", nodes["art_1/para_1"]["text"])
        self.assertIn("Art. 12 bis", nodes["art_1/para_2"]["text"])
        self.assertIn("Art. 862:", nodes["art_1/para_2"]["text"])
        # the bold quotation keeps its old behaviour (be/661.11 T4: `**Art. 16**` inside `Art. T4-1`)
        n2, an2 = snippet("**Art. 1**\nT\n\n1\n\nx\n\nArt. T4-1 *****\n\n**Art. 16**\n1\n\nQuote\n\nArt. T4-2 *****\n\n1\n\ny\n")
        self.assertIn("art_16", n2)
        self.assertEqual([a["eid"] for a in an2 if a["type"] == "duplicate_eid"], [])

    def test_item_rows_with_marker_and_nested_rows(self):
        # be/661.11 art. 229: `a ***** |  text` rows with nested `|  1\\. ***** |  text` rows each followed by `---|---|---`
        body = ("**Art. 229**\nVerjährung\n\n1\n\nDie Strafverfolgung verjährt\n\na ***** |  drei Jahre\nb ***** |  sechs Jahre\n"
                "c ***** |  bei vollendeter Hinterziehung\n|  1\\. ***** |  zehn Jahre\n---|---|---\n|  2\\. ***** |  zehn Jahre nach\n"
                "---|---|---\nd ***** |  15 Jahre\n2\n\nText\n\n")
        nodes, _ = snippet(body)
        self.assertEqual([k for k in nodes if k.startswith("art_229/para_1/")],
                         ["art_229/para_1/let_a", "art_229/para_1/let_b", "art_229/para_1/let_c",
                          "art_229/para_1/let_c/let_1", "art_229/para_1/let_c/let_2", "art_229/para_1/let_d"])
        self.assertTrue(all(nodes[k]["live"] for k in nodes))
        self.assertEqual(nodes["art_229/para_1/let_c"]["text"], "bei vollendeter Hinterziehung")
        self.assertEqual(nodes["art_229/para_1/let_c/let_2"]["parent"], "art_229/para_1/let_c")
        self.assertEqual(nodes["art_229/para_1/let_d"]["parent"], "art_229/para_1")
        # the separator that directly follows the first row still makes a data table (header + rows): rows are text
        nodes, _ = snippet("**Art. 2**\n\n1\n\nTabelle\n\nName  |  Wert\n---|---\na  |  1\nb  |  2\n\n")
        self.assertEqual(list(nodes), ["art_2", "art_2/para_1"])

    def test_annex_rows_a_paren_are_items_data_rows_are_not(self):
        # vs/540.101 annex 1 para 3: `a)  |  text  |` + `---|---|---`, nested 3-column rows are table data
        body = ("**Art. 1**\nT\n\n1\n\nx\n\nA1 Anhang 1\n\nArt. A1-1\n\n1\n\nMindestens:\n\na)  |  Text eins  |\n---|---|---\n"
                "|  1\\.  |  Zeile  |  2x pro Jahr\n---|---|---|---\nb)  |  Text zwei  |\n---|---|---\n\n"
                "2\n\n1\\.  |  Motorfahrrad  |\n---|---|---\n|  a)  |  Elektrisch  |  Fr. 21\n---|---|---|---\n"
                "|  b)  |  Anderes  |  Fr. 42\n---|---|---|---\n")
        nodes, _ = snippet(body)
        self.assertEqual([k for k in nodes if k.startswith("art_a1-1")],
                         ["art_a1-1", "art_a1-1/para_1", "art_a1-1/para_1/let_a", "art_a1-1/para_1/let_b", "art_a1-1/para_2"])
        self.assertEqual(nodes["art_a1-1/para_1/let_a"]["ctx"], "annex")
        self.assertIn("Zeile", nodes["art_a1-1/para_1/let_a"]["text"])      # the numbered row is text of the item
        self.assertIn("Elektrisch", nodes["art_a1-1/para_2"]["text"])       # tariff rows: text
        self.assertEqual(nodes["art_a1-1/para_1"]["parent"], "art_a1-1")


GOLDEN = {
    # act: {lang: (nodes, kinds, repealed, ctx counts)}
    "be/101.1": {"de": (685, {"article": 146, "heading": 42, "item": 117, "paragraph": 380}, 3,
                        {"amending": 3, "body": 654, "transitional_final": 28})},
    "be/721.0": {"de": (1229, {"article": 221, "heading": 42, "item": 282, "paragraph": 684}, 30,
                        {"body": 1131, "transitional_final": 98})},
    "fr/10.1": {"de": (560, {"article": 154, "heading": 20, "item": 65, "paragraph": 321}, 0,
                      {"body": 533, "transitional_final": 27})},
    "fr/137.12": {"de": (136, {"article": 39, "heading": 5, "item": 24, "paragraph": 68}, 16,
                        {"amending": 2, "body": 126, "transitional_final": 8})},
    "vs/101.1": {"de": (498, {"article": 113, "heading": 24, "item": 94, "paragraph": 267}, 36,
                       {"body": 491, "transitional_final": 7})},
    "vs/172.230": {"de": (141, {"article": 35, "heading": 8, "item": 26, "paragraph": 72}, 5,
                         {"body": 138, "transitional_final": 3})},        # art. 33 'Schlussbestimmungen und Inkrafttreten'
    "gr/110.100": {"de": (470, {"article": 110, "heading": 39, "item": 71, "paragraph": 250}, 10,
                          {"body": 434, "transitional_final": 36}),
                   "it": (470, {"article": 110, "heading": 39, "item": 71, "paragraph": 250}, 10,
                          {"body": 434, "transitional_final": 36})},
    "gr/820.100": {"de": (237, {"article": 67, "heading": 16, "item": 18, "paragraph": 136}, 7,
                          {"amending": 3, "body": 219, "transitional_final": 15}),
                   "it": (237, {"article": 67, "heading": 16, "item": 18, "paragraph": 136}, 7,
                          {"amending": 3, "body": 219, "transitional_final": 15})},
}


class GoldenActs(unittest.TestCase):
    def test_pinned_sources(self):
        for key, d in DOCS.items():
            self.assertEqual(d["sha"], SHA256[key], "snapshot of %s/%s changed" % key)

    def test_counts(self):
        for act, langs in GOLDEN.items():
            other = {"de": "fr"}
            for lang, (n, kinds, rep, ctx) in langs.items():
                d = DOCS[(act, lang)]
                self.assertEqual(len(d["list"]), n, (act, lang))
                self.assertEqual(dict(sorted(Counter(x["kind"] for x in d["list"]).items())), kinds, (act, lang))
                self.assertEqual(sum(1 for x in d["list"] if not x["live"]), rep, (act, lang))
                self.assertEqual(dict(sorted(Counter(x["ctx"] for x in d["list"]).items())), ctx, (act, lang))
        # the second language of the BE/FR/VS acts has the same counts (key sets are compared below)
        for act in ("be/101.1", "be/721.0", "fr/10.1", "fr/137.12", "vs/101.1", "vs/172.230"):
            self.assertEqual(len(DOCS[(act, "fr")]["list"]), GOLDEN[act]["de"][0], act)

    def test_counts_match_raw_markdown(self):
        """Article nodes = raw article-start lines; paragraph nodes = raw paragraph-number lines (duplicates counted)."""
        art_line = re.compile(r"^(?:\*\*Art|Art\. ?[A-Za-z]{0,2}\d)")
        for (act, lang), d in DOCS.items():
            if d["fm"].get("source") == "LexFind":
                continue
            text = d["text"].split("\n#  Änderungstabelle")[0].split("\n#  Tableau des modifications")[0] \
                .split("\n#  Tabella modifiche")[0]
            raw_art = sum(1 for ln in text.split("\n") if art_line.match(ln))
            dup = sum(1 for a in d["anomalies"] if a["type"] == "duplicate_eid" and a["detail"].startswith("kind=article"))
            self.assertEqual(sum(1 for n in d["list"] if n["kind"] == "article") + dup, raw_art, (act, lang))

    def test_be_constitution_keys(self):
        n = DOCS[("be/101.1", "de")]["nodes"]
        self.assertEqual((n["art_1"]["kind"], n["art_1"]["ctx"], n["art_1"]["heading"]), ("article", "body", "Der Kanton Bern"))
        self.assertEqual(n["art_74a"]["id_kind"], "designation")                     # letter-suffix designation
        self.assertTrue(n["art_101a"]["live"])
        self.assertEqual(n["art_6/para_2/let_a"]["parent"], "art_6/para_2")
        self.assertEqual(n["art_93/para_5"]["live"], False)                           # '… *****'
        self.assertEqual(n["art_93/para_5"]["text"], "…")
        self.assertEqual(n["art_99/para_1/let_b-d"]["id_kind"], "range")              # 'b–d ***** |  …'
        self.assertEqual(n["art_99/para_1/let_b-d"]["live"], False)
        self.assertTrue(n["art_93"]["live"])                                           # live paragraphs below
        self.assertEqual(n["hd_1"]["kind"], "heading")
        self.assertEqual(n["hd_1"]["heading"], "Allgemeine Grundsätze")
        self.assertEqual(n["hd_9"]["ctx"], "body")
        self.assertEqual(n["hd_10"]["ctx"], "transitional_final")
        self.assertEqual(n["art_130"]["ctx"], "transitional_final")
        self.assertEqual(n["art_135"]["ctx"], "transitional_final")
        self.assertEqual(n["art_131"]["ctx"], "amending")                              # title 'Aufhebung bisherigen Rechts'
        self.assertEqual(n["art_131/para_1"]["ctx"], "amending")
        self.assertEqual(DOCS[("be/101.1", "fr")]["nodes"]["art_131"]["ctx"], "amending")   # fr title 'Abrogation'
        self.assertEqual(DOCS[("be/101.1", "fr")]["nodes"]["art_131"]["heading"], "Abrogation")
        self.assertEqual(n["art_t1-1"]["ctx"], "transitional_final")                  # BE 'Art. T1-1'
        self.assertEqual(n["art_t1-1/para_1"]["ctx"], "transitional_final")
        self.assertIn("art_t2-1", n)
        self.assertEqual(DOCS[("be/101.1", "de")]["anomalies"], [])
        self.assertEqual(set(n), set(DOCS[("be/101.1", "fr")]["nodes"]))              # de/fr key sets identical
        for k, v in n.items():
            self.assertEqual(v["live"], DOCS[("be/101.1", "fr")]["nodes"][k]["live"], k)

    def test_be_building_act_ranges(self):
        n = DOCS[("be/721.0", "de")]["nodes"]
        self.assertEqual((n["art_2/para_2-3"]["id_kind"], n["art_2/para_2-3"]["live"]), ("range", False))
        self.assertIn("art_2a", n)
        self.assertIn("art_10c", n)
        self.assertEqual(n["art_t4-3"]["ctx"], "transitional_final")
        self.assertEqual(set(n), set(DOCS[("be/721.0", "fr")]["nodes"]))

    def test_fr_constitution_and_stubs(self):
        n = DOCS[("fr/10.1", "de")]["nodes"]
        self.assertEqual(n["art_139a"]["live"], True)                                  # letter suffix
        self.assertEqual(n["art_1/para_1"]["ctx"], "body")
        self.assertEqual(n["hd_1"]["heading"], "Allgemeine Bestimmungen")
        self.assertEqual(set(n), set(DOCS[("fr/10.1", "fr")]["nodes"]))
        # 137.12: '…' stubs and the '... (gegenstandslos gewordenes Übergangsrecht)' / '... (droit transitoire devenu sans
        # objet)' stubs, identical in de and fr (the latter is the stub form of obsolete transitional law)
        for lang, text in (("de", "... (gegenstandslos gewordenes Übergangsrecht)"),
                           ("fr", "... (droit transitoire devenu sans objet)")):
            m = DOCS[("fr/137.12", lang)]["nodes"]
            self.assertEqual(m["art_36/para_2"]["text"], text)
            self.assertEqual((m["art_36/para_2"]["live"], m["art_36/para_2"]["ctx"]), (False, "transitional_final"))
            self.assertEqual((m["art_4"]["live"], m["art_4"]["text"]), (False, "…"))  # article whose only text is '…'
            self.assertEqual(m["art_1"]["live"], True)
        self.assertEqual(set(DOCS[("fr/137.12", "de")]["nodes"]), set(DOCS[("fr/137.12", "fr")]["nodes"]))

    def test_vs_footnote_and_marker_only_stub(self):
        for lang, txt in (("de", ""), ("fr", "Abrogé")):
            n = DOCS[("vs/172.230", lang)]["nodes"]
            self.assertEqual((n["art_32/para_1"]["live"], n["art_32/para_1"]["text"]), (False, txt), lang)
            self.assertEqual(n["art_32/para_2"]["live"], True)
        self.assertEqual(DOCS[("vs/172.230", "de")]["anomalies"], [])                  # '1 *****' is an explicit stub
        n = DOCS[("vs/101.1", "de")]["nodes"]
        self.assertEqual(n["art_3"]["fn"], ["In der Verfassung gilt jede Bezeichnung einer Person, eines Statuts oder "
                                           "einer Funktion in gleicher Weise für Mann oder Frau."])
        self.assertEqual(n["art_3"]["text"], "")                                       # the call '[1]' is not text
        self.assertIn("art_13a", n)
        self.assertEqual(n["art_28/para_2"]["live"], False)
        self.assertEqual(set(n), set(DOCS[("vs/101.1", "fr")]["nodes"]))
        self.assertEqual(set(DOCS[("vs/172.230", "de")]["nodes"]), set(DOCS[("vs/172.230", "fr")]["nodes"]))

    def test_gr_de_it(self):
        for lang in ("de", "it"):
            n = DOCS[("gr/820.100", lang)]["nodes"]
            self.assertEqual(n["art_32/para_3"]["live"], False, lang)                  # '3 *****' (it) / '3 ...' (de)
            self.assertEqual(n["art_53/para_3"]["live"], False, lang)
            self.assertEqual(n["art_32"]["live"], True)
            self.assertEqual(n["hd_8"]["kind"], "heading")                             # '8. Strafbestimmungen' / 'Disposizioni penali'
            self.assertEqual(n["art_32/para_1/let_a"]["parent"], "art_32/para_1")
        self.assertEqual(set(DOCS[("gr/820.100", "de")]["nodes"]), set(DOCS[("gr/820.100", "it")]["nodes"]))
        n = DOCS[("gr/110.100", "de")]["nodes"]
        self.assertIn("art_51a", n)
        self.assertIn("art_83a", n)
        self.assertEqual(n["art_51/para_3"]["live"], False)
        self.assertEqual(n["art_11/para_1/let_5"]["live"], False)                      # '5. ***** |  …'
        self.assertEqual(set(n), set(DOCS[("gr/110.100", "it")]["nodes"]))

    def test_key_set_differences_are_source_differences(self):
        # be/945.1-1: art_12/para_3 has a number but no text in the German file (line 211), text in the French file
        de, fr = DOCS[("be/945.1-1", "de")]["nodes"], DOCS[("be/945.1-1", "fr")]["nodes"]
        self.assertEqual(set(de), set(fr))
        self.assertEqual((de["art_12/para_3"]["live"], fr["art_12/para_3"]["live"]), (False, True))
        self.assertIn(("empty_not_stub", "art_12/para_3"),
                      {(a["type"], a["eid"]) for a in DOCS[("be/945.1-1", "de")]["anomalies"]})
        # be/661.521.1: '5a Veranlagungsverfahren ... *****' is a heading in de, '5a *****' (text lost) a paragraph in fr
        de, fr = DOCS[("be/661.521.1", "de")]["nodes"], DOCS[("be/661.521.1", "fr")]["nodes"]
        self.assertEqual(sorted(set(de) - set(fr)), ["hd_5a"])
        self.assertEqual(sorted(set(fr) - set(de)), ["art_7/para_5a"])

    def test_rung2_non_bold_articles(self):
        for lang, title in (("de", "Urheberrechte"), ("fr", "Droits d'auteur")):
            n = DOCS[("fr/431.0.1", lang)]["nodes"]
            self.assertEqual((n["art_10cbis"]["kind"], n["art_10cbis"]["heading"], n["art_10cbis"]["live"]),
                             ("article", title, True), lang)
            self.assertEqual([k for k in n if k.startswith("art_10cbis/")], ["art_10cbis/para_%d" % i for i in range(1, 6)])
            self.assertEqual([k for k in n if k.startswith("art_10c/")], ["art_10c/para_%d" % i for i in range(1, 4)])
            self.assertEqual([a for a in DOCS[("fr/431.0.1", lang)]["anomalies"] if a["type"] == "duplicate_eid"], [])
        self.assertEqual(set(DOCS[("fr/431.0.1", "de")]["nodes"]), set(DOCS[("fr/431.0.1", "fr")]["nodes"]))
        for lang in ("de", "it"):
            n = DOCS[("gr/210.100", lang)]["nodes"]                       # `Art. 63a bis *****`, `Art. 63a ter *****`
            self.assertEqual([k for k in n if k.startswith(("art_63abis", "art_63ater"))],
                             ["art_63abis", "art_63abis/para_1", "art_63abis/para_2", "art_63abis/para_3", "art_63ater",
                              "art_63ater/para_1"])
        for lang in ("de", "fr"):                                          # `Art. 6 à 77` + `... [4]`
            n = DOCS[("fr/122.0.4", lang)]["nodes"]
            self.assertEqual((n["art_6-77"]["id_kind"], n["art_6-77"]["live"]), ("range", False))

    def test_rung2_be_661_11_items_and_unchanged_t4(self):
        for lang in ("de", "fr"):
            n = DOCS[("be/661.11", lang)]["nodes"]
            self.assertEqual([k for k in n if k.startswith("art_229/para_1/")],
                             ["art_229/para_1/let_a", "art_229/para_1/let_b", "art_229/para_1/let_c",
                              "art_229/para_1/let_c/let_1", "art_229/para_1/let_c/let_2", "art_229/para_1/let_d"], lang)
            self.assertNotIn("art_229/para_1/let_1", n)
            self.assertEqual(n["art_229/para_1/let_c/let_1"]["parent"], "art_229/para_1/let_c")
            self.assertTrue(all(n[k]["live"] for k in n if k.startswith("art_229/para_1/")))
        # the quoted `Art. 16` and the T4 articles are read as before: the only de/fr differences are the 13 + 2 known ones
        de, fr = DOCS[("be/661.11", "de")]["nodes"], DOCS[("be/661.11", "fr")]["nodes"]
        self.assertEqual(sorted(set(de) - set(fr)), ["art_t4-2/para_%s" % x for x in ("1", "2", "3", "3/let_a", "3/let_b", "3/let_c",
                                                                                      "3/let_d", "3/let_e", "3/let_f", "4")])
        self.assertEqual(sorted(set(fr) - set(de)), ["art_16/para_3/let_e", "art_16/para_3/let_f", "art_t4-1/para_1"])
        self.assertEqual(sorted(k for k in set(de) & set(fr) if de[k]["live"] != fr[k]["live"]), ["art_t4-1", "art_t4-2"])

    def test_rung2_annex_rows_and_gr_annex_documents(self):
        for lang in ("de", "fr"):
            n = DOCS[("vs/540.101", lang)]["nodes"]
            self.assertEqual((n["art_a1-1/para_3/let_a"]["ctx"], n["art_a1-1/para_3/let_b"]["live"]), ("annex", True), lang)
            self.assertEqual(n["art_a1-1/para_3/let_a"]["parent"], "art_a1-1/para_3")
        # gr/430.300: the annex is a separate annex document (a link line under `##  Anhänge`), not in the file: there is no
        # `Art. A1-1` to read, so the portal's art_a1-1 .. art_a1-4 cannot come from the primary Markdown
        for lang in ("de", "it"):
            d = DOCS[("gr/430.300", lang)]
            body = d["text"].split("\n#  Änderungstabelle")[0].split("\n#  Tabella modifiche")[0]
            self.assertEqual([ln for ln in body.split("\n") if re.match(r"^(\*\*)?Art\. A\d", ln)], [])
            self.assertEqual(sum(1 for ln in body.split("\n") if "annex_document_dictionaries" in ln), 1)
            self.assertEqual([k for k in d["nodes"] if k.startswith("art_a")], [])
            self.assertNotIn("annex", {n["ctx"] for n in d["list"]})

    def test_pdf_derived_acts(self):
        for act, lang, arts in (("fr/121.4", "de", 23), ("fr/121.4", "fr", 23), ("gr/219.140", "de", None)):
            if (act, lang) not in DOCS:
                continue
            d = DOCS[(act, lang)]
            self.assertEqual(d["fm"]["source"], "LexFind")
            self.assertIn("art_1", d["nodes"])
            if arts is not None:
                self.assertEqual(sum(1 for n in d["list"] if n["kind"] == "article"), arts)
        self.assertEqual(len(DOCS[("fr/121.4", "de")]["list"]), 85)
        self.assertEqual(len(DOCS[("gr/219.140", "de")]["list"]), 95)
        self.assertEqual(set(DOCS[("fr/121.4", "de")]["nodes"]), set(DOCS[("fr/121.4", "fr")]["nodes"]))


if __name__ == "__main__":
    unittest.main()
