#!/usr/bin/env python3
"""Build static cantonal dashboard data under site/data/cantons/.

Usage (isolated, standard library only):
    python3 -I tools/build_site_cantons.py

Design guarantees:
- Deterministic, sorted output: consecutive runs produce byte-identical files.
- Every aggregate count is recomputed from results/cantons/*.csv(.gz) and
  cross-checked against results/counts_cantons.json; any mismatch exits non-zero.
- Never modifies federal files under site/data/.
- Relative paths only; no personal data or local home-directory paths are ever written.
- Gracefully handles optional future files:
    * results/cantons/portal_confirmation.json
    * council/cantons/precision.json
"""

import collections
import csv
import gzip
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
CANTONS_RES = RESULTS / "cantons"
COUNCIL_CANTONS = ROOT / "council" / "cantons"
CACHE_PRIMARY = ROOT / ".cache" / "cantons" / "primary"
OUT_DIR = ROOT / "site" / "data" / "cantons"

CANTONS = ("BE", "FR", "VS", "GR")
CANTON_LANGS = {
    "BE": ("de", "fr"),
    "FR": ("de", "fr"),
    "VS": ("de", "fr"),
    "GR": ("de", "it"),
}
PORTALS = {
    "BE": {"name": "BeLex", "host": "belex.sites.be.ch", "url": "https://www.belex.sites.be.ch"},
    "FR": {"name": "BDLF", "host": "bdlf.fr.ch", "url": "https://bdlf.fr.ch"},
    "VS": {"name": "Lex VS", "host": "lex.vs.ch", "url": "https://lex.vs.ch"},
    "GR": {"name": "GR-Lex", "host": "gr-lex.gr.ch", "url": "https://www.gr-lex.gr.ch"},
}

SLUG_RE = re.compile(r"[^A-Za-z0-9._-]")
NUM_TOKEN_RE = re.compile(r"(\d+|[^\d]+)")


def fail(msg: str) -> None:
    print(f"ERROR (build_site_cantons): {msg}", file=sys.stderr)
    sys.exit(1)


def check_eq(label: str, actual, expected) -> None:
    if actual != expected:
        fail(f"Consistency mismatch for {label}: computed {actual!r} != counts_cantons.json {expected!r}")


def slugify(number: str) -> str:
    return SLUG_RE.sub("_", number)


def num_sort_key(number: str, actid: str = ""):
    parts = []
    for tok in NUM_TOKEN_RE.findall(str(number or "")):
        if tok.isdigit():
            parts.append((0, int(tok), ""))
        else:
            parts.append((1, 0, tok.lower()))
    return (parts, str(actid))


def read_csv(path: Path, gz: bool = False):
    if not path.exists():
        return None
    opener = gzip.open if gz else open
    with opener(path, "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def read_json(path: Path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    disallowed = "/" + "Users" + "/"
    if disallowed in text:
        fail(f"Refusing to write absolute local home path to {path}")
    path.write_text(text, encoding="utf-8")


def parse_snapshot_cantons(path: Path) -> dict:
    """Parse SNAPSHOT_CANTONS into primary (benjamin-arfa/swiss-law, MIT)
    and second reader (jonashertner/swisslaw-git, CC0) provenance records."""
    if not path.exists():
        fail(f"Missing {path}")
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]

    primary = {
        "repo": "benjamin-arfa/swiss-law",
        "url": "https://github.com/benjamin-arfa/swiss-law",
        "licence": "MIT",
        "branch": "main",
        "commit": "",
        "commit_short": "",
        "commit_date": "",
        "snapshot_date": "",
    }
    second = {
        "repo": "jonashertner/swisslaw-git",
        "url": "https://github.com/jonashertner/swisslaw-git",
        "licence": "CC0",
        "copyright_note": "Texts of acts are not protected by copyright (Art. 5 URG).",
        "branch": "main",
        "commit": "",
        "commit_short": "",
        "version_date": "",
        "snapshot_date": "",
    }

    for ln in lines:
        m_hash = re.search(r"\b([0-9a-f]{40})\b", ln)
        m_clone = re.search(r"shallow clone (\d{4}-\d{2}-\d{2})", ln)
        if "benjamin-arfa/swiss-law" in ln:
            if m_hash:
                primary["commit"] = m_hash.group(1)
                primary["commit_short"] = m_hash.group(1)[:12]
            m_cdate = re.search(r"commit (\d{4}-\d{2}-\d{2})", ln)
            if m_cdate:
                primary["commit_date"] = m_cdate.group(1)
            if m_clone:
                primary["snapshot_date"] = m_clone.group(1)
        elif "swisslaw-git" in ln:
            if m_hash:
                second["commit"] = m_hash.group(1)
                second["commit_short"] = m_hash.group(1)[:12]
            m_vdate = re.search(r"last version date (\d{4}-\d{2}-\d{2})", ln)
            if m_vdate:
                second["version_date"] = m_vdate.group(1)
            if m_clone:
                second["snapshot_date"] = m_clone.group(1)

    if not primary["commit"] or not primary["snapshot_date"]:
        fail("Could not parse primary source commit/date from SNAPSHOT_CANTONS")
    if not second["commit"] or not second["snapshot_date"]:
        fail("Could not parse second reader commit/date from SNAPSHOT_CANTONS")

    if not primary["commit_date"]:
        fail("Could not parse primary source commit date from SNAPSHOT_CANTONS")
    return {
        # the snapshot of a finding is the date of the primary rendering's commit (its content);
        # the per-source `snapshot_date` is the day the shallow clone was made
        "snapshot_date": primary["commit_date"],
        "primary": primary,
        "second_reader": second,
    }


