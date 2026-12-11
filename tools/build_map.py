#!/usr/bin/env python3
"""Build simplified Swiss language-regions map data at site/data/language_map.json.

Usage (isolated, Python 3 standard library only):
    python3 -I tools/build_map.py            # build from .cache/map/
    python3 -I tools/build_map.py --fetch    # download official BFS sources to .cache/map/ first

Sources (official Swiss Federal Statistical Office / BFS, Swiss OGD OPEN-BY):
- Geodata: Kartengeometrien ThemaKart - Set 2026 (BFS asset 36390072, mb-x-00.07.01.01-26)
  - Language regions: 2026_GEOM_TK/03_ANAL/Gesamtfläche_gf/K4_sprg20220501_gf/K4sprg20220501gf_ch2007Poly
  - Major lakes:      2026_GEOM_TK/00_TOPO/K4_seenyyyymmdd/k4seenyyyymmdd11_ch2007Poly
- Population by language region: BFS STATPOP DF_STATPOP_REGLING_PERM (2025 definitive)

Design guarantees:
- Deterministic output: consecutive runs produce byte-identical site/data/language_map.json.
- Topology-preserving Douglas-Peucker simplification so shared borders between adjacent
  language regions share identical vertices with zero gaps or slivers.
- No third-party packages; no personal data or local filesystem paths in output.
"""

import argparse
import collections
import csv
import json
import math
import struct
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE_MAP = ROOT / ".cache" / "map"
OUT_PATH = ROOT / "site" / "data" / "language_map.json"

THEMAKART_ZIP = CACHE_MAP / "themakart-2026.zip"
STATPOP_CSV = CACHE_MAP / "statpop_regling_2025.csv"

THEMAKART_URL = "https://dam-api.bfs.admin.ch/hub/api/dam/assets/36390072/master"
STATPOP_URL = (
    "https://disseminate.stats.swiss/rest/data/"
    "CH1.STATPOP,DF_STATPOP_REGLING_PERM,1.0.0/._T._T._T.A"
    "?startPeriod=2025&endPeriod=2025&dimensionAtObservation=AllDimensions"
)

SPRG_BASE = (
    "2026_GEOM_TK/03_ANAL/Gesamtfl\u00e4che_gf/"
    "K4_sprg20220501_gf/K4sprg20220501gf_ch2007Poly"
)
LAKES_BASE = "2026_GEOM_TK/00_TOPO/K4_seenyyyymmdd/k4seenyyyymmdd11_ch2007Poly"

BFS_ID_TO_LANG = {
    "1": "de",
    "2": "fr",
    "3": "it",
    "4": "rm",
}
LANG_ORDER = ("de", "fr", "it", "rm")

# Simplification tolerances in CH1903+ LV95 meters (Switzerland is ~349 km wide;
# at viewBox width 600, 1 px ~= 605 m).
REGION_EPS_M = 450.0
LAKE_EPS_M = 400.0

SVG_WIDTH = 600
SVG_HEIGHT = 390
SVG_PAD = 12.0


