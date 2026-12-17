#!/usr/bin/env python3
"""LexFind (lexfind.ch): one index of the legislation of all 26 cantons, with status and PDF copies.

    python3 -I tools/lexfind.py index [CT ...]            act list per canton -> results/cantons/lexfind/<CT>.csv
    python3 -I tools/lexfind.py versions CT [--inactive] [--number N ...]
                                                           version history per act (cached JSON)
    python3 -I tools/lexfind.py pdf CT [--active] [--number N ...]
                                                           LexFind's copy of the current PDF -> .cache/lexfind/pdf/
    python3 -I tools/lexfind.py status CT ...                 status table from LexFind -> results/cantons/status/<CT>.csv
    python3 -I tools/lexfind.py agreement                  LexFind status vs the official registers
                                                           -> results/cantons/lexfind/agreement.json

Why: three cantons have no structured official text we can read (Zurich and Jura publish PDF only;
Schwyz's website asks crawlers to stay away, so sz.ch is never requested), and Neuchâtel has no
register of repealed acts we may read (rsn.ne.ch allows /DATA/ only). LexFind, run by the Institut
du Fédéralisme (University of Fribourg) with the cantons, indexes every canton's systematic
collection: for each act its number, title, whether a version is in force (`is_active`), every
version with the dates it was in force, and a copy of each version's PDF served from lexfind.ch.

It is a second source, not the canton's register, so `agreement` measures it against the official
registers we already read (results/cantons/status/<CT>.csv: LexWork indexes, Ticino's index, the
Geneva and Vaud portals): how often LexFind's in-force flag matches the official status. A status
taken from LexFind is labelled `lexfind` wherever it is used.

API (the JSON behind www.lexfind.ch/fe, read from its own front-end code; robots.txt allows all):
  /api/fe/de/entities                                   the 26 cantons, the Confederation, Intlex
  /api/fe/de/entities/<id>/systematics                  the systematic tree; with
      ?active_only=false&tols_for_systematics[]=<node>…  the acts under the given nodes
  /api/fe/de/texts-of-law/<id>/with-version-groups      one act: its PDF links per language and its
                                                        versions (version_active_since,
                                                        version_inactive_since, is_active)
  /tol/<id>/<lang>                                      the current version's PDF (LexFind's copy;
                                                        `original_url` names the canton's file)

Requests: GET only, generic User-Agent, robots.txt read first, at most 1 request per second, every
request logged in .cache/official/reqlog.txt, every response cached under .cache/lexfind/ (never
fetched twice; delete a file to refresh it). Outputs are deterministic.
"""
import argparse
import csv
import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import urllib.robotparser
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = "https://www.lexfind.ch"
CACHE = ROOT / ".cache" / "lexfind"
REQLOG = ROOT / ".cache" / "official" / "reqlog.txt"
OUT = ROOT / "results" / "cantons" / "lexfind"
STATUS = ROOT / "results" / "cantons" / "status"
UA = "lean-swiss-law research client (max 1 req/s)"
CANTONS = ["ZH", "BE", "LU", "UR", "SZ", "OW", "NW", "GL", "ZG", "FR", "SO", "BS", "BL", "SH", "AR", "AI",
           "SG", "GR", "AG", "TG", "TI", "VD", "VS", "NE", "GE", "JU"]
COLS = ["number", "lexfind_id", "title", "is_active", "category_id", "languages"]
NODE_BATCH = 120          # systematic nodes per index request (keeps the URL short)
_last = [0.0]
_robots = []


def allowed(url):
    if not _robots:
        p = CACHE / "robots.txt"
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(_get(HOST + "/robots.txt") or b"")
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(p.read_text(errors="replace").splitlines())
        _robots.append(rp)
    return _robots[0].can_fetch(UA, url)


