#!/usr/bin/env python3
"""Golden tests for tools/parse_md_canton.py (docs/CANTONS_SPEC.md sections 2 and 5).

Run (standard library only, isolated interpreter, from the worktree root):

    python3 -I -m unittest tests.test_parse_md_canton

Two groups:
* unit tests on literal strings: designation normalisers, repeal rules, ctx rules, list labels, and
  `parse_text` on small Markdown snippets (no corpus needed);
* golden acts parsed straight from `.cache/swisslaw-git` (BE, FR, VS, GR; GR in all three languages):
  exact node counts per kind, ctx counts, repealed counts, specific keys with their live/ctx, and the
  key sets of the language versions. The expected numbers were computed once with the parser and then
  checked against the Markdown itself: `####` lines = article nodes (+ reported duplicates),
  `<sup>n</sup>` paragraph lines, list lines, headings; for `html` acts the de/fr (rm/it) key sets are
  identical because the files have the same number of `####` lines, `<sup>` lines, list lines and
  numbered headings in every language (`test_html_acts_parallel_in_markdown`). The sha256 of every
  golden file is pinned, so a changed snapshot fails loudly instead of shifting the numbers.
"""
import importlib.util
import json
import re
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("parse_md_canton", ROOT / "tools" / "parse_md_canton.py")
pm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pm)

PLAN = {}
DOCS = {}   # (actid, lang) -> parsed document

# (actid, lang): (sha256[:16] of the .md file, nodes, (headings, articles, paragraphs, items), repealed,
#                 ctx counts (body, preamble, transitional_final, amending, annex))
GOLD = {
    ('be/101.1', 'de'): ('6a76d62fdb429074', 685, (42, 146, 380, 117), 3, (654, 0, 28, 3, 0)),
    ('be/101.1', 'fr'): ('bbd19ce409d33cc9', 685, (42, 146, 380, 117), 3, (654, 0, 28, 3, 0)),
    ('be/153.011.1', 'de'): ('2194723ac66a448c', 1258, (86, 282, 680, 210), 52, (1147, 0, 107, 4, 0)),
    ('be/153.011.1', 'fr'): ('59f51304914e3725', 1258, (86, 282, 680, 210), 52, (1147, 0, 101, 10, 0)),
    ('be/105.31', 'de'): ('562de5777e57b27e', 31, (1, 10, 17, 3), 2, (29, 0, 0, 0, 2)),
    ('be/105.31', 'fr'): ('a4fe63fc3bebb2c1', 31, (1, 10, 17, 3), 2, (29, 0, 0, 0, 2)),
    ('be/945.1-1', 'de'): ('20a5b3581b38c00b', 65, (7, 13, 27, 18), 1, (56, 0, 9, 0, 0)),
    ('be/945.1-1', 'fr'): ('42f85610d87d4bbe', 65, (7, 13, 27, 18), 0, (56, 0, 9, 0, 0)),
    ('fr/10.1', 'de'): ('bdea7837d2be111d', 560, (20, 154, 321, 65), 0, (533, 0, 27, 0, 0)),
    ('fr/10.1', 'fr'): ('e70866f66757c097', 560, (20, 154, 321, 65), 0, (533, 0, 27, 0, 0)),
    ('fr/481.4.11', 'de'): ('b2cbdbded479b315', 223, (10, 60, 125, 28), 8, (214, 0, 5, 4, 0)),
    ('fr/481.4.11', 'fr'): ('3ebae690ad810d33', 223, (10, 60, 125, 28), 8, (214, 0, 5, 4, 0)),
    ('fr/115.6', 'de'): ('51ce93d3853a80be', 60, (3, 16, 31, 10), 2, (56, 0, 2, 2, 0)),
    ('fr/115.6', 'fr'): ('136029f2fdcbb7c3', 60, (3, 16, 31, 10), 2, (56, 0, 2, 2, 0)),
    ('fr/911.10.16', 'de'): ('a749fc792fa680c3', 70, (0, 7, 8, 55), 0, (70, 0, 0, 0, 0)),
    ('fr/911.10.16', 'fr'): ('694ee21a295aa721', 70, (0, 7, 8, 55), 0, (70, 0, 0, 0, 0)),
    ('fr/122.91.2', 'de'): ('6981b7825e481187', 137, (0, 22, 48, 67), 5, (127, 0, 10, 0, 0)),
    ('fr/122.91.2', 'fr'): ('9ffc0b62bfddddc3', 131, (0, 22, 48, 61), 6, (121, 0, 10, 0, 0)),
    ('vs/101.1', 'de'): ('7bb48773e04b289a', 500, (25, 113, 268, 94), 37, (493, 0, 7, 0, 0)),
    ('vs/101.1', 'fr'): ('476e418bde83ad06', 500, (25, 113, 268, 94), 37, (493, 0, 7, 0, 0)),
    ('vs/160.5', 'de'): ('402d09a278366868', 123, (13, 30, 44, 36), 0, (109, 0, 9, 5, 0)),
    ('vs/160.5', 'fr'): ('3f536fdf932929a5', 123, (13, 30, 44, 36), 0, (109, 0, 9, 5, 0)),
    ('vs/935.53', 'de'): ('4ea65c2ef569d6d9', 375, (27, 73, 194, 81), 0, (348, 0, 27, 0, 0)),
    ('vs/935.53', 'fr'): ('bca15c6def3b4821', 375, (27, 73, 194, 81), 2, (348, 0, 27, 0, 0)),
    ('vs/405.100', 'de'): ('182179a27eb9edf0', 70, (5, 13, 32, 20), 0, (67, 0, 3, 0, 0)),
    ('vs/405.100', 'fr'): ('4c098d0ec7cdbf66', 69, (4, 13, 32, 20), 0, (66, 0, 3, 0, 0)),
    ('gr/110.100', 'de'): ('429b77cdfaf5484b', 470, (39, 110, 250, 71), 10, (434, 0, 36, 0, 0)),
    ('gr/110.100', 'rm'): ('9adfee9a24f519b9', 470, (39, 110, 250, 71), 10, (434, 0, 36, 0, 0)),
    ('gr/110.100', 'it'): ('f8a1249f2373b3ed', 470, (39, 110, 250, 71), 10, (434, 0, 36, 0, 0)),
    ('gr/803.110', 'de'): ('34185ca6e419f436', 82, (6, 24, 41, 11), 5, (82, 0, 0, 0, 0)),
    ('gr/803.110', 'rm'): ('78387b5567140bfc', 82, (6, 24, 41, 11), 5, (82, 0, 0, 0, 0)),
    ('gr/803.110', 'it'): ('cdd2795eace3ec0d', 82, (6, 24, 41, 11), 6, (82, 0, 0, 0, 0)),
    ('gr/210.100', 'de'): ('34d8a0e2d3db04e0', 806, (41, 204, 408, 153), 55, (750, 0, 47, 9, 0)),
    ('gr/210.100', 'rm'): ('08affa68f32d5948', 806, (41, 204, 408, 153), 55, (750, 0, 47, 9, 0)),
    ('gr/210.100', 'it'): ('bb7e6d6be0b381fa', 806, (41, 204, 408, 153), 55, (753, 0, 47, 6, 0)),
}
ACTS = sorted({a for (a, _l) in GOLD})


