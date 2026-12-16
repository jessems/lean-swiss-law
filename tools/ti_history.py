#!/usr/bin/env python3
"""Ticino's acts no longer in force, from archived copies of the official index of acts in force.

    python3 -I tools/ti_history.py fetch    archived copies of the RLeggi "elenco atti" (Internet Archive) -> cache
    python3 -I tools/ti_history.py build    -> results/cantons/ti_history/{index,history,oldnumbers}.csv, summary.json

The official portal (m3.ti.ch, formerly www3.ti.ch) lists the acts in force only; earlier versions of an act are
behind a login and a repealed act's page answers "L'atto normativo cercato non è presente". The index itself was
archived by the Internet Archive many times since 2019. Each archived copy is the official list of acts in force
on the day it was taken. An act listed in an earlier copy and absent from the current index left the collection
between the last copy that lists it (`last_seen`) and the first later copy that does not (`gone_by`): the
repeal date lies in that window. Each copy is dated by its own header ("data ultimo Bollettino ufficiale con
modifiche"), not by the day it was archived; copies of the same state count once. An act whose internal portal id or whose title is still in the current index
under another number was renumbered, not repealed (`renumbered_to`).

Before 2019 the index used another numbering (1.1.1.2) and was published per volume ("libro/id/<n>"); the archive
holds complete sets of the volume pages from 2013 to 2017 (dated by the day they were archived). An act of the
last of them (2017-11-12) is followed into the renumbered index (2018-12-28) by its enactment date and title words
(oldnumbers.csv: old number -> number, when exactly one act matches); one that matches none left the collection
at the renumbering (gone_by = the first copy of the renumbered index). Acts that left the collection before 2013
are not in the archive.

One copy per month and host is taken (the first that the archive returns with status 200 and a full page);
GET only, one request every 2 seconds, every copy cached in .cache/official/raw/ti/wayback/<timestamp>.html.
"""
import csv
import html as H
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import official_reader as O  # noqa: E402

CACHE = O.OFF / "raw" / "ti" / "wayback"
OUT = ROOT / "results" / "cantons" / "ti_history"
UA = O.UA
HOSTS = ["m3.ti.ch", "www3.ti.ch"]
PATH = "/CAN/RLeggi/public/index.php/raccolta-leggi/elenco-atti"
LINK = re.compile(r'href="(?:https?://[^"/]+)?(?:/web/\d+(?:id_)?/https?://[^"/]+)?/CAN/RLeggi/public/index\.php/'
                  r'raccolta-leggi/legge(?:-piatta)?/num/(\d+)"[^>]*>(.*?)</a>', re.S)


def get_retry(url, timeout=300, tries=4):
    for k in range(tries):
        data = get(url, timeout)
        if data:
            return data
        time.sleep(20 * (k + 1))
    return None