def _get(url, accept="*/*"):
    wait = 1.05 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    status, data = "ok", None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
        with urllib.request.urlopen(req, timeout=90) as r:
            data = r.read()
    except Exception as e:  # noqa: BLE001 - logged; the caller decides
        status = f"error {e}"
    REQLOG.parent.mkdir(parents=True, exist_ok=True)
    with open(REQLOG, "a") as f:
        f.write(f"{int(_last[0])} GET {url} {status}\n")
    return data


def cached(path, url, accept="application/json"):
    """The response for `url`, from `path` if cached, else fetched (and cached when it succeeds)."""
    if path.exists():
        return path.read_bytes()
    if not allowed(url):
        raise SystemExit(f"robots.txt disallows {url}")
    data = _get(url, accept)
    if data is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)
    return data


def entities():
    data = cached(CACHE / "entities.json", f"{HOST}/api/fe/de/entities")
    return {e["abbreviation"]: e["id"] for e in json.loads(data)}


def safe(number):
    return re.sub(r"[^A-Za-z0-9._-]", "_", number)


# ---------------------------------------------------------------------------------------------- index

def index_canton(ct):
    eid = entities()[ct]
    tree = json.loads(cached(CACHE / "systematics" / f"{ct}.json", f"{HOST}/api/fe/de/entities/{eid}/systematics"))
    nodes = sorted(int(k) for k in tree if k)
    tols = {}
    for i in range(0, len(nodes), NODE_BATCH):
        batch = nodes[i:i + NODE_BATCH]
        q = "&".join(f"tols_for_systematics[]={n}" for n in batch)
        url = f"{HOST}/api/fe/de/entities/{eid}/systematics?active_only=false&{q}"
        part = json.loads(cached(CACHE / "systematics" / f"{ct}.tols.{i // NODE_BATCH}.json", url))
        for v in part.values():
            for t in v.get("tols") or []:
                tols[t["id"]] = t
    rows = []
    for t in tols.values():
        rows.append({"number": (t.get("systematic_number") or "").strip(), "lexfind_id": t["id"],
                     "title": re.sub(r"\s+", " ", t.get("title") or "").strip(),
                     "is_active": "true" if t.get("is_active") else "false",
                     "category_id": t.get("category_id") or "", "languages": ""})
    rows.sort(key=lambda r: (r["number"], int(r["lexfind_id"])))
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"{ct}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    c = Counter(r["is_active"] for r in rows)
    print(ct, len(rows), "acts;", c["true"], "with a version in force,", c["false"], "without", flush=True)
    return rows


def load_index(ct):
    p = OUT / f"{ct}.csv"
    if not p.exists():
        return index_canton(ct)
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def cmd_index(args):
    for ct in args.canton or CANTONS:
        index_canton(ct.upper())


# ------------------------------------------------------------------------------------------- versions

def versions(lexfind_id):
    """The act record with its version groups (cached)."""
    url = f"{HOST}/api/fe/de/texts-of-law/{lexfind_id}/with-version-groups"
    data = cached(CACHE / "tol" / f"{lexfind_id}.json", url)
    return json.loads(data) if data else None


def dmy(s):
    m = re.fullmatch(r"(\d\d)\.(\d\d)\.(\d{4})", s or "")
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else ""


def summary(rec):
    """Status facts of one act record: in force, the date its last version stopped being in force,
    the current version's start date, and its PDF links per language."""
    vs = [v for fam in rec.get("families") or [] for grp in fam for v in grp]
    current = [v for v in vs if v.get("is_active")]
    ends = sorted(dmy(v.get("version_inactive_since")) for v in vs if v.get("version_inactive_since"))
    return {"in_force": bool(rec.get("is_active")),
            "inactive_since": "" if rec.get("is_active") else (ends[-1] if ends else ""),
            "current_since": max((dmy(v.get("version_active_since")) for v in current), default=""),
            "pdf": {u["language"]: u for u in rec.get("dta_urls") or []}}


