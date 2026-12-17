#!/usr/bin/env python3
"""Build the law atlas entirely from versioned results. No network or checkout cache.

Run after the federal review, dashboard and canton shards have been built:
  python3 -I tools/build_site_atlas.py [--check]

The unit is (jurisdiction, act number), never a language pair or an alert row.
A portal index and a set of statuses for *only the acts read* are different
things. Only a separate LexWork index supplies a denominator for coverage.
"""

import argparse
import csv
import gzip
import io
import json
import re
import urllib.parse
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site/data"
CT = ROOT / "results/cantons"
OUT = SITE / "atlas"


STATUS_SOURCE = {"TI": "ti-index", "ZH": "zh-page", "JU": "ju-page", "NE": "lexfind", "SZ": "lexfind"}
NE_PAGE = "https://rsn.ne.ch/DATA/program/books/rsne/htm/"  # the official page read by tools/official_reader.py


def load(name):
    return json.loads((SITE / (name + ".json")).read_text(encoding="utf8"))


def rows(name):
    path = CT / name
    with (gzip.open if name.endswith(".gz") else open)(path, "rt", newline="", encoding="utf8") as f:
        yield from csv.DictReader(f)


def order(code):
    # Preserve distinctions such as '1.02' vs '1.2' independently of hash order.
    return ([int(s) if s.isdigit() else s for s in re.split(r"(\d+)", code)], code)


def federal():
    overview = load("federal/overview")
    summary = load("summary")
    assert summary["snapshot"] == overview["snapshot"]
    f = summary["funnel"]
    by_sr = {r[1]: r[0] for r in load("search_index")["rows"]}
    assert len(by_sr) == f["checked"]
    published = {r["sr"]: r for r in overview["acts_published"]}
    review = [r for r in load("federal-review") if r["assessment"] == "discrepancy"]
    leads = {r["sr"] for r in review}
    assert leads <= by_sr.keys()
    assert all(by_sr[sr] == r["actid"] for sr, r in published.items())
    skipped = {r["sr"]: r for r in summary["skipped_acts"]}
    plan = json.loads((ROOT / "data/plan.json").read_text(encoding="utf8"))
    xml = {r["sr"] for r in plan["planned"]}
    skipped_urls = {
        r["sr"]: r["abs"].replace("https://fedlex.data.admin.ch/", "https://www.fedlex.admin.ch/")
        for r in plan["planned"] + plan["skipped"]
        if r["sr"] in skipped
    }
    assert skipped.keys() == skipped_urls.keys()
    assert len(xml) == f["downloaded_3_langs"] and by_sr.keys() <= xml
    assert len(skipped) == f["skipped"] and by_sr.keys().isdisjoint(skipped)
    evidence = defaultdict(list)
    for r in load("federal/impossible_date")["rows"]:
        assert r["written"] in r["excerpt"]
        evidence[r["sr"]].append([r["lang"], r["written"], r["excerpt"], r["link"]])
    dates = {sr: items[0][1] for sr, items in evidence.items()}
    assert set(dates) == {sr for sr, r in published.items() if r["impossible_date"]}
    # Flags are overlapping measurements, never add them to each other.
    flags = {}
    for sr, r in published.items():
        flags[sr] = ["published"]
        if r["missing"] or r["repealed_live"]:
            flags[sr].append("structural")
        if any(r[k] for k in ("article_gap", "dup_eid", "dup_label", "label_order", "paragraph_gap")):
            flags[sr].append("numbering")
        if r["impossible_date"]:
            flags[sr].append("dates")
    review_ids = defaultdict(list)
    for r in review:
        review_ids[r["sr"]].append(r["versions"][0]["id"])
    for sr in sorted(leads):
        flags.setdefault(sr, []).append("review")
    for sr in skipped:
        flags[sr] = ["skipped", "empty" if sr in xml else "noXML"]
    assert len(published) == overview["corpus"]["acts_with_any_published"]
    assert sum("structural" in v for v in flags.values()) == f["with_headline_finding"]
    assert len(by_sr) + len(skipped) == f["acts_in_force"]
    return by_sr, {
        "snapshot": summary["snapshot"],
        "listed": f["acts_in_force"],
        "xml": len(xml),
        "parsed": len(by_sr),
        "published": len(published),
        "dates": dates,
        "evidence": evidence,
        "flags": flags,
        "review": len({(r["sr"], r["eid"]) for r in review}),
        "reviewActs": len(leads),
        "skippedUrls": skipped_urls,
        "reviewIds": review_ids,
    }


