"""Unit tests for the PDF text reader of the text-only layer (tools/cantonal_text.py, no cache needed)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import cantonal_dates as D  # noqa: E402
import cantonal_text as T  # noqa: E402

FM = "---\ncanton: X\n---\n"

# Jura: side headings in the left margin, body indented, footnote calls "1)" glued to words and years,
# footnotes at the bottom of each page.
JU = FM + """170.31


                    Loi
                    du 29 avril 19821)

Champ               Article premier La présente loi s’applique aux membres
d’application
                    des autorités et des magistrats dès le 1 er janvier 2011.

                    Art. 419)

Délai               Art. 5 La décision est rendue le 31 septembre 2020 au plus tard2).
                    Elle est notifiée aux parties par écrit et motivée en fait
                    et en droit, avec l’indication des voies de recours.


                                                                                   170.31

1) RSJU 101
2) Nouvelle teneur selon le ch. I de la loi du 8 décembre 2010, en vigueur depuis le
    1er août 2011
"""

# Schwyz / Zurich: body at the left edge, page footers, endnotes after the last provision.
SZ = FM + """100.100
Verfassung des Kantons Schwyz 1

(Vom 24. November 2010) 2

§1              Kanton Schwyz
  Der Kanton tritt am 30. Februar 2012 in Kraft und ist ein Stand der Eidgenossen-
schaft.


SRSZ 1.2.2019                                                                  1
100.100

§2              Inkrafttreten
  Diese Verfassung tritt am 1. Januar 2013 in Kraft.

1 GS 22-136.
2 Angenommen in der Volksabstimmung vom 31. Juni 2011.
"""


class PdfSegments(unittest.TestCase):
    def test_jura_columns(self):
        segs = T.pdf_segments(JU, "170.31", margin_headings=True)
        body = [(w, t) for w, k, t in segs if k == "body"]
        notes = [(w, t) for w, k, t in segs if k == "note"]
        self.assertEqual(body[0], ("", "Loi du 29 avril 1982"))  # footnote call cut from the year
        self.assertIn(("Art. 1", "Article premier La présente loi s’applique aux membres des autorités et des magistrats dès le 1er janvier 2011."), body)
        self.assertNotIn("d’application", " ".join(t for _, t in body))  # side heading dropped
        self.assertEqual([w for w, _ in body if w == "Art. 4"], ["Art. 4"])  # "Art. 419)" = Art. 4, call 19
        self.assertEqual([w for w, _ in notes], ["[1]", "[2]"])
        self.assertTrue(notes[1][1].endswith("1er août 2011"))

    def test_jura_dates(self):
        _, occ = D.act_dates(T.pdf_segments(JU, "170.31", margin_headings=True), "fr")
        bad = [(o[0], o[5]) for o in occ if not D.valid(o[2], o[3], o[4])]
        self.assertEqual(bad, [("Art. 5", "31 septembre 2020")])

    def test_schwyz_endnotes(self):
        segs = T.pdf_segments(SZ, "100.100")
        body = [(w, t) for w, k, t in segs if k == "body"]
        notes = [(w, t) for w, k, t in segs if k == "note"]
        self.assertFalse(any("SRSZ" in t for _, t in body))  # page footer dropped
        self.assertIn("Eidgenossenschaft.", body[2][1])  # hyphenated across lines
        self.assertEqual(body[2][0], "§ 1")
        self.assertEqual([w for w, _ in notes], ["[1]", "[2]"])
        _, occ = D.act_dates(segs, "de")
        bad = sorted((o[0], o[1], o[5]) for o in occ if not D.valid(o[2], o[3], o[4]))
        self.assertEqual(bad, [("[2]", 1, "31. Juni 2011"), ("§ 1", 0, "30. Februar 2012")])


if __name__ == "__main__":
    unittest.main()