def select(rows, args, field=None):
    nums = set(args.number or [])
    out = [r for r in rows if (not nums or r["number"] in nums)]
    if field == "inactive":
        out = [r for r in out if r["is_active"] == "false"]
    if field == "active":
        out = [r for r in out if r["is_active"] == "true"]
    return out


def cmd_versions(args):
    ct = args.canton.upper()
    rows = select(load_index(ct), args, "inactive" if args.inactive else None)
    print(ct, len(rows), "acts", flush=True)
    for r in rows:
        versions(r["lexfind_id"])


# ------------------------------------------------------------------------------------------------ pdf

def pdf_path(ct, lang, number):
    return CACHE / "pdf" / ct.lower() / lang / (safe(number) + ".pdf")


def fetch_pdf(ct, row, langs=None):
    """LexFind's copy of the act's current PDF in each language it has (or in `langs`).
    Returns [(lang, path, original_url)]."""
    rec = versions(row["lexfind_id"])
    if not rec:
        return []
    out = []
    for lang, u in sorted(summary(rec)["pdf"].items()):
        if langs and lang not in langs:
            continue
        p = pdf_path(ct, lang, row["number"])
        data = cached(p, HOST + u["url"], "application/pdf")
        if data and data.startswith(b"%PDF"):
            out.append((lang, p, u.get("original_url") or ""))
        elif p.exists():
            p.unlink()
    return out


def cmd_pdf(args):
    ct = args.canton.upper()
    rows = select(load_index(ct), args, "active" if args.active else None)
    log = OUT / f"{ct}_pdf.csv"
    seen = {}
    if log.exists():
        with open(log, encoding="utf-8") as f:
            seen = {(r["number"], r["lang"]): r for r in csv.DictReader(f)}
    print(ct, len(rows), "acts", flush=True)
    for r in rows:
        for lang, p, original in fetch_pdf(ct, r, args.lang):
            data = p.read_bytes()
            seen[r["number"], lang] = {"number": r["number"], "lang": lang, "lexfind_id": r["lexfind_id"],
                                       "url": f"{HOST}/tol/{r['lexfind_id']}/{lang}", "original_url": original,
                                       "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    with open(log, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["number", "lang", "lexfind_id", "url", "original_url", "bytes", "sha256"],
                           lineterminator="\n")
        w.writeheader()
        w.writerows(v for _, v in sorted(seen.items()))


# --------------------------------------------------------------------------------------------- status

STATUS_COLS = ["number", "official_status", "abrogation_date", "source", "page", "rendering_flag",
               "rendering_repealed_date", "title", "note"]


