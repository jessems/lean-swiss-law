"""Unit tests for the official Neuchâtel HTML reader (tools/official_reader.py ne_html_keys, no cache needed)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import official_reader as O  # noqa: E402

# Word-export markup as published on rsn.ne.ch, one quirk per article.
PAGE = """<html><body>
<p class=xMarginale><a name="LVMPMRG_1">Objet</a></p>
<p class=xNormal><a name="LVMPART_1"><b>Article premier</b></a><a href="#_ftn2" name="_ftnref2"><span
class=MsoFootnoteReference><b>[1]</b></span></a> <sup>1</sup>Premier alinéa. </p>
<p class=xNormal><sup><span lang=FR>2</span></sup>Deuxième alinéa. </p>
<p class=xNormal><a name="LVMPART_2"><b>Art. 2</b></a> Texte. </p>
<table><tr><td><p class=xNormal><b>Art.</b> <b>3</b>   Article dans un tableau. </p></td></tr></table>
<p class=xNormal><a name="LVMPART_4"><b>Art 4</b></a> <span style='font-size:7.0pt;position:relative;top:-3.0pt'>1</span>Sans point. </p>
<p class=MsoNormal style='margin-bottom:6.0pt'>Une liste: </p>
<p class=xRetrait1a><i>a)</i>  première; </p>
<p class=xRetrait1a><i>b</i>)  deuxième; </p>
<p class=xNormal><a name="LVMPART_5"><b>Art. 5 à Art. 7</b></a><a href="#_ftn3" name="_ftnref3">[2]</a></p>
<p class=xNormal><a name="LVMPART_6"><b>Art. 8 et Art. 9</b></a></p>
<p class=xNormal><a name="LVMPART_7"><b>Art. 10</b></a> Fin. </p>
<div style='mso-element:footnote-list'>
<p class=MsoFootnoteText><b>Art. 99</b> Note de bas de page.</p>
</div></body></html>"""


class NeHtml(unittest.TestCase):
    def test_keys(self):
        keys = O.ne_html_keys(PAGE)
        self.assertEqual([k for k in keys if "/" not in k], ["art_1", "art_2", "art_3", "art_4", "art_5-7", "art_8-9", "art_10"])
        self.assertIn("art_1/para_2", keys)  # paragraph number in <sup><span>
        self.assertIn("art_4/para_1", keys)  # paragraph number as raised small text
        self.assertEqual([k for k in keys if "/let_" in k], ["art_4/para_1/let_a", "art_4/para_1/let_b"])  # "<i>b</i>)"

    def test_sequences(self):
        arts, _, _ = O.sequences_from_keys(O.ne_html_keys(PAGE))
        self.assertEqual(arts, list(range(1, 11)))  # no gap: grouped repealed articles count as present


if __name__ == "__main__":
    unittest.main()
