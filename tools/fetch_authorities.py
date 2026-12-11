#!/usr/bin/env python3
"""Fetch responsible federal institutions per act from Fedlex SPARQL.

Usage (isolated, standard library only):
    python3 -I tools/fetch_authorities.py [--refresh]

Guarantees:
- Python standard library only; HTTP GET only to fedlex.data.admin.ch.
- User-Agent: lean-swiss-law research client (max 2 req/s), rate-limited <= 2 req/s.
- Chunked SPARQL queries, cached under .cache/authorities/.
- No personal data and no contact details (jolux:address is excluded).
- Deterministic, sorted output in data/authorities.json.
"""

import argparse
import collections
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CACHE_DIR = ROOT / ".cache" / "authorities"
OUT_PATH = DATA_DIR / "authorities.json"

UA = "lean-swiss-law research client (max 2 req/s)"
EP = "https://fedlex.data.admin.ch/sparqlendpoint"
VOCAB_PREFIX = "https://fedlex.data.admin.ch/vocabulary/legal-institution/"
VOCAB_SCHEME = "https://fedlex.data.admin.ch/vocabulary/legal-institution"
LANGS_KEEP = ("de", "fr", "it", "en", "rm")

_last_req = [0.0]


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def sparql_get(query: str, tries: int = 6) -> dict:
    url = EP + "?" + urllib.parse.urlencode({"query": query})
    assert urllib.parse.urlparse(url).hostname == "fedlex.data.admin.ch", url
    delay = 2.0
    for attempt in range(tries):
        wait = 0.55 - (time.time() - _last_req[0])
        if wait > 0:
            time.sleep(wait)
        _last_req[0] = time.time()
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": UA,
                "Accept": "application/sparql-results+json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                ra = e.headers.get("Retry-After")
                sleep_s = float(ra) if ra and ra.isdigit() else delay
                print(f"HTTP {e.code} on attempt {attempt+1}, retrying in {sleep_s}s...", file=sys.stderr)
                time.sleep(sleep_s)
                delay = min(delay * 2, 120.0)
                continue
            raise
        except Exception as e:
            print(f"Error on attempt {attempt+1}: {e}, retrying in {delay}s...", file=sys.stderr)
            time.sleep(delay)
            delay = min(delay * 2, 120.0)
    raise SystemExit("SPARQL query failed after retries")


