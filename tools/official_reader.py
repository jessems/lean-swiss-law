#!/usr/bin/env python3
"""Read the cantons' OFFICIAL structured texts (not a third-party rendering) into numbering sequences.

    python3 -I tools/official_reader.py fetch --canton ur ow ...   download (cached, polite)
    python3 -I tools/official_reader.py read  --canton ur ow ...   -> .cache/official/sequences/<CT>_<lang>.json

Readers, one per publication system:
  lexwork   /api/<lang>/texts_of_law/<number> -> `xhtml_tol` (the structured text the portal page shows);
            parsed with tools/portal_check.py into keys art_<n>, art_<n>/para_<m>, .../let_<x>
  (more systems are added as separate readers; see READERS)

Act list: the systematic numbers of the acts in force in benjamin-arfa/swiss-law (is_active not
false); an act the portal marks `abrogated` is skipped. Requests: GET only, generic User-Agent,
at most 1 request per second per host (hosts in parallel), the host's robots.txt read first
(tools/official_reader.py records it), every request logged in .cache/official/reqlog.txt, every
response cached in .cache/official/raw/ (a cached act is never fetched again).

The sequences have the semantics of tools/consistency_build.py (article numbers in document order
with repeats collapsed and range stubs counted; paragraphs 1..n of each article; plain list labels
as positions with "j" skipped), so the same kernel check applies.
"""
import argparse
import json
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import portal_check as pc  # noqa: E402

ARFA = ROOT / ".cache" / "swiss-law-arfa" / "ch"
OFF = ROOT / ".cache" / "official"
UA = "lean-swiss-law research client (max 1 req/s)"
POS = "abcdefghiklmnopqrstuvwxyz"     # German/French drafting skips "j"
POS_IT = "abcdefghilmnopqrstuvz"       # Italian drafting skips j, k (and w, x, y)
LEXWORK = {"ur": ("https://rechtsbuch.ur.ch", "de"), "ow": ("https://gdb.ow.ch", "de"),
           "nw": ("https://gesetze.nw.ch", "de"), "sh": ("https://rechtsbuch.sh.ch", "de"),
           "ai": ("https://ai.clex.ch", "de")}
TI_HOST = "https://m3.ti.ch"
TI_INDEX = TI_HOST + "/CAN/RLeggi/public/index.php/raccolta-leggi/elenco-atti/"
TI_ACT = TI_HOST + "/CAN/RLeggi/public/index.php/raccolta-leggi/legge/num/{num}"
_log_lock = threading.Lock()


def http_get(url, accept="*/*"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    status = "ok"
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
    except Exception as e:  # noqa: BLE001
        data, status = None, f"error {e}"
    with _log_lock, open(OFF / "reqlog.txt", "a") as f:
        f.write(f"{int(time.time())} GET {url} {status}\n")
    return data


def ti_index():
    """[(internal num, systematic number, title)] from the official index (cached)."""
    p = OFF / "raw" / "ti" / "index.html"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(http_get(TI_INDEX))
    t = p.read_text(encoding="utf-8", errors="replace")
    import html as H
    out = []
    for num, txt in re.findall(r'href="/CAN/RLeggi/public/index.php/raccolta-leggi/legge-piatta/num/(\d+)"[^>]*>(.*?)</a>', t, re.S):
        txt = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", txt))).strip()
        m = re.match(r"(\S+)\s+(.*)", txt)
        if m:
            out.append((num, m.group(1), m.group(2)))
    return out


def ti_fetch():
    last = 0.0
    for num, nr, _ in ti_index():
        p = OFF / "raw" / "ti" / "it" / (re.sub(r"[^A-Za-z0-9._-]", "_", nr) + ".html")
        if p.exists():
            continue
        wait = 1.05 - (time.time() - last)
        if wait > 0:
            time.sleep(wait)
        last = time.time()
        data = http_get(TI_ACT.format(num=num), "text/html")
        if data:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)