def normalize_not_compared_reason(cls: str, reason: str) -> str:
    r = (reason or "").strip()
    if cls == "not_in_force" or r.startswith("not in force"):
        if "repealed" in r:
            return "not_in_force_repealed"
        return "not_in_force"
    if cls == "missing_language" or r.startswith("missing language"):
        return r
    if cls == "version_mismatch" or r.startswith("versions differ"):
        return "versions_differ"
    if r.startswith("skipped: empty_tree"):
        return r
    return r or cls


def make_finding_id(cls: str, eid: str) -> str:
    h = hashlib.sha256(f"{cls}\0{eid}".encode("utf-8")).hexdigest()[:10]
    return f"{cls}_{h}"


def trim_text(s: str, max_len: int = 1200) -> str:
    s = (s or "").strip()
    if len(s) <= max_len:
        return s
    return s[: max_len - 1].rstrip() + "…"


def serialize_node(node: dict, is_target: bool = False) -> dict:
    return {
        "eid": node.get("eid", ""),
        "kind": node.get("kind", ""),
        "des": node.get("des", ""),
        "heading": trim_text(node.get("heading", ""), 300),
        "text": trim_text(node.get("text", ""), 1200),
        "live": bool(node.get("live", True)),
        "ctx": node.get("ctx", ""),
        "fn": [trim_text(x, 400) for x in (node.get("fn") or [])[:5]],
        "is_target": is_target,
    }


def extract_canton_excerpts(act_row: dict, finding_groups: list, langs: tuple) -> list:
    """Extract side-by-side provision + parent article excerpts from primary parsed JSON."""
    ct = act_row["canton"].lower()
    slug = slugify(act_row["number"])
    parsed = {}
    by_eid = {}
    children_by_parent = {}
    order_idx = {}

    for l in langs:
        p = CACHE_PRIMARY / ct / slug / f"{l}.json"
        if not p.exists():
            fail(f"Missing primary parsed JSON for {act_row['actid']} ({l}): {p}")
        data = read_json(p)
        nodes = data.get("nodes") or []
        parsed[l] = nodes
        by_eid[l] = {n["eid"]: n for n in nodes}
        order_idx[l] = {n["eid"]: i for i, n in enumerate(nodes)}
        cbp = collections.defaultdict(list)
        for n in nodes:
            cbp[n.get("parent") or ""].append(n)
        children_by_parent[l] = cbp

    out_findings = []
    for fg in finding_groups:
        eid = fg["eid"]
        cls = fg["cls"]

        # Choose a reference language where eid is present
        ref_lang = None
        for l in langs:
            if eid in by_eid[l]:
                ref_lang = l
                break

        art_eid = eid.split("/", 1)[0] if eid.startswith("art_") else ""
        parent_eid = ""
        if ref_lang is not None:
            parent_eid = by_eid[ref_lang][eid].get("parent") or ""
        elif "/" in eid:
            parent_eid = eid.rsplit("/", 1)[0]

        # Reference sibling order for placing the absent placeholder box
        ref_sib_eids = []
        if ref_lang is not None and parent_eid:
            ref_sib_eids = [n["eid"] for n in children_by_parent[ref_lang].get(parent_eid, [])]

        excerpts = {}
        for l in langs:
            node = by_eid[l].get(eid)
            art_node = by_eid[l].get(art_eid) if art_eid else None
            parent_article = None
            if art_node is not None and art_eid != eid:
                parent_article = {
                    "eid": art_node["eid"],
                    "des": art_node.get("des", ""),
                    "heading": trim_text(art_node.get("heading", ""), 300),
                    "text": trim_text(art_node.get("text", ""), 800),
                    "live": bool(art_node.get("live", True)),
                    "fn": [trim_text(x, 400) for x in (art_node.get("fn") or [])[:3]],
                }

            items = []
            omitted_before = 0
            omitted_after = 0
            insert_idx = 0

            if parent_eid and parent_eid in by_eid[l]:
                sibs = children_by_parent[l].get(parent_eid, [])
                if node is not None:
                    t_idx = next((i for i, n in enumerate(sibs) if n["eid"] == eid), 0)
                    lo = max(0, t_idx - 2)
                    hi = min(len(sibs), t_idx + 3)
                    omitted_before = lo
                    omitted_after = len(sibs) - hi
                    items = [serialize_node(n, is_target=(n["eid"] == eid)) for n in sibs[lo:hi]]
                    insert_idx = -1
                else:
                    # Place absent box at expected sibling index based on ref_sib_eids
                    if eid in ref_sib_eids:
                        ref_pos = ref_sib_eids.index(eid)
                        before_set = set(ref_sib_eids[:ref_pos])
                        exp = 0
                        for i, n in enumerate(sibs):
                            if n["eid"] in before_set:
                                exp = i + 1
                    else:
                        exp = len(sibs)
                    lo = max(0, exp - 2)
                    hi = min(len(sibs), exp + 2)
                    omitted_before = lo
                    omitted_after = len(sibs) - hi
                    items = [serialize_node(n, is_target=False) for n in sibs[lo:hi]]
                    insert_idx = exp - lo
            else:
                # Top-level article / heading or parent itself is absent in this language
                if node is not None:
                    items = [serialize_node(node, is_target=True)]
                    # If article has no own text, show up to 3 direct children for context
                    if node.get("kind") == "article" and not (node.get("text") or "").strip():
                        kids = children_by_parent[l].get(eid, [])
                        for kn in kids[:3]:
                            items.append(serialize_node(kn, is_target=False))
                        omitted_after = max(0, len(kids) - 3)
                    insert_idx = -1
                else:
                    # Try to show 1 neighbouring node before & after if matched in ref_lang
                    if ref_lang is not None and eid in order_idx[ref_lang]:
                        rnodes = parsed[ref_lang]
                        rpos = order_idx[ref_lang][eid]
                        prev_n = None
                        for j in range(rpos - 1, max(-1, rpos - 8), -1):
                            cand = by_eid[l].get(rnodes[j]["eid"])
                            if cand is not None:
                                prev_n = cand
                                break
                        next_n = None
                        for j in range(rpos + 1, min(len(rnodes), rpos + 8)):
                            cand = by_eid[l].get(rnodes[j]["eid"])
                            if cand is not None:
                                next_n = cand
                                break
                        if prev_n is not None:
                            items.append(serialize_node(prev_n, is_target=False))
                            insert_idx = 1
                        else:
                            insert_idx = 0
                        if next_n is not None and (prev_n is None or next_n["eid"] != prev_n["eid"]):
                            items.append(serialize_node(next_n, is_target=False))
                    else:
                        insert_idx = 0

            excerpts[l] = {
                "present": node is not None,
                "live": (bool(node.get("live", True)) if node is not None else None),
                "parent_article": parent_article,
                "items": items,
                "insert_idx": insert_idx,
                "omitted_before": omitted_before,
                "omitted_after": omitted_after,
            }

        out_findings.append(
            {
                "fid": fg["fid"],
                "cls": cls,
                "eid": eid,
                "kind": fg["kind"],
                "des": fg["des"],
                "ctx": fg["ctx"],
                "id_kind": fg["id_kind"],
                "group": fg["group"],
                "is_headline": fg["is_headline"],
                "second_status": fg["second_status"],
                "second_reason": fg["second_reason"],
                "pairs": fg["pairs"],
                "portal_status": fg.get("portal_status", "not_checked"),
                "portal_urls": {l: act_row.get(f"url_{l}", "") for l in langs},
                "excerpts": excerpts,
            }
        )

    return out_findings


