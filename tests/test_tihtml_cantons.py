"""Unit tests for the official Ticino HTML segments (tools/cantonal_text.py ti_segments) and the ingress
of a Ticino act (tools/cantonal_canrefs.py ti_ingress). No cache needed."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import cantonal_text as T  # noqa: E402
import cantonal_canrefs as R  # noqa: E402
import ti_history as H  # noqa: E402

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


VOLUME = """<title>
  CAN - Raccolta delle leggi vigenti del Canton Ticino - 2 ORGANIZZAZIONE DEL CANTONE  </title>
<a href="/CAN/RLeggi/public/index.php/raccolta-leggi/legge/numero/2.1.1.1">2.1.1.1L concernente le Circoscrizioni - 25 giugno 1803</a>
<a href="/CAN/RLeggi/public/index.php/raccolta-leggi/legge/vid/02_72">2.1.1.2.1DL urgente sul moltiplicatore – 21 giugno 2011</a>
<a href="/CAN/RLeggi/public/index.php/raccolta-leggi/libro/id/3">INDICE</a>"""
INDEX = """<h3>data ultimo Bollettino ufficiale con modifiche: 28.12.2018</h3>
<a href="/CAN/RLeggi/public/index.php/raccolta-leggi/legge-piatta/num/2">110.100 Legge sui colori e sigillo del Cantone - 25 maggio 1803</a>"""


class TiHistory(unittest.TestCase):
    def test_volume_page(self):
        vol, acts = H.parse_volume(VOLUME)
        self.assertEqual(vol, 2)
        self.assertEqual(acts, [("2.1.1.1", "L concernente le Circoscrizioni - 25 giugno 1803"),
                                ("2.1.1.2.1", "DL urgente sul moltiplicatore – 21 giugno 2011")])

    def test_index_copy(self):
        self.assertEqual(H.bu_date(INDEX), "2018-12-28")
        self.assertEqual(H.parse(INDEX), [("2", "110.100", "Legge sui colori e sigillo del Cantone - 25 maggio 1803")])

    def test_title_key(self):
        # the date after the dash is the enactment date; a date after "del" belongs to the title
        self.assertEqual(H.title_key("R della L sulla polizia del 12 dicembre 1989 - 6 marzo 1990")[0], (1990, 3, 6))
        self.assertEqual(H.title_key("Concordato sulle misure contro la violenza – 15 novembre 2007 – 2 febbraio 2012")[0],
                         (2007, 11, 15))

    def test_matcher(self):
        find = H.matcher([("110.100", "Legge sui colori e sigillo del Cantone - 25 maggio 1803"),
                          ("191.115", "Statuto diocesano - 11 novembre 2004"),
                          ("178.100", "Legge di procedura per le cause davanti al Tribunale cantonale delle assicurazioni (Lptca) - 23 giugno 2008")])
        self.assertEqual(find("L sui colori e sigillo del Cantone - 25 maggio 1803"), ["110.100"])
        self.assertEqual(find("Statuto diocesano"), ["191.115"])  # no date: the same words
        self.assertEqual(find("L di procedura per le cause davanti al Tribunale cantonale delle assicurazioni (Lptca) – 3 giugno 2008"),
                         ["178.100"])  # a day written differently, same year and words
        self.assertEqual(find("L sulla polizia - 25 maggio 1803"), [])


if __name__ == "__main__":
    unittest.main()
