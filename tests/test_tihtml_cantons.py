"""Unit tests for the official Ticino HTML segments (tools/cantonal_text.py ti_segments) and the ingress
of a Ticino act (tools/cantonal_canrefs.py ti_ingress). No cache needed."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import cantonal_text as T  # noqa: E402
import cantonal_canrefs as R  # noqa: E402

B = 'style="font-family:Arial; font-weight:bold"'
N = 'style="font-family:Arial"'
TAB = '<span style="width:23.49pt; display:inline-block; -aw-tabstop-align:left"></span>'
SUP = '<span style="font-family:Arial; font-size:8pt; vertical-align:2pt">1</span>'
# Word-export markup as published on m3.ti.ch: the article designation in one bold span, split over
# bold spans, or split over plain spans; the first paragraph's text follows on the same line.
PAGE = f"""<div class="numeroLegge">1.1</div>
<p><span {N}>visti:</span></p>
<p><span {N}>-il Decreto legislativo sulla protezione delle bellezze naturali del 16 gennaio 1940;</span></p>
<p><span {N}>decreta:</span></p>
<p><span {B}>Art. 1</span>{TAB}<span {N}>Testo uno.</span></p>
<p><span {B}>Art.</span><span {B}> </span><span {B}>2</span>{TAB}{SUP}<span {N}>È istituito un ufficio.</span></p>
<p><span {N}>Art.</span><span {N}> </span><span {N}>4</span>{TAB}{SUP}<span {N}>Il presidente.</span></p>
<p><span {N}>Secondo l’art. 5 della legge.</span></p>
"""


class TiSegments(unittest.TestCase):
    def test_article_split_over_spans(self):
        segs = T.ti_segments(PAGE)
        where = {t: w for w, k, t in segs if k == "body"}
        self.assertEqual(where["Testo uno."], "Art. 1")
        self.assertEqual(where["1È istituito un ufficio."], "Art. 2")
        self.assertEqual(where["1Il presidente."], "Art. 4")
        # a lower-case reference inside the text is not a heading
        self.assertEqual(where["Secondo l’art. 5 della legge."], "Art. 4")

    def test_ingress(self):
        segs = T.ti_segments(PAGE)
        ing = [segs[i][2] for i in sorted(R.ti_ingress(segs))]
        self.assertEqual(ing, ["visti:", "-il Decreto legislativo sulla protezione delle bellezze naturali del 16 gennaio 1940;"])


if __name__ == "__main__":
    unittest.main()