def references(by_sr):
    # Count distinct matching *target acts*, even if the same citation appears in two languages.
    # Keep one example of a citing number, so every square in the links view is traceable.
    targets = defaultdict(dict)
    for r in rows("fedrefs/refs.csv.gz"):
        if r["class"] != "ok":
            continue
        sr = r["target_sr"]
        assert by_sr.get(sr) == r["target_id"].replace("/", "_")
        targets[r["canton"]].setdefault(sr, r["number"])
    return targets


def build():
    by_sr, ch = federal()
    targets = references(by_sr)
    checked = defaultdict(lambda: defaultdict(list))
    for r in rows("consistency/acts.csv"):
        checked[r["canton"]][r["number"]].append(r["lang"])
    alerts = defaultdict(lambda: defaultdict(list))
    for source, classes, target in [
        ("fedrefs", {"act_repealed", "article_repealed", "article_absent"}, "target_sr"),
        ("canrefs", {"target_repealed", "target_not_in_force"}, "target"),
    ]:
        for r in rows(source + "/findings.csv"):
            if r["class"] in classes:
                alerts[r["canton"]][r["number"]].append(
                    [r["lang"], r["where"], r["class"], r[target], r["excerpt"]]
                )
    excerpts = {(r["canton"], r["number"]): r["excerpt"] for r in rows("dates/findings.csv")}
    portals = json.loads((CT / "dates/portal_check.json").read_text(encoding="utf8"))["items"]
    verified = {(r["canton"], r["number"]): r for r in portals if r["verdict"] == "official"}
    t = load("cantons/textchecks")["cantons"]
    cross = load("cantons/summary")
    data = {"federal": ch, "sourceDate": cross["sources"]["primary"]["snapshot_date"], "cantons": {}}
    conf = load("cantons/consistency")["cantons"]
    assert set(conf) == {item["id"] for item in load("canton_map")["cantons"]}
    for code, c in sorted(conf.items()):
        if c["status"] != "checked":
            assert code not in checked
            data["cantons"][code] = {"scope": "blocked" if "robots.txt" in c["reason"] else "pdf"}
            continue
        parsed = checked[code]
        assert len(parsed) == c["acts_checked"]
        assert sum(map(len, parsed.values())) == t[code]["dates"]["acts"]
        # Ticino: the official index of acts in force with its archived states (cantonal_status.py ti)
        # Zurich and Jura: each act's official page (act_pages.py); Neuchâtel and Schwyz: LexFind
        direct = c["source"] in ("ge-html", "vd-akn")
        has_table = (CT / f"status/{code}.csv").exists()
        scope = "subset" if direct else "index" if has_table else "nostatus"
        status = {}
        if scope != "nostatus":
            status = {r["number"]: r for r in rows(f"status/{code}.csv")}
            assert parsed.keys() <= status.keys()
            if scope == "index":
                assert all(r["source"] == STATUS_SOURCE.get(code, "lexwork") for r in status.values())
        live = {n for n, r in status.items() if r["official_status"] == "in_force"}
        matched = len(live & parsed.keys())
        if scope == "subset":
            assert live == parsed.keys()
        gaps = defaultdict(list)
        for r in c["article_gaps"]:
            gaps[r["number"]].append([r["lang"], r["from"], r["to"], r["portal"]])
        assert len(gaps) == c["acts_with_article_gap"] and gaps.keys() <= parsed.keys()
        official = {
            n for n, gs in gaps.items() if any(g[3] in ("official", "read_from_official") for g in gs)
        }
        dates = {r["number"]: [r["written"], r["where"]] for r in t[code]["dates"]["items"]}
        assert len(dates) == t[code]["dates"]["confirmed"] and dates.keys() <= live
        compared, confirmed = {}, {}
        if code in cross["cantons"]:
            details = load("cantons/acts_" + code.lower())
            compared = {r["number"]: r for r in details["acts"]}
            assert len(compared) == cross["cantons"][code]["acts"]["compared"]
            confirmed = {
                r["number"]: r["fid"] for r in details["findings"] if r["portal_status"] == "confirmed"
            }
        assert set(targets[code].values()) <= parsed.keys()
        if scope == "index":
            assert all(status[n]["official_status"] == "abrogated" for n in parsed.keys() - live)
        assert alerts[code].keys() <= parsed.keys()
        items = []
        for n in sorted(live | parsed.keys() | compared.keys(), key=order):
            r = status.get(n, {})
            item = {
                "number": n,
                "langs": sorted(parsed.get(n, [])),
                "status": r.get("official_status", "unknown"),
            }
            if r.get("page"):
                assert r["page"].startswith("https://")
                item["url"] = r["page"]
            if c["source"] == "ne-html":  # the official page the text was read from
                item["url"] = NE_PAGE + urllib.parse.quote(n) + ".htm"
            if r.get("title"):
                item["title"] = r["title"]
            if n in compared:
                item["compared"] = True
                item["titles"] = compared[n]["titles"]
            if n in confirmed:
                item["confirmed"] = confirmed[n]
            if n in gaps:
                item["gaps"] = gaps[n]
            if n in dates:
                item["date"] = dates[n]
                item["excerpt"] = excerpts[code, n]
                portal = verified[code, n]
                assert dates[n][0] in item["excerpt"] and dates[n][0] in portal["official_excerpt"]
                assert item["url"] == portal["official_page"]
            if n in alerts[code]:
                item["refs"] = alerts[code][n]
            items.append(item)
        info = {
            "scope": scope,
            "parsed": len(parsed),
            "languages": c["languages"],
            "listed": len(live) if scope == "index" else None,
            "matched": matched if scope == "index" else None,
            "versions": sum(map(len, parsed.values())),
            "gaps": len(gaps),
            "official": len(official) if status or scope == "nostatus" else None,
            "dates": dates,
            "compared": len(compared) or None,
            "confirmed": confirmed,
            "refs": len(alerts[code]) if status or scope == "nostatus" else None,
            "targets": len(targets[code]),
            "source": c["source"],
        }
        data["cantons"][code] = info
        yield code + ".json", {"acts": items, "targets": targets[code]}
    yield "index.json", data
    buf = io.StringIO(newline="")
    cols = [
        "canton",
        "scope",
        "listed",
        "matched",
        "parsed",
        "versions",
        "gaps",
        "official",
        "dates",
        "compared",
        "refs",
        "targets",
    ]
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(cols)
    for code, r in data["cantons"].items():
        writer.writerow([code] + [len(r[k]) if k == "dates" and k in r else r.get(k) for k in cols[1:]])
    yield "cantons.csv", buf.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not args.check:
        OUT.mkdir(parents=True, exist_ok=True)
    outputs = dict(build())
    for name, obj in outputs.items():
        path = OUT / name
        payload = (
            obj
            if isinstance(obj, str)
            else json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
        )
        if args.check:
            if not path.exists() or path.read_bytes() != payload.encode():
                raise SystemExit(f"Stale atlas file: {path}")
        else:
            path.write_bytes(payload.encode())
    print(f"{'Verified' if args.check else 'Wrote'} {len(outputs)} atlas files")
