#!/usr/bin/env python3
"""Build the simplified canton map for the dashboard: site/data/canton_map.json.

    python3 -I tools/build_canton_map.py

Source (official, Swiss Federal Statistical Office BFS, Swiss OGD OPEN-BY "open use, must provide
the source"): Kartengeometrien ThemaKart - Set 2026 (BFS asset 36390072, mb-x-00.07.01.01-26),
layer 01_INST/Gesamtfläche_gf/K4_kant20260101_gf/K4kant20260101gf_ch2007Poly (cantons, total
area, generalised, LV95), read from .cache/map/themakart-2026.zip (download: tools/build_map.py
--fetch). Reuses the shapefile reader and the topology-preserving simplification of
tools/build_map.py (shared borders keep identical vertices). Deterministic output; no paths.
"""
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_map as bm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "data" / "canton_map.json"
BASE = ("2026_GEOM_TK/01_INST/Gesamtfläche_gf/K4_kant20260101_gf/"
        "K4kant20260101gf_ch2007Poly")
EPS_M = 300.0
# BFS canton number -> abbreviation (official order of the Federal Constitution, Art. 1)
ABBR = {1: "ZH", 2: "BE", 3: "LU", 4: "UR", 5: "SZ", 6: "OW", 7: "NW", 8: "GL", 9: "ZG", 10: "FR",
        11: "SO", 12: "BS", 13: "BL", 14: "SH", 15: "AR", 16: "AI", 17: "SG", 18: "GR", 19: "AG",
        20: "TG", 21: "TI", 22: "VD", 23: "VS", 24: "NE", 25: "GE", 26: "JU"}


def main():
    zf = zipfile.ZipFile(bm.THEMAKART_ZIP)
    recs = bm.read_dbf(zf.read(BASE + ".dbf"))
    bbox, shapes = bm.read_shp_polygons(zf.read(BASE + ".shp"))
    if len(recs) != len(shapes) or len(recs) != 26:
        sys.exit(f"unexpected record count {len(recs)} / {len(shapes)}")
    raw = {}
    names = {}
    for rec, rings in zip(recs, shapes):
        ab = ABBR[int(rec["id"])]
        names[ab] = rec["name"].strip()
        raw[ab] = [q for q in (bm.quantize_ring(r) for r in rings) if len(q) >= 3]
    bm.LANG_ORDER = tuple(ABBR[n] for n in sorted(ABBR))  # the function iterates this global
    simp = bm.simplify_regions_topology_preserving(raw, EPS_M)
    # Same projection as site/data/language_map.json (tools/build_map.py): the bounding box is the
    # union of the language-region and lake layers, so the two maps can be overlaid exactly.
    sb, _ = bm.read_shp_polygons(zf.read(bm.SPRG_BASE + ".shp"))
    lb, _ = bm.read_shp_polygons(zf.read(bm.LAKES_BASE + ".shp"))
    min_x, min_y = min(sb[0], lb[0]), min(sb[1], lb[1])
    max_x, max_y = max(sb[2], lb[2]), max(sb[3], lb[3])
    w, h, pad = bm.SVG_WIDTH, bm.SVG_HEIGHT, bm.SVG_PAD
    scale = min((w - 2 * pad) / (max_x - min_x), (h - 2 * pad) / (max_y - min_y))
    off_x = (w - (max_x - min_x) * scale) / 2.0
    off_y = (h - (max_y - min_y) * scale) / 2.0
    out = []
    for num in sorted(ABBR):
        ab = ABBR[num]
        rings = simp[ab]
        # label point: centroid of the largest ring's vertices (simple, deterministic)
        big = max(rings, key=len)
        cx = sum(p[0] for p in big) / len(big)
        cy = sum(p[1] for p in big) / len(big)
        out.append({"id": ab, "bfs": num, "name": names[ab],
                    "d": bm.rings_to_svg_path(rings, min_x, max_y, scale, off_x, off_y),
                    "lx": round((cx - min_x) * scale + off_x, 1),
                    "ly": round((max_y - cy) * scale + off_y, 1)})
    doc = {"width": w, "height": h, "cantons": out,
           "source": {"dataset": "Kartengeometrien ThemaKart - Set 2026, cantons 2026-01-01 (generalised)",
                      "publisher": "Swiss Federal Statistical Office (BFS/OFS)",
                      "asset": "https://www.bfs.admin.ch/asset/de/36390072", "year": 2026,
                      "licence": "Swiss OGD OPEN-BY (open use, must provide the source)"}}
    data = json.dumps(doc, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    OUT.write_text(data, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(data.encode())} bytes")


if __name__ == "__main__":
    main()
