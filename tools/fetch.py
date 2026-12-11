#!/usr/bin/env python3
"""Crawl Fedlex: build the act index (SPARQL) and download AKN XML for de/fr/it.

Resumable and idempotent. Cache under .cache/. Rate limit 2 req/s, backoff on 429/5xx.
Only HTTP GET to fedlex.data.admin.ch.

  python3 tools/fetch.py index      # SPARQL -> .cache/index/*.csv, data/plan.json
  python3 tools/fetch.py files      # download planned files (pilot acts first)
  python3 tools/fetch.py all
"""
import csv, hashlib, io, json, os, re, shutil, sys, time, urllib.parse, urllib.request, urllib.error
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".cache")
UA = "lean-swiss-law research client (max 2 req/s)"
EP = "https://fedlex.data.admin.ch/sparqlendpoint"
SNAPSHOT = open(os.path.join(ROOT, "SNAPSHOT")).read().strip()
LANGS = {"de": "DEU", "fr": "FRA", "it": "ITA"}
PILOT = ["101", "172.021", "220"]
MIN_FREE = 20 * 1024**3
_last = [0.0]

def log_err(msg):
    os.makedirs(os.path.join(CACHE, "logs"), exist_ok=True)
    with open(os.path.join(CACHE, "logs", "fetch_errors.log"), "a") as f:
        f.write(time.strftime("%Y-%m-%dT%H:%M:%S") + " " + msg[:300] + "\n")

def get(url, accept=None, tries=6):
    assert urllib.parse.urlparse(url).hostname == "fedlex.data.admin.ch", url
    delay = 2.0
    for i in range(tries):
        wait = 0.5 - (time.time() - _last[0])
        if wait > 0: time.sleep(wait)
        _last[0] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA, **({"Accept": accept} if accept else {})})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                ra = e.headers.get("Retry-After")
                time.sleep(float(ra) if ra and ra.isdigit() else delay); delay = min(delay * 2, 120); continue
            log_err(f"HTTP {e.code} {url}"); return None
        except Exception as e:
            time.sleep(delay); delay = min(delay * 2, 120)
    log_err(f"GAVEUP {url}"); return None

def sparql(q):
    body = get(EP + "?" + urllib.parse.urlencode({"query": q}), accept="text/csv")
    if body is None: raise SystemExit("sparql failed")
    return list(csv.DictReader(io.StringIO(body.decode("utf-8"))))

def atomic_write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".part"
    with open(tmp, "wb") as f: f.write(data)
    os.replace(tmp, path)

PFX = "PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>\nPREFIX xsd: <http://www.w3.org/2001/XMLSchema#>\n"