def _to_pct_triple(rate, lo, hi):
    """Normalize a (rate, wilson_low, wilson_high) triple to 0..100 percentages."""
    vals = [v for v in (rate, lo, hi) if isinstance(v, (int, float))]
    if not vals:
        return (None, None, None)
    # Treat as 0..1 proportion only when all present values are <= 1.0 and at least one is in (0, 1)
    is_prop = all(0.0 <= v <= 1.0 for v in vals) and any(0.0 < v < 1.0 for v in vals)
    mult = 100.0 if is_prop else 1.0
    def conv(v):
        return round(float(v) * mult, 1) if isinstance(v, (int, float)) else None
    return (conv(rate), conv(lo), conv(hi))


def load_optional_portal_confirmation() -> dict:
    p = CANTONS_RES / "portal_confirmation.json"
    if not p.exists():
        return {"available": False, "cantons": {}}
    raw = read_json(p)
    by_ct = {}
    src = raw.get("cantons") if isinstance(raw, dict) and isinstance(raw.get("cantons"), dict) else raw
    raw_items = raw.get("items") if isinstance(raw, dict) and isinstance(raw.get("items"), list) else []
    items_by_ct = collections.Counter(str(it.get("canton", "")).upper() for it in raw_items if isinstance(it, dict))

    if isinstance(src, dict):
        for ct in CANTONS:
            entry = src.get(ct) or src.get(ct.lower())
            if not isinstance(entry, dict):
                continue
            if "headline" in entry or "all_html_findings" in entry:
                hl = entry.get("headline") or {}
                ah = entry.get("all_html_findings") or {}
                hl_counts = hl.get("counts") or {}
                ah_counts = ah.get("counts") or {}
                hl_checked = int(hl.get("checked") or 0)
                ah_checked = int(ah.get("checked") or 0)

                if hl_checked > 0:
                    scope = "headline"
                    active_checked = hl_checked
                    active_counts = hl_counts
                    r_pct, lo_pct, hi_pct = _to_pct_triple(hl.get("rate"), hl.get("wilson_low"), hl.get("wilson_high"))
                elif ah_checked > 0:
                    scope = "all_html_findings"
                    active_checked = ah_checked
                    active_counts = ah_counts
                    r_pct, lo_pct, hi_pct = _to_pct_triple(ah.get("rate"), ah.get("wilson_low"), ah.get("wilson_high"))
                else:
                    scope = "none"
                    active_checked = 0
                    active_counts = {}
                    r_pct, lo_pct, hi_pct = (None, None, None)

                rs = entry.get("recall_sample") or None
                recall_obj = None
                if isinstance(rs, dict):
                    _, rs_lo, rs_hi = _to_pct_triple(None, rs.get("share_wilson_low"), rs.get("share_wilson_high"))
                    recall_obj = {
                        "acts": int(rs.get("acts") or 0),
                        "acts_with_official_differences": int(rs.get("acts_with_official_differences") or 0),
                        "official_differences": int(rs.get("official_differences") or 0),
                        "in_kernel_lists": int(rs.get("in_kernel_lists") or 0),
                        "share_wilson_low_pct": rs_lo,
                        "share_wilson_high_pct": rs_hi,
                    }

                by_ct[ct] = {
                    "available": True,
                    "scope": scope,
                    "sampled": active_checked,
                    "confirmed": int(active_counts.get("confirmed") or 0),
                    "not_confirmed": int(active_counts.get("not_confirmed") or 0),
                    "not_found": int(active_counts.get("not_found") or 0),
                    "rate": r_pct,
                    "wilson_low": lo_pct,
                    "wilson_high": hi_pct,
                    "headline_checked": hl_checked,
                    "all_html_checked": ah_checked,
                    "pdf_findings_not_checkable": int(entry.get("pdf_findings_not_checkable") or 0),
                    "recall_sample": recall_obj,
                    "items_count": int(items_by_ct.get(ct, 0)),
                }
            else:
                r_pct, lo_pct, hi_pct = _to_pct_triple(entry.get("rate"), entry.get("wilson_low"), entry.get("wilson_high"))
                by_ct[ct] = {
                    "available": True,
                    "scope": "flat",
                    "sampled": int(entry.get("sampled") or 0),
                    "confirmed": int(entry.get("confirmed") or 0),
                    "not_confirmed": int(entry.get("not_confirmed") or 0),
                    "not_found": int(entry.get("not_found") or 0),
                    "rate": r_pct,
                    "wilson_low": lo_pct,
                    "wilson_high": hi_pct,
                    "headline_checked": int(entry.get("sampled") or 0),
                    "all_html_checked": int(entry.get("sampled") or 0),
                    "pdf_findings_not_checkable": 0,
                    "recall_sample": None,
                    "items_count": len(entry.get("items") or []),
                }
    return {"available": bool(by_ct), "cantons": by_ct}