def index_rows(ct):
    """{number, url} of a canton's acts: swisslaw-git's index when it is cached, else the official page URLs
    recorded in results/cantons/status/<CT>.csv (the acts of the published results)."""
    import csv
    idx = ROOT / ".cache" / "swisslaw-git" / "index.csv"
    if idx.exists():
        return [{"number": r["number"], "url": r["url"]} for r in csv.DictReader(open(idx))
                if r["jurisdiction"] == ct and r["kind"] == "cantonal"]
    with open(ROOT / "results" / "cantons" / "status" / f"{ct}.csv", newline="") as f:
        return [{"number": r["number"], "url": r["page"]} for r in csv.DictReader(f) if r["page"]]


GE_DELAY = 5.1  # silgeneve.ch robots.txt: Crawl-delay: 5


def ge_list():
    """[(systematic number, official page url)] for Geneva: the official silgeneve.ch page URLs listed
    in swisslaw-git's index (the act list only; the text is read from the official page)."""
    import csv
    out = {}
    for r in index_rows("GE"):
        if "silgeneve.ch/legis/program/books/rsg/htm/" in r["url"]:
            out[r["number"]] = r["url"]
    return sorted(out.items())


def ge_fetch():
    last = 0.0
    for nr, url in ge_list():
        p = OFF / "raw" / "ge" / "fr" / (re.sub(r"[^A-Za-z0-9._-]", "_", nr) + ".htm")
        if p.exists():
            continue
        wait = GE_DELAY - (time.time() - last)
        if wait > 0:
            time.sleep(wait)
        last = time.time()
        data = http_get(url, "text/html")
        if data:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)


NE_HOST = "https://rsn.ne.ch/DATA/program/books/rsne/htm/"  # robots.txt: Disallow /, Allow /DATA/


def ne_fetch():
    """Official Neuchâtel pages (rsn.ne.ch, cp1252 HTML) of the acts in force in the snapshot."""
    last = 0.0
    for nr in acts_in_force("ne", "fr"):
        p = OFF / "raw" / "ne" / "fr" / (re.sub(r"[^A-Za-z0-9._-]", "_", nr) + ".htm")
        if p.exists():
            continue
        wait = 1.05 - (time.time() - last)
        if wait > 0:
            time.sleep(wait)
        last = time.time()
        data = http_get(NE_HOST + urllib.parse.quote(nr) + ".htm", "text/html")
        if data:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)


GE_ART = re.compile(r"^Art\.?\s*(\d+)\s*([A-Z](?![a-zé])|bis|ter|quater|quinquies|sexies)?(?:\s*[–−-]\s*(\d+)[A-Z]?)?\b")
GE_LET = re.compile(r"^([a-z]|\d{1,2})\)\s")


