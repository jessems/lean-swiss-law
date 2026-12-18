#!/usr/bin/env python3
"""Build the per-act test ledger, after build_site_atlas.py.

Normal rebuilds and --check require only the checkout. Use --import-scan PATH
once after a new federal wording scan to retain its compact run manifest.
A cell is a nonnegative count only when that test ran. -1 means missing,
-2 outside the test's design, -3 no applicable input (e.g. no tagged links).
"""

import argparse
import csv
import gzip
import io
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site/data"
RESULTS = ROOT / "results"
COVERAGE = ROOT / "data/coverage"
MANIFEST = COVERAGE / "wording_coverage.csv"
OUTPUT = SITE / "coverage.json"
TESTS = [
    "dates",
    "structure",
    "numbering",
    "references",
    "local",
    "links",
    "figures",
    "wording",
    "negation",
]
WORDING = {"quantity", "threshold", "connector", "modality", "sentence_count"}
MISSING, OUTSIDE, NO_INPUT = -1, -2, -3
ALERTS = {"act_repealed", "article_repealed", "article_absent"}  # as tools/build_site_atlas.py (`alerts`)


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def records(path):
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", newline="", encoding="utf8") as src:
        yield from csv.DictReader(src)


def scan_manifest(path):
    """Preserve actual article alignment and scan counts, including zeroes."""
    report = load(path)
    review = load(SITE / "federal-review.json")
    reviewed = {v["id"] for row in review for v in row["versions"]}
    assert reviewed == {r["id"] for r in report["items"] if r["kind"] in WORDING}
    assert report["snapshot"] == load(SITE / "atlas/index.json")["federal"]["snapshot"]
    counts = Counter()
    for item in report["items"]:
        if item.get("role") == "snapshot" and item["kind"] in WORDING | {"negation"}:
            counts[item["sr"], "negation" if item["kind"] == "negation" else "wording"] += 1
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["sr", "consolidation", "aligned", "wording", "negation"])
    for row in sorted(report["versions"], key=lambda v: v["sr"]):
        if row["role"] == "snapshot":
            assert row["status"] == "ok"
            sr = row["sr"]
            writer.writerow(
                [
                    sr,
                    row["cons"],
                    row["aligned_articles_and_parts"],
                    counts[sr, "wording"],
                    counts[sr, "negation"],
                ]
            )
    return buf.getvalue()