def cmd_status(args):
    """Status table of a canton without a readable register of its own, from LexFind:
    results/cantons/status/<CT>.csv with source `lexfind`. An act is in force when LexFind lists a
    version in force; otherwise abrogated, with the date its last version stopped being in force
    when the version history is cached (`versions CT --inactive`). Several LexFind entries with one
    number (a renumbered or re-enacted act) count as in force when any of them is."""
    for ct in [c.upper() for c in args.canton]:
        if (STATUS / f"{ct}.csv").exists() and not args.force:
            with open(STATUS / f"{ct}.csv", encoding="utf-8") as f:
                src = {r["source"] for r in csv.DictReader(f)}
            if src != {"lexfind"}:
                raise SystemExit(f"{ct}: results/cantons/status/{ct}.csv comes from {src}; not replaced (--force)")
        groups = defaultdict(list)
        for r in load_index(ct):
            if r["number"]:
                groups[norm(r["number"])].append(r)
        rows = []
        for n, rs in sorted(groups.items()):
            active = [r for r in rs if r["is_active"] == "true"]
            pick = active[0] if active else max(rs, key=lambda r: int(r["lexfind_id"]))
            date, note = "", f"LexFind {'lists a version in force' if active else 'lists no version in force'}"
            if not active:
                p = CACHE / "tol" / f"{pick['lexfind_id']}.json"
                if p.exists():
                    date = summary(json.loads(p.read_bytes()))["inactive_since"]
                    note += f"; last version in force until {date}" if date else "; no end date given"
            rows.append({"number": n, "official_status": "in_force" if active else "abrogated", "abrogation_date": date,
                         "source": "lexfind", "page": f"{HOST}/fe/de/tol/{pick['lexfind_id']}",
                         "rendering_flag": "", "rendering_repealed_date": "", "title": pick["title"], "note": note})
        STATUS.mkdir(parents=True, exist_ok=True)
        with open(STATUS / f"{ct}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, STATUS_COLS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        c = Counter(r["official_status"] for r in rows)
        print(ct, dict(c), sum(1 for r in rows if r["abrogation_date"]), "with a date")


# ------------------------------------------------------------------------------------------ agreement

def norm(number):
    return re.sub(r"\s+", " ", number).strip()


def cmd_agreement(args):
    """LexFind's in-force flag against each official register: per canton, the acts both list and
    how often they agree, with the disagreements listed."""
    out = {"note": "official status (results/cantons/status/<CT>.csv) vs LexFind is_active, for the acts both list",
           "cantons": {}}
    for p in sorted(STATUS.glob("*.csv")):
        ct = p.stem
        with open(p, encoding="utf-8") as f:
            official = {norm(r["number"]): r for r in csv.DictReader(f)}
        if {r["source"] for r in official.values()} <= {"lexfind"}:
            continue  # a table built from LexFind itself
        lf = defaultdict(list)
        for r in load_index(ct):
            lf[norm(r["number"])].append(r)
        both = sorted(set(official) & set(lf))
        c, diffs = Counter(), []
        for n in both:
            o = official[n]["official_status"]
            if o not in ("in_force", "abrogated"):
                c[f"official_{o}"] += 1
                continue
            active = any(r["is_active"] == "true" for r in lf[n])
            agree = (o == "in_force") == active
            c["agree" if agree else "disagree"] += 1
            c[f"{o}/{'active' if active else 'inactive'}"] += 1
            if not agree:
                diffs.append({"number": n, "official": o, "lexfind_active": active,
                              "source": official[n]["source"], "note": official[n].get("note", "")})
        judged = c["agree"] + c["disagree"]
        out["cantons"][ct] = {"official": len(official), "lexfind": len(lf), "both": len(both),
                              "only_official": len(set(official) - set(lf)),
                              "only_lexfind": len(set(lf) - set(official)),
                              "counts": dict(sorted(c.items())),
                              "agreement": round(c["agree"] / judged, 4) if judged else None,
                              "disagreements": diffs}
    tot = Counter()
    for v in out["cantons"].values():
        tot.update({k: n for k, n in v["counts"].items() if "/" in k or k in ("agree", "disagree")})
    judged = tot["agree"] + tot["disagree"]
    out["total"] = dict(sorted(tot.items()))
    out["total"]["agreement"] = round(tot["agree"] / judged, 4) if judged else None
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "agreement.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    for ct, v in out["cantons"].items():
        print(ct, v["both"], "in both;", v["counts"], "agreement", v["agreement"])
    print("total", out["total"])


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("index")
    s.add_argument("canton", nargs="*")
    s = sub.add_parser("versions")
    s.add_argument("canton")
    s.add_argument("--inactive", action="store_true")
    s.add_argument("--number", nargs="+")
    s = sub.add_parser("pdf")
    s.add_argument("canton")
    s.add_argument("--active", action="store_true")
    s.add_argument("--number", nargs="+")
    s.add_argument("--lang", nargs="+")
    s = sub.add_parser("status")
    s.add_argument("canton", nargs="+")
    s.add_argument("--force", action="store_true")
    sub.add_parser("agreement")
    args = ap.parse_args()
    {"index": cmd_index, "versions": cmd_versions, "pdf": cmd_pdf, "status": cmd_status, "agreement": cmd_agreement}[args.cmd](args)


if __name__ == "__main__":
    main()