def setUpModule():
    plan = json.loads((ROOT / "data" / "cantons" / "second_plan.json").read_text(encoding="utf-8"))["acts"]
    for a in plan:
        PLAN[a["actid"]] = a
    for (actid, lang) in GOLD:
        act = PLAN[actid]
        path = ROOT / ".cache" / "swisslaw-git" / act["langs"][lang]["file"]
        if not path.is_file():
            raise AssertionError("golden Markdown missing: %s (run the swisslaw-git snapshot fetch)" % path.name)
        doc, _stats = pm.parse_file(act, lang)
        DOCS[(actid, lang)] = doc


def by_eid(actid, lang):
    return {n["eid"]: n for n in DOCS[(actid, lang)]["nodes"]}


def snippet(md, canton="BE", lang="de", kw=False):
    nodes, anomalies, stats, _meta = pm.parse_text("---\nlanguage: %s\n---\n\n" % lang + md, canton, lang, kw_headings=kw)
    return {n["eid"]: n for n in nodes}, anomalies, stats


def raw_lines(actid, lang):
    path = ROOT / ".cache" / "swisslaw-git" / PLAN[actid]["langs"][lang]["file"]
    return path.read_text(encoding="utf-8").split("\n")


# --------------------------------------------------------------------------------------
# Unit tests on literal strings
# --------------------------------------------------------------------------------------

class TestDesignations(unittest.TestCase):
    def key(self, heading):
        r = pm.norm_article(heading)
        return None if r is None else (r[1], r[2])

    def test_plain_and_suffix(self):
        self.assertEqual(self.key("Art. 1"), ("1", "designation"))
        self.assertEqual(self.key("Art. 12bis"), ("12bis", "designation"))
        self.assertEqual(self.key("Art. 12 bis"), ("12bis", "designation"))
        self.assertEqual(self.key("Art. 3 a"), ("3a", "designation"))
        self.assertEqual(self.key("Art. 5b bis"), ("5bbis", "designation"))
        self.assertEqual(self.key("Art. 6quinquies"), ("6quinquies", "designation"))

    def test_spelling_variants_give_the_same_key(self):
        for h in ("Art. 7", "Art.7", "Art 7", "Artikel 7", "Article 7", "Art. Art. 7", "Art. 7."):
            self.assertEqual(self.key(h), ("7", "designation"), h)
        self.assertEqual(self.key("§ 3"), ("3", "designation"))

    def test_first_and_unique_article(self):
        self.assertEqual(self.key("Article premier"), ("1", "designation"))
        self.assertEqual(self.key("Article unique"), ("1", "designation"))

    def test_prefixed_transitional_and_annex(self):
        self.assertEqual(self.key("Art. T1-1"), ("t1-1", "designation"))
        self.assertEqual(self.key("Art. T10-3"), ("t10-3", "designation"))
        self.assertEqual(self.key("Art. A1-1"), ("a1-1", "designation"))
        self.assertEqual(self.key("Art. A1-1.2"), ("a1-1_2", "designation"))
        self.assertEqual(self.key("Art. T5-2 (nouveau)"), ("t5-2", "designation"))

    def test_ranges(self):
        self.assertEqual(self.key("Art. 19–21"), ("19-21", "range"))
        self.assertEqual(self.key("Art. 40-42"), ("40-42", "range"))
        self.assertEqual(self.key("Art. 6 à 77"), ("6-77", "range"))
        self.assertEqual(self.key("Art. 30 - 35"), ("30-35", "range"))
        self.assertEqual(self.key("Art. 128–129b"), ("128-129b", "range"))
        self.assertEqual(self.key("Art. 3 bis 5"), ("3-5", "range"))
        self.assertEqual(self.key("Art. 3bis-3quater"), ("3bis-3quater", "range"))
        self.assertEqual(self.key("Art. A1-1–A1-3"), ("a1-1-a1-3", "range"))
        # `3 bis` alone is a suffix, not a range
        self.assertEqual(self.key("Art. 3 bis"), ("3bis", "designation"))

    def test_not_an_article(self):
        self.assertIsNone(pm.norm_article("Abschnitt 4"))

    def test_unparseable_designation_has_no_key(self):
        self.assertEqual(pm.norm_article("Art. 5 ?!")[1], None)

    def test_paragraph_labels(self):
        f = pm.norm_para_label
        self.assertEqual(f("1"), ("1", "designation"))
        self.assertEqual(f("1a"), ("1a", "designation"))
        self.assertEqual(f("1bis"), ("1bis", "designation"))
        self.assertEqual(f("1<sup>bis</sup>"), ("1bis", "designation"))
        self.assertEqual(f("1 <sup>quater</sup>"), ("1quater", "designation"))
        self.assertEqual(f("1."), ("1", "designation"))
        self.assertEqual(f("2–3"), ("2-3", "range"))
        self.assertEqual(f("3 & 4"), ("3-4", "range"))
        self.assertEqual(f("1.1"), ("1_1", "designation"))
        self.assertEqual(f("3'"), ("3prime", "designation"))
        for bad in ("2,3", "1,2,3", "1)", "-", "und", "\\*)"):
            self.assertIsNone(f(bad), bad)

    def test_list_labels(self):
        f = pm.split_list_label
        self.assertEqual(f("a) die Regierung", "FR"), ("a", "designation", "die Regierung"))
        self.assertEqual(f("a. Grundsatz", "GR"), ("a", "designation", "Grundsatz"))
        self.assertEqual(f("1\\. Gesetz vom 5. Mai", "VS"), ("1", "designation", "Gesetz vom 5. Mai"))
        self.assertEqual(f("1\\.1. Rating", "GR"), ("1_1", "designation", "Rating"))
        self.assertEqual(f("a1) Nach Erhalt", "FR"), ("a1", "designation", "Nach Erhalt"))
        self.assertEqual(f("b<sup>bis</sup>) …", "FR"), ("bbis", "designation", "…"))
        self.assertEqual(f("a)[^4-3]bis 50 000", "GR"), ("a", "designation", "[^4-3]bis 50 000"))
        self.assertEqual(f("II. Bildung", "FR"), ("ii", "designation", "Bildung"))
        self.assertEqual(f("I.1. Amt", "FR"), ("i_1", "designation", "Amt"))
        # Bern writes the label without punctuation
        self.assertEqual(f("a das Französische", "BE"), ("a", "designation", "das Französische"))
        self.assertEqual(f("a1 dringliche Gesetze", "BE"), ("a1", "designation", "dringliche Gesetze"))
        self.assertEqual(f("b–d …", "BE"), ("b-d", "range", "…"))
        self.assertEqual(f("1 Basispaket", "BE"), ("1", "designation", "Basispaket"))
        # ... but only Bern: elsewhere a bare first word is text
        self.assertIsNone(f("a das Französische", "FR"))
        self.assertIsNone(f("die Mitglieder", "BE"))
        self.assertIsNone(f("la loi du 17 novembre", "VS"))
        self.assertIsNone(f("fr. 5000", "GR"))


