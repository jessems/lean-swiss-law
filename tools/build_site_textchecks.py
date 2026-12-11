#!/usr/bin/env python3
"""Site data for the cantonal text checks -> site/data/cantons/textchecks.json

    python3 -I tools/build_site_textchecks.py   (also called by tools/build_site.py)

One entry per canton (all 26): official status table, impossible dates, references to federal acts
and to acts of the same canton, each by class, with the published-as decision of every class.
Numbers come only from results/cantons/textchecks.json (tools/counts_textchecks.py). Deterministic.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "cantons" / "textchecks.json"
OUT = ROOT / "site" / "data" / "cantons" / "textchecks.json"
ALL = ["ZH", "BE", "LU", "UR", "SZ", "OW", "NW", "GL", "ZG", "FR", "SO", "BS", "BL", "SH", "AR", "AI",
       "SG", "GR", "AG", "TG", "TI", "VD", "VS", "NE", "GE", "JU"]


def published(classes):
    """{class: published_as} over the languages: findings only if every sampled language reaches the threshold."""
    out = {}
    for c in classes:
        if c["class"] in ("ok", "unresolved"):
            continue
        prev = out.get(c["class"])
        cur = c["published_as"]
        if c["published_as"] in ("kept apart",):
            continue
        out[c["class"]] = cur if prev is None or prev == cur else "unverified candidates"
    return out


def main():
    tc = json.loads(SRC.read_text())
    out = {"threshold": tc["threshold"], "seats": tc.get("council_seats", {}),
           "dates": {k: tc["dates"][k] for k in ("impossible", "portal_judged", "portal_same", "precision", "wilson_low", "wilson_high", "published_as")},
           "federal_dates": tc["dates"]["federal"],
           "fedrefs": {"classes": tc["fedrefs"]["classes"], "published": published(tc["fedrefs"]["classes"]),
                       "age_days": tc["fedrefs"].get("age_days", {})},
           "canrefs": {"classes": tc["canrefs"]["classes"], "published": published(tc["canrefs"]["classes"]),
                       "age_days": tc["canrefs"].get("age_days", {}), "not_checkable": tc["canrefs"].get("not_checkable", {})},
           "lean": tc["lean"], "cantons": {}}
    for ct in ALL:
        out["cantons"][ct] = {"status": tc["status"].get(ct),
                              "dates": tc["dates"]["cantons"].get(ct),
                              "fedrefs": tc["fedrefs"]["cantons"].get(ct),
                              "canrefs": tc["canrefs"]["cantons"].get(ct)}
    OUT.write_text(json.dumps(out, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