def cached_sparql(cache_file: Path, query: str, refresh: bool = False) -> dict:
    if not refresh and cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))
    data = sparql_get(query)
    atomic_write(cache_file, (json.dumps(data, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
    return data


def abs_uri_to_actid(uri: str) -> str:
    return uri.split("fedlex.data.admin.ch/")[-1].strip("/").replace("/", "_")


def inst_uri_to_id(uri: str) -> str:
    if uri.startswith(VOCAB_PREFIX):
        return uri[len(VOCAB_PREFIX):].strip("/")
    return uri.rstrip("/").rsplit("/", 1)[-1]


def inst_sort_key(inst_id: str) -> tuple:
    if inst_id.isdigit():
        return (0, int(inst_id), inst_id)
    return (1, 0, inst_id)


def fetch_institution_metadata(uris: list[str], prefix: str, refresh: bool) -> dict[str, dict]:
    """Fetch SKOS / EUVOC / DCT metadata for a list of legal-institution URIs."""
    uris = sorted(set(uris))
    raw_by_uri: dict[str, dict] = {
        u: {
            "id": inst_uri_to_id(u),
            "uri": u,
            "labels": {},
            "alt_labels": {},
            "broader": set(),
            "deprecated": False,
            "status": "",
            "start_date": "",
            "end_date": "",
            "history_notes": set(),
            "replaces": set(),
            "replaced_by": set(),
        }
        for u in uris
    }

    chunk_size = 40
    for i in range(0, len(uris), chunk_size):
        chunk = uris[i : i + chunk_size]
        vals = " ".join(f"<{u}>" for u in chunk)
        q = f"""PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX euvoc: <http://publications.europa.eu/ontology/euvoc#>
PREFIX dct: <http://purl.org/dc/terms/>

SELECT DISTINCT ?inst ?p ?o WHERE {{
  VALUES ?inst {{ {vals} }}
  {{
    ?inst ?p ?o .
    FILTER(?p IN (
      skos:prefLabel,
      skos:altLabel,
      skos:broader,
      owl:deprecated,
      euvoc:status,
      euvoc:startDate,
      euvoc:endDate,
      skos:historyNote,
      dct:replaces
    ))
  }} UNION {{
    ?o dct:replaces ?inst .
    BIND(<urn:inverse:replaces> AS ?p)
  }}
}}"""
        cf = CACHE_DIR / f"{prefix}_{i // chunk_size:03d}.json"
        res = cached_sparql(cf, q, refresh=refresh)
        for b in res["results"]["bindings"]:
            u = b["inst"]["value"]
            if u not in raw_by_uri:
                continue
            rec = raw_by_uri[u]
            p = b["p"]["value"]
            o = b["o"]
            val = o["value"]
            lang = o.get("xml:lang", "").lower()

            if p == "http://www.w3.org/2004/02/skos/core#prefLabel":
                if lang in LANGS_KEEP:
                    clean_val = " ".join(val.split())
                    if clean_val and (lang not in rec["labels"] or clean_val < rec["labels"][lang]):
                        rec["labels"][lang] = clean_val
            elif p == "http://www.w3.org/2004/02/skos/core#altLabel":
                if lang in LANGS_KEEP:
                    clean_val = " ".join(val.split())
                    if clean_val and (lang not in rec["alt_labels"] or clean_val < rec["alt_labels"][lang]):
                        rec["alt_labels"][lang] = clean_val
            elif p == "http://www.w3.org/2004/02/skos/core#broader":
                if val.startswith(VOCAB_PREFIX):
                    rec["broader"].add(inst_uri_to_id(val))
            elif p == "http://www.w3.org/2002/07/owl#deprecated":
                if val.lower() in ("1", "true"):
                    rec["deprecated"] = True
            elif p == "http://publications.europa.eu/ontology/euvoc#status":
                st = val.rsplit("/", 1)[-1]
                rec["status"] = st
                if st.upper() == "DEPRECATED":
                    rec["deprecated"] = True
            elif p == "http://publications.europa.eu/ontology/euvoc#startDate":
                rec["start_date"] = val
            elif p == "http://publications.europa.eu/ontology/euvoc#endDate":
                rec["end_date"] = val
            elif p == "http://www.w3.org/2004/02/skos/core#historyNote":
                note = " ".join(val.split())
                if note:
                    rec["history_notes"].add(note)
            elif p == "http://purl.org/dc/terms/replaces":
                if val.startswith(VOCAB_PREFIX):
                    rec["replaces"].add(inst_uri_to_id(val))
            elif p == "urn:inverse:replaces":
                if val.startswith(VOCAB_PREFIX):
                    rec["replaced_by"].add(inst_uri_to_id(val))

    out: dict[str, dict] = {}
    for u, rec in raw_by_uri.items():
        iid = rec["id"]
        out[iid] = {
            "id": iid,
            "uri": rec["uri"],
            "labels": {k: rec["labels"][k] for k in LANGS_KEEP if k in rec["labels"]},
            "alt_labels": {k: rec["alt_labels"][k] for k in LANGS_KEEP if k in rec["alt_labels"]},
            "broader": sorted(rec["broader"], key=inst_sort_key),
            "deprecated": bool(rec["deprecated"]),
            "status": rec["status"],
            "start_date": rec["start_date"],
            "end_date": rec["end_date"],
            "history_notes": sorted(rec["history_notes"]),
            "replaces": sorted(rec["replaces"], key=inst_sort_key),
            "replaced_by": sorted(rec["replaced_by"], key=inst_sort_key),
        }
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch Fedlex responsible institutions per act.")
    parser.add_argument("--refresh", action="store_true", help="Ignore cached SPARQL responses and re-fetch.")
    args = parser.parse_args()

    plan = json.loads((DATA_DIR / "plan.json").read_text(encoding="utf-8"))
    all_abs_uris = sorted(
        {p["abs"] for p in plan.get("planned", [])}
        | {s["abs"] for s in plan.get("skipped", [])}
    )
    print(f"Loaded {len(all_abs_uris)} in-force SR 1-9 act abstracts from data/plan.json", flush=True)

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    qdate_file = CACHE_DIR / "query_date.txt"
    if args.refresh or not qdate_file.exists():
        query_date = datetime.date.today().isoformat()
        atomic_write(qdate_file, (query_date + "\n").encode("utf-8"))
    else:
        query_date = qdate_file.read_text(encoding="utf-8").strip()

    # 1. Fetch act -> responsible institutions in chunks of 40
    act_to_insts: dict[str, set[str]] = {abs_uri_to_actid(u): set() for u in all_abs_uris}
    referenced_inst_uris: set[str] = set()

    chunk_size = 40
    total_chunks = (len(all_abs_uris) + chunk_size - 1) // chunk_size
    for i in range(0, len(all_abs_uris), chunk_size):
        chunk = all_abs_uris[i : i + chunk_size]
        vals = " ".join(f"<{u}>" for u in chunk)
        q = f"""PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>
SELECT DISTINCT ?abs ?inst WHERE {{
  VALUES ?abs {{ {vals} }}
  ?abs jolux:basicAct ?b .
  ?b jolux:responsibilityOf ?inst .
}}"""
        cf = CACHE_DIR / f"act_inst_{i // chunk_size:03d}.json"
        res = cached_sparql(cf, q, refresh=args.refresh)
        for b in res["results"]["bindings"]:
            a_uri = b["abs"]["value"]
            i_uri = b["inst"]["value"]
            aid = abs_uri_to_actid(a_uri)
            if not i_uri.startswith(VOCAB_PREFIX):
                print(f"Note: skipping non-vocabulary responsibilityOf URI {i_uri} on {aid}", file=sys.stderr)
                continue
            iid = inst_uri_to_id(i_uri)
            if aid in act_to_insts:
                act_to_insts[aid].add(iid)
                referenced_inst_uris.add(i_uri)
        if (i // chunk_size + 1) % 10 == 0 or (i // chunk_size + 1) == total_chunks:
            print(f"  act->institution chunks: {i // chunk_size + 1}/{total_chunks}", flush=True)

    # 2. Fetch metadata for all referenced institutions
    print(f"Fetching metadata for {len(referenced_inst_uris)} referenced institutions...", flush=True)
    institutions = fetch_institution_metadata(list(referenced_inst_uris), "inst_meta", refresh=args.refresh)

    # 3. Fetch metadata for related institutions (broader parents, replaces, replaced_by) up to 2 hops
    related: dict[str, dict] = {}
    seen_ids = set(institutions.keys())
    for hop in range(2):
        needed_ids: set[str] = set()
        pool = institutions if hop == 0 else related
        for rec in pool.values():
            for ref in rec["broader"] + rec["replaces"] + rec["replaced_by"]:
                if ref not in seen_ids:
                    needed_ids.add(ref)
        if not needed_ids:
            break
        needed_uris = [VOCAB_PREFIX + iid for iid in sorted(needed_ids, key=inst_sort_key)]
        print(f"Fetching related institution metadata (hop {hop + 1}): {len(needed_uris)} entries...", flush=True)
        fetched = fetch_institution_metadata(needed_uris, f"related_hop{hop + 1}", refresh=args.refresh)
        related.update(fetched)
        seen_ids.update(fetched.keys())

    # 4. Build deterministic output JSON
    acts_out = {
        aid: sorted(insts, key=inst_sort_key)
        for aid, insts in sorted(act_to_insts.items())
        if insts
    }
    insts_out = {
        iid: institutions[iid]
        for iid in sorted(institutions.keys(), key=inst_sort_key)
    }
    related_out = {
        iid: related[iid]
        for iid in sorted(related.keys(), key=inst_sort_key)
    }

    payload = {
        "source": EP,
        "vocabulary": VOCAB_SCHEME,
        "query_date": query_date,
        "acts_queried": len(all_abs_uris),
        "acts_with_institution": len(acts_out),
        "acts": acts_out,
        "institutions": insts_out,
        "related_institutions": related_out,
    }
    atomic_write(
        OUT_PATH,
        (json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8"),
    )

    multi = sum(1 for v in acts_out.values() if len(v) > 1)
    deprecated_n = sum(1 for v in insts_out.values() if v["deprecated"])
    print(
        f"Wrote {OUT_PATH.relative_to(ROOT)}: "
        f"{len(acts_out)}/{len(all_abs_uris)} acts have >=1 institution ({multi} with >1), "
        f"{len(insts_out)} distinct institutions ({deprecated_n} deprecated), "
        f"{len(related_out)} related parent/successor entries, query_date={query_date}."
    )


if __name__ == "__main__":
    main()