def ge_keys(t):
    """Official Geneva HTML (Word export, classes article / TexteTL / retrait1) -> keys in order."""
    import html as H
    keys, art, para = [], None, None
    for cls, inner in re.findall(r"<p\s+class=\"?([A-Za-z0-9]+)\"?[^>]*>(.*?)</p>", t, re.S):
        segs = [re.sub(r"\s+", " ", H.unescape(x)).strip() for x in re.split(r"<[^>]+>", inner)]
        segs = [x for x in segs if x and not re.fullmatch(r"\(\d+\)", x)]
        if not segs:
            continue
        text = " ".join(segs)
        if cls == "article" and re.match(r"^\[\s*Art", text.lstrip()):
            # repealed articles listed together: "[Art. 34, 35]", "[Art. 22 à 39]"
            body = re.sub(r"\(\d+\)", "", text).strip("[] ")
            body = re.sub(r"^Art\.?\s*", "", body.split("]")[0].strip())
            nums = []
            for part in re.split(r"\s*(?:,|et)\s*", body):
                m = re.match(r"^(\d+)([A-Z]?)\s*(?:à|[–−-])\s*(\d+)", part)
                if m:
                    keys.append(f"art_{m.group(1)}-{m.group(3)}")
                    continue
                m = re.match(r"^(\d+)\s*([A-Z]|bis|ter|quater)?$", part.strip())
                if m:
                    keys.append("art_" + m.group(1) + (m.group(2) or "").lower())
            art, para = None, None
            continue
        bold_art = (((cls.startswith("Texte") and re.match(r"\s*<b\b", inner)) or cls.startswith("sousmarg"))
                    and GE_ART.match(re.sub(r"\(\d+\)", "", text).strip()))
        if cls == "article" or bold_art:
            m = GE_ART.match(re.sub(r"\(\d+\)", "", text).strip())
            if m:
                art = "art_" + m.group(1) + (m.group(2) or "").lower() + (("-" + m.group(3)) if m.group(3) else "")
                keys.append(art)
                para = None
            continue
        if art is None:
            continue
        if (cls.startswith("Texte") and re.fullmatch(r"\d{1,2}[a-z]*", segs[0])
                and (cls == "TexteTL" or (len(segs) > 1 and re.match(r"[A-ZÀ-Ýa-zà-ÿ«(…]", segs[1])))):
            n = int(re.match(r"\d+", segs[0]).group(0))
            last = int(re.match(r"\d+", para.rsplit("_", 1)[1]).group(0)) if para else 0
            if last < n <= last + 5 or (para and n == last and segs[0] != para.rsplit("_", 1)[1]):
                # within a few steps of the previous paragraph; anything else is table content
                para = f"{art}/para_{segs[0]}"
                keys.append(para)
            continue
        if cls.startswith("retrait"):
            m = GE_LET.match(text)
            if m:
                keys.append(f"{para or art}/let_{m.group(1)}")
    return keys


VD_BASE = "https://prestations.vd.ch/pub/blv-publication/"


def vd_list():
    """[(systematic number, act id, official page url)] from the official URLs listed in swisslaw-git's index."""
    import csv
    out = {}
    for r in index_rows("VD"):
        m = re.search(r"/actes/consolide/([^?]+)\?id=([0-9a-f-]+)", r["url"])
        if m:
            out[m.group(1)] = (m.group(2), r["url"])
    return sorted((k, v[0], v[1]) for k, v in out.items())


def vd_fetch():
    last = 0.0

    def get(url, accept):
        nonlocal last
        wait = 1.05 - (time.time() - last)
        if wait > 0:
            time.sleep(wait)
        last = time.time()
        return http_get(url, accept)

    for nr, aid, _ in vd_list():
        p = OFF / "raw" / "vd" / "fr" / (re.sub(r"[^A-Za-z0-9._-]", "_", nr) + ".html")
        if p.exists():
            continue
        v = get(f"{VD_BASE}api/actes/CONSOLIDE?id={aid}&cote={urllib.parse.quote(nr)}", "application/json")
        try:
            versions = json.loads(v or b"[]")
        except ValueError:
            continue
        cur = next((x for x in versions if x.get("versionType") == "ACTUELLE"), versions[-1] if versions else None)
        if not cur or cur.get("statut") not in (None, "EN_VIGUEUR"):
            continue
        h = get(f"{VD_BASE}api/actes/{cur['htmlId']}/html", "text/html")
        if h:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(h)


VD_POS = re.compile(r'class="(akn-article-container|akn-alinea[^"]*|akn-point)"[^>]*?position="([^"]*)"')


def vd_keys(t):
    """Official Vaud HTML (Akoma Ntoso classes with a `position` attribute such as
    "Titre I, Chapitre II, Art. 12, Al. 3, , a") -> keys in order."""
    import html as H
    keys = []
    for cls, pos in VD_POS.findall(t):
        parts = [x.strip() for x in H.unescape(pos).split(",")]
        i = next((j for j, x in enumerate(parts) if x.startswith("Art.")), None)
        if i is None:
            continue
        m = re.match(r"^Art\.\s*(\d+)\s*([a-z]+)?(?:\s*[–−-]\s*(\d+))?$", parts[i])
        if not m:
            continue
        a = "art_" + m.group(1) + (m.group(2) or "") + (("-" + m.group(3)) if m.group(3) else "")
        rest = parts[i + 1:]
        if cls == "akn-article-container":
            keys.append(a)
            continue
        al = re.match(r"^Al\.\s*(\d+[a-z]*)$", rest[0]) if rest else None
        if cls.startswith("akn-alinea"):
            if al:
                keys.append(f"{a}/para_{al.group(1)}")
            continue
        labels = [x for x in rest[1:] if x]
        if len(labels) == 1:  # first-level list items only
            label = re.sub(r"[.)\s]", "", labels[0])
            keys.append(f"{a}/para_{al.group(1)}/let_{label}" if al else f"{a}/let_{label}")
    return keys