def federal(index):
    atlas = index["federal"]
    plan = load(ROOT / "data/plan.json")
    acts = {r[1]: r for r in load(SITE / "search_index.json")["rows"]}
    published = {r["sr"]: r for r in load(SITE / "federal/overview.json")["acts_published"]}
    xml = {r["sr"]: r["cons"] for r in plan["planned"]}
    skipped = {r["sr"] for r in plan["skipped"]}
    assert len(xml) == atlas["xml"] and len(xml) + len(skipped) == atlas["listed"]
    assert acts.keys() <= xml.keys() and published.keys() <= acts.keys()
    assert {r["sr"] for r in records(RESULTS / "fedcons/acts.csv")} == acts.keys()
    proved = defaultdict(set)
    for row in records(RESULTS / "theorems.csv.gz"):
        proved[row["kind"]].add(row["actid"])
    assert proved["cross"] == {r[0] for r in acts.values()}
    corpus = load(SITE / "federal/overview.json")["corpus"]
    links = defaultdict(set)
    missing_links = Counter()
    for row in records(RESULTS / "links.csv.gz"):
        links[row["actid"]].add(row["status"])
        if row["status"] == "0":
            missing_links[row["actid"]] += 1
    assert proved["links"] == links.keys()
    assert sum("3" in statuses for statuses in links.values()) == corpus["links_in_corpus_acts"]
    assert corpus["links_not_in_index"] == sum(missing_links.values())
    assert proved["links"] <= proved["cross"]
    words = {row["sr"]: row for row in records(MANIFEST)}
    assert {sr: row["consolidation"] for sr, row in words.items()} == xml
    reviewed = defaultdict(list)
    for row in load(SITE / "federal-review.json"):
        for v in row["versions"]:
            if v["role"] == "snapshot":
                reviewed[row["sr"]].append(v["id"])
    assert Counter({sr: len(ids) for sr, ids in reviewed.items()}) == Counter(
        {sr: int(row["wording"]) for sr, row in words.items()}
    )
    figures = Counter(r["sr"] for r in records(RESULTS / "tierb_figures.csv.gz") if r["ctx"] == "body")
    assert load(RESULTS / "tierb_figures_summary.json")["acts_processed"] == len(xml)
    refs = Counter()
    for lang in ["de", "fr", "it"]:
        assert load(RESULTS / "dates_federal/summary.json")["langs"][lang]["acts"] == len(xml)
        assert load(RESULTS / "tierb_refs_summary.json")["languages"][lang]["acts"] == len(xml)
        refs.update(r[1] for r in load(SITE / f"federal/tierb_refs_{lang}.json")["rows"])
    assert refs.keys() | figures.keys() <= xml.keys()
    metadata = load(COVERAGE / "skipped_titles.json")
    assert metadata.keys() == (xml.keys() | skipped) - acts.keys()
    rows = []
    for item in plan["planned"] + plan["skipped"]:
        sr = item["sr"]
        record = acts.get(sr)
        row = published.get(sr, {})
        parsed = record is not None
        available = sr in xml
        checks = {t: MISSING for t in TESTS}
        checks["local"] = OUTSIDE
        extra = {}
        if parsed:
            checks["structure"] = row.get("missing_provs", 0) + row.get("repealed_live_provs", 0)
            checks["numbering"] = sum(
                row.get(k, 0)
                for k in [
                    "article_gap",
                    "paragraph_gap",
                    "dup_eid",
                    "dup_label",
                    "label_order",
                ]
            )
            checks["links"] = missing_links[record[0]] if record[0] in proved["links"] else NO_INPUT
            extra["id"] = record[0]
            extra["aliases"] = " ".join(dict.fromkeys(filter(None, record[3:6])))
        if available:
            checks["dates"] = int(sr in atlas["dates"])
            checks["references"] = refs[sr]
            checks["figures"] = figures[sr]
            for key in ("wording", "negation"):
                n = int(words[sr][key])
                if int(words[sr]["aligned"]):
                    checks[key] = n
                else:
                    assert n == 0
            if not item["is_version_in_force"]:
                extra["older"] = item["appl"]
        if sr in reviewed:
            extra["review"] = reviewed[sr]
        if sr in atlas["dates"]:
            extra["date"] = atlas["dates"][sr]
        # The two tests for which alignment failed remain missing, even when the XML was fetched.
        if parsed:
            title = dict(zip(["de", "fr", "it"], record[6:9]))
        else:
            meta = metadata[sr]
            assert meta.get("consolidation", meta.get("abstract")) == item.get("cons", item["abs"])
            title = meta["titles"]
            if meta.get("related"):
                assert meta["related"].startswith("https://www.fedlex.admin.ch/eli/")
                extra["related"] = meta["related"]
        url = item["abs"].replace("https://fedlex.data.admin.ch/", "https://www.fedlex.admin.ch/")
        rows.append(
            [
                sr,
                title,
                "de fr it" if available else "",
                "xml" if available else "noXML",
                "in_force",
                "" if parsed else "empty" if available else "noXML",
                url,
                [checks[t] for t in TESTS],
                extra,
            ]
        )
    # The plan appends skipped acts. Keep each number near its neighbours.
    rows.sort(key=lambda r: r[0])
    return {"scope": "index", "rows": rows}


def canton_runs():
    ct = RESULTS / "cantons"

    def key(row):
        return row["canton"], row["number"], row["lang"]

    numbers = {key(r): int(r["findings"]) for r in records(ct / "consistency/acts.csv")}
    dates = {key(r): int(r["invalid"]) for r in records(ct / "dates/acts.csv.gz")}
    assert dates.keys() == numbers.keys()
    # Both citation pipelines scan the numbering corpus. Their logs give
    # the per-language population, not an individual row for zero matches.
    groups = Counter(c + "/" + lang for c, _, lang in numbers)
    runs = {}
    for name in ("canrefs", "fedrefs"):
        data = load(ct / name / "summary.json")["cantons"]
        assert all(r["acts"] == groups[k] for k, r in data.items())
        if name == "fedrefs":
            assert data.keys() == groups.keys()
        runs[name] = {k.split("/")[0] for k in data}
    comparisons = {
        (r["canton"], r["number"]): r["langs"] for r in records(ct / "acts.csv") if r["status"] == "checked"
    }
    skipped = {
        (r["canton"], r["number"]): "empty_" + r["class"]
        if r["reason"] == "skipped: empty_tree_de"
        else r["class"]
        for r in records(ct / "not_compared.csv")
    }
    return numbers, dates, runs, comparisons, skipped