def load_optional_council_precision(counts_cantons: dict) -> dict:
    raw_items = []
    method = ""
    p = COUNCIL_CANTONS / "precision.json"
    if p.exists():
        raw = read_json(p)
        if isinstance(raw, list):
            raw_items = [x for x in raw if isinstance(x, dict)]
        elif isinstance(raw, dict):
            method = str(raw.get("method") or "")
            if isinstance(raw.get("precision"), list):
                raw_items = [x for x in raw["precision"] if isinstance(x, dict)]
            elif isinstance(raw.get("classes"), dict):
                for cls_name, val in sorted(raw["classes"].items()):
                    if isinstance(val, dict):
                        raw_items.append({"class": cls_name, **val})
            elif "judged" in raw or "precision" in raw:
                raw_items = [raw]
            else:
                for cls_name, val in sorted(raw.items()):
                    if isinstance(val, dict) and ("judged" in val or "precision" in val or "votes" in val):
                        raw_items.append({"class": cls_name, **val})
    elif counts_cantons.get("precision"):
        raw_items = list(counts_cantons["precision"])

    items = []
    by_canton = {ct: [] for ct in CANTONS}
    for it in raw_items:
        norm = dict(it)
        lo_raw = norm.get("wilson_low")
        hi_raw = norm.get("wilson_high")
        if isinstance(norm.get("interval"), (list, tuple)) and len(norm["interval"]) == 2:
            lo_raw, hi_raw = norm["interval"][0], norm["interval"][1]
        elif isinstance(norm.get("ci95"), (list, tuple)) and len(norm["ci95"]) == 2:
            lo_raw, hi_raw = norm["ci95"][0], norm["ci95"][1]
        p_pct, lo_pct, hi_pct = _to_pct_triple(norm.get("precision", norm.get("pct")), lo_raw, hi_raw)
        norm["precision_pct"] = p_pct
        norm["wilson_low_pct"] = lo_pct
        norm["wilson_high_pct"] = hi_pct
        items.append(norm)

        ct = str(norm.get("canton", "")).upper()
        if ct not in by_canton:
            cls_s = str(norm.get("class") or "")
            for cand_ct in CANTONS:
                if cls_s.endswith(f"_{cand_ct}") or cls_s.startswith(f"{cand_ct}_"):
                    ct = cand_ct
                    break
        if ct in by_canton:
            by_canton[ct].append(norm)

    return {
        "available": bool(items),
        "method": method,
        "items": items,
        "by_canton": by_canton,
    }


def summarize_pilot_portal(path: Path) -> dict:
    if not path.exists():
        return {"available": False, "acts_sampled": 0, "by_canton": {}}
    raw = read_json(path)
    acts = raw.get("acts") or []
    by_ct = collections.defaultdict(lambda: {"acts": 0, "exact_lang_matches": 0, "langs_checked": 0})
    for a in acts:
        ct = a.get("canton", "")
        by_ct[ct]["acts"] += 1
        for _l, info in (a.get("langs") or {}).items():
            by_ct[ct]["langs_checked"] += 1
            if not info.get("only_official") and not info.get("only_primary") and not info.get("live_disagree"):
                by_ct[ct]["exact_lang_matches"] += 1
    return {
        "available": True,
        "seed": raw.get("seed"),
        "acts_sampled": len(acts),
        "by_canton": dict(sorted(by_ct.items())),
    }