NE_ART = re.compile(r"^\*\*\s*(Article premier|Art\.)\**\s*(?:(\d+)\s*(bis|ter|quater|quinquies|sexies|[a-z])?(?:\s*(?:à|[–−-])\s*(\d+)[a-z]*)?)?\s*\*\*(.*)$")
NE_PARA = re.compile(r"^(\d{1,2})(bis|ter|quater|[a-z])?(?:(?!er\b|re\b|e\b)(?=[A-ZÀ-Ýa-zà-ÿ«(…])|\s(?=[A-ZÀ-Ý«(…]))")
NE_STUB = re.compile(r"^(\d{1,2})(bis|ter|quater|[a-z])?\s+(?:Abrog|…|\.\.\.)")
NE_LET = re.compile(r"^([a-z]|\d{1,2})[).]\s")


def ne_keys(t):
    """Neuchâtel as rendered in benjamin-arfa/swiss-law (copied from rsn.ne.ch HTML): bold article lines,
    paragraph numbers glued to their text ("1Le ..."), list items "a) ..."."""
    keys, art, para = [], None, None
    body = t.split("\n---\n", 1)[1] if t.startswith("---") else t
    for raw in body.splitlines():
        line = raw.strip().replace("\\.", ".").replace("_", "")
        if not line:
            continue
        bold = line.startswith("**")
        m = NE_ART.match(line) if bold else None
        if m and m.group(1) != "Article premier" and not m.group(2):
            m = None
        if m:
            if m.group(1) == "Article premier":
                art = "art_1"
            else:
                art = "art_" + m.group(2) + (m.group(3) or "") + (("-" + m.group(4)) if m.group(4) else "")
            keys.append(art)
            para = None
            line = m.group(5)
        line = re.sub(r"\[\d+\]", "", line).replace("*", "").strip()
        if not line:
            continue
        if art is None:
            continue
        m = NE_PARA.match(line) or NE_STUB.match(line)
        if m:
            para = f"{art}/para_{m.group(1)}{m.group(2) or ''}"
            keys.append(para)
            continue
        m = NE_LET.match(line)
        if m:
            keys.append(f"{para or art}/let_{m.group(1)}")
        elif bold or line.startswith("#") or re.match(r"^(CHAPITRE|TITRE|Section)\b", line):
            para = None
    return keys


NEH_ART = re.compile(r"^(Article premier|Art\.?\s*(\d+)\s*(bis|ter|quater|quinquies|sexies|[a-z](?![a-zà-ÿ]))?"  # "Art 40" (no period) occurs in the official text
                     r"(?:\s*(?:à|et|[–−-])\s*(?:Art\.\s*)?(\d+)\s*[a-z]*)?)")  # "Art. 24 à Art. 28", "Art. 5 et Art. 6"
NEH_LET = re.compile(r"^([a-z]|\d{1,2})[).]\s")