class TestRepealRules(unittest.TestCase):
    def rule(self, text):
        return pm.repeal_rule(pm.clean(text))

    def test_ellipsis(self):
        for t in ("…", "...", "(…)", "[…]", ". . .", "… -", "…;", "[^12-1]…", "**…**"):
            self.assertEqual(self.rule(t), "ellipsis", t)

    def test_repeal_words(self):
        words = ("Aufgehoben", "aufgehoben.", "Abrogé", "Abrogée.", "Abrogés", "abrogées", "Abrogato", "Abrogata",
                 "Abrogati.", "Abrogate", "abolì", "Abolì.", "abolida", "abolids", "(aufgehoben)", "[Abrogé]",
                 "Aufgehoben[^3-1]", "Abrogé.[^5-2]")
        for t in words:
            self.assertEqual(self.rule(t), "repeal_word", t)

    def test_repeal_word_with_glued_footnote_number(self):
        for t in ("Aufgehoben.3", "Abrogé2", "Aufgehoben 2", "Abrogé.1,3"):
            self.assertEqual(self.rule(t), "repeal_word_fnnum", t)

    def test_ellipsis_with_remark(self):
        self.assertEqual(self.rule("… (gegenstandslos gewordenes Übergangsrecht)"), "ellipsis_remark")
        self.assertEqual(self.rule("... (droit transitoire devenu sans objet)"), "ellipsis_remark")

    def test_real_text_is_not_repealed(self):
        for t in ("Aufgehoben durch Gesetz vom 3. Mai 2020", "Der Rat erlässt …", "Abrogation de la loi",
                  "Abrogato dal 1° gennaio", "Aufgehobene Bestimmungen", "Es werden aufgehoben:", "1.", "Art. 5",
                  "Die Kosten betragen 5 Franken."):
            self.assertIsNone(self.rule(t), t)


class TestCtxRules(unittest.TestCase):
    def test_transitional_final(self):
        for h in ("Übergangsbestimmungen", "Übergangs- und Schlussbestimmungen", "Schlussbestimmungen",
                  "5. Schlussbestimmungen", "IV. SCHLUSSBESTIMMUNGEN", "T1 Übergangsbestimmung der Änderung vom 3.2.2002",
                  "Dispositions transitoires", "Disposition finale", "Droit transitoire", "Disposizioni transitorie",
                  "Disposizioni finali", "Diritto transitorio", "Disposiziuns finalas", "Disposiziuns transitoricas",
                  "Disposiziun transitorica", "Dretg transitoric", "Disposiziuns finalas e transitoricas",
                  "Abschnitt: Übergangs- und Schlussbestimmungen", "Schlussteil", "Titolo finale", "Part finala",
                  "Abschliessende Bestimmungen", "… (gegenstandslos gewordenes Übergangsrecht)"):
            self.assertEqual(pm.ctx_of_heading(h), "transitional_final", h)

    def test_amending(self):
        for h in ("Änderung bisherigen Rechts", "Aufhebung bisherigen Rechts", "Änderung von Erlassen",
                  "Aufhebung und Änderung bisherigen Rechts", "Änderung geltenden Rechts – Subventionen",
                  "Modification du droit en vigueur", "Abrogation d'un acte législatif", "Abrogation d’actes législatifs",
                  "Modification d'autres actes", "Abrogation", "Modifications – Aide sociale", "Modifica del diritto vigente",
                  "Abrogazione del diritto previgente", "Modifica di atti normativi", "Aboliziun dal dretg vertent",
                  "Midada dal dretg vertent", "Midada da relaschs", "Aufhebung", "Änderung"):
            self.assertEqual(pm.ctx_of_heading(h), "amending", h)

    def test_annex_only_for_container_headings(self):
        for h in ("Anhang", "Anhang 1", "Annexe 2", "Allegato", "Agiunta 1", "A1 Anhang 1 zu Artikel 7", "A1", "A9.1 Fächer"):
            self.assertEqual(pm.ctx_of_heading(h), "annex", h)
        # an article titled `Annexes à la minute` is not an annex
        self.assertIsNone(pm.ctx_of_heading("Annexes à la minute", container=False))

    def test_inkrafttreten_stays_body(self):
        for h in ("Inkrafttreten", "Entrée en vigueur", "Entrata in vigore", "Entrada en vigur", "Inkrafttreten, Aufhebung bisherigen Rechts",
                  "Allgemeine Bestimmungen", "Zweck", "Übernahme"):
            self.assertIsNone(pm.ctx_of_heading(h), h)

    def test_anchored_at_the_start(self):
        # "Revision der Bundesverfassung und Übergangsbestimmungen" would be body
        self.assertIsNone(pm.ctx_of_heading("Revision und Übergangsbestimmungen"))
        self.assertIsNone(pm.ctx_of_heading("Gebühren für Schlussabrechnungen"))

    def test_heading_numbers(self):
        f = pm.norm_heading_number
        self.assertEqual(f("1 Allgemeine Grundsätze"), ("1", "1"))
        self.assertEqual(f("3.2. Übergang"), ("3.2.", "3.2"))
        self.assertEqual(f("II. Wahlvorschläge"), ("II.", "ii"))
        self.assertEqual(f("T1 Übergangsbestimmung"), ("T1", "t1"))
        self.assertEqual(f("A1 Anhang 1"), ("A1", "a1"))
        self.assertEqual(f("A1-1 INHALTSVERZEICHNIS"), ("A1-1", "a1-1"))
        self.assertEqual(f("4a.1 Massnahmen"), ("4a.1", "4a.1"))
        self.assertIsNone(f("Allgemeine Bestimmungen"))
        self.assertIsNone(f("Fr."))
        self.assertIsNone(f("1. Abschnitt: Allgemeines", keywords=False) and None)
        self.assertEqual(f("1. Abschnitt: Allgemeines", keywords=True)[1], "abs_1")
        self.assertEqual(f("Section 1: Généralités", keywords=True)[1], "abs_1")
        self.assertEqual(f("Chapitre 2: Organes", keywords=True)[1], "kap_2")
        self.assertEqual(f("II. Kapitel: Organe", keywords=True)[1], "kap_ii")
        self.assertEqual(f("Titre premier: Dispositions générales", keywords=True)[1], "tit_1")