def cantons(index):
    numbers, dates, runs, comparisons, skipped = canton_runs()
    bilingual = {code for code, _ in comparisons}
    for code, info in index["cantons"].items():
        scope = info["scope"]
        out = {"scope": scope, "rows": []}
        if "parsed" not in info:
            assert code not in runs["fedrefs"] and code not in bilingual
            yield code, out
            continue
        status = {}
        if scope == "index":
            status = {
                r["number"]: r["rendering_flag"] for r in records(RESULTS / f"cantons/status/{code}.csv")
            }
        cross = Counter()
        if code in bilingual:
            cross.update(r["number"] for r in load(SITE / f"cantons/acts_{code.lower()}.json")["findings"])
        for act in load(SITE / f"atlas/{code}.json")["acts"]:
            number = act["number"]
            langs = act["langs"]
            compared = comparisons.get((code, number))
            assert bool(compared) == bool(act.get("compared"))
            checks = {t: OUTSIDE for t in TESTS}
            if code in bilingual:
                checks["structure"] = cross[number] if compared else MISSING
            for t in ["dates", "numbering", "references", "local"]:
                checks[t] = MISSING
            if langs:
                checks["dates"] = sum(dates[code, number, lang] for lang in langs)
                assert checks["dates"] == int("date" in act)
                checks["numbering"] = sum(numbers[code, number, lang] for lang in langs)
                refs = act.get("refs", [])
                local = sum(row[2] in ("target_repealed", "target_not_in_force") for row in refs)
                checks["references"] = len(refs) - local
                if code in runs["canrefs"]:
                    checks["local"] = local
                else:
                    assert local == 0
            text = (
                "read"
                if (langs or compared)
                else ("absent" if status[number] == "not_in_rendering" else "file")
            )
            extra = {}
            if "date" in act:
                extra["date"], extra["where"] = act["date"]
            if "confirmed" in act:
                extra["confirmed"] = act["confirmed"]
            if any(g[3] in ("official", "read_from_official") for g in act.get("gaps", [])):
                extra["officialGap"] = True
            if scope == "index" and status.get(number) == "repealed" and act["status"] == "in_force":
                extra["conflict"] = True
            titles = {**act.get("titles", {})}
            if act.get("title") and act["title"] not in titles.values():
                titles["original"] = act["title"]
            display_langs = sorted(set(langs) | set(compared.split("+") if compared else []))
            row = [
                number,
                titles or "",
                " ".join(display_langs),
                text,
                act["status"],
                skipped.get((code, number), ""),
                act.get("url", ""),
                [checks[t] for t in TESTS],
            ]
            if extra:
                row.append(extra)
            out["rows"].append(row)
        assert {r[0] for r in out["rows"] if r[7][0] >= 0} == {n for c, n, _ in numbers if c == code}
        assert {r[0] for r in out["rows"] if r[7][1] >= 0} == {n for c, n in comparisons if c == code}
        if scope == "index":
            assert sum(row[4] == "in_force" for row in out["rows"]) == info["listed"]
        yield code, out


def not_in_force():
    """{(CT, number): evidence} of catalogue-only acts the official site shows not in force
    (tools/missing_official.py: Vaud's BLV status ABROGE, CADUC or none, Jura's page not marked in force, a
    LexWork record marked abrogated; a Geneva page that no longer exists counts when LexFind lists no
    version in force either). The checks apply to acts in force: such an act is outside them."""
    log = RESULTS / "cantons/textonly/missing_official.csv"
    if not log.exists():
        return {}
    inactive = defaultdict(set)
    for p in sorted((RESULTS / "cantons/lexfind").glob("[A-Z][A-Z].csv")):
        active = defaultdict(bool)
        for r in records(p):
            active[r["number"]] |= r["is_active"] == "true"
        inactive[p.stem] = {n for n, a in active.items() if not a}
    out = {}
    for r in records(log):
        st = r["status"]
        if (st.startswith("status ") and st != "status EN_VIGUEUR") or st in ("not marked in force", "abrogated") \
                or ("404" in st and r["number"] in inactive[r["canton"]]):
            out[r["canton"], r["number"]] = st
    return out