def ne_html_keys(t):
    """Official Neuchâtel HTML (rsn.ne.ch, Word export): article headings in bold or anchored
    LVMPART_n ("<b>Art.</b> <b>3</b>" may be split), paragraph numbers as <sup>, list items "a) ..."
    in any paragraph class (xRetrait*, MsoNormal); the footnote list at the end is left out."""
    import html as H
    keys, art, para = [], None, None
    t = t.split("mso-element:footnote-list")[0]  # the footnotes at the end of the page
    for cls, inner in re.findall(r"<p\s+class=\"?([A-Za-z0-9]+)\"?[^>]*>(.*?)</p>", t, re.S):
        inner = re.sub(r"<a\s+href=\"#_ftn\d+\".*?</a>", "", inner, flags=re.S)  # footnote calls
        inner = re.sub(r"<sup[^>]*>(.*?)</sup>", lambda m: (lambda d: " \x01" + d + " " if re.fullmatch(r"\d{1,2}[a-z]*", d) else m.group(0))(
            re.sub(r"<[^>]+>|&nbsp;|\s", "", m.group(1))), inner, flags=re.S)  # paragraph numbers, also "<sup><span>2</span></sup>"
        # a paragraph number set as raised small text instead of <sup>
        inner = re.sub(r"<span[^>]*(?:top:-\d|font-size:[67](?:\.\d)?pt)[^>]*>\s*(\d{1,2}[a-z]?)\s*</span>",
                       lambda m: " \x01" + m.group(1) + " ", inner)
        # tags join without a space ("<i>b</i>)"), except a line break or the end of a bold run
        # ("<b>Art. 21</b><b>1</b>" is article 21, paragraph 1)
        text = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br[^>]*>|</b>", " ", inner)))).strip()
        text = re.sub(r"^Art\s+\.", "Art.", text)  # "<b>Art</b><b>. 4</b>"
        if not text:
            continue
        if "Citation" in cls:
            continue  # text quoted by an amending provision: another act's articles and lists
        if cls.startswith(("xTitre", "xNom", "xMarginale", "xSection", "xChapitre", "xEdition", "xDateAdoption")):
            para = None  # headings, side headings ("b) procédure"), title block
            continue
        bold = re.match(r"\s*(?:<a[^>]*>\s*)?<b\b", inner) or 'name="LVMPART_' in inner
        m = NEH_ART.match(text) if bold else None
        if m:
            art = "art_1" if m.group(1) == "Article premier" else (
                "art_" + m.group(2) + (m.group(3) or "") + (("-" + m.group(4)) if m.group(4) else ""))
            keys.append(art)
            para = None
            text = text[m.end():].strip()
        if art is None:
            continue
        for n in re.findall(r"\x01(\d{1,2}[a-z]*)", text if text.startswith("\x01") else ""):
            para = f"{art}/para_{n}"
            keys.append(para)
            break
        if not text.startswith("\x01"):
            mm = NEH_LET.match(text.strip())
            if mm:
                keys.append(f"{para or art}/let_{mm.group(1)}")
    return keys


TI_ART = re.compile(r"^Art\.\s*(\d+)\s*(bis|ter|quater|quinquies|sexies|septies|octies|[a-z])?\s*(?:[–−-]\s*(\d+)\s*[a-z]*)?\s*$")
TI_LET = re.compile(r"^([a-z]|\d{1,2})\)\s*")


def ti_keys(t):
    """Official Ticino HTML (Word export) -> keys in document order, as portal_check.parse_xhtml."""
    import html as H
    keys, art, para = [], None, None
    for p in re.findall(r"<p\b[^>]*>(.*?)</p>", t, re.S):
        spans = []
        for st, x in re.findall(r'<span style="([^"]*)">(.*?)</span>', p, re.S):
            x = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", x))).strip()
            if x and not re.fullmatch(r"\[\d+\]", x):  # footnote call markers
                spans.append(("bold" in st, "vertical-align" in st, x))
        if not spans:
            continue
        # the bold heading can be split over several spans ("Art. " + "16"): join leading bold spans
        k = 0
        while k < len(spans) and spans[k][0] and not spans[k][1]:
            k += 1
        if k > 1:
            spans = [(True, False, " ".join(x for _, _, x in spans[:k]))] + spans[k:]
        bold, sup, x = spans[0]
        rest = spans
        if bold and TI_ART.match(x):
            m = TI_ART.match(x)
            art = "art_" + m.group(1) + (m.group(2) or "") + (("-" + m.group(3)) if m.group(3) else "")
            keys.append(art)
            para = None
            rest = spans[1:]
        if art is None:
            continue
        if rest and rest[0][1] and re.fullmatch(r"\d+[a-z]*", rest[0][2]):
            para = f"{art}/para_{rest[0][2]}"
            keys.append(para)
            continue
        if rest and not rest[0][1]:
            m = TI_LET.match(rest[0][2])
            if m:
                keys.append(f"{para or art}/let_{m.group(1)}")
    return keys