def build_index():
    d = os.path.join(CACHE, "index"); os.makedirs(d, exist_ok=True)
    absf = os.path.join(d, "abstracts.csv")
    if not os.path.exists(absf):
        rows = sparql(PFX + """SELECT ?abs ?sr ?status ?eif ?title WHERE {
  ?abs a jolux:ConsolidationAbstract ; jolux:historicalLegalId ?sr .
  OPTIONAL { ?abs jolux:inForceStatus ?status }
  OPTIONAL { ?abs jolux:dateEntryInForce ?eif } }""")
        buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n")
        w.writerow(["abs", "sr", "status", "eif"])
        for r in sorted({(r["abs"], r["sr"], r["status"], r["eif"]) for r in rows}): w.writerow(r)
        atomic_write(absf, buf.getvalue().encode())
    rows = list(csv.DictReader(open(absf)))
    inforce = sorted({r["abs"] for r in rows if r["status"].endswith("enforcement-status/0")})
    sr_of = {}
    for r in rows: sr_of.setdefault(r["abs"], r["sr"])
    acts = [a for a in inforce if not sr_of[a].startswith("0") and re.match(r"^[1-9]", sr_of[a])]
    # abstracts without an SR number: not in the corpus, but valid footnote-link targets
    nosrf = os.path.join(d, "abstracts_nosr.csv")
    if not os.path.exists(nosrf):
        rows2 = sparql(PFX + """SELECT ?abs ?status WHERE { ?abs a jolux:ConsolidationAbstract .
  OPTIONAL { ?abs jolux:inForceStatus ?status } FILTER NOT EXISTS { ?abs jolux:historicalLegalId ?x } }""")
        buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); w.writerow(["abs", "status"])
        for r in sorted({(r["abs"], r["status"]) for r in rows2}): w.writerow(r)
        atomic_write(nosrf, buf.getvalue().encode())
    # consolidations with XML files in de/fr/it, applicable on or before SNAPSHOT
    consf = os.path.join(d, "consolidations.csv")
    if not os.path.exists(consf):
        out = []
        for i in range(0, len(acts), 40):
            chunk = acts[i:i+40]
            vals = " ".join(f"<{a}>" for a in chunk)
            q = PFX + f"""SELECT ?abs ?cons ?appl ?end ?lang ?file WHERE {{
  VALUES ?abs {{ {vals} }}
  ?cons jolux:isMemberOf ?abs ; jolux:dateApplicability ?appl .
  OPTIONAL {{ ?cons jolux:dateEndApplicability ?end }}
  FILTER(?appl <= "{SNAPSHOT}"^^xsd:date)
  ?cons jolux:isRealizedBy ?expr . ?expr jolux:language ?lang .
  FILTER(?lang IN (<http://publications.europa.eu/resource/authority/language/DEU>, <http://publications.europa.eu/resource/authority/language/FRA>, <http://publications.europa.eu/resource/authority/language/ITA>))
  ?expr jolux:isEmbodiedBy ?man . ?man jolux:isExemplifiedBy ?file .
  FILTER(CONTAINS(STR(?file), "/xml/"))
}}"""
            out += sparql(q)
            print(f"index chunk {i//40+1}/{(len(acts)+39)//40}: {len(out)} rows", flush=True)
        buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n")
        w.writerow(["abs", "cons", "appl", "end", "lang", "file"])
        for r in sorted({(r["abs"], r["cons"], r["appl"], r["end"], r["lang"][-3:], r["file"]) for r in out}): w.writerow(r)
        atomic_write(consf, buf.getvalue().encode())
    # all consolidations (any date) per act, to know the version in force at SNAPSHOT
    allf = os.path.join(d, "all_consolidations.csv")
    if not os.path.exists(allf):
        out = []
        for i in range(0, len(acts), 60):
            vals = " ".join(f"<{a}>" for a in acts[i:i+60])
            out += sparql(PFX + f"""SELECT ?abs ?cons ?appl WHERE {{ VALUES ?abs {{ {vals} }}
  ?cons jolux:isMemberOf ?abs ; jolux:dateApplicability ?appl . FILTER(?appl <= "{SNAPSHOT}"^^xsd:date) }}""")
        buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); w.writerow(["abs", "cons", "appl"])
        for r in sorted({(r["abs"], r["cons"], r["appl"]) for r in out}): w.writerow(r)
        atomic_write(allf, buf.getvalue().encode())
    # plan
    files = defaultdict(lambda: defaultdict(dict))  # abs -> cons -> lang -> file
    appl = {}
    for r in csv.DictReader(open(consf)):
        lang = {v: k for k, v in LANGS.items()}[r["lang"]]
        prev = files[r["abs"]][r["cons"]].get(lang)
        def suf(u):
            m = re.search(r"-xml-(\d+)\.xml$", u); return int(m.group(1)) if m else 0
        if prev is None or suf(r["file"]) > suf(prev): files[r["abs"]][r["cons"]][lang] = r["file"]
        appl[r["cons"]] = r["appl"]
    latest_any = {}
    for r in csv.DictReader(open(allf)):
        if r["abs"] not in latest_any or r["appl"] > latest_any[r["abs"]][1]: latest_any[r["abs"]] = (r["cons"], r["appl"])
    plan, skipped = [], []
    srcount = defaultdict(int)
    for a in acts: srcount[sr_of[a]] += 1
    for a in acts:
        full = [(appl[c], c) for c, ls in files[a].items() if all(l in ls for l in LANGS)]
        if not full:
            skipped.append({"abs": a, "sr": sr_of[a], "reason": "no consolidation <= snapshot with XML in de, fr and it",
                            "langs_seen": sorted({l for ls in files[a].values() for l in ls})}); continue
        ap, c = max(full)
        inforce_c = latest_any.get(a, (None, None))[0]
        plan.append({"abs": a, "sr": sr_of[a], "cons": c, "appl": ap, "files": files[a][c],
                     "is_version_in_force": c == inforce_c, "version_in_force": inforce_c,
                     "sr_shared": srcount[sr_of[a]] > 1})
    pri = {s: i for i, s in enumerate(PILOT)}
    plan.sort(key=lambda p: (pri.get(p["sr"], 99), p["sr"], p["abs"]))
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    atomic_write(os.path.join(ROOT, "data", "plan.json"), json.dumps(
        {"snapshot": SNAPSHOT, "acts_in_force_non_treaty": len(acts), "planned": plan, "skipped": skipped},
        indent=1, sort_keys=True, ensure_ascii=False).encode())
    print(f"acts {len(acts)} planned {len(plan)} skipped {len(skipped)}")

def local_path(url):
    p = urllib.parse.urlparse(url).path.lstrip("/")
    return os.path.join(CACHE, "xml", p)

def fetch_files():
    plan = json.load(open(os.path.join(ROOT, "data", "plan.json")))["planned"]
    manf = os.path.join(CACHE, "manifest.jsonl")
    done = set()
    if os.path.exists(manf):
        for line in open(manf):
            try: done.add(json.loads(line)["url"])
            except Exception: pass
    n = 0
    for p in plan:
        for lang in ("de", "fr", "it"):
            url = p["files"][lang]; lp = local_path(url)
            if url in done and os.path.exists(lp): continue
            if shutil.disk_usage(ROOT).free < MIN_FREE: log_err("DISK <20GB, stopping"); raise SystemExit("disk")
            body = get(url)
            if body is None: continue
            head = body[:2000].lstrip()
            if not (head.startswith(b"<?xml") or head.startswith(b"<")) or b"<akomaNtoso" not in body[:5000]:
                log_err(f"NOT_AKN {url}"); continue
            atomic_write(lp, body)
            with open(manf, "a") as f:
                f.write(json.dumps({"sr": p["sr"], "abs": p["abs"], "cons": p["cons"], "lang": lang, "url": url,
                                    "path": os.path.relpath(lp, ROOT), "sha256": hashlib.sha256(body).hexdigest(),
                                    "bytes": len(body)}) + "\n")
            n += 1
            if n % 50 == 0: print(f"fetched {n} (at SR {p['sr']})", flush=True)
    print(f"done, fetched {n} new files")

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("index", "all"): build_index()
    if cmd in ("files", "all"): fetch_files()