def add_catalogues(collections):
    """Fill missing titles. Keep unmatched catalogue keys separate from audit evidence.

    A match supplies a title only, never the status of an act or proof of a test.
    The independent indexes have priority. These source lists supplement only
    the cantons without a full status index. Ticino's catalogue is the official
    index of acts in force, which is also its status index: there it only
    cross-checks that every listed act has a row marked in force.
    """
    repealed = not_in_force()
    catalogues = defaultdict(dict)
    for meta in records(COVERAGE / "coverage_catalogues.csv.gz"):
        entries = catalogues[meta["canton"]]
        assert meta["number"] not in entries
        entries[meta["number"]] = meta
    assert catalogues.keys() >= {c for c, items in collections.items() if items["scope"] != "index"} | {"TI"}
    for code, items in collections.items():
        if items["scope"] == "index":
            listed = {row[0]: row for row in items["rows"]}
            if code == "TI":
                assert catalogues[code].keys() == {n for n, row in listed.items() if row[4] == "in_force"}
                for number, meta in catalogues[code].items():
                    act = listed[number]
                    assert act[6] == meta["page"] and act[1] == {"original": meta["title"]}
                    act[1] = {meta["language"]: meta["title"]}
            elif code in catalogues:
                # Zurich, Jura, Neuchâtel, Schwyz: the status index (official pages, LexFind) came
                # later than the catalogue; the catalogue only names the title's language
                for number, meta in catalogues[code].items():
                    act = listed.get(number)
                    if act is not None and act[1] in ("", {"original": meta["title"]}):
                        act[1] = {meta["language"]: meta["title"]}
            continue
        by_number = {row[0]: row for row in items["rows"]}
        for number, meta in catalogues[code].items():
            title = {meta["language"]: meta["title"]}
            if number in by_number:
                act = by_number[number]
                assert not act[1] and act[3] == "read"
                if code in {"GE", "VD"}:
                    if act[6].startswith("https://www.lexfind.ch/"):  # a PDF-only act read from LexFind's copy
                        act[6] = meta["page"]  # link the official page, as for the other acts
                    assert act[6] == meta["page"]
                act[1] = title
                continue
            checks = {key: OUTSIDE for key in TESTS}
            gone = repealed.get((code, number))
            if not gone:
                for key in ("dates", "numbering", "references", "local"):
                    checks[key] = MISSING
            items["rows"].append(
                [
                    number,
                    title,
                    "",
                    "catalogue",
                    "abrogated" if gone else "unknown",
                    "officialNotInForce" if gone else "",
                    meta["page"],
                    [checks[t] for t in TESTS],
                    {"origin": meta["source"], "format": meta["format"]},
                ]
            )
        assert all(row[1] and row[6] for row in items["rows"])

        def sort_key(row):
            return (
                [int(s) if s.isdigit() else s for s in re.split(r"(\d+)", row[0])],
                row[0],
            )

        items["rows"].sort(key=sort_key)