def acts_in_force(ct, lang):
    out = []
    d = ARFA / ct / lang
    for p in sorted(d.rglob("*.md")):
        head = p.read_text(encoding="utf-8", errors="replace")[:3000]
        if re.search(r"^is_active: false", head, re.M):
            continue
        m = re.search(r"^systematic_number: '?([^'\n]+)'?", head, re.M)
        out.append(m.group(1).strip() if m else p.stem)
    return sorted(set(out))


def raw_path(ct, lang, number):
    return OFF / "raw" / ct / lang / (re.sub(r"[^A-Za-z0-9._-]", "_", number) + ".json")


def fetch_host(ct, numbers, host, lang):
    last = 0.0
    for nr in numbers:
        p = raw_path(ct, lang, nr)
        if p.exists():
            continue
        wait = 1.05 - (time.time() - last)
        if wait > 0:
            time.sleep(wait)
        url = f"{host}/api/{lang}/texts_of_law/{urllib.parse.quote(nr)}"
        last = time.time()
        status = "ok"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(p)
        except Exception as e:  # noqa: BLE001 - logged, not retried
            status = f"error {e}"
        with _log_lock, open(OFF / "reqlog.txt", "a") as f:
            f.write(f"{int(last)} GET {url} {status}\n")


def cmd_fetch(args):
    OFF.mkdir(parents=True, exist_ok=True)
    threads = []
    for ct in args.canton:
        if ct == "vd":
            th = threading.Thread(target=vd_fetch)
            th.start()
            threads.append(th)
            continue
        if ct == "ge":
            th = threading.Thread(target=ge_fetch)
            th.start()
            threads.append(th)
            continue
        if ct == "ne":
            th = threading.Thread(target=ne_fetch)
            th.start()
            threads.append(th)
            continue
        if ct == "ti":
            th = threading.Thread(target=ti_fetch)
            th.start()
            threads.append(th)
            continue
        host, lang = LEXWORK[ct]
        nums = acts_in_force(ct, lang)
        print(ct, host, len(nums), "acts", flush=True)
        th = threading.Thread(target=fetch_host, args=(ct, nums, host, lang))
        th.start()
        threads.append(th)
    for th in threads:
        th.join()


INT = re.compile(r"^(\d+)([a-z]*)$")
RANGE = re.compile(r"^(\d+)[a-z]*[–−-](\d+)[a-z]*$")


def sequences_from_keys(keys, lang="de"):
    """keys: official keys in document order (portal_check.parse_xhtml) -> (arts, paras, lets)."""
    arts, present = [], set()
    paras = defaultdict(list)
    lets = defaultdict(list)
    order = []
    for k in keys:
        parts = k.split("/")
        top = parts[0][4:] if parts[0].startswith("art_") else None
        if top is None:
            continue
        if len(parts) == 1:
            m = RANGE.match(top)
            if m:
                a, b = int(m.group(1)), int(m.group(2))
                present.update(range(a, b + 1))
                for x in (a, b):
                    if not arts or arts[-1] != x:
                        arts.append(x)
                continue
            m = INT.match(top)
            if m:
                x = int(m.group(1))
                present.add(x)
                if not arts or arts[-1] != x:
                    arts.append(x)
        elif len(parts) == 2 and parts[1].startswith("para_"):
            v = parts[1][5:]
            m = RANGE.match(v)
            if m:
                paras[parts[0]].extend(range(int(m.group(1)), int(m.group(2)) + 1))
            elif v.isdigit():
                paras[parts[0]].append(int(v))
        elif parts[-1].startswith("let_") and len(parts) >= 2:
            parent = "/".join(parts[:-1])
            if parent not in order:
                order.append(parent)
            lets[parent].append(parts[-1][4:])
    filled = []
    for i, a in enumerate(arts):
        if i and a > arts[i - 1] + 1:
            filled.extend(x for x in range(arts[i - 1] + 1, a) if x in present)
        filled.append(a)
    para_out = []
    for art, nums in paras.items():
        if not INT.match(art[4:]) or len(nums) < 2:
            continue
        nums = sorted(set(nums))
        para_out.append((art, [x for x in nums if x >= 1]))
    let_out = []
    pos = POS_IT if lang == "it" else POS
    for parent in order:
        labels = lets[parent]
        plain = [x for x in labels if len(x) == 1 and x in pos]
        if (len(plain) >= 2 and plain == sorted(plain, key=pos.index) and plain[0] == "a"
                and len(plain) == len([x for x in labels if x.isalpha()])):
            let_out.append((parent, [pos.index(x) + 1 for x in plain]))
        digits = [int(x) for x in labels if x.isdigit()]
        if len(digits) >= 2 and digits == sorted(digits) and digits[0] == 1:
            let_out.append((parent + "#n", digits))
    return filled, para_out, let_out