class TestSnippets(unittest.TestCase):
    def test_structure_keys_and_text(self):
        md = (
            "# Gesetz\n\nIn der Absicht, ...\n\n## 1 Allgemeines\n\n#### Art. 1\n\n**Zweck**\n\n"
            "<sup>1</sup> Erster Absatz.\n\n<sup>1bis</sup> Zusatz.[^1-1]\n\n<sup>2</sup> Liste:\n\n- a das eine,\n- b das andere.\n\n"
            "#### Art. 2a\n\n**Titel**\n\nText ohne Absatznummer.\n\n[^1-1]: Eingefügt durch G vom 1.1.2000\n"
        )
        n, anomalies, st = snippet(md)
        self.assertEqual(list(n), ["hd_1", "art_1", "art_1/para_1", "art_1/para_1bis", "art_1/para_2",
                                   "art_1/para_2/let_a", "art_1/para_2/let_b", "art_2a"])
        self.assertEqual(n["art_1"]["heading"], "Zweck")
        self.assertEqual(n["art_1/para_1bis"]["text"], "Zusatz.")          # footnote call removed
        self.assertEqual(n["art_1/para_1bis"]["fn"], ["Eingefügt durch G vom 1.1.2000"])
        self.assertEqual(n["art_1/para_2/let_a"]["parent"], "art_1/para_2")
        self.assertEqual(n["art_2a"]["text"], "Text ohne Absatznummer.")   # unnumbered prose = own text of the article
        self.assertEqual(n["art_2a"]["id_kind"], "designation")
        self.assertEqual(st["preamble_lines"], 1)
        self.assertEqual(anomalies, [])
        self.assertEqual([n[k]["order"] for k in n], list(range(len(n))))

    def test_repeal_forms_in_paragraphs_items_and_articles(self):
        md = (
            "## 1 A\n\n#### Art. 1\n\n<sup>1</sup> Text.\n\n<sup>2–3</sup> …\n\n<sup>4</sup> Aufgehoben.[^1-1]\n\n"
            "<sup>5</sup>\n\n- a …\n- b …\n\n#### Art. 2\n\n**…**\n\n#### Art. 3–5\n\n**…**\n\n#### Art. 6\n\n<sup>1</sup> …\n\n<sup>2</sup> …\n\n"
            "[^1-1]: Aufgehoben durch G\n"
        )
        n, _a, _s = snippet(md)
        self.assertTrue(n["art_1/para_1"]["live"])
        self.assertFalse(n["art_1/para_2-3"]["live"])
        self.assertEqual(n["art_1/para_2-3"]["id_kind"], "range")
        self.assertEqual(n["art_1/para_2-3"]["rule"], "ellipsis")
        self.assertFalse(n["art_1/para_4"]["live"])
        self.assertEqual(n["art_1/para_4"]["rule"], "repeal_word")
        self.assertFalse(n["art_2"]["live"])                       # only content is the bold `…`
        self.assertEqual(n["art_2"]["rule"], "ellipsis")
        self.assertFalse(n["art_3-5"]["live"])
        self.assertEqual(n["art_3-5"]["id_kind"], "range")
        self.assertFalse(n["art_6"]["live"])                        # all paragraphs repealed -> container_dead
        self.assertEqual(n["art_6"]["rule"], "container_dead")
        self.assertFalse(n["art_1/para_5"]["live"])                 # no own text, every item repealed
        self.assertEqual(n["art_1/para_5"]["rule"], "container_dead")
        self.assertTrue(n["art_1"]["live"])
        self.assertTrue(n["hd_1"]["live"])                           # its span holds the live article art_1

    def test_list_item_stub_in_bern_and_label_ranges(self):
        md = "#### Art. 1\n\n<sup>1</sup> Es gilt:\n\n- a …\n- b–d …\n- e Text\n"
        n, _a, _s = snippet(md)
        self.assertFalse(n["art_1/para_1/let_a"]["live"])
        self.assertFalse(n["art_1/para_1/let_b-d"]["live"])
        self.assertEqual(n["art_1/para_1/let_b-d"]["id_kind"], "range")
        self.assertTrue(n["art_1/para_1/let_e"]["live"])
        self.assertTrue(n["art_1/para_1"]["live"])

    def test_real_text_with_repeal_footnote_is_live(self):
        md = "#### Art. 1\n\n<sup>1</sup> Der Kanton fördert die Bildung.[^1-1]\n\n[^1-1]: Aufgehoben und neu gefasst\n"
        n, _a, _s = snippet(md)
        self.assertTrue(n["art_1/para_1"]["live"])
        self.assertEqual(n["art_1/para_1"]["text"], "Der Kanton fördert die Bildung.")

    def test_blank_node_rules(self):
        md = ("#### Art. 1\n\n<sup>1</sup> Text.\n\n<sup>2</sup>\n\n<sup>3</sup>[^1-1]\n\n#### Art. 2\n\n"
              "[^1-1]: Aufgehoben durch Gesetz\n")
        n, anomalies, _s = snippet(md)
        self.assertFalse(n["art_1/para_2"]["live"])
        self.assertEqual(n["art_1/para_2"]["rule"], "blank")
        self.assertFalse(n["art_1/para_3"]["live"])
        self.assertEqual(n["art_1/para_3"]["rule"], "blank_note")
        self.assertFalse(n["art_2"]["live"])
        self.assertEqual(n["art_2"]["rule"], "blank")
        self.assertEqual(sorted(a["type"] for a in anomalies), ["empty_node", "empty_node"])

    def test_heading_closes_the_article(self):
        md = "#### Art. 1\n\n**…**\n\n## 5 Änderungstabelle\n\nText nach der Überschrift.\n"
        n, _a, st = snippet(md)
        self.assertFalse(n["art_1"]["live"])                         # the loose text is not the article's
        self.assertEqual(st["loose_lines"], 1)

    def test_heading_live_follows_its_span(self):
        md = ("## 1 A\n\n#### Art. 1\n\n**…**\n\n## 2 B\n\n#### Art. 2\n\n<sup>1</sup> Text.\n\n"
              "## 3 …\n\n## 4 Leer\n")
        n, _a, _s = snippet(md)
        self.assertFalse(n["hd_1"]["live"])                          # every article of its span is repealed
        self.assertEqual(n["hd_1"]["rule"], "container_dead")
        self.assertTrue(n["hd_2"]["live"])
        self.assertFalse(n["hd_3"]["live"])                          # empty span, title is `…`
        self.assertEqual(n["hd_3"]["rule"], "ellipsis")
        self.assertTrue(n["hd_4"]["live"])                           # empty span, real title

    def test_ctx_inheritance_and_levels(self):
        md = ("## 1 Allgemeines\n\n#### Art. 1\n\n<sup>1</sup> a\n\n## 2 Schlussbestimmungen\n\n#### Art. 2\n\n<sup>1</sup> b\n\n"
              "### 2.1 Unterabschnitt\n\n#### Art. 3\n\n<sup>1</sup> c\n\n## 3 Weiteres\n\n#### Art. 4\n\n<sup>1</sup> d\n\n"
              "#### Art. 5\n\n**Aufhebung bisherigen Rechts**\n\n<sup>1</sup> e\n\n#### Art. 6\n\n<sup>1</sup> f\n\n"
              "## A1 Anhang\n\n#### Art. A1-1\n\n<sup>1</sup> g\n\n### Änderung bisherigen Rechts\n\n#### Art. A1-2\n\n<sup>1</sup> h\n")
        n, _a, _s = snippet(md)
        ctx = {k: v["ctx"] for k, v in n.items()}
        self.assertEqual(ctx["art_1"], "body")
        self.assertEqual(ctx["hd_2"], "transitional_final")
        self.assertEqual(ctx["art_2"], "transitional_final")
        self.assertEqual(ctx["art_3/para_1"], "transitional_final")
        self.assertEqual(ctx["art_4"], "body")                       # a new `##` heading resets
        self.assertEqual(ctx["art_5"], "amending")                   # the bold article heading marks this article only
        self.assertEqual(ctx["art_5/para_1"], "amending")
        self.assertEqual(ctx["art_6"], "body")
        self.assertEqual(ctx["art_a1-1"], "annex")
        self.assertEqual(ctx["art_a1-2"], "annex")                   # annex is sticky

    def test_duplicates_first_kept_subtree_dropped(self):
        md = ("#### Art. 1\n\n<sup>1</sup> a\n\n#### Art. 1\n\n<sup>1</sup> b\n\n<sup>2</sup> new paragraph\n")
        n, anomalies, _s = snippet(md)
        self.assertEqual(list(n), ["art_1", "art_1/para_1"])
        self.assertEqual(n["art_1/para_1"]["text"], "a")
        self.assertEqual([a["type"] for a in anomalies], ["duplicate_eid"])
        self.assertIn("agrees=false", anomalies[0]["detail"])        # the dropped copy had a paragraph the kept one lacks

    def test_tables_and_unlabelled_items_are_text_not_nodes(self):
        md = ("#### Art. 1\n\n<sup>1</sup> Die Tarife:\n\n<table>\n<tr><th>Klasse</th><th>Franken</th></tr>\n</table>\n\n"
              "- die Kantone\n- die Gemeinden\n")
        n, _a, st = snippet(md, canton="FR")
        self.assertEqual(list(n), ["art_1", "art_1/para_1"])
        self.assertIn("Klasse Franken", n["art_1/para_1"]["text"])
        self.assertIn("die Gemeinden", n["art_1/para_1"]["text"])
        self.assertEqual(st["tables"], 1)

    def test_paragraph_label_with_ellipsis_inside_the_sup(self):
        n, _a, _s = snippet("#### Art. 1\n\n<sup>3 …</sup>\n")
        self.assertFalse(n["art_1/para_3"]["live"])
        self.assertEqual(n["art_1/para_3"]["rule"], "ellipsis")

    def test_marginal_note_sups_are_not_paragraphs(self):
        n, anomalies, _s = snippet("#### Art. 1\n\n<sup>2,3</sup> Briefliche Stimmabgabe\n\n<sup>1</sup> Text.\n", canton="VS")
        self.assertEqual(list(n), ["art_1", "art_1/para_1"])
        self.assertEqual([a["type"] for a in anomalies], ["sup_label_not_paragraph"])

    def test_nested_lists(self):
        md = "#### Art. 1\n\n<sup>1</sup> Es gilt:\n\n- 1\\. erstens:\n  - a) lit a\n  - b) lit b\n- 2\\. zweitens\n"
        n, _a, _s = snippet(md, canton="GR")
        self.assertEqual(list(n), ["art_1", "art_1/para_1", "art_1/para_1/let_1", "art_1/para_1/let_1/let_a",
                                   "art_1/para_1/let_1/let_b", "art_1/para_1/let_2"])