def add_textonly(collections):
    """The date check on text extracted from PDFs, and on the official HTML of a few catalogue-only
    Neuchâtel acts (results/cantons/textonly, tools/textonly_acts.py).

    It fills the dates cell of the listed act and, from the federal-reference check on the same text
    (fedrefs_*), its references cell: the references to a repealed federal act or article or to an
    absent article, as for the acts of the numbering check; from the check of references to the
    canton's own acts on the same text (canrefs_*), its local cell. It adds the language read and marks
    the row's text as `pdfText` when nothing else had read it. Numbering stays as it was: an act the
    numbering check read is in its corpus; one that prints neither article headings nor numbered items
    (results/cantons/consistency/not_numbered.csv) has nothing to check there. Acts the collection does
    not list are counted, not added. An act whose whole text is under 200 characters (its title and a
    line: an annex that is a drawing, a tariff kept at an office) has nothing to check in any of these.
    """
    base = RESULTS / "cantons/textonly"
    if not (base / "acts.csv").exists():
        return {}
    invalid = {(r["canton"], r["number"], r["lang"]): int(r["invalid"]) for r in records(base / "dates_acts.csv.gz")}
    refs = Counter()
    fed_run = (base / "fedrefs_summary.json").exists()
    if fed_run:
        fed_acts = load(base / "fedrefs_summary.json")["total"]["acts"]
        assert fed_acts == len(invalid), (fed_acts, len(invalid))
        for r in records(base / "fedrefs_findings.csv"):
            if r["class"] in ALERTS:
                refs[r["canton"], r["number"], r["lang"]] += 1
    can_run = set()
    local = Counter()
    if (base / "canrefs_summary.json").exists():
        can_run = set(load(base / "canrefs_summary.json")["cantons"])
        for r in records(base / "canrefs_findings.csv"):
            if r["class"] in ("target_repealed", "target_not_in_force"):
                local[r["canton"], r["number"], r["lang"]] += 1
    nothing = set()
    if (RESULTS / "cantons/consistency/not_numbered.csv").exists():
        nothing = {(r["canton"], r["number"], r["lang"]) for r in records(RESULTS / "cantons/consistency/not_numbered.csv")
                   if r["reason"] == "no_articles"}
    first = {}
    for r in records(base / "dates_findings.csv"):
        first.setdefault((r["canton"], r["number"]), (r["written"], r["where"]))
    rows_by = {code: {row[0]: row for row in group["rows"]} for code, group in collections.items()}
    unmatched = Counter()
    for a in records(base / "acts.csv"):
        code, number, lang = a["canton"], a["number"], a["lang"]
        if a["status"] == "empty" and int(a["chars"]) > 0 and number in rows_by.get(code, {}):
            # the act's text is its title and a line or two (an annex that is a drawing or a form, a tariff
            # "available from the tax office", a coat of arms): no date, reference or numbering to check.
            # A PDF with no text at all (a scan) stays missing.
            row = rows_by[code][number]
            for t in ("dates", "references", "local", "numbering"):
                if row[7][TESTS.index(t)] == MISSING:
                    row[7][TESTS.index(t)] = NO_INPUT
            if len(row) < 9:
                row.append({})
            row[8]["emptyText"] = int(a["chars"])
            continue
        if a["status"] != "read":
            continue
        row = rows_by.get(code, {}).get(number)
        if row is None:
            unmatched[code] += 1
            continue
        found = invalid[code, number, lang]
        checks = row[7]
        checks[0] = found if checks[0] < 0 else checks[0] + found
        if fed_run:
            k = TESTS.index("references")
            checks[k] = refs[code, number, lang] + max(checks[k], 0)
        if f"{code}/{lang}" in can_run:
            k = TESTS.index("local")
            checks[k] = local[code, number, lang] + max(checks[k], 0)
        k = TESTS.index("numbering")
        if (code, number, lang) in nothing and checks[k] == MISSING:
            checks[k] = NO_INPUT
        row[2] = " ".join(sorted(set(row[2].split()) | {lang}))
        if row[3] != "read":
            row[3] = "pdfText" if a["source"] in ("pdf-copy", "zh-pdf", "ju-pdf", "lexwork-pdf", "lexfind-pdf") else "read"  # official HTML/JSON is not PDF text
        if len(row) < 9:
            row.append({})
        extra = row[8]
        extra["pdfText"] = a["source"]
        if (code, number) in first and "date" not in extra:
            extra["date"], extra["where"] = first[code, number]
    return dict(unmatched)


def build():
    index = load(SITE / "atlas/index.json")
    collections = {"CH": federal(index), **dict(cantons(index))}
    add_catalogues(collections)
    unmatched = add_textonly(collections)
    for group in collections.values():
        assert len({r[0] for r in group["rows"]}) == len(group["rows"])
        assert all(r[1] and r[6].startswith("https://") for r in group["rows"])
    return {
        "federal": index["federal"]["snapshot"],
        "cantonal": index["sourceDate"],
        "review": index["federal"]["review"],
        "tests": TESTS,
        "catalogueDate": "2026-12-13",
        "columns": [
            "number",
            "titles",
            "languages",
            "text",
            "status",
            "reason",
            "url",
            "checks",
            "extra",
        ],
        "collections": collections,
        "textonlyUnlisted": unmatched,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--import-scan", type=Path, metavar="PATH")
    args = cli.parse_args()
    if args.import_scan:
        MANIFEST.write_text(scan_manifest(args.import_scan), encoding="utf8")
    data = build()
    content = json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n"
    if args.check:
        if OUTPUT.read_text(encoding="utf8") != content:
            cli.error("coverage.json is stale. Run tools/build_site_coverage.py")
    else:
        OUTPUT.write_text(content, encoding="utf8")
    print(
        "Verified",
        sum(len(g["rows"]) for g in data["collections"].values()),
        "distinct jurisdiction/act pairs.",
    )


if __name__ == "__main__":
    main()