def main() -> None:
    counts_path = RESULTS / "counts_cantons.json"
    if not counts_path.exists():
        fail(f"Missing {counts_path}")
    counts = read_json(counts_path)

    sources = parse_snapshot_cantons(ROOT / "SNAPSHOT_CANTONS")

    acts = read_csv(CANTONS_RES / "acts.csv")
    not_compared = read_csv(CANTONS_RES / "not_compared.csv")
    findings = read_csv(CANTONS_RES / "findings.csv.gz", gz=True)
    corroboration = read_csv(CANTONS_RES / "corroboration.csv")
    provisions = read_csv(CANTONS_RES / "provisions.csv")
    theorems = read_csv(CANTONS_RES / "theorems.csv.gz", gz=True)

    for name, data in [
        ("acts.csv", acts),
        ("not_compared.csv", not_compared),
        ("findings.csv.gz", findings),
        ("provisions.csv", provisions),
        ("theorems.csv.gz", theorems),
    ]:
        if data is None:
            fail(f"Missing results/cantons/{name}")

    version_drift = read_json(CANTONS_RES / "version_drift_summary.json") if (CANTONS_RES / "version_drift_summary.json").exists() else {}
    romansh = read_json(CANTONS_RES / "romansh_summary.json") if (CANTONS_RES / "romansh_summary.json").exists() else {}
    pilot_portal = summarize_pilot_portal(CANTONS_RES / "pilot_portal_agreement.json")
    portal_conf = load_optional_portal_confirmation()
    # per-finding portal status (tools/portal_confirmation.py): confirmed | not_confirmed | not_found |
    # pdf_only; findings without an entry are `not_checked`
    _pc_path = CANTONS_RES / "portal_confirmation.json"
    portal_item = {}
    if _pc_path.exists():
        for it in read_json(_pc_path).get("items", []):
            portal_item[(it["actid"], it["src"], it["dst"], it["class"], it["eid"])] = it["portal"]
    council_prec = load_optional_council_precision(counts)

    # Cross-check Lean theorem totals
    check_eq("lean.theorems", len(theorems), counts["lean"]["theorems"])
    check_eq(
        "lean.cross_theorems",
        sum(1 for r in theorems if r["kind"] == "cross"),
        counts["lean"]["cross_theorems"],
    )

    theorem_by_act = {r["actid"]: r for r in theorems if r["kind"] == "cross"}
    prov_by_act = {r["actid"]: int(r["common_body_designation"]) for r in provisions}

    # Build corroboration lookup and verify 1-to-1 with findings
    corr_map = None
    if corroboration is not None:
        sk = "second_status" if corroboration and "second_status" in corroboration[0] else "arfa_status"
        rk = sk.replace("status", "reason")
        check_eq("corroboration.row_count", len(corroboration), len(findings))
        corr_map = {}
        for r in corroboration:
            key = (r["actid"], r["src"], r["dst"], r["class"], r["eid"])
            if key in corr_map:
                fail(f"Duplicate corroboration key: {key}")
            corr_map[key] = (r[sk], r.get(rk, ""))

    # Clean output directory cleanly so stale shards never remain
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    summary_cantons = {}
    search_rows = []
    total_finding_files = 0

    for ct in CANTONS:
        exp_ct = counts["cantons"][ct]
        langs = CANTON_LANGS[ct]

        ct_acts = [r for r in acts if r["canton"] == ct]
        ct_compared = [r for r in ct_acts if r["status"] == "checked"]
        ct_nc_acts = [r for r in ct_acts if r["status"] == "not_compared"]
        ct_nc_rows = [r for r in not_compared if r["canton"] == ct]
        ct_prov = [r for r in provisions if r["canton"] == ct]
        ct_findings = [r for r in findings if r["canton"] == ct]

        # Strict cross-checks against counts_cantons.json
        by_class = dict(sorted(collections.Counter(r["class"] for r in ct_acts).items()))
        compared_by_class = dict(sorted(collections.Counter(r["class"] for r in ct_compared).items()))
        check_eq(f"{ct}.acts.total", len(ct_acts), exp_ct["acts"]["total"])
        check_eq(f"{ct}.acts.compared", len(ct_compared), exp_ct["acts"]["compared"])
        check_eq(f"{ct}.acts.not_compared", len(ct_nc_acts), exp_ct["acts"]["not_compared"])
        check_eq(f"{ct}.not_compared.csv_rows", len(ct_nc_rows), exp_ct["acts"]["not_compared"])
        check_eq(f"{ct}.acts.quarantined", sum(1 for r in ct_acts if r["status"] == "quarantined"), exp_ct["acts"]["quarantined"])
        check_eq(f"{ct}.acts.dup_conflict", sum(1 for r in ct_compared if r["dup_conflict"] == "1"), exp_ct["acts"]["dup_conflict"])
        check_eq(f"{ct}.acts.by_class", by_class, exp_ct["acts"]["by_class"])
        check_eq(f"{ct}.acts.compared_by_class", compared_by_class, exp_ct["acts"]["compared_by_class"])

        prov_compared = sum(int(r["common_body_designation"]) for r in ct_prov if r["act_class"] == "html" and r["dup_conflict"] == "0")
        prov_dup = sum(int(r["common_body_designation"]) for r in ct_prov if r["act_class"] == "html" and r["dup_conflict"] == "1")
        prov_pdf = sum(int(r["common_body_designation"]) for r in ct_prov if r["act_class"] == "pdf")
        check_eq(f"{ct}.provisions.compared", prov_compared, exp_ct["provisions"]["compared"])
        check_eq(f"{ct}.provisions.html_dup_conflict", prov_dup, exp_ct["provisions"]["html_dup_conflict"])
        check_eq(f"{ct}.provisions.pdf", prov_pdf, exp_ct["provisions"]["pdf"])

        # Findings cross-checks
        cgp = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(int)))
        cg = collections.defaultdict(lambda: collections.defaultdict(int))
        cc = collections.defaultdict(lambda: collections.defaultdict(int))
        for r in ct_findings:
            pair = f"{r['src']}-{r['dst']}"
            cgp[r["class"]][r["group"]][pair] += 1
            cg[r["class"]][r["group"]] += 1
            cc[r["class"]][r["ctx"]] += 1

        plain_cgp = {k: {k2: dict(sorted(v2.items())) for k2, v2 in sorted(v.items())} for k, v in sorted(cgp.items())}
        plain_cg = {k: dict(sorted(v.items())) for k, v in sorted(cg.items())}
        plain_cc = {k: dict(sorted(v.items())) for k, v in sorted(cc.items())}
        check_eq(f"{ct}.findings.total", len(ct_findings), exp_ct["findings"]["total"])
        check_eq(f"{ct}.findings.by_class_group", plain_cg, exp_ct["findings"]["by_class_group"])
        check_eq(f"{ct}.findings.by_class_group_pair", plain_cgp, exp_ct["findings"]["by_class_group_pair"])
        check_eq(f"{ct}.findings.by_class_ctx", plain_cc, exp_ct["findings"]["by_class_ctx"])

        # Corroboration cross-check + strictly disjoint kept-apart partition
        cand_status = collections.Counter()
        cand_reasons = collections.Counter()
        all_corr_status = collections.Counter()
        all_corr_reasons = collections.Counter()
        hl_by_class = collections.defaultdict(int)
        hl_by_class_pair = collections.defaultdict(lambda: collections.defaultdict(int))

        ka_buckets = {
            "act_pdf": 0,
            "contexts": 0,
            "contexts_by_group": collections.Counter(),
            "dup_conflict": 0,
            "range_or_positional": 0,
            "contradicted": 0,
            "not_comparable": 0,
            "not_comparable_reasons": collections.Counter(),
            "other": 0,
        }

        findings_by_act = collections.defaultdict(list)
        findings_summary_rows = []

        for r in ct_findings:
            key = (r["actid"], r["src"], r["dst"], r["class"], r["eid"])
            st, why = corr_map.get(key, ("no_row", "")) if corr_map is not None else ("unavailable", "")
            all_corr_status[st] += 1
            if why:
                all_corr_reasons[f"{st}:{why}"] += 1

            grp = r["group"]
            is_hl = grp == "candidate" and st == "corroborated"
            if grp == "candidate":
                cand_status[st] += 1
                cand_reasons[f"{st}:{why}"] += 1
                if st == "corroborated":
                    hl_by_class[r["class"]] += 1
                    hl_by_class_pair[r["class"]][f"{r['src']}-{r['dst']}"] += 1
                elif st == "contradicted":
                    ka_buckets["contradicted"] += 1
                elif st == "not_comparable":
                    ka_buckets["not_comparable"] += 1
                    ka_buckets["not_comparable_reasons"][why or "unknown"] += 1
                else:
                    ka_buckets["other"] += 1
            elif grp == "act_pdf":
                ka_buckets["act_pdf"] += 1
            elif grp.startswith("ctx_"):
                ka_buckets["contexts"] += 1
                ka_buckets["contexts_by_group"][grp] += 1
            elif grp == "dup_conflict":
                ka_buckets["dup_conflict"] += 1
            elif grp == "range_or_positional" or grp.startswith("id_"):
                ka_buckets["range_or_positional"] += 1
            else:
                ka_buckets["other"] += 1

            findings_by_act[r["actid"]].append((r, st, why, is_hl))
            fid = make_finding_id(r["class"], r["eid"])
            findings_summary_rows.append(
                {
                    "fid": fid,
                    "actid": r["actid"],
                    "number": r["number"],
                    "slug": slugify(r["number"]),
                    "cls": r["class"],
                    "src": r["src"],
                    "dst": r["dst"],
                    "eid": r["eid"],
                    "kind": r["kind"],
                    "des": r["des"],
                    "ctx": r["ctx"],
                    "id_kind": r["id_kind"],
                    "act_class": r["act_class"],
                    "group": grp,
                    "is_headline": is_hl,
                    "second_status": st,
                    "second_reason": why,
                    "url_src": r["url_src"],
                    "url_dst": r["url_dst"],
                    "portal_status": portal_item.get((r["actid"], r["src"], r["dst"], r["class"], r["eid"]), "not_checked"),
                }
            )

        hl_total = sum(hl_by_class.values())
        hl_rate = round(1000.0 * hl_total / prov_compared, 4) if prov_compared else None

        if corr_map is not None:
            exp_corr = exp_ct["corroboration"]
            check_eq(f"{ct}.corroboration.available", True, exp_corr["available"])
            check_eq(f"{ct}.corroboration.candidates", sum(cand_status.values()), exp_corr["candidates"])
            check_eq(
                f"{ct}.corroboration.status",
                {k: cand_status[k] for k in ("corroborated", "contradicted", "not_comparable", "no_row")},
                exp_corr["status"],
            )
            check_eq(f"{ct}.corroboration.reasons", dict(sorted(cand_reasons.items())), exp_corr["reasons"])
            check_eq(f"{ct}.headline.total", hl_total, exp_corr["headline"]["total"])
            check_eq(f"{ct}.headline.by_class", dict(sorted(hl_by_class.items())), exp_corr["headline"]["by_class"])
            check_eq(
                f"{ct}.headline.by_class_pair",
                {k: dict(sorted(v.items())) for k, v in sorted(hl_by_class_pair.items())},
                exp_corr["headline"]["by_class_pair"],
            )
            check_eq(
                f"{ct}.headline.per_1000",
                hl_rate,
                exp_corr["headline"]["per_1000_compared_provisions"],
            )

        # Verify disjoint partition sums to findings.total
        kept_apart_total = (
            ka_buckets["act_pdf"]
            + ka_buckets["contexts"]
            + ka_buckets["dup_conflict"]
            + ka_buckets["range_or_positional"]
            + ka_buckets["contradicted"]
            + ka_buckets["not_comparable"]
            + ka_buckets["other"]
        )
        check_eq(f"{ct}.disjoint_partition", hl_total + kept_apart_total, len(ct_findings))

        # Not-compared breakdown by class and reason bucket
        nc_reason_counts = collections.Counter()
        for r in ct_nc_rows:
            bucket = normalize_not_compared_reason(r["class"], r["reason"])
            nc_reason_counts[(r["class"], bucket)] += 1
        nc_by_reason = [
            {"cls": c, "reason_key": b, "count": cnt}
            for (c, b), cnt in sorted(nc_reason_counts.items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1]))
        ]
        check_eq(f"{ct}.not_compared_breakdown_sum", sum(x["count"] for x in nc_by_reason), len(ct_nc_rows))

        # Build per-act list and on-demand findings files
        ct_compared_sorted = sorted(ct_compared, key=lambda r: num_sort_key(r["number"], r["actid"]))
        acts_list = []

        for r in ct_compared_sorted:
            aid = r["actid"]
            slug = slugify(r["number"])
            act_f_rows = findings_by_act.get(aid, [])
            hl_cnt = sum(1 for _fr, _st, _why, is_hl in act_f_rows if is_hl)
            ka_cnt = len(act_f_rows) - hl_cnt

            titles = {l: r.get(f"title_{l}", "") for l in langs}
            urls = {l: r.get(f"url_{l}", "") for l in langs}
            nodes = {l: int(r[f"nodes_{l}"]) if r.get(f"nodes_{l}") else 0 for l in langs}
            nodes_max = max(nodes.values()) if nodes else 0
            th = theorem_by_act.get(aid)
            mod_name = r.get("module") or (th["module"] if th else "")

            act_entry = {
                "actid": aid,
                "canton": ct,
                "number": r["number"],
                "slug": slug,
                "cls": r["class"],
                "version": r.get("version", ""),
                "dup_conflict": r.get("dup_conflict") == "1",
                "titles": titles,
                "urls": urls,
                "nodes": nodes,
                "nodes_max": nodes_max,
                "common_body_designation": prov_by_act.get(aid, 0),
                "module": f"ChLaw.Cantons.D.{mod_name}" if mod_name else "",
                "check_module": f"ChLaw.Cantons.C.{mod_name}" if mod_name else "",
                "theorem": f"ChLaw.Cantons.C.{mod_name}.{th['theorem']}" if (mod_name and th) else "",
                "findings_total": len(act_f_rows),
                "headline_total": hl_cnt,
                "kept_apart_total": ka_cnt,
            }
            acts_list.append(act_entry)

            # Add to cantonal search index
            search_rows.append(
                [
                    aid,
                    ct,
                    r["number"],
                    slug,
                    r["class"],
                    r.get("title_de", ""),
                    r.get("title_fr", ""),
                    r.get("title_it", ""),
                    nodes_max,
                    hl_cnt,
                    len(act_f_rows),
                ]
            )

            # Write per-act findings JSON on demand when act has findings
            if act_f_rows:
                # Group by (class, eid)
                grouped = collections.OrderedDict()
                for fr, st, why, is_hl in sorted(
                    act_f_rows, key=lambda x: (x[0]["class"], x[0]["eid"], x[0]["src"], x[0]["dst"])
                ):
                    gk = (fr["class"], fr["eid"])
                    if gk not in grouped:
                        grouped[gk] = {
                            "fid": make_finding_id(fr["class"], fr["eid"]),
                            "cls": fr["class"],
                            "eid": fr["eid"],
                            "kind": fr["kind"],
                            "des": fr["des"],
                            "ctx": fr["ctx"],
                            "id_kind": fr["id_kind"],
                            "group": fr["group"],
                            "is_headline": is_hl,
                            "second_status": st,
                            "second_reason": why,
                            "pairs": [],
                        }
                    grouped[gk]["pairs"].append([fr["src"], fr["dst"]])
                    ps = portal_item.get((fr["actid"], fr["src"], fr["dst"], fr["class"], fr["eid"]), "not_checked")
                    rank = ["confirmed", "not_confirmed", "not_found", "pdf_only", "not_checked"]
                    prev = grouped[gk].get("portal_status", "not_checked")
                    grouped[gk]["portal_status"] = min(prev, ps, key=rank.index)
                    if is_hl:
                        grouped[gk]["is_headline"] = True

                detailed_findings = extract_canton_excerpts(r, list(grouped.values()), langs)
                write_json(
                    OUT_DIR / "findings" / ct.lower() / f"{slug}.json",
                    {
                        "act": act_entry,
                        "languages": list(langs),
                        "portal": PORTALS[ct],
                        "findings": detailed_findings,
                    },
                )
                total_finding_files += 1

        # Sort findings_summary_rows and not_compared deterministically
        findings_summary_rows.sort(
            key=lambda x: (not x["is_headline"], num_sort_key(x["number"], x["actid"]), x["cls"], x["eid"], x["src"], x["dst"])
        )
        nc_list = [
            {
                "actid": r["actid"],
                "number": r["number"],
                "cls": r["class"],
                "reason": r["reason"],
                "reason_key": normalize_not_compared_reason(r["class"], r["reason"]),
                "langs_present": r["langs_present"],
                "versions": r["versions"],
            }
            for r in sorted(ct_nc_rows, key=lambda x: num_sort_key(x["number"], x["actid"]))
        ]

        write_json(
            OUT_DIR / f"acts_{ct.lower()}.json",
            {
                "canton": ct,
                "languages": list(langs),
                "portal": PORTALS[ct],
                "acts": acts_list,
                "not_compared": nc_list,
                "findings": findings_summary_rows,
            },
        )

        # Version drift slice for this canton
        vd_ct = (version_drift.get("cantons") or {}).get(ct) or {}
        drift_out = {
            "available": bool(vd_ct),
            "acts_in_both": vd_ct.get("acts_in_both", 0),
            "compared_in_both": vd_ct.get("compared_in_both", 0),
            "primary_newer_compared": vd_ct.get("primary_newer_than_second_compared", 0),
            "primary_newer_all": vd_ct.get("primary_newer_than_second_all", 0),
            "second_newer_compared": vd_ct.get("second_newer_than_primary_compared", 0),
            "second_newer_all": vd_ct.get("second_newer_than_primary_all", 0),
            "primary_only_compared": vd_ct.get("primary_only_compared", 0),
            "second_only_compared": vd_ct.get("second_only_compared", 0),
            "relation_compared": vd_ct.get("relation_compared", {}),
            "relation_all": vd_ct.get("relation_all", {}),
        }

        ct_portal_conf = portal_conf["cantons"].get(ct, {"available": False})

        summary_cantons[ct] = {
            "code": ct,
            "languages": list(langs),
            "portal": PORTALS[ct],
            "acts": {
                "total": len(ct_acts),
                "compared": len(ct_compared),
                "compared_by_class": compared_by_class,
                "by_class": by_class,
                "not_compared": len(ct_nc_acts),
                "quarantined": exp_ct["acts"]["quarantined"],
                "dup_conflict": exp_ct["acts"]["dup_conflict"],
            },
            "not_compared_by_reason": nc_by_reason,
            "provisions": {
                "compared": prov_compared,
                "html_dup_conflict": prov_dup,
                "pdf": prov_pdf,
                "definition": exp_ct["provisions"]["definition"],
            },
            "findings": {
                "total": len(ct_findings),
                "by_class_group": plain_cg,
                "by_class_group_pair": plain_cgp,
                "by_class_ctx": plain_cc,
            },
            "kept_apart": {
                "total": kept_apart_total,
                "act_pdf": ka_buckets["act_pdf"],
                "contexts": ka_buckets["contexts"],
                "contexts_by_group": dict(sorted(ka_buckets["contexts_by_group"].items())),
                "dup_conflict": ka_buckets["dup_conflict"],
                "range_or_positional": ka_buckets["range_or_positional"],
                "contradicted": ka_buckets["contradicted"],
                "not_comparable": ka_buckets["not_comparable"],
                "not_comparable_reasons": dict(sorted(ka_buckets["not_comparable_reasons"].items())),
                "other": ka_buckets["other"],
                "all_corroboration_status": dict(sorted(all_corr_status.items())),
                "all_corroboration_reasons": dict(sorted(all_corr_reasons.items())),
            },
            "corroboration": {
                "available": corr_map is not None,
                "candidates": sum(cand_status.values()),
                "status": {k: cand_status[k] for k in ("corroborated", "contradicted", "not_comparable", "no_row")},
                "reasons": dict(sorted(cand_reasons.items())),
                "headline": {
                    "total": hl_total,
                    "by_class": dict(sorted(hl_by_class.items())),
                    "by_class_pair": {k: dict(sorted(v.items())) for k, v in sorted(hl_by_class_pair.items())},
                    "per_1000_compared_provisions": hl_rate,
                    "definition": exp_ct["corroboration"]["headline"]["definition"]
                    if exp_ct.get("corroboration", {}).get("available")
                    else "group candidate AND second-reader status corroborated",
                },
            },
            "version_drift": drift_out,
            "portal_confirmation": ct_portal_conf,
            "precision": council_prec["by_canton"].get(ct, []),
        }

    # Write cantonal search index
    search_rows.sort(key=lambda row: (CANTONS.index(row[1]), num_sort_key(row[2], row[0])))
    write_json(
        OUT_DIR / "search_index.json",
        {
            "cols": ["actid", "canton", "number", "slug", "cls", "t_de", "t_fr", "t_it", "nodes_max", "hl", "f_total"],
            "rows": search_rows,
        },
    )

    # Write cantonal summary.json
    romansh_out = {
        "available": bool(romansh),
        "acts_considered": romansh.get("acts_considered", 0),
        "acts_with_differences": romansh.get("acts_with_differences", 0),
        "rows": romansh.get("rows", 0),
        "by_class": romansh.get("by_class", {}),
        "by_class_pair": romansh.get("by_class_pair", {}),
        "acts": romansh.get("acts", []),
        "label": romansh.get("label", "single rendering (swisslaw-git), unverified candidates"),
        "note": romansh.get("note", ""),
    }

    summary = {
        "canton_order": list(CANTONS),
        "sources": sources,
        "lean": {
            "theorems": counts["lean"]["theorems"],
            "cross_theorems": counts["lean"]["cross_theorems"],
        },
        "cantons": summary_cantons,
        "version_drift_total": version_drift.get("total", {}),
        "romansh": romansh_out,
        "pilot_portal_agreement": pilot_portal,
        "portal_confirmation": {
            "available": portal_conf["available"],
            "cantons": portal_conf["cantons"],
        },
        "precision": {
            "available": council_prec["available"],
            "items": council_prec["items"],
        },
    }
    # Cantonal authority pages: one per canton, for the body that publishes the systematic collection
    # (data/cantons/authorities.json, verified on the official portals). Headline findings grouped by
    # act with their portal status; findings confirmed on the portal but kept apart are listed separately.
    auth_src = read_json(ROOT / "data" / "cantons" / "authorities.json")
    all_rows = []
    for ct in CANTONS:
        all_rows += read_json(OUT_DIR / f"acts_{ct.lower()}.json")["findings"]
    auth_out = {"verified_on": auth_src.get("verified_on"), "note": auth_src.get("note"), "cantons": {}}
    for ct in CANTONS:
        a = auth_src["cantons"][ct]
        rows = [r for r in all_rows if r["actid"].split("/")[0].upper() == ct]
        head = [r for r in rows if r["is_headline"]]
        kept_confirmed = [r for r in rows if not r["is_headline"] and r.get("portal_status") == "confirmed"]
        def by_act(rs):
            acts = {}
            for r in rs:
                acts.setdefault(r["actid"], {"actid": r["actid"], "number": r["number"], "slug": r["slug"], "provisions": {}})
                pv = acts[r["actid"]]["provisions"].setdefault((r["cls"], r["eid"]), {
                    "fid": r["fid"], "cls": r["cls"], "eid": r["eid"], "des": r["des"], "kind": r["kind"],
                    "ctx": r["ctx"], "group": r["group"], "pairs": [], "portal_status": r.get("portal_status"),
                    "second_status": r["second_status"], "url_src": r["url_src"], "url_dst": r["url_dst"]})
                pv["pairs"].append([r["src"], r["dst"]])
            out = []
            for k in sorted(acts, key=lambda x: num_sort_key(acts[x]["number"], x)):
                v = acts[k]
                v["provisions"] = [v["provisions"][q] for q in sorted(v["provisions"])]
                out.append(v)
            return out
        auth_out["cantons"][ct] = {
            "id": f"canton-{ct.lower()}", "canton": ct, "authority": a, "portal": PORTALS[ct],
            "headline_provisions": len({(r["actid"], r["cls"], r["eid"]) for r in head}),
            "headline_rows": len(head), "headline_by_act": by_act(head),
            "kept_apart_confirmed_by_act": by_act(kept_confirmed),
        }
    write_json(OUT_DIR / "authorities.json", auth_out)

    write_json(OUT_DIR / "summary.json", summary)

    print(
        f"Built site/data/cantons/ successfully: "
        f"{len(search_rows)} compared acts across {len(CANTONS)} cantons, "
        f"{counts['lean']['cross_theorems']} Lean cross theorems, "
        f"{total_finding_files} per-act finding files."
    )


if __name__ == "__main__":
    main()