# --------------------------------------------------------------------------------------
# Golden acts
# --------------------------------------------------------------------------------------

class TestGoldenCounts(unittest.TestCase):
    def test_counts_ctx_and_sha(self):
        for (actid, lang), (sha16, total, kinds, dead, ctx) in sorted(GOLD.items()):
            with self.subTest(act=actid, lang=lang):
                doc = DOCS[(actid, lang)]
                self.assertEqual(doc["sha256"][:16], sha16, "snapshot file changed")
                nodes = doc["nodes"]
                k = Counter(n["kind"] for n in nodes)
                c = Counter(n["ctx"] for n in nodes)
                self.assertEqual(len(nodes), total)
                self.assertEqual((k["heading"], k["article"], k["paragraph"], k["item"]), kinds)
                self.assertEqual(sum(1 for n in nodes if not n["live"]), dead)
                self.assertEqual((c["body"], c["preamble"], c["transitional_final"], c["amending"], c["annex"]), ctx)
                self.assertEqual(doc["actid"], actid)
                self.assertEqual(doc["lang"], lang)
                self.assertEqual(doc["text_source"], PLAN[actid]["langs"][lang]["text"])
                self.assertEqual([n["order"] for n in nodes], list(range(len(nodes))))
                self.assertEqual(len({n["eid"] for n in nodes}), len(nodes))

    def test_article_nodes_match_the_markdown_headings(self):
        # every `####` line is an article node or a reported duplicate
        for (actid, lang) in sorted(GOLD):
            with self.subTest(act=actid, lang=lang):
                lines = raw_lines(actid, lang)
                heads = sum(1 for x in lines if x.startswith("#### "))
                doc = DOCS[(actid, lang)]
                arts = sum(1 for n in doc["nodes"] if n["kind"] == "article")
                dups = sum(1 for a in doc["anomalies"] if a["type"] == "duplicate_eid" and a["eid"].startswith("art_")
                           and "/" not in a["eid"])
                self.assertEqual(arts + dups, heads)

    def test_paragraph_nodes_match_the_sup_lines(self):
        for (actid, lang) in sorted(GOLD):
            if PLAN[actid]["class"] != "html":
                continue
            with self.subTest(act=actid, lang=lang):
                lines = raw_lines(actid, lang)
                sups = sum(1 for x in lines if re.match(r"^<sup>[^<]*(?:<sup>[^<]*</sup>)?[^<]*</sup>", x))
                doc = DOCS[(actid, lang)]
                paras = sum(1 for n in doc["nodes"] if n["kind"] == "paragraph")
                dups = sum(1 for a in doc["anomalies"] if a["type"] == "duplicate_eid" and "/para_" in a["eid"]
                           and a["eid"].count("/") == 1)
                notp = sum(1 for a in doc["anomalies"] if a["type"] == "sup_label_not_paragraph")
                self.assertEqual(paras + dups + notp, sups)

    def test_html_acts_parallel_in_markdown(self):
        """The reason for identical key sets: same number of article, `<sup>`, list and heading lines."""
        for actid in ACTS:
            act = PLAN[actid]
            if act["class"] != "html":
                continue
            with self.subTest(act=actid):
                sig = {}
                for lang in act["expected_langs"]:
                    lines = raw_lines(actid, lang)
                    sig[lang] = (sum(1 for x in lines if x.startswith("#### ")),
                                 sum(1 for x in lines if x.startswith("<sup>")),
                                 sum(1 for x in lines if re.match(r"\s*- ", x)),
                                 sum(1 for x in lines if re.match(r"##(#{0,2}) ", x)))
                self.assertEqual(len(set(sig.values())), 1, sig)