def get(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    status = "ok"
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
    except Exception as e:  # noqa: BLE001 - logged
        data, status = None, f"error {e}"
    with open(O.OFF / "reqlog.txt", "a") as f:
        f.write(f"{int(time.time())} GET {url} {status}\n")
    return data


def snapshots():
    """[(timestamp, original url)], one per month and host, full pages only."""
    out = {}
    for host in HOSTS:
        url = (f"http://web.archive.org/cdx/search/cdx?url={host}{PATH}*&output=json&fl=timestamp,original,length"
               f"&filter=statuscode:200&collapse=timestamp:6")
        data = get_retry(url)
        time.sleep(2)
        if not data:
            raise SystemExit(f"CDX query failed for {host}")
        for ts, orig, length in json.loads(data)[1:]:
            if orig.rstrip("/").endswith("elenco-atti") and length.isdigit() and int(length) >= 20000:
                out.setdefault((ts[:6], host), (ts, orig))
    return sorted(out.values())


def volume_pages():
    """[(timestamp, original url)] of the archived volume pages of the index before 2019 ("libro/id/<n>"),
    which list each volume's acts under the old numbering (1.1.1.2)."""
    url = ("http://web.archive.org/cdx/search/cdx?url=www3.ti.ch/CAN/RLeggi/public/index.php/raccolta-leggi/libro/id/*"
           "&output=json&fl=timestamp,original,length&filter=statuscode:200&to=2018")
    data = get_retry(url)
    time.sleep(2)
    if not data:
        raise SystemExit("CDX query failed for the volume pages")
    return sorted((ts, orig) for ts, orig, length in json.loads(data)[1:] if length.isdigit() and int(length) >= 3000)


def cmd_fetch():
    CACHE.mkdir(parents=True, exist_ok=True)
    vols = volume_pages()
    (CACHE / "volumes.json").write_text(json.dumps(vols, indent=1) + "\n")
    print(len(vols), "volume pages", flush=True)
    for ts, orig in vols:
        p = CACHE / f"libro_{ts}_{orig.rstrip('/').rsplit('/', 1)[1]}.html"
        if p.exists():
            continue
        data = get(f"http://web.archive.org/web/{ts}id_/{orig}")
        time.sleep(2)
        if data:
            p.write_bytes(data)
            print(p.name, len(data), flush=True)
    snaps = snapshots()
    (CACHE / "snapshots.json").write_text(json.dumps(snaps, indent=1) + "\n")
    print(len(snaps), "snapshots", flush=True)
    for ts, orig in snaps:
        p = CACHE / f"{ts}.html"
        if p.exists():
            continue
        data = get(f"http://web.archive.org/web/{ts}id_/{orig}")
        time.sleep(2)
        if data:
            p.write_bytes(data)
            print(ts, len(data), flush=True)


def parse(t):
    """[(internal num, systematic number, title)] of one copy of the index."""
    out = []
    for num, txt in LINK.findall(t):
        txt = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", txt))).strip()
        m = re.match(r"(\S+)\s+(.*)", txt)
        if m:
            out.append((num, m.group(1), m.group(2)))
    return out


def bu_date(t):
    """The copy's own date: "data ultimo Bollettino ufficiale con modifiche: 28.12.2018" -> 2018-12-28."""
    m = re.search(r"data ultimo Bollettino ufficiale con modifiche:\s*(\d{1,2})\.(\d{1,2})\.(\d{4})", t)
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else ""


VOL_LINK = re.compile(r'href="[^"]*/raccolta-leggi/legge/(?:numero|vid)/[^"]+"[^>]*>(.*?)</a>', re.S)
TITLE_DATE = re.compile(r"(?:\s[-–]|\bdel(?:l['’])?)\s*(\d{1,2})°?\s+([a-z]+)\s+(\d{4})", re.I)
TYPE_WORDS = {"legge", "regolamento", "decreto", "esecutivo", "legislativo", "conc", "concernente", "della", "delle",
              "dello", "degli", "sulla", "sulle", "sugli", "sullo", "cantonale", "cantonali", "cantone", "ticino",
              "applicazione", "d'applicazione", "risoluzione", "ordinanza", "convenzione", "concordato"}


def parse_volume(t):
    """(volume number, [(old systematic number, title)]) of one archived volume page."""
    m = re.search(r"<title>[^<]*?-\s*(\d+)\s+[^<]*</title>", t)
    acts = []
    for txt in VOL_LINK.findall(t):
        txt = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", txt))).strip()
        m2 = re.match(r"(\d+(?:\.\d+)+)\s*(.*)", txt)  # the old number starts the link text ("1.1.1.2L sui colori ...")
        if m2:
            acts.append((m2.group(1), m2.group(2)))
    return (int(m.group(1)) if m else None), acts


def title_key(title):
    """(enactment date, significant words) of an index title ("L sui colori e sigillo del Cantone - 25 maggio 1803")."""
    import cantonal_dates as D
    ms = list(TITLE_DATE.finditer(title))
    # the enactment date follows a dash ("... - 25 maggio 1803"); a date after "del" is part of the title
    m = next((x for x in ms if x.group(0).lstrip()[0] in "-–"), ms[-1] if ms else None)
    date = None
    if m:
        mon = D.MONTHS_BY_LANG["it"].get(m.group(2).lower())
        if mon:
            date = (int(m.group(3)), mon, int(m.group(1)))
    words = {w for w in re.findall(r"\w{4,}", (title[:m.start()] if m else title).lower())} - TYPE_WORDS
    return date, words


def norm(title):
    return re.sub(r"\W+", " ", title.lower()).strip()


def old_states():
    """[(date, {volume: [(old number, title)]})]: the archived index before 2019, one state per month (the volume
    pages of one month were archived together, mostly on the same day; the date is the earliest page's)."""
    p = CACHE / "volumes.json"
    if not p.exists():
        return []
    by_month = {}
    for ts, orig in json.loads(p.read_text()):
        f = CACHE / f"libro_{ts}_{orig.rstrip('/').rsplit('/', 1)[1]}.html"
        if not f.exists():
            continue
        vol, acts = parse_volume(f.read_text(encoding="utf-8", errors="replace"))
        if vol is None or len(acts) < 5:
            continue
        st = by_month.setdefault(ts[:6], {"date": f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}", "vols": {}})
        st["vols"].setdefault(vol, acts)
    return sorted((st["date"], st["vols"]) for st in by_month.values())


def matcher(titles):
    """title -> function(title) -> [numbers of `titles` with the same enactment date and a shared significant word]."""
    by_date, keyed = {}, []
    for nr, t in titles:
        d, w = title_key(t)
        keyed.append((nr, d, w))
        if d:
            by_date.setdefault(d, []).append((nr, w))

    def find(title):
        d, w = title_key(title)
        cands = by_date.get(d, []) if d else []
        out = {nr for nr, w2 in cands if (w & w2) or (not w and not w2)}
        if not out and w:
            # no date, or a date written differently: (nearly) the same significant words
            def close(d2, w2):
                if not w2:
                    return False
                j = len(w & w2) / len(w | w2)
                if d is None or d2 is None:
                    return j >= (1.0 if len(w) < 3 else 0.6)
                return d2[0] == d[0] and j >= 0.75  # same year, a day or month written differently
            out = {nr for nr, d2, w2 in keyed if close(d2, w2)}
        return sorted(out)
    return find


def old_rows(old, first_new, current, dates_new):
    """Acts of the old numbering that left the collection before the renumbered index (or before 2019)."""
    if not old:
        return [], {}
    all_vols = sorted(set().union(*(set(v) for _, v in old)))
    in_new = matcher([(nr, t) for _, nr, t in first_new])
    in_cur = matcher([(nr, t) for _, nr, t in current])
    seen = {}
    for d, vols in old:
        for vol, acts in vols.items():
            for nr, title in acts:
                s = seen.setdefault(nr, {"first": d, "last": d, "title": title, "vol": vol})
                s["last"], s["title"] = d, title
    rows, aliases = [], []
    for nr, s in sorted(seen.items()):
        later = [d for d, vols in old if d > s["last"] and s["vol"] in vols]
        if later:
            gone_by = later[0]
        else:
            succ = in_new(s["title"])
            if succ:  # still listed in the first copy of the renumbered index: followed there
                if len(succ) == 1:
                    aliases.append({"old_number": nr, "number": succ[0], "title": s["title"], "last_seen_old": s["last"]})
                continue
            gone_by = dates_new[0]
        rows.append({"number": nr, "title": s["title"], "first_seen": s["first"], "last_seen": s["last"], "gone_by": gone_by,
                     "portal_ids": "", "renumbered_to": " ".join(in_cur(s["title"])),
                     "evidence": "old numbering: archived volume page of " + s["last"]})
    summ = {"states": [{"date": d, "volumes": sorted(v), "acts": sum(len(a) for a in v.values())} for d, v in old],
            "volumes": all_vols, "acts_ever_listed": len(seen),
            "followed_into_renumbered_index": len(seen) - len(rows)}
    summ["aliases"] = len(aliases)
    summ["ambiguous_successor"] = summ["followed_into_renumbered_index"] - len(aliases)
    return rows, summ, aliases


def cmd_build():
    snaps = json.loads((CACHE / "snapshots.json").read_text())
    current = O.ti_index()
    global CURRENT
    CURRENT = bu_date((O.OFF / "raw" / "ti" / "index.html").read_text(encoding="utf-8", errors="replace"))
    cur_nr = {nr for _, nr, _ in current}
    cur_num = {num: nr for num, nr, _ in current}
    cur_title = {norm(t): nr for _, nr, t in current}
    copies = []
    for ts, orig in snaps:
        p = CACHE / f"{ts}.html"
        if not p.exists():
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        acts = parse(t)
        if len(acts) < 300 or not bu_date(t):  # an error page or a partial copy
            continue
        copies.append((bu_date(t), ts, orig, acts))
    # the same state of the index archived twice counts once (same Bollettino date)
    copies = sorted({c[0]: c for c in sorted(copies)}.values())
    dates = [d for d, _, _, _ in copies]
    seen = {}  # number -> {first, last, titles, nums}
    for d, ts, orig, acts in copies:
        for num, nr, title in acts:
            s = seen.setdefault(nr, {"first": d, "last": d, "title": title, "nums": set(), "url": orig})
            s["last"] = d
            s["ts"] = ts
            s["title"] = title
            s["nums"].add(num)
    rows = []
    for nr, s in sorted(seen.items()):
        if nr in cur_nr:
            continue
        later = [d for d in dates if d > s["last"]]
        ren = sorted({cur_num[n] for n in s["nums"] if n in cur_num} | ({cur_title[norm(s["title"])]} if norm(s["title"]) in cur_title else set()))
        rows.append({"number": nr, "title": s["title"], "first_seen": s["first"], "last_seen": s["last"],
                     "gone_by": later[0] if later else CURRENT, "portal_ids": " ".join(sorted(s["nums"], key=int)),
                     "renumbered_to": " ".join(ren),
                     "evidence": f"https://web.archive.org/web/{s['ts']}/{s['url']}"})
    orows, osumm, aliases = old_rows(old_states(), copies[0][3], current, dates)
    for r in rows:
        r["era"] = "RL numbering (2019-)"
    for r in orows:
        r["era"] = "old numbering (-2018)"
    rows = orows + rows
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "history.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["number"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    with open(OUT / "oldnumbers.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["old_number", "number", "title", "last_seen_old"], lineterminator="\n")
        w.writeheader()
        w.writerows(aliases)
    summ = {"copies": len(copies), "first_copy": dates[0] if dates else "", "last_copy": dates[-1] if dates else "",
            "current_index": CURRENT,
            "acts_ever_listed": len(seen), "in_current_index": len(cur_nr), "no_longer_listed": len(rows),
            "renumbered": sum(bool(r["renumbered_to"]) for r in rows),
            "left_the_collection": sum(not r["renumbered_to"] for r in rows),
            "left_at_renumbering": sum(not r["renumbered_to"] and r["gone_by"] == dates[0] for r in rows),
            "old_numbering": {k: v for k, v in osumm.items() if k != "states"},
            "per_copy": [{"bollettino": d, "archived": ts, "acts": len(a)} for d, ts, _, a in copies],
            "per_old_state": osumm.get("states", [])}
    (OUT / "summary.json").write_text(json.dumps(summ, indent=1) + "\n")
    with open(OUT / "index.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["number", "portal_id", "title", "page", "bollettino"])
        for num, nr, title in current:
            w.writerow([nr, num, title, O.TI_ACT.format(num=num), CURRENT])
    print(json.dumps({k: v for k, v in summ.items() if k != "per_copy"}, indent=1))


if __name__ == "__main__":
    {"fetch": cmd_fetch, "build": cmd_build}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__))()