def fail(msg: str) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def fetch_sources() -> None:
    CACHE_MAP.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": "Mozilla/5.0"}

    if not THEMAKART_ZIP.exists():
        req = urllib.request.Request(THEMAKART_URL, headers=headers)
        with urllib.request.urlopen(req, timeout=60) as resp:
            THEMAKART_ZIP.write_bytes(resp.read())

    if not STATPOP_CSV.exists():
        req = urllib.request.Request(
            STATPOP_URL,
            headers={
                **headers,
                "Accept": "application/vnd.sdmx.data+csv;version=1.0.0;labels=both",
            },
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            STATPOP_CSV.write_bytes(resp.read())


def read_dbf(data: bytes) -> list[dict[str, str]]:
    num_rec = struct.unpack("<I", data[4:8])[0]
    header_len = struct.unpack("<H", data[8:10])[0]
    fields: list[tuple[str, int]] = []
    pos = 32
    while pos < header_len - 1 and data[pos] != 0x0D:
        name = data[pos : pos + 11].split(b"\x00")[0].decode("ascii")
        flen = data[pos + 16]
        fields.append((name, flen))
        pos += 32

    records: list[dict[str, str]] = []
    offset = header_len
    for _ in range(num_rec):
        flag = data[offset]
        offset += 1
        rec: dict[str, str] = {}
        for name, flen in fields:
            rec[name] = data[offset : offset + flen].decode("utf-8", errors="replace").strip()
            offset += flen
        if flag != 0x2A:  # skip deleted records
            records.append(rec)
    return records


def read_shp_polygons(data: bytes) -> tuple[tuple[float, float, float, float], list[list[list[tuple[float, float]]]]]:
    file_code = struct.unpack(">I", data[0:4])[0]
    if file_code != 9994:
        fail(f"Invalid Shapefile header code: {file_code}")
    bbox = struct.unpack("<4d", data[36:68])
    shapes: list[list[list[tuple[float, float]]]] = []
    pos = 100
    while pos < len(data):
        _, content_len = struct.unpack(">II", data[pos : pos + 8])
        pos += 8
        rec_end = pos + content_len * 2
        stype = struct.unpack("<I", data[pos : pos + 4])[0]
        if stype == 5:  # Polygon
            num_parts, num_pts = struct.unpack("<II", data[pos + 36 : pos + 44])
            parts = list(struct.unpack(f"<{num_parts}I", data[pos + 44 : pos + 44 + 4 * num_parts]))
            pts_off = pos + 44 + 4 * num_parts
            pts = [
                struct.unpack("<2d", data[pts_off + 16 * i : pts_off + 16 * (i + 1)])
                for i in range(num_pts)
            ]
            rings = []
            for i, start in enumerate(parts):
                end = parts[i + 1] if i + 1 < num_parts else num_pts
                rings.append(pts[start:end])
            shapes.append(rings)
        else:
            shapes.append([])
        pos = rec_end
    return bbox, shapes


def quantize_ring(ring: list[tuple[float, float]]) -> list[tuple[int, int]]:
    """Quantize LV95 coordinates to nearest meter and remove consecutive duplicates."""
    pts: list[tuple[int, int]] = []
    for x, y in ring:
        p = (int(round(x)), int(round(y)))
        if not pts or pts[-1] != p:
            pts.append(p)
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()
    return pts


def perp_dist_sq(p: tuple[int, int], a: tuple[int, int], b: tuple[int, int]) -> float:
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    if dx == 0 and dy == 0:
        return float((p[0] - a[0]) ** 2 + (p[1] - a[1]) ** 2)
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    proj_x = a[0] + t * dx
    proj_y = a[1] + t * dy
    return (p[0] - proj_x) ** 2 + (p[1] - proj_y) ** 2


def douglas_peucker(pts: list[tuple[int, int]], eps: float) -> list[tuple[int, int]]:
    """Iterative Douglas-Peucker simplification for an open polyline."""
    n = len(pts)
    if n <= 2:
        return list(pts)
    eps_sq = eps * eps
    keep = [False] * n
    keep[0] = True
    keep[n - 1] = True
    stack = [(0, n - 1)]
    while stack:
        lo, hi = stack.pop()
        if hi - lo <= 1:
            continue
        a = pts[lo]
        b = pts[hi]
        max_d = -1.0
        max_i = -1
        for i in range(lo + 1, hi):
            d = perp_dist_sq(pts[i], a, b)
            if d > max_d:
                max_d = d
                max_i = i
        if max_d > eps_sq and max_i != -1:
            keep[max_i] = True
            stack.append((lo, max_i))
            stack.append((max_i, hi))
    return [pts[i] for i in range(n) if keep[i]]


def simplify_arc_canonical(arc: list[tuple[int, int]], eps: float) -> list[tuple[int, int]]:
    """Simplify an open arc identically regardless of traversal direction."""
    rev = list(reversed(arc))
    if rev < arc:
        simp = douglas_peucker(rev, eps)
        simp.reverse()
        return simp
    return douglas_peucker(arc, eps)


def simplify_closed_ring_free(pts: list[tuple[int, int]], eps: float) -> list[tuple[int, int]]:
    """Simplify a closed ring with no shared junctions by splitting at two extremal vertices."""
    n = len(pts)
    if n <= 4:
        return pts
    # Pick lexicographically smallest vertex, then farthest vertex from it (deterministic).
    i0 = min(range(n), key=lambda i: pts[i])
    p0 = pts[i0]
    i1 = max(range(n), key=lambda i: ((pts[i][0] - p0[0]) ** 2 + (pts[i][1] - p0[1]) ** 2, pts[i]))
    if i1 == i0:
        return pts
    # Rotate so i0 is at index 0
    rot = pts[i0:] + pts[:i0]
    split = (i1 - i0) % n
    arc1 = rot[: split + 1]
    arc2 = rot[split:] + [rot[0]]
    s1 = simplify_arc_canonical(arc1, eps)
    s2 = simplify_arc_canonical(arc2, eps)
    merged = s1[:-1] + s2[:-1]
    return merged if len(merged) >= 3 else pts


def simplify_regions_topology_preserving(
    regions_rings: dict[str, list[list[tuple[int, int]]]],
    eps: float,
) -> dict[str, list[list[tuple[int, int]]]]:
    """Simplify polygon rings while preserving exact shared borders across all regions."""
    neighbors: dict[tuple[int, int], set[tuple[int, int]]] = collections.defaultdict(set)
    owners: dict[tuple[int, int], set[str]] = collections.defaultdict(set)

    for lang, rings in regions_rings.items():
        for ring in rings:
            n = len(ring)
            if n < 3:
                continue
            for i in range(n):
                u = ring[i]
                v = ring[(i + 1) % n]
                if u != v:
                    neighbors[u].add(v)
                    neighbors[v].add(u)
                owners[u].add(lang)

    # Pin any vertex where >= 3 edges meet OR where adjacent region ownership changes.
    pinned: set[tuple[int, int]] = set()
    for v, nbrs in neighbors.items():
        if len(nbrs) != 2:
            pinned.add(v)
        else:
            v_own = owners[v]
            if any(owners[u] != v_own for u in nbrs):
                pinned.add(v)

    arc_cache: dict[tuple[tuple[int, int], ...], list[tuple[int, int]]] = {}

    def get_simplified_arc(arc: list[tuple[int, int]]) -> list[tuple[int, int]]:
        key = tuple(arc)
        if key not in arc_cache:
            arc_cache[key] = simplify_arc_canonical(arc, eps)
        return arc_cache[key]

    out: dict[str, list[list[tuple[int, int]]]] = {}
    for lang in LANG_ORDER:
        simp_rings: list[list[tuple[int, int]]] = []
        for ring in regions_rings[lang]:
            n = len(ring)
            if n < 3:
                continue
            pin_indices = [i for i, p in enumerate(ring) if p in pinned]
            if len(pin_indices) < 2:
                sring = simplify_closed_ring_free(ring, eps)
            else:
                sring = []
                m = len(pin_indices)
                for k in range(m):
                    a_idx = pin_indices[k]
                    b_idx = pin_indices[(k + 1) % m]
                    if b_idx > a_idx:
                        arc = ring[a_idx : b_idx + 1]
                    else:
                        arc = ring[a_idx:] + ring[: b_idx + 1]
                    sarc = get_simplified_arc(arc)
                    sring.extend(sarc[:-1])
            if len(sring) >= 3:
                simp_rings.append(sring)
        out[lang] = simp_rings
    return out


def fmt_coord(val: float) -> str:
    r = round(val, 1)
    if r == 0.0:
        return "0"
    if r == math.trunc(r):
        return str(int(r))
    return f"{r:.1f}"


def rings_to_svg_path(
    rings: list[list[tuple[int, int]]],
    min_x: float,
    max_y: float,
    scale: float,
    off_x: float,
    off_y: float,
) -> str:
    cmds: list[str] = []
    for ring in rings:
        pts_svg: list[tuple[str, str]] = []
        for x, y in ring:
            sx = fmt_coord(off_x + (x - min_x) * scale)
            sy = fmt_coord(off_y + (max_y - y) * scale)
            if not pts_svg or pts_svg[-1] != (sx, sy):
                pts_svg.append((sx, sy))
        if len(pts_svg) > 1 and pts_svg[0] == pts_svg[-1]:
            pts_svg.pop()
        if len(pts_svg) < 3:
            continue
        seg = [f"M{pts_svg[0][0]} {pts_svg[0][1]}"]
        for sx, sy in pts_svg[1:]:
            seg.append(f"L{sx} {sy}")
        seg.append("Z")
        cmds.append("".join(seg))
    return "".join(cmds)


def load_statpop() -> tuple[int, dict[str, int]]:
    if not STATPOP_CSV.exists():
        fail(f"Missing {STATPOP_CSV}; run with --fetch to download official BFS STATPOP data.")
    total = None
    by_lang: dict[str, int] = {}
    with STATPOP_CSV.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        # Find the linguistic-region column regardless of labels=both suffix
        reg_col = next((c for c in (reader.fieldnames or []) if c.startswith("REG_LING")), None)
        val_col = next((c for c in (reader.fieldnames or []) if c == "OBS_VALUE"), None)
        if not reg_col or not val_col:
            fail(f"Unexpected STATPOP CSV columns: {reader.fieldnames}")
        for row in reader:
            code = row[reg_col].split(":", 1)[0].strip()
            val = int(round(float(row[val_col])))
            if code == "_T":
                total = val
            elif code in BFS_ID_TO_LANG:
                by_lang[BFS_ID_TO_LANG[code]] = val

    if total is None or set(by_lang.keys()) != set(LANG_ORDER):
        fail(f"Incomplete STATPOP totals: total={total}, by_lang={by_lang}")
    if sum(by_lang.values()) != total:
        fail(f"STATPOP region sum {sum(by_lang.values())} != total {total}")
    return total, by_lang


def main() -> None:
    parser = argparse.ArgumentParser(description="Build simplified Swiss language regions map JSON.")
    parser.add_argument("--fetch", action="store_true", help="Download official BFS files to .cache/map/")
    args = parser.parse_args()

    if args.fetch:
        fetch_sources()

    if not THEMAKART_ZIP.exists():
        fail(f"Missing {THEMAKART_ZIP}; run with --fetch to download official BFS ThemaKart Set 2026.")

    pop_total, pop_by_lang = load_statpop()

    with zipfile.ZipFile(THEMAKART_ZIP) as zf:
        sprg_recs = read_dbf(zf.read(SPRG_BASE + ".dbf"))
        sprg_bbox, sprg_shapes = read_shp_polygons(zf.read(SPRG_BASE + ".shp"))
        lake_bbox, lake_shapes = read_shp_polygons(zf.read(LAKES_BASE + ".shp"))

    if len(sprg_recs) != len(sprg_shapes):
        fail(f"DBF/SHP record count mismatch: {len(sprg_recs)} vs {len(sprg_shapes)}")

    regions_raw: dict[str, list[list[tuple[int, int]]]] = {}
    for rec, rings in zip(sprg_recs, sprg_shapes):
        bfs_id = rec["id"].strip()
        if bfs_id not in BFS_ID_TO_LANG:
            fail(f"Unexpected BFS language region id: {rec}")
        lang = BFS_ID_TO_LANG[bfs_id]
        qrings = [quantize_ring(r) for r in rings]
        regions_raw[lang] = [r for r in qrings if len(r) >= 3]

    if set(regions_raw.keys()) != set(LANG_ORDER):
        fail(f"Missing language regions: got {sorted(regions_raw.keys())}")

    lakes_raw: list[list[tuple[int, int]]] = []
    for rings in lake_shapes:
        for r in rings:
            qr = quantize_ring(r)
            if len(qr) >= 3:
                lakes_raw.append(qr)

    # Simplify language regions with shared-border preservation
    regions_simp = simplify_regions_topology_preserving(regions_raw, REGION_EPS_M)
    lakes_simp = [simplify_closed_ring_free(r, LAKE_EPS_M) for r in lakes_raw]
    lakes_simp = [r for r in lakes_simp if len(r) >= 3]

    # Unified LV95 bounding box across language regions and major lakes
    min_x = min(sprg_bbox[0], lake_bbox[0])
    min_y = min(sprg_bbox[1], lake_bbox[1])
    max_x = max(sprg_bbox[2], lake_bbox[2])
    max_y = max(sprg_bbox[3], lake_bbox[3])

    span_x = max_x - min_x
    span_y = max_y - min_y
    inner_w = SVG_WIDTH - 2 * SVG_PAD
    inner_h = SVG_HEIGHT - 2 * SVG_PAD
    scale = min(inner_w / span_x, inner_h / span_y)
    used_w = span_x * scale
    used_h = span_y * scale
    off_x = (SVG_WIDTH - used_w) / 2.0
    off_y = (SVG_HEIGHT - used_h) / 2.0

    regions_out = []
    total_pts = 0
    for lang in LANG_ORDER:
        bfs_id = next(k for k, v in BFS_ID_TO_LANG.items() if v == lang)
        rings = regions_simp[lang]
        total_pts += sum(len(r) for r in rings)
        d = rings_to_svg_path(rings, min_x, max_y, scale, off_x, off_y)
        pop = pop_by_lang[lang]
        share_pct = round((pop * 100.0) / pop_total, 1)
        regions_out.append(
            {
                "id": lang,
                "bfs_id": bfs_id,
                "population": pop,
                "share_pct": share_pct,
                "d": d,
            }
        )

    lakes_d = rings_to_svg_path(lakes_simp, min_x, max_y, scale, off_x, off_y)
    lake_pts = sum(len(r) for r in lakes_simp)

    payload = {
        "viewBox": f"0 0 {SVG_WIDTH} {SVG_HEIGHT}",
        "width": SVG_WIDTH,
        "height": SVG_HEIGHT,
        "regions": regions_out,
        "lakes_d": lakes_d,
        "population_total": pop_total,
        "population_year": 2025,
        "source": {
            "geodata": "BFS / OFS ThemaKart Set 2026 (Sprachgebiete 2020/2022, K4)",
            "geodata_url": "https://www.bfs.admin.ch/asset/de/36390072",
            "population": "BFS / OFS STATPOP (DF_STATPOP_REGLING_PERM, 2025)",
            "population_url": "https://www.bfs.admin.ch/asset/en/DF_STATPOP_REGLING_PERM",
            "license": "Swiss OGD (OPEN-BY)",
        },
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    OUT_PATH.write_text(text + "\n", encoding="utf-8")

    size = OUT_PATH.stat().st_size
    if size >= 150 * 1024:
        fail(f"Output exceeds 150 KB budget: {size} bytes")
    print(
        f"Wrote {OUT_PATH.relative_to(ROOT)}: {size:,} bytes "
        f"({total_pts} region vertices, {lake_pts} lake vertices)"
    )


if __name__ == "__main__":
    main()