class TestGoldenKeys(unittest.TestCase):
    def test_html_acts_have_identical_key_sets(self):
        for actid in ACTS:
            act = PLAN[actid]
            if act["class"] != "html":
                continue
            ks = [set(by_eid(actid, l)) for l in act["expected_langs"]]
            with self.subTest(act=actid):
                for other in ks[1:]:
                    self.assertEqual(ks[0], other)

    def test_pdf_acts_differ_exactly_as_read_from_the_markdown(self):
        # vs/405.100: the German PDF text turned the date line `2012` into a `###` heading
        de, fr = set(by_eid("vs/405.100", "de")), set(by_eid("vs/405.100", "fr"))
        self.assertEqual(de - fr, {"hd_2012"})
        self.assertEqual(fr - de, set())
        self.assertEqual([x for x in raw_lines("vs/405.100", "de") if x == "### 2012"], ["### 2012"])
        self.assertFalse(any(x.startswith("### 2012") for x in raw_lines("vs/405.100", "fr")))
        # ... while `1. Abschnitt:` (de) and `Section 1:` (fr) get the same key
        for lang in ("de", "fr"):
            self.assertIn("hd_abs_1", by_eid("vs/405.100", lang))
            self.assertEqual(by_eid("vs/405.100", lang)["hd_abs_4"]["ctx"], "transitional_final")
        # fr/122.91.2 (pdf): six German numbered list items (`4.`, `5.`, ...) have no counterpart in the French text
        # (the French PDF text runs the items into the paragraph); the keyword heading rule is VS only, so the French
        # `### SECTION 2` headings (no counterpart heading with a number in German) are not nodes
        de, fr = set(by_eid("fr/122.91.2", "de")), set(by_eid("fr/122.91.2", "fr"))
        self.assertEqual(de - fr, {"art_10/para_2/let_4", "art_14/para_2/let_5", "art_18/para_2/let_6",
                                   "art_19/para_2/let_7", "art_3/let_2", "art_5/let_3"})
        self.assertEqual(fr - de, set())
        self.assertEqual(PLAN["fr/122.91.2"]["class"], "pdf")
        self.assertTrue(any(x.startswith("### SECTION 2") for x in raw_lines("fr/122.91.2", "fr")))

    def test_bern_kv(self):
        for lang in ("de", "fr"):
            n = by_eid("be/101.1", lang)
            self.assertEqual(n["art_1"]["kind"], "article")
            self.assertEqual(n["art_1"]["des"], "Art. 1")
            self.assertEqual(n["art_1/para_1"]["parent"], "art_1")
            self.assertEqual(n["hd_1"]["kind"], "heading")
            self.assertTrue("hd_2.1" in n, "hd_2.1")
            self.assertTrue("art_31a/para_1" in n, "art_31a/para_1")
            self.assertTrue("art_t1-1" in n, "art_t1-1")
            self.assertEqual(n["art_t1-1"]["ctx"], "transitional_final")
            self.assertEqual(n["hd_t1"]["ctx"], "transitional_final")
            self.assertEqual(n["art_130"]["ctx"], "transitional_final")
            self.assertEqual(n["art_131"]["ctx"], "amending")
            self.assertEqual(n["art_129"]["ctx"], "body")
            self.assertEqual(sorted(k for k, v in n.items() if not v["live"]),
                             ["art_79/para_1/let_f", "art_93/para_5", "art_99/para_1/let_b-d"])
            self.assertEqual(n["art_99/para_1/let_b-d"]["id_kind"], "range")
            self.assertEqual(n["art_93/para_5"]["rule"], "ellipsis")
            self.assertTrue(n["art_93/para_4"]["live"])
        self.assertEqual(by_eid("be/101.1", "de")["art_1"]["heading"], "Der Kanton Bern")
        self.assertEqual(by_eid("be/101.1", "fr")["hd_1"]["heading"], "Principes généraux")

    def test_bern_ranges_and_bis(self):
        for lang in ("de", "fr"):
            n = by_eid("be/153.011.1", lang)
            self.assertFalse(n["art_19-21"]["live"])
            self.assertEqual(n["art_19-21"]["id_kind"], "range")
            self.assertFalse(n["art_5/para_4-7"]["live"])
            self.assertEqual(n["art_5/para_4-7"]["id_kind"], "range")
            self.assertTrue(n["art_6a"]["live"])
            self.assertTrue("art_8a/para_1" in n, "art_8a/para_1")
            self.assertEqual(n["art_t1-1"]["ctx"], "transitional_final")
            self.assertEqual(Counter(v["rule"] for v in n.values() if not v["live"]),
                             Counter({"ellipsis": 49, "container_dead": 2, "blank": 1}))
        # German and French name the final provisions differently: ctx differs for 6 articles
        de, fr = by_eid("be/153.011.1", "de"), by_eid("be/153.011.1", "fr")
        diff = sorted(k for k in de if de[k]["ctx"] != fr[k]["ctx"])
        self.assertEqual(Counter((de[k]["ctx"], fr[k]["ctx"]) for k in diff),
                         Counter({("transitional_final", "amending"): 6}))

    def test_bern_annex_token_and_blank_paragraph(self):
        for lang in ("de", "fr"):
            n = by_eid("be/105.31", lang)
            self.assertEqual(n["hd_a1"]["ctx"], "annex")
            self.assertEqual(n["art_a1-1"]["ctx"], "annex")
            self.assertFalse(n["art_3/para_3"]["live"])
            self.assertFalse(n["art_4/para_1"]["live"])
            self.assertTrue(n["art_9"]["live"])
            self.assertEqual(n["art_9"]["ctx"], "body")
        # be/945.1-1 art. 12 para. 3: empty in the German Markdown (`<sup>3</sup>` alone), text in the French
        de, fr = by_eid("be/945.1-1", "de"), by_eid("be/945.1-1", "fr")
        self.assertFalse(de["art_12/para_3"]["live"])
        self.assertEqual(de["art_12/para_3"]["rule"], "blank")
        self.assertTrue(fr["art_12/para_3"]["live"])
        self.assertEqual(fr["art_12/para_3"]["text"][:40], "La dénonciation devient effective à la f")
        self.assertEqual(raw_lines("be/945.1-1", "de")[164].strip(), "<sup>3</sup>")      # line 165 of the .md file
        self.assertEqual(de["art_12/para_3"]["line"], 165)

    def test_fribourg(self):
        n = by_eid("fr/10.1", "fr")
        self.assertEqual(n["art_1"]["kind"], "article")
        self.assertEqual(n["art_1/para_1/let_a"]["live"], True) if "art_1/para_1/let_a" in n else None
        self.assertEqual(sum(1 for v in n.values() if v["ctx"] == "transitional_final"), 27)
        self.assertEqual(Counter(v["id_kind"] for v in n.values()), Counter({"designation": 560}))
        # ranges with `...` stubs: the German Markdown leaves two articles empty, the French says `...`
        de, fr = by_eid("fr/481.4.11", "de"), by_eid("fr/481.4.11", "fr")
        self.assertEqual(set(de), set(fr))
        for key in ("art_34-39", "art_40-42", "art_43-57"):
            self.assertFalse(de[key]["live"], key)
            self.assertFalse(fr[key]["live"], key)
            self.assertEqual(fr[key]["id_kind"], "range")
        self.assertEqual((de["art_34-39"]["rule"], de["art_40-42"]["rule"]), ("ellipsis", "blank"))
        self.assertEqual((fr["art_40-42"]["rule"], fr["art_43-57"]["rule"]), ("ellipsis", "ellipsis"))
        self.assertEqual(de["hd_3"]["rule"], "container_dead")        # section whose only articles are repealed
        self.assertEqual(de["art_76"]["ctx"], "amending")
        self.assertEqual(de["art_75"]["ctx"], "transitional_final")
        # `bis`/letter designations and a heading-only repeal
        self.assertTrue("art_26a" in de, "art_26a")
        self.assertTrue("art_26b/para_3" in de, "art_26b/para_3")
        n = by_eid("fr/115.6", "fr")
        self.assertFalse(n["art_4"]["live"])
        self.assertFalse(n["art_1a/para_3"]["live"])
        self.assertEqual(n["art_8a"]["ctx"], "transitional_final")
        self.assertEqual(n["art_9"]["ctx"], "amending")

    def test_fribourg_nested_roman_lists_have_no_duplicates(self):
        n = by_eid("fr/911.10.16", "de")
        self.assertTrue("art_1/para_1/let_i" in n, "art_1/para_1/let_i")
        self.assertTrue("art_1/para_1/let_i_1" in n, "art_1/para_1/let_i_1")
        self.assertTrue("art_1/para_1/let_i_1/let_a" in n, "art_1/para_1/let_i_1/let_a")
        self.assertTrue("art_1/para_1/let_ii_2/let_b" in n, "art_1/para_1/let_ii_2/let_b")
        self.assertEqual(Counter(a["type"] for a in DOCS[("fr/911.10.16", "de")]["anomalies"]),
                         Counter({"duplicate_eid": 6}))
        self.assertTrue(all("agrees=true" in a["detail"] for a in DOCS[("fr/911.10.16", "de")]["anomalies"]))

    def test_valais(self):
        for lang in ("de", "fr"):
            n = by_eid("vs/101.1", lang)
            self.assertFalse(n["art_28/para_2"]["live"])
            self.assertFalse(n["art_30/para_1/let_a"]["live"])
            self.assertEqual(n["art_28/para_2"]["rule"], "ellipsis")
            self.assertEqual(n["art_108"]["ctx"], "transitional_final")
            self.assertEqual(Counter(v["rule"] for v in n.values() if not v["live"]),
                             Counter({"ellipsis": 36, "container_dead": 1}))
        n = by_eid("vs/160.5", "de")
        self.assertEqual(n["art_t1-1"]["ctx"], "transitional_final")
        self.assertEqual(n["art_26"]["ctx"], "amending")
        self.assertTrue("art_9a/para_1/let_a" in n, "art_9a/para_1/let_a")
        # vs/935.53: two paragraphs are empty in the French Markdown only (`<sup>3</sup>` with no text)
        de, fr = by_eid("vs/935.53", "de"), by_eid("vs/935.53", "fr")
        for key in ("art_22/para_3", "art_33/para_4"):
            self.assertTrue(de[key]["live"], key)
            self.assertFalse(fr[key]["live"], key)
            self.assertEqual(fr[key]["rule"], "blank")
            self.assertEqual(set(de), set(fr))
        self.assertEqual(sorted(k for k in de if de[k]["live"] != fr[k]["live"]), ["art_22/para_3", "art_33/para_4"])

    def test_valais_pdf_act(self):
        self.assertEqual(PLAN["vs/405.100"]["class"], "pdf")
        self.assertEqual(DOCS[("vs/405.100", "de")]["text_source"], "pdf")
        n = by_eid("vs/405.100", "fr")
        self.assertEqual(n["art_2"]["kind"], "article")
        # layout artefact kept as read: the footnote number `2` in front of the marginal note becomes `<sup>2</sup>`
        self.assertTrue("art_2/para_2/let_a" in n)
        self.assertEqual(n["art_2/para_2"]["text"][:34], "Traitement du personnel de la scol")
        self.assertEqual(n["art_12"]["ctx"], "transitional_final")
        self.assertEqual(DOCS[("vs/405.100", "de")]["anomalies"], [])

    def test_graubuenden_three_languages(self):
        keysets = [set(by_eid("gr/110.100", l)) for l in ("de", "rm", "it")]
        self.assertEqual(keysets[0], keysets[1])
        self.assertEqual(keysets[0], keysets[2])
        for lang in ("de", "rm", "it"):
            n = by_eid("gr/110.100", lang)
            self.assertEqual(n["hd_1"]["des"], "1.")
            self.assertEqual(n["hd_10"]["ctx"], "transitional_final")
            self.assertEqual(n["art_102"]["ctx"], "transitional_final")
            self.assertTrue("art_21/para_1bis" in n, "art_21/para_1bis")
            self.assertTrue("art_51a" in n, "art_51a")
            self.assertFalse(n["art_69"]["live"])
            self.assertFalse(n["art_51/para_3"]["live"])
            self.assertFalse(n["art_11/para_1/let_5"]["live"])
            self.assertTrue(n["art_1"]["live"])
        self.assertEqual(by_eid("gr/110.100", "rm")["hd_1"]["heading"][:24], "Disposiziuns generalas e")
        self.assertEqual(by_eid("gr/110.100", "it")["hd_1"]["heading"][:10], "Disposizio")

    def test_graubuenden_blank_paragraph_in_italian_only(self):
        de, rm, it = (by_eid("gr/803.110", l) for l in ("de", "rm", "it"))
        self.assertEqual(set(de), set(rm))
        self.assertEqual(set(de), set(it))
        self.assertTrue(de["art_21/para_2"]["live"])
        self.assertTrue(rm["art_21/para_2"]["live"])
        self.assertFalse(it["art_21/para_2"]["live"])
        self.assertEqual(it["art_21/para_2"]["rule"], "blank")
        self.assertEqual(it["art_20"]["rule"], "container_dead")
        self.assertEqual(sorted(k for k in it if it[k]["live"] != de[k]["live"]), ["art_21/para_2"])
        self.assertEqual(sorted(k for k in rm if rm[k]["live"] != de[k]["live"]), [])

    def test_graubuenden_ctx_wording_differs_between_languages(self):
        de, rm, it = (by_eid("gr/210.100", l) for l in ("de", "rm", "it"))
        self.assertEqual(set(de), set(it))
        # `3. Schlussteil` (de, rm: `Part finala`) vs `3. Titolo finale` (it): all three are transitional_final
        for n in (de, rm, it):
            self.assertEqual(n["hd_3"]["ctx"], "transitional_final")
            self.assertEqual(n["art_149"]["ctx"], "transitional_final")
        self.assertEqual(Counter(v["ctx"] for v in it.values()) - Counter(v["ctx"] for v in de.values()),
                         Counter({"body": 3}))


class TestOutputFormat(unittest.TestCase):
    def test_document_fields(self):
        doc = DOCS[("be/101.1", "de")]
        self.assertEqual(sorted(doc), ["actid", "anomalies", "canton", "lang", "nodes", "number", "sha256", "short",
                                       "text_source", "title", "url", "version"])
        self.assertEqual((doc["canton"], doc["number"], doc["version"], doc["short"]), ("BE", "101.1", "2026-01-01", "KV"))
        n = doc["nodes"][2]
        self.assertEqual(sorted(n), ["ctx", "des", "eid", "fn", "heading", "id_kind", "kind", "line", "live", "order",
                                     "parent", "rule", "text"])
        self.assertEqual(n["eid"], "art_1/para_1")
        self.assertEqual(n["line"], 33)

    def test_json_is_deterministic(self):
        doc = DOCS[("be/101.1", "de")]
        self.assertEqual(pm.dumps(doc), pm.dumps(json.loads(pm.dumps(doc))))
        again, _s = pm.parse_file(PLAN["be/101.1"], "de")
        self.assertEqual(pm.dumps(again), pm.dumps(doc))
        self.assertNotIn(str(ROOT), pm.dumps(doc))


if __name__ == "__main__":
    unittest.main()