def lexwork_keys(tol):
    """The structure keys of a LexWork record's text (`text_of_law`), or None when it has no structured text."""
    x = (tol.get("selected_version") or {}).get("xhtml_tol") or ""
    if not x:
        return None
    # keep dotted article numbers ("Art. 8.1") distinct: portal_check would read them as 81
    x = re.sub(r"(<span class='number'>\s*\d+)\.(\d+)", r"\1_\2", x)
    return list(pc.parse_xhtml(x).keys())


def cmd_read(args):
    out_dir = OFF / "sequences"
    out_dir.mkdir(parents=True, exist_ok=True)
    for ct in args.canton:
        if ct == "ne":
            # the official page (ne_fetch) of each act in force in the snapshot; the rendering was the
            # source while rsn.ne.ch did not answer (tools/ne_portal.py measured its findings)
            acts, skipped = [], defaultdict(int)
            for nr in acts_in_force("ne", "fr"):
                p = OFF / "raw" / "ne" / "fr" / (re.sub(r"[^A-Za-z0-9._-]", "_", nr) + ".htm")
                if not p.exists():
                    skipped["not_fetched"] += 1
                    continue
                keys = ne_html_keys(p.read_bytes().decode("cp1252", errors="replace"))
                if not keys:
                    skipped["no_articles"] += 1
                    continue
                arts, paras, lets = sequences_from_keys(keys)
                acts.append({"number": nr, "version": None, "page": NE_HOST + nr + ".htm",
                             "arts": arts, "paras": paras, "lets": lets})
            doc = {"canton": "NE", "lang": "fr", "reader": "ne-html", "host": "https://rsn.ne.ch",
                   "note": "official HTML (rsn.ne.ch); acts in force as listed in benjamin-arfa/swiss-law",
                   "acts": acts, "skipped": dict(sorted(skipped.items()))}
            (out_dir / "NE_fr.json").write_text(json.dumps(doc, ensure_ascii=False, sort_keys=True) + "\n")
            print("ne", len(acts), "acts read;", dict(skipped))
            continue
        if ct == "vd":
            acts, skipped = [], defaultdict(int)
            for nr, aid, url in vd_list():
                p = OFF / "raw" / "vd" / "fr" / (re.sub(r"[^A-Za-z0-9._-]", "_", nr) + ".html")
                if not p.exists():
                    skipped["not_fetched_or_not_in_force"] += 1
                    continue
                keys = vd_keys(p.read_text(encoding="utf-8", errors="replace"))
                if not keys:
                    skipped["no_articles"] += 1
                    continue
                arts, paras, lets = sequences_from_keys(keys)
                acts.append({"number": nr, "version": None, "page": url, "arts": arts, "paras": paras, "lets": lets})
            doc = {"canton": "VD", "lang": "fr", "reader": "vd-akn", "host": "https://prestations.vd.ch",
                   "acts": acts, "skipped": dict(sorted(skipped.items()))}
            (out_dir / "VD_fr.json").write_text(json.dumps(doc, ensure_ascii=False, sort_keys=True) + "\n")
            print("vd", len(acts), "acts read;", dict(skipped))
            continue
        if ct == "ge":
            acts, skipped = [], defaultdict(int)
            for nr, url in ge_list():
                p = OFF / "raw" / "ge" / "fr" / (re.sub(r"[^A-Za-z0-9._-]", "_", nr) + ".htm")
                if not p.exists():
                    skipped["not_fetched"] += 1
                    continue
                keys = ge_keys(p.read_bytes().decode("cp1252", errors="replace"))
                if not keys:
                    skipped["no_articles"] += 1
                    continue
                arts, paras, lets = sequences_from_keys(keys)
                acts.append({"number": nr, "version": None, "page": url, "arts": arts, "paras": paras, "lets": lets})
            doc = {"canton": "GE", "lang": "fr", "reader": "ge-html", "host": "https://silgeneve.ch",
                   "acts": acts, "skipped": dict(sorted(skipped.items()))}
            (out_dir / "GE_fr.json").write_text(json.dumps(doc, ensure_ascii=False, sort_keys=True) + "\n")
            print("ge", len(acts), "acts read;", dict(skipped))
            continue
        if ct == "ti":
            acts, skipped = [], defaultdict(int)
            for num, nr, title in ti_index():
                p = OFF / "raw" / "ti" / "it" / (re.sub(r"[^A-Za-z0-9._-]", "_", nr) + ".html")
                if not p.exists():
                    skipped["not_fetched"] += 1
                    continue
                keys = ti_keys(p.read_text(encoding="utf-8", errors="replace"))
                if not keys:
                    skipped["no_articles"] += 1
                    continue
                arts, paras, lets = sequences_from_keys(keys, "it")
                acts.append({"number": nr, "version": None, "page": TI_ACT.format(num=num),
                             "arts": arts, "paras": paras, "lets": lets})
            doc = {"canton": "TI", "lang": "it", "reader": "ti-html", "host": TI_HOST,
                   "acts": acts, "skipped": dict(sorted(skipped.items()))}
            (out_dir / "TI_it.json").write_text(json.dumps(doc, ensure_ascii=False, sort_keys=True) + "\n")
            print("ti", len(acts), "acts read;", dict(skipped))
            continue
        host, lang = LEXWORK[ct]
        acts, skipped = [], defaultdict(int)
        for nr in acts_in_force(ct, lang):
            p = raw_path(ct, lang, nr)
            if not p.exists():
                skipped["not_fetched"] += 1
                continue
            try:
                d = json.loads(p.read_bytes())
            except ValueError:
                skipped["not_json"] += 1
                continue
            tol = d.get("text_of_law") or {}
            if tol.get("abrogated"):
                skipped["abrogated_on_portal"] += 1
                continue
            keys = lexwork_keys(tol)
            if keys is None:
                skipped["no_structured_text"] += 1
                continue
            arts, paras, lets = sequences_from_keys(keys)
            acts.append({"number": nr, "version": tol.get("publication_enactment"),
                         "page": f"{host}/app/{lang}/texts_of_law/{nr}",
                         "arts": arts, "paras": paras, "lets": lets})
        doc = {"canton": ct.upper(), "lang": lang, "reader": "lexwork", "host": host,
               "acts": acts, "skipped": dict(sorted(skipped.items()))}
        (out_dir / f"{ct.upper()}_{lang}.json").write_text(json.dumps(doc, ensure_ascii=False, sort_keys=True) + "\n")
        print(ct, len(acts), "acts read;", dict(skipped))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("fetch", "read"):
        s = sub.add_parser(c)
        s.add_argument("--canton", nargs="+", required=True)
    args = ap.parse_args()
    {"fetch": cmd_fetch, "read": cmd_read}[args.cmd](args)


if __name__ == "__main__":
    main()
