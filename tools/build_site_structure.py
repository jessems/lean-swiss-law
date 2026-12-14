#!/usr/bin/env python3
"""Build site/data/structure.json: how each collection groups its acts.

Inputs (committed):
  data/coverage/sr_taxonomy.json       Fedlex legal taxonomy, SR 1-9 and 10-99,
                                       from the Fedlex SPARQL endpoint (query below).
  data/coverage/canton_systematics.json Top-level divisions of each cantonal
                                       collection, with the official source read
                                       and the federal subject area each maps to.

The dashboard derives the tree itself from coverage.json. This file only adds
names, the rule that turns an act number into a division, and the area mapping.

Fedlex query (https://fedlex.data.admin.ch/sparqlendpoint):
  SELECT ?notation (lang(?label) AS ?l) ?label WHERE {
    ?c skos:inScheme <https://fedlex.data.admin.ch/vocabulary/legal-taxonomy> ;
       skos:notation ?notation ; skos:prefLabel ?label .
    FILTER(lang(?label) IN ("de","fr","it","en","rm"))
    FILTER(STRLEN(STR(?notation))<=2 && !STRSTARTS(STR(?notation),"0")) }
"""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/coverage"
OUTPUT = ROOT / "site/data/structure.json"
LANGS = ("en", "de", "fr", "it")
RULES = {"digit", "letter", "roman", "range", "int"}

# Column headings for the subject matrix. Abbreviations of the official SR titles.
SHORT = {
    "1": {"en": "State", "de": "Staat", "fr": "État", "it": "Stato"},
    "2": {"en": "Private law", "de": "Privatrecht", "fr": "Droit privé", "it": "Diritto privato"},
    "3": {"en": "Criminal law", "de": "Strafrecht", "fr": "Droit pénal", "it": "Diritto penale"},
    "4": {"en": "Education, culture", "de": "Schule, Kultur", "fr": "École, culture", "it": "Scuola, cultura"},
    "5": {"en": "Defence", "de": "Verteidigung", "fr": "Défense", "it": "Difesa"},
    "6": {"en": "Finance", "de": "Finanzen", "fr": "Finances", "it": "Finanze"},
    "7": {"en": "Works, energy, transport", "de": "Bau, Energie, Verkehr", "fr": "Travaux, énergie, transports", "it": "Opere, energia, trasporti"},
    "8": {"en": "Health, work, social", "de": "Gesundheit, Arbeit, Soziales", "fr": "Santé, travail, social", "it": "Sanità, lavoro, socialità"},
    "9": {"en": "Economy", "de": "Wirtschaft", "fr": "Économie", "it": "Economia"},
}


def labels(entry):
    return {k: entry[k].replace(" - ", " – ") for k in LANGS if entry.get(k)}


def build():
    tax = json.loads((SRC / "sr_taxonomy.json").read_text(encoding="utf-8"))
    domains = {k: labels(tax[k]) for k in sorted(tax) if len(k) == 1}
    sr2 = {k: labels(tax[k]) for k in sorted(tax) if len(k) == 2}
    if sorted(domains) != [str(i) for i in range(1, 10)]:
        sys.exit("sr_taxonomy.json must hold SR 1-9")
    collections = {
        "CH": {
            "abbr": "SR",
            "name": {"en": "Classified Compilation of Federal Legislation", "de": "Systematische Rechtssammlung",
                     "fr": "Recueil systématique du droit fédéral", "it": "Raccolta sistematica del diritto federale"},
            "source": "https://www.fedlex.admin.ch/de/cc/internal-law",
            "rule": "digit",
            "divisions": {k: {"label": v, "domain": k} for k, v in domains.items()},
        }
    }
    cant = SRC / "canton_systematics.json"
    if cant.exists():
        for code, c in json.loads(cant.read_text(encoding="utf-8")).items():
            if code == "CH":
                continue
            rule = c.get("rule", "digit")
            if rule not in RULES:
                sys.exit(f"{code}: unknown rule {rule}")
            divisions = {}
            for key, d in c.get("divisions", {}).items():
                dom = d.get("domain") or ""
                if dom and dom not in domains:
                    sys.exit(f"{code} {key}: unknown domain {dom}")
                divisions[key] = {"label": {k: v for k, v in d.get("label", {}).items() if v}, "domain": dom}
                if d.get("mixed"):
                    divisions[key]["mixed"] = True
            out = {"abbr": c.get("abbr", ""), "name": c.get("name", {}), "source": c.get("source", ""),
                   "verified": bool(c.get("verified")), "rule": rule, "divisions": divisions}
            for k in ("ranges", "prefixes", "long"):
                if k in c:
                    out[k] = c[k]
            collections[code] = out
    check_divisions(collections)
    return {"domains": domains, "short": SHORT, "sr2": sr2, "collections": collections}


def division_of(number, coll):
    """Python twin of divisionOf() in site/assets/coverageStructure.js."""
    n = number.strip()
    for p in coll.get("prefixes", []):
        if n.startswith(p + " "):
            return p
    rule = coll.get("rule", "digit")
    if rule == "letter":
        return n[:1].upper()
    if rule == "roman":
        return n.split()[0]
    if rule == "int":
        return n.split(".")[0]
    if rule == "range":
        m = re.match(r"\d+", n)
        v = int(m.group()) if m else -1
        return next((k for lo, hi, k in coll["ranges"] if lo <= v <= hi), "?")
    head = n.split(".")[0]
    if coll.get("long") and re.fullmatch(r"\d{4,}", head):
        return head[: coll["long"]]
    return n[:1] or "?"


def check_divisions(collections):
    data = json.loads((ROOT / "site/data/coverage.json").read_text(encoding="utf-8"))
    bad = {}
    for code, group in data["collections"].items():
        coll = collections.get(code)
        if not coll:
            continue
        for row in group["rows"]:
            key = division_of(row[0], coll)
            if key not in coll["divisions"]:
                bad.setdefault(code, set()).add(key)
    if bad:
        sys.exit("acts outside every known division: " + "; ".join(f"{c}: {sorted(k)}" for c, k in bad.items()))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="fail if structure.json is stale")
    args = ap.parse_args()
    text = json.dumps(build(), ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != text:
            sys.exit("structure.json is stale. Run tools/build_site_structure.py")
        print("structure.json is current")
        return
    OUTPUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(ROOT)} ({len(text):,} bytes)")


if __name__ == "__main__":
    main()
