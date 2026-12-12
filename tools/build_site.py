#!/usr/bin/env python3
"""Build static dashboard data under site/data/ from results/, data/, and .cache/.

Usage (isolated, standard library only):
    python3 -I tools/build_site.py

Design guarantees:
- Deterministic, sorted output: two consecutive runs on the same git HEAD produce
  byte-identical files under site/data/.
- Every number shown in the dashboard comes from results/ and is cross-checked against
  results/counts.json. Any mismatch exits non-zero.
- No personal data or local filesystem paths are ever written into site/.
- XML excerpts for headline findings are extracted from .cache/xml/ (stripping
  authorialNote from running text, while preserving repeal footnotes where relevant).
"""

import collections
import csv
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
DATA_DIR = ROOT / "data"
CACHE = ROOT / ".cache"
SITE = ROOT / "site"
SITE_DATA = SITE / "data"

LANGS = ("de", "fr", "it")
PAIRS = ("de-fr", "de-it", "fr-de", "fr-it", "it-de", "it-fr")
CTXS = ("body", "preamble", "transitional_final", "amending", "annex")

NODE_KINDS = frozenset(
    """book part title chapter subchapter section subsection subdivision level article
    paragraph item point subparagraph hcontainer transitional proviso preface preamble
    conclusions attachment annex""".split()
)
WRAPPER_KINDS = frozenset({"content", "list", "blockList", "body", "mainBody"})
REPEAL_RE = re.compile(
    r"aufgehoben|abrogé|abrogée|abrogés|abrogées|abrogato|abrogata|abrogati|abrogate",
    re.IGNORECASE,
)

DOWNLOAD_FILES = [
    ("counts.json", "counts.json", "metadata", "dl_counts"),
    ("acts.csv", "acts.csv", "kernel", "dl_acts"),
    ("faults_structure.csv.gz", "faults_structure.csv.gz", "kernel", "dl_faults"),
    ("links.csv.gz", "links.csv.gz", "kernel", "dl_links"),
    ("theorems.csv.gz", "theorems.csv.gz", "kernel", "dl_theorems"),
    ("fedcons/findings.csv.gz", "fedcons_findings.csv.gz", "kernel", "dl_fedcons_findings"),
    ("dates_federal/findings.csv", "dates_federal_findings.csv", "kernel", "dl_dates_federal_findings"),
    ("skipped.csv", "skipped.csv", "metadata", "dl_skipped"),
    ("anomalies.csv", "anomalies.csv", "metadata", "dl_anomalies"),
    ("tierb_figures.csv.gz", "tierb_figures.csv.gz", "heuristic", "dl_tierb_figures"),
    ("tierb_figures_summary.json", "tierb_figures_summary.json", "heuristic", "dl_tierb_figures_summary"),
    ("tierb_refs_summary.json", "tierb_refs_summary.json", "heuristic", "dl_tierb_refs_summary"),
    ("tierb_refs_de.csv.gz", "tierb_refs_de.csv.gz", "heuristic", "dl_tierb_refs_de"),
    ("tierb_refs_fr.csv.gz", "tierb_refs_fr.csv.gz", "heuristic", "dl_tierb_refs_fr"),
    ("tierb_refs_it.csv.gz", "tierb_refs_it.csv.gz", "heuristic", "dl_tierb_refs_it"),
]

# Confirmed examples from MORNING.md / counts.json for the landing page stepper.
WORKED_EXAMPLES_SPEC = [
    {
        "key": "vpga_25",
        "sr": "142.316",
        "cls": "repealed_live",
        "eid": "art_25/para_2/lbl_b",
        "where": "Art. 25 para. 2 let. b & d",
    },
    {
        "key": "patgg_35",
        "sr": "173.41",
        "cls": "missing",
        "eid": "art_35/para_22",
        "where": "Art. 35 para. 2 / 22",
    },
    {
        "key": "or_644",
        "sr": "220",
        "cls": "missing",
        "eid": "art_644/para_2",
        "where": "Art. 644 para. 2",
    },
    {
        "key": "geomv_4",
        "sr": "211.432.261",
        "cls": "missing",
        "eid": "art_4/para_2",
        "where": "Art. 4 para. 2",
    },
    {
        "key": "or_1033",
        "sr": "220",
        "cls": "missing",
        "eid": "art_1033/para_2",
        "where": "Art. 1033 para. 2",
    },
]


def fail(msg: str) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def check_eq(label: str, actual, expected) -> None:
    if actual != expected:
        fail(f"Consistency mismatch for {label}: computed {actual!r} != counts.json {expected!r}")


def local_tag(tag) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def norm_ws(s: str) -> str:
    return " ".join(unicodedata.normalize("NFC", s).split())


def truncate(s: str, limit: int) -> str:
    if len(s) <= limit:
        return s
    cut = s[:limit].rsplit(" ", 1)[0]
    if len(cut) < limit // 2:
        cut = s[:limit]
    return cut.rstrip(" ,;:") + " …"


def sr_sort_key(sr: str, actid: str = "") -> tuple:
    return (tuple(sr.split(".")), actid)


def eli_from_consolidation(cons_url: str) -> tuple[str, str]:
    """Extract ('eli/cc/...', 'YYYY-MM-DD') from a Fedlex consolidation URL."""
    # e.g. https://fedlex.data.admin.ch/eli/cc/54/757_781_799/20261101
    path = cons_url.split("fedlex.data.admin.ch/")[-1].strip("/")
    parts = path.split("/")
    cons_date = ""
    if len(parts) >= 5 and re.fullmatch(r"\d{8}", parts[-1]):
        d = parts[-1]
        cons_date = f"{d[0:4]}-{d[4:6]}-{d[6:8]}"
        eli = "/".join(parts[:-1])
    else:
        eli = path
    return eli, cons_date


def fedlex_act_url(eli: str, lang: str) -> str:
    return f"https://www.fedlex.admin.ch/{eli}/{lang}"


def fedlex_anchor_url(eli: str, lang: str, eid: str) -> str:
    if not eid:
        return fedlex_act_url(eli, lang)
    anchor = eid.replace("/", "_")
    return f"https://www.fedlex.admin.ch/{eli}/{lang}#{anchor}"


def make_finding_id(actid: str, cls: str, eid: str) -> str:
    h = hashlib.sha256(f"{cls}\0{eid}".encode("utf-8")).hexdigest()[:10]
    return f"{actid}~{h}"


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    path.write_text(text + "\n", encoding="utf-8")


def git_info() -> dict:
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "--short=12", "HEAD"], cwd=ROOT, text=True
        ).strip()
        commit_date = subprocess.check_output(
            ["git", "show", "-s", "--format=%cs", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except Exception as exc:
        fail(f"Could not read git commit metadata: {exc}")
    return {"commit": commit, "commit_date": commit_date}


def parse_corrections_md() -> list[dict]:
    path = ROOT / "CORRECTIONS.md"
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("## Cantonal layer"):
            break  # cantonal corrections belong to the cantonal layer, never to the federal page
        if not s.startswith("|") or not s.endswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) != 5:
            continue
        if cells[0].lower().startswith("when") or set(cells[0]) <= {"-", ":"}:
            continue
        rows.append(
            {
                "when": cells[0],
                "what": cells[1],
                "old": cells[2],
                "new": cells[3],
                "why": cells[4],
            }
        )
    return rows


def text_without(el: ET.Element, drop_tags: frozenset[str]) -> str:
    parts: list[str] = []

    def walk(node: ET.Element, is_root: bool = False) -> None:
        tag = local_tag(node.tag)
        if not is_root and tag in drop_tags:
            return
        if tag in ("br", "p", "item", "point", "paragraph", "listIntroduction", "heading", "num"):
            parts.append(" ")
        if node.text:
            parts.append(node.text)
        for ch in node:
            walk(ch, False)
            if ch.tail:
                parts.append(ch.tail)
        if tag in ("p", "item", "point", "paragraph", "listIntroduction", "heading", "num"):
            parts.append(" ")

    walk(el, True)
    return norm_ws("".join(parts))


def direct_child_text(el: ET.Element, tag_name: str) -> str:
    for ch in el:
        if local_tag(ch.tag) == tag_name:
            return text_without(ch, frozenset({"authorialNote"}))
    return ""


def collect_own_notes(el: ET.Element) -> list[str]:
    """Collect authorialNote texts belonging to el itself (not inside child structural nodes)."""
    notes: list[str] = []

    def walk(node: ET.Element, is_root: bool) -> None:
        tag = local_tag(node.tag)
        if not is_root and tag in NODE_KINDS and node.attrib.get("eId"):
            return
        if tag == "authorialNote":
            t = text_without(node, frozenset())
            if t:
                notes.append(truncate(t, 280))
            return
        for ch in node:
            walk(ch, False)

    walk(el, True)
    return notes


def direct_structural_children(el: ET.Element) -> list[ET.Element]:
    """Return immediate structural child nodes (stepping through transparent wrappers)."""
    out: list[ET.Element] = []

    def walk(node: ET.Element) -> None:
        for ch in node:
            tag = local_tag(ch.tag)
            if tag == "authorialNote":
                continue
            if tag in NODE_KINDS and ch.attrib.get("eId"):
                out.append(ch)
            elif tag in WRAPPER_KINDS or (tag in NODE_KINDS and not ch.attrib.get("eId")):
                walk(ch)

    walk(el)
    return out


def extract_container_intro(el: ET.Element) -> str:
    """Extract introductory sentence (e.g. listIntroduction or content/p) before child items."""
    parts: list[str] = []
    for ch in el:
        tag = local_tag(ch.tag)
        if tag in ("num", "heading", "subheading", "authorialNote"):
            continue
        if tag in NODE_KINDS and ch.attrib.get("eId"):
            break
        if tag in ("listIntroduction", "p"):
            t = text_without(ch, frozenset({"authorialNote"}))
            if t:
                parts.append(t)
        elif tag in WRAPPER_KINDS:
            for sub in ch:
                stag = local_tag(sub.tag)
                if stag in NODE_KINDS and sub.attrib.get("eId"):
                    break
                if stag in ("listIntroduction", "p"):
                    t = text_without(sub, frozenset({"authorialNote"}))
                    if t:
                        parts.append(t)
                elif stag == "blockList":
                    for bsub in sub:
                        btag = local_tag(bsub.tag)
                        if btag in NODE_KINDS and bsub.attrib.get("eId"):
                            break
                        if btag in ("listIntroduction", "p"):
                            t = text_without(bsub, frozenset({"authorialNote"}))
                            if t:
                                parts.append(t)
    return truncate(norm_ws(" ".join(parts)), 450)


def extract_node_running_text(el: ET.Element) -> str:
    """Running text of a structural node, excluding its own num/heading and all footnotes."""
    parts: list[str] = []
    for ch in el:
        tag = local_tag(ch.tag)
        if tag in ("num", "heading", "subheading", "authorialNote"):
            continue
        t = text_without(ch, frozenset({"authorialNote"}))
        if t:
            parts.append(t)
    return truncate(norm_ws(" ".join(parts)), 650)


def load_xml_index(xml_path: Path) -> tuple[dict[str, ET.Element], dict[ET.Element, ET.Element]]:
    tree = ET.parse(xml_path)
    root = tree.getroot()
    by_eid: dict[str, ET.Element] = {}
    parent_map: dict[ET.Element, ET.Element] = {}
    for parent in root.iter():
        eid = parent.attrib.get("eId")
        if eid and eid not in by_eid:
            by_eid[eid] = parent
        for ch in parent:
            parent_map[ch] = parent
    return by_eid, parent_map


def build_finding_excerpts(
    eid: str,
    cls: str,
    xml_indices: dict[str, tuple[dict[str, ET.Element], dict[ET.Element, ET.Element]]],
    parsed_nodes: dict[str, dict[str, dict]],
    parsed_order: dict[str, list[dict]],
) -> dict:
    """Build 3-column structured excerpts (provision + neighbours) for a headline finding."""
    # Determine structural parent eId from a language where eid is present
    parent_eid = ""
    ref_sibling_order: list[str] = []
    for l in LANGS:
        if eid in parsed_nodes[l]:
            parent_eid = parsed_nodes[l][eid]["parent"]
            break
    if not parent_eid and "/" in eid:
        parent_eid = eid.rsplit("/", 1)[0]

    # Reference sibling sequence from a language where eid IS present (for slot alignment)
    for l in LANGS:
        by_eid, _ = xml_indices[l]
        if eid in by_eid and parent_eid and parent_eid in by_eid:
            ref_sibling_order = [
                c.attrib["eId"] for c in direct_structural_children(by_eid[parent_eid])
            ]
            if eid in ref_sibling_order:
                break

    result: dict[str, dict] = {}
    for l in LANGS:
        by_eid, parent_map = xml_indices[l]
        present = eid in by_eid
        node_info = parsed_nodes[l].get(eid)

        # Locate best container element in this language
        container = None
        container_eid = ""
        if parent_eid and parent_eid in by_eid:
            container = by_eid[parent_eid]
            container_eid = parent_eid
        elif present:
            el = by_eid[eid]
            cur = parent_map.get(el)
            while cur is not None:
                ce = cur.attrib.get("eId", "")
                if ce and local_tag(cur.tag) in NODE_KINDS:
                    container = cur
                    container_eid = ce
                    break
                cur = parent_map.get(cur)
        else:
            # Walk up eId segments to find nearest existing ancestor
            segs = eid.split("/")
            for k in range(len(segs) - 1, 0, -1):
                cand = "/".join(segs[:k])
                if cand in by_eid:
                    container = by_eid[cand]
                    container_eid = cand
                    break

        if container is None:
            # Top-level element (e.g. article or chapter directly under body)
            if present:
                el = by_eid[eid]
                own_notes = collect_own_notes(el)
                live = node_info["live"] if node_info else True
                repeal_notes = (
                    own_notes
                    if not live
                    else [n for n in own_notes if REPEAL_RE.search(n)]
                )
                # Also grab up to 1 neighbour before/after from parsed_order with same parent
                top_sibs = [n for n in parsed_order[l] if n["parent"] == parent_eid]
                idx = next((i for i, n in enumerate(top_sibs) if n["eid"] == eid), -1)
                window = (
                    top_sibs[max(0, idx - 1) : min(len(top_sibs), idx + 2)]
                    if idx >= 0
                    else []
                )
                items = []
                for n in window:
                    ne = by_eid.get(n["eid"])
                    if ne is None:
                        continue
                    n_notes = collect_own_notes(ne)
                    n_live = n["live"]
                    n_rnotes = (
                        n_notes
                        if not n_live
                        else [x for x in n_notes if REPEAL_RE.search(x)]
                    )
                    items.append(
                        {
                            "eid": n["eid"],
                            "num": direct_child_text(ne, "num") or n["des"],
                            "heading": direct_child_text(ne, "heading"),
                            "text": extract_node_running_text(ne),
                            "repeal_notes": n_rnotes[:2],
                            "live": n_live,
                            "is_target": n["eid"] == eid,
                        }
                    )
                result[l] = {
                    "present": True,
                    "live": live,
                    "container_eid": "",
                    "container_num": "",
                    "container_heading": "",
                    "container_intro": "",
                    "anchor_eid": eid,
                    "items": items,
                    "insert_idx": None,
                    "omitted_before": max(0, idx - 1) if idx >= 0 else 0,
                    "omitted_after": max(0, len(top_sibs) - (idx + 2)) if idx >= 0 else 0,
                }
            else:
                # Top-level element absent in this language
                result[l] = {
                    "present": False,
                    "live": False,
                    "container_eid": "",
                    "container_num": "",
                    "container_heading": "",
                    "container_intro": "",
                    "anchor_eid": "",
                    "items": [],
                    "insert_idx": 0,
                    "omitted_before": 0,
                    "omitted_after": 0,
                }
            continue

        # Container found
        children = direct_structural_children(container)
        child_eids = [c.attrib["eId"] for c in children]

        # Determine target index or expected insertion slot
        target_idx = child_eids.index(eid) if eid in child_eids else -1
        insert_idx = None
        if not present:
            # Align using reference sibling order from a present language
            insert_idx = len(children)
            if ref_sibling_order and eid in ref_sibling_order:
                ref_pos = ref_sibling_order.index(eid)
                before_set = set(ref_sibling_order[:ref_pos])
                after_set = set(ref_sibling_order[ref_pos + 1 :])
                # Find last child that belongs before eid, or first child that belongs after eid
                last_before = -1
                first_after = len(children)
                for i, ce in enumerate(child_eids):
                    if ce in before_set:
                        last_before = i
                    if ce in after_set and first_after == len(children):
                        first_after = i
                if last_before >= 0:
                    insert_idx = last_before + 1
                elif first_after < len(children):
                    insert_idx = first_after
            elif not children:
                insert_idx = 0

        # Window if many children (> 7)
        n_ch = len(children)
        if n_ch > 7:
            pivot = target_idx if target_idx >= 0 else (insert_idx if insert_idx is not None else 0)
            start = max(0, pivot - 2)
            end = min(n_ch, pivot + 3)
            # Ensure at least 5 items if available
            if end - start < 5:
                if start == 0:
                    end = min(n_ch, 5)
                elif end == n_ch:
                    start = max(0, n_ch - 5)
        else:
            start, end = 0, n_ch

        sliced = children[start:end]
        adj_insert = None if insert_idx is None else max(0, min(len(sliced), insert_idx - start))

        items = []
        for ch in sliced:
            ce = ch.attrib["eId"]
            cn = parsed_nodes[l].get(ce)
            c_live = cn["live"] if cn else True
            own_notes = collect_own_notes(ch)
            # Show all own footnotes on stub (non-live) nodes; on live nodes only repeal notes
            if not c_live:
                rnotes = own_notes[:2]
            else:
                rnotes = [n for n in own_notes if REPEAL_RE.search(n)][:2]
            items.append(
                {
                    "eid": ce,
                    "num": direct_child_text(ch, "num") or (cn["des"] if cn else ""),
                    "heading": direct_child_text(ch, "heading"),
                    "text": extract_node_running_text(ch),
                    "repeal_notes": rnotes,
                    "live": c_live,
                    "is_target": ce == eid,
                }
            )

        # Special case: eid is present inside container, but deeper than direct children
        # (for example container is an ancestor like art_4 while eid is art_4/para_2/lbl_a)
        if present and target_idx < 0:
            el = by_eid[eid]
            en = parsed_nodes[l].get(eid)
            e_live = en["live"] if en else True
            own_notes = collect_own_notes(el)
            rnotes = own_notes[:2] if not e_live else [n for n in own_notes if REPEAL_RE.search(n)][:2]
            items = [
                {
                    "eid": eid,
                    "num": direct_child_text(el, "num") or (en["des"] if en else ""),
                    "heading": direct_child_text(el, "heading"),
                    "text": extract_node_running_text(el),
                    "repeal_notes": rnotes,
                    "live": e_live,
                    "is_target": True,
                }
            ]
            start = 0
            end = n_ch

        result[l] = {
            "present": present,
            "live": (node_info["live"] if node_info else False) if present else False,
            "container_eid": container_eid,
            "container_num": direct_child_text(container, "num"),
            "container_heading": direct_child_text(container, "heading"),
            "container_intro": extract_container_intro(container),
            "anchor_eid": eid if present else container_eid,
            "items": items,
            "insert_idx": adj_insert,
            "omitted_before": start,
            "omitted_after": max(0, n_ch - end),
        }

    return result


def inst_sort_key(inst_id: str) -> tuple:
    if inst_id.isdigit():
        return (0, int(inst_id), inst_id)
    return (1, 0, inst_id)


def validate_reports_json(path: Path) -> None:
    """Validate hand-maintained site/data/reports.json without modifying it."""
    if not path.exists():
        fail(f"Expected hand-maintained reports file missing: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"Could not parse {path}: {exc}")
    if not isinstance(data, dict):
        fail(f"{path} must be a JSON object mapping institution id -> list of {{date, note}}")
    for k, v in data.items():
        if not isinstance(k, str) or not k.strip():
            fail(f"{path}: invalid institution id key {k!r}")
        if not isinstance(v, list):
            fail(f"{path}: value for {k!r} must be a list")
        for idx, item in enumerate(v):
            if not isinstance(item, dict):
                fail(f"{path}: entry {idx} for {k!r} must be an object")
            if set(item.keys()) != {"date", "note"}:
                fail(f"{path}: entry {idx} for {k!r} must have exactly keys 'date' and 'note'")
            if not isinstance(item["date"], str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", item["date"]):
                fail(f"{path}: entry {idx} for {k!r} has invalid date {item['date']!r} (expected YYYY-MM-DD)")
            if not isinstance(item["note"], str):
                fail(f"{path}: entry {idx} for {k!r} has non-string note")


def main() -> None:
    counts = json.loads((RESULTS / "counts.json").read_text(encoding="utf-8"))
    snapshot = (ROOT / "SNAPSHOT").read_text(encoding="utf-8").strip()
    check_eq("snapshot", snapshot, counts["snapshot"])

    ginfo = git_info()

    # Validate hand-maintained site/data/reports.json (never modified by build_site.py)
    validate_reports_json(SITE_DATA / "reports.json")

    # Load offline authority mapping generated by tools/fetch_authorities.py
    auth_path = DATA_DIR / "authorities.json"
    if not auth_path.exists():
        fail(f"Missing {auth_path}; run `python3 -I tools/fetch_authorities.py` first.")
    auth_data = json.loads(auth_path.read_text(encoding="utf-8"))
    auth_acts_map: dict[str, list[str]] = auth_data.get("acts", {})
    auth_insts_map: dict[str, dict] = auth_data.get("institutions", {})
    auth_related_map: dict[str, dict] = auth_data.get("related_institutions", {})
    auth_all_meta: dict[str, dict] = {**auth_related_map, **auth_insts_map}
    auth_query_date: str = auth_data.get("query_date", "")
    auth_vocabulary: str = auth_data.get("vocabulary", "https://fedlex.data.admin.ch/vocabulary/legal-institution")

    # 1. Load acts.csv, skipped.csv, theorems.csv.gz, links.csv.gz, faults_structure.csv.gz
    acts_rows = list(csv.DictReader((RESULTS / "acts.csv").open(encoding="utf-8")))
    skipped_rows = list(csv.DictReader((RESULTS / "skipped.csv").open(encoding="utf-8")))
    with gzip.open(RESULTS / "theorems.csv.gz", "rt", encoding="utf-8") as f:
        theorem_rows = list(csv.DictReader(f))
    with gzip.open(RESULTS / "links.csv.gz", "rt", encoding="utf-8") as f:
        link_rows = list(csv.DictReader(f))
    with gzip.open(RESULTS / "faults_structure.csv.gz", "rt", encoding="utf-8") as f:
        fault_rows = list(csv.DictReader(f))
    with gzip.open(RESULTS / "tierb_figures.csv.gz", "rt", encoding="utf-8") as f:
        tb_fig_rows = list(csv.DictReader(f))
    tb_fig_summary = json.loads((RESULTS / "tierb_figures_summary.json").read_text(encoding="utf-8"))
    tb_refs_summary = json.loads((RESULTS / "tierb_refs_summary.json").read_text(encoding="utf-8"))

    # 2. Strict consistency checks against results/counts.json
    check_eq("acts.checked", len(acts_rows), counts["acts"]["checked"])
    check_eq("acts.skipped", len(skipped_rows), counts["acts"]["skipped"])
    check_eq(
        "acts.dup_conflict",
        sum(1 for a in acts_rows if a["dup_conflict"] == "1"),
        counts["acts"]["dup_conflict"],
    )
    check_eq("lean.theorems", len(theorem_rows), counts["lean"]["theorems"])
    for l in LANGS:
        check_eq(f"lean.nodes.{l}", sum(int(a[f"nodes_{l}"]) for a in acts_rows), counts["lean"]["nodes"][l])

    # Faults verification
    hl_missing_pair = collections.Counter()
    hl_repealed_pair = collections.Counter()
    all_missing_ctx = collections.Counter()
    all_repealed_ctx = collections.Counter()
    all_missing_pair = collections.Counter()
    all_repealed_pair = collections.Counter()
    gen_m_body = gen_r_body = gen_m_tot = gen_r_tot = 0
    dup_m_body = dup_r_body = 0

    for r in fault_rows:
        cls = r["class"]
        ctx = r["ctx"]
        pair = f"{r['src']}-{r['dst']}"
        is_dup = r["dup_conflict"] == "1"
        is_gen = r["generated_id"] == "1"
        if cls == "missing":
            all_missing_ctx[ctx] += 1
            all_missing_pair[pair] += 1
            if is_gen:
                gen_m_tot += 1
                if ctx == "body" and not is_dup:
                    gen_m_body += 1
            if is_dup and ctx == "body":
                dup_m_body += 1
            if ctx == "body" and not is_dup and not is_gen:
                hl_missing_pair[pair] += 1
        elif cls == "repealed_live":
            all_repealed_ctx[ctx] += 1
            all_repealed_pair[pair] += 1
            if is_gen:
                gen_r_tot += 1
                if ctx == "body" and not is_dup:
                    gen_r_body += 1
            if is_dup and ctx == "body":
                dup_r_body += 1
            if ctx == "body" and not is_dup and not is_gen:
                hl_repealed_pair[pair] += 1
        else:
            fail(f"Unexpected fault class {cls!r}")

    check_eq("headline.missing.body", sum(hl_missing_pair.values()), counts["headline"]["missing"]["body"])
    check_eq(
        "headline.missing.by_pair",
        {p: hl_missing_pair[p] for p in PAIRS},
        counts["headline"]["missing"]["by_pair"],
    )
    check_eq("headline.repealed_live.body", sum(hl_repealed_pair.values()), counts["headline"]["repealed_live"]["body"])
    check_eq(
        "headline.repealed_live.by_pair",
        {p: hl_repealed_pair[p] for p in PAIRS},
        counts["headline"]["repealed_live"]["by_pair"],
    )
    check_eq("classes.missing.total", sum(all_missing_ctx.values()), counts["classes"]["missing"]["total"])
    check_eq(
        "classes.missing.by_ctx",
        {c: all_missing_ctx[c] for c in CTXS},
        counts["classes"]["missing"]["by_ctx"],
    )
    check_eq(
        "classes.missing.by_pair",
        {p: all_missing_pair[p] for p in PAIRS},
        counts["classes"]["missing"]["by_pair"],
    )
    check_eq("classes.repealed_live.total", sum(all_repealed_ctx.values()), counts["classes"]["repealed_live"]["total"])
    check_eq(
        "classes.repealed_live.by_ctx",
        {c: all_repealed_ctx[c] for c in CTXS},
        counts["classes"]["repealed_live"]["by_ctx"],
    )
    check_eq(
        "classes.repealed_live.by_pair",
        {p: all_repealed_pair[p] for p in PAIRS},
        counts["classes"]["repealed_live"]["by_pair"],
    )
    check_eq("generated_id.missing_body", gen_m_body, counts["generated_id"]["missing_body"])
    check_eq("generated_id.missing_total", gen_m_tot, counts["generated_id"]["missing_total"])
    check_eq("generated_id.repealed_live_body", gen_r_body, counts["generated_id"]["repealed_live_body"])
    check_eq("generated_id.repealed_live_total", gen_r_tot, counts["generated_id"]["repealed_live_total"])
    check_eq("dup_conflict.missing_body", dup_m_body, counts["dup_conflict"]["missing_body"])
    check_eq("dup_conflict.repealed_live_body", dup_r_body, counts["dup_conflict"]["repealed_live_body"])

    # Links verification
    link_status_counts = collections.Counter(r["status"] for r in link_rows)
    check_eq("links.total", len(link_rows), counts["links"]["total"])
    for st in ("0", "1", "2", "3"):
        check_eq(f"links.{st}", link_status_counts[st], counts["links"][st])

    # Tier B figures verification
    check_eq("tierb.figures.with_differences", len(tb_fig_rows), counts["tierb"]["figures"]["with_differences"])
    check_eq(
        "tierb.figures.body",
        sum(1 for r in tb_fig_rows if r["ctx"] == "body"),
        counts["tierb"]["figures"]["body"],
    )

    # Tier B refs verification and collection of flagged candidates (target_missing, target_repealed)
    tb_refs_by_act: dict[str, list] = collections.defaultdict(list)
    for l in LANGS:
        total_r = 0
        body_missing = 0
        body_repealed = 0
        with gzip.open(RESULTS / f"tierb_refs_{l}.csv.gz", "rt", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                total_r += 1
                c = r["class"]
                if r["ctx"] == "body":
                    if c == "target_missing":
                        body_missing += 1
                    elif c == "target_repealed":
                        body_repealed += 1
                if c in ("target_missing", "target_repealed"):
                    tb_refs_by_act[r["actid"]].append(
                        [l, r["eid"], r["ctx"], r["span"], r["target"], r["target_actid"], c]
                    )
        check_eq(f"tierb.refs.{l}.refs", total_r, counts["tierb"]["refs"][l]["refs"])
        check_eq(
            f"tierb.refs.{l}.body.target_missing",
            body_missing,
            counts["tierb"]["refs"][l]["body"]["target_missing"],
        )
        check_eq(
            f"tierb.refs.{l}.body.target_repealed",
            body_repealed,
            counts["tierb"]["refs"][l]["body"]["target_repealed"],
        )

    # 3. Load XML manifest and parsed metadata (titles & abbreviations in de/fr/it)
    xml_manifest: dict[tuple[str, str], Path] = {}
    with (CACHE / "manifest.jsonl").open(encoding="utf-8") as f:
        for line in f:
            x = json.loads(line)
            aid = x["abs"].split("fedlex.data.admin.ch/")[-1].replace("/", "_")
            xml_manifest[(aid, x["lang"])] = ROOT / x["path"]

    # Index theorems and links per act
    theorems_by_act: dict[str, list[dict]] = collections.defaultdict(list)
    for t in theorem_rows:
        if t["actid"]:
            theorems_by_act[t["actid"]].append(
                {
                    "theorem": t["theorem"],
                    "kind": t["kind"],
                    "lang": t["lang"],
                    "listed": int(t["listed"]) if t["listed"] else 0,
                    "count3": int(t["count3"]) if t["count3"] else 0,
                }
            )
    for aid in theorems_by_act:
        theorems_by_act[aid].sort(key=lambda x: (x["kind"], x["lang"], x["theorem"]))

    links_by_act: dict[str, dict[str, dict[str, int]]] = collections.defaultdict(
        lambda: {l: {"0": 0, "1": 0, "2": 0, "3": 0} for l in LANGS}
    )
    for r in link_rows:
        links_by_act[r["actid"]][r["lang"]][r["status"]] += 1

    tb_figs_by_act: dict[str, list] = collections.defaultdict(list)
    for r in tb_fig_rows:
        tb_figs_by_act[r["actid"]].append(
            [
                r["eid"],
                r["ctx"],
                r["diff_class"],
                r["odd_lang"],
                r["diff_types"],
                r["figures_de"],
                r["figures_fr"],
                r["figures_it"],
            ]
        )

    # Partition faults into headline vs disjoint kept-apart buckets
    hl_rows: list[dict] = []
    hl_by_act: dict[str, list[dict]] = collections.defaultdict(list)
    ka_by_act: dict[str, list[dict]] = collections.defaultdict(list)
    ka_by_sr1: dict[str, list[list]] = collections.defaultdict(list)
    disjoint_ka_counts = collections.Counter()

    for r in fault_rows:
        ctx = r["ctx"]
        is_dup = r["dup_conflict"] == "1"
        is_gen = r["generated_id"] == "1"
        if ctx == "body" and not is_dup and not is_gen:
            hl_rows.append(r)
            hl_by_act[r["actid"]].append(r)
        else:
            if ctx != "body":
                reason = f"non_body:{ctx}"
            elif is_dup:
                reason = "dup_conflict"
            else:
                reason = "generated_id"
            disjoint_ka_counts[reason] += 1
            ka_row = {
                "actid": r["actid"],
                "sr": r["sr"],
                "cls": r["class"],
                "src": r["src"],
                "dst": r["dst"],
                "eid": r["eid"],
                "kind": r["kind"],
                "des": r["des"],
                "ctx": ctx,
                "reason": reason,
                "link": r["fedlex_link"],
            }
            ka_by_act[r["actid"]].append(ka_row)
            sr1 = r["sr"].split(".")[0][0]
            ka_by_sr1[sr1].append(
                [
                    r["actid"],
                    r["sr"],
                    r["class"],
                    r["src"],
                    r["dst"],
                    r["eid"],
                    r["kind"],
                    r["des"],
                    ctx,
                    reason,
                    r["fedlex_link"],
                    auth_acts_map.get(r["actid"], []),
                ]
            )

    # Sort acts deterministically by SR
    acts_rows.sort(key=lambda a: sr_sort_key(a["sr"], a["actid"]))
    acts_by_id = {a["actid"]: a for a in acts_rows}

    # Verify authority partition invariant on checked acts
    act_insts: dict[str, list[str]] = {}
    for a in acts_rows:
        aid = a["actid"]
        iids = sorted(auth_acts_map.get(aid, []), key=inst_sort_key)
        for iid in iids:
            if iid not in auth_insts_map:
                fail(f"Institution id {iid!r} referenced by act {aid} missing from authorities.json institutions")
        act_insts[aid] = iids
    acts_with_inst = sum(1 for aid in act_insts if act_insts[aid])
    acts_without_inst = sum(1 for aid in act_insts if not act_insts[aid])
    check_eq("authorities.acts_partition", acts_with_inst + acts_without_inst, counts["acts"]["checked"])

    # Read titles and short abbreviations for all 1,761 acts from .cache/parsed/
    act_meta: dict[str, dict] = {}
    for a in acts_rows:
        aid = a["actid"]
        sr = a["sr"]
        sr_main = sr.split(".")[0]
        sr1 = sr_main[0]
        sr2 = sr_main[:2]
        eli, cons_date = eli_from_consolidation(a["consolidation"])
        titles = {}
        shorts = {}
        for l in LANGS:
            p = CACHE / "parsed" / aid / f"{l}.json"
            with p.open(encoding="utf-8") as f:
                pj = json.load(f)
            titles[l] = norm_ws(pj.get("title", "") or a["title"])
            shorts[l] = norm_ws(pj.get("short", ""))
        nodes = {l: int(a[f"nodes_{l}"]) for l in LANGS}
        act_auth_list = [
            {
                "id": iid,
                "uri": auth_insts_map[iid]["uri"],
                "labels": auth_insts_map[iid]["labels"],
                "alt_labels": auth_insts_map[iid]["alt_labels"],
                "deprecated": auth_insts_map[iid]["deprecated"],
            }
            for iid in act_insts[aid]
        ]
        act_meta[aid] = {
            "actid": aid,
            "sr": sr,
            "sr1": sr1,
            "sr2": sr2,
            "eli": eli,
            "consolidation": a["consolidation"],
            "consolidation_date": cons_date,
            "is_version_in_force": a["is_version_in_force"] == "1",
            "module": f"ChLaw.D.{a['module']}",
            "check_module": f"ChLaw.C.{a['module']}",
            "raw_module": a["module"],
            "titles": titles,
            "shorts": shorts,
            "nodes": nodes,
            "nodes_max": max(nodes.values()),
            "dup_conflict": a["dup_conflict"] == "1",
            "dup_status": a["dup_status"],
            "fedlex_act_urls": {l: fedlex_act_url(eli, l) for l in LANGS},
            "authorities": act_auth_list,
        }

    # 4. Group headline rows into unique findings per (actid, class, eid) and extract XML excerpts
    unique_fids: set[str] = set()
    headline_groups_by_act: dict[str, list[dict]] = {}
    odd_by_key: dict[tuple[str, str, str], tuple[str, str]] = {}
    odd_summary = {
        "missing": {l: {"only": 0, "lacks": 0, "total": 0} for l in LANGS},
        "repealed_live": {l: {"only_stub": 0, "only_live": 0, "total": 0} for l in LANGS},
    }
    examples_lookup: dict[tuple[str, str, str], dict] = {}

    for aid in sorted(hl_by_act.keys(), key=lambda x: sr_sort_key(acts_by_id[x]["sr"], x)):
        meta = act_meta[aid]
        # Load parsed nodes & XML indices for this act once
        parsed_nodes: dict[str, dict[str, dict]] = {}
        parsed_order: dict[str, list[dict]] = {}
        xml_indices: dict[str, tuple[dict[str, ET.Element], dict[ET.Element, ET.Element]]] = {}
        for l in LANGS:
            with (CACHE / "parsed" / aid / f"{l}.json").open(encoding="utf-8") as f:
                pj = json.load(f)
            parsed_order[l] = pj["nodes"]
            parsed_nodes[l] = {n["eid"]: n for n in pj["nodes"]}
            xml_indices[l] = load_xml_index(xml_manifest[(aid, l)])

        grouped: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
        for r in hl_by_act[aid]:
            grouped[(r["class"], r["eid"])].append(r)

        act_findings = []
        for (cls, eid) in sorted(grouped.keys()):
            rows = sorted(grouped[(cls, eid)], key=lambda r: (r["src"], r["dst"]))
            fid = make_finding_id(aid, cls, eid)
            if fid in unique_fids:
                fail(f"Hash collision on finding id {fid}")
            unique_fids.add(fid)

            pairs = [[r["src"], r["dst"]] for r in rows]
            srcs = sorted({r["src"] for r in rows})
            dsts = sorted({r["dst"] for r in rows})
            if len(srcs) == 1 and len(dsts) == 2:
                odd = srcs[0]
                odd_role = "only" if cls == "missing" else "only_stub"
            elif len(dsts) == 1 and len(srcs) == 2:
                odd = dsts[0]
                odd_role = "lacks" if cls == "missing" else "only_live"
            else:
                odd = srcs[0]
                odd_role = "other"

            odd_by_key[(aid, cls, eid)] = (odd, odd_role)
            if odd in odd_summary[cls] and odd_role in odd_summary[cls][odd]:
                odd_summary[cls][odd][odd_role] += 1
                odd_summary[cls][odd]["total"] += 1

            excerpts = build_finding_excerpts(eid, cls, xml_indices, parsed_nodes, parsed_order)
            flinks = {
                l: fedlex_anchor_url(meta["eli"], l, excerpts[l]["anchor_eid"]) for l in LANGS
            }
            present_langs = [l for l in LANGS if excerpts[l]["present"]]
            absent_langs = [l for l in LANGS if not excerpts[l]["present"]]
            stub_langs = [l for l in LANGS if excerpts[l]["present"] and not excerpts[l]["live"]]
            live_langs = [l for l in LANGS if excerpts[l]["present"] and excerpts[l]["live"]]
            finding_obj = {
                "fid": fid,
                "actid": aid,
                "sr": meta["sr"],
                "cls": cls,
                "eid": eid,
                "kind": rows[0]["kind"],
                "des": rows[0]["des"],
                "ctx": rows[0]["ctx"],
                "pairs": pairs,
                "odd": odd,
                "odd_role": odd_role,
                "present_langs": present_langs,
                "absent_langs": absent_langs,
                "stub_langs": stub_langs,
                "live_langs": live_langs,
                "theorem": f"{meta['check_module']}.cross_ok",
                "data_module": meta["module"],
                "fedlex_links": flinks,
                "excerpts": excerpts,
            }
            act_findings.append(finding_obj)
            examples_lookup[(meta["sr"], cls, eid)] = finding_obj

        headline_groups_by_act[aid] = act_findings

    # 5. Clean output directories (keep reports.json untouched; everything else deterministic)
    for sub in ("acts", "authorities", "chapters", "kept_apart", "downloads"):
        d = SITE_DATA / sub
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    # 6. Write per-act JSON shards and accumulate chapter / map / search structures
    corpus_map_rows = []
    search_rows = []
    chapters_acts: dict[str, list[dict]] = collections.defaultdict(list)
    chapter_stats: dict[str, dict] = {
        str(i): {
            "sr1": str(i),
            "acts": 0,
            "nodes_max_sum": 0,
            "acts_with_headline": 0,
            "headline_missing": 0,
            "headline_repealed_live": 0,
            "kept_apart": 0,
            "dup_conflict_acts": 0,
            "tierb_figures": 0,
            "tierb_refs_flagged": 0,
            "subchapters": collections.defaultdict(
                lambda: {
                    "acts": 0,
                    "nodes_max_sum": 0,
                    "acts_with_headline": 0,
                    "headline_missing": 0,
                    "headline_repealed_live": 0,
                    "kept_apart": 0,
                }
            ),
        }
        for i in range(1, 10)
    }

    for a in acts_rows:
        aid = a["actid"]
        meta = act_meta[aid]
        hl_act_rows = hl_by_act.get(aid, [])
        hl_m = sum(1 for r in hl_act_rows if r["class"] == "missing")
        hl_r = sum(1 for r in hl_act_rows if r["class"] == "repealed_live")
        hl_groups = headline_groups_by_act.get(aid, [])

        ka_list = sorted(
            ka_by_act.get(aid, []),
            key=lambda x: (x["reason"], x["cls"], x["eid"], x["src"], x["dst"]),
        )
        ka_compact = [
            [x["cls"], x["src"], x["dst"], x["eid"], x["kind"], x["des"], x["ctx"], x["reason"], x["link"]]
            for x in ka_list
        ]

        figs_list = sorted(tb_figs_by_act.get(aid, []), key=lambda x: (x[1], x[0]))
        refs_list = sorted(tb_refs_by_act.get(aid, []), key=lambda x: (x[0], x[2], x[1], x[3]))

        # Per-act shard
        act_shard = {
            **meta,
            "theorems": theorems_by_act.get(aid, []),
            "links_counts": links_by_act.get(aid, {l: {"0": 0, "1": 0, "2": 0, "3": 0} for l in LANGS}),
            "counts": {
                "hl_missing": hl_m,
                "hl_repealed_live": hl_r,
                "hl_pairs": hl_m + hl_r,
                "hl_unique": len(hl_groups),
                "kept_apart": len(ka_compact),
                "tierb_figures": len(figs_list),
                "tierb_refs_flagged": len(refs_list),
            },
            "headline": hl_groups,
            "kept_apart_cols": ["cls", "src", "dst", "eid", "kind", "des", "ctx", "reason", "link"],
            "kept_apart": ka_compact,
            "tierb_figures_cols": [
                "eid",
                "ctx",
                "diff_class",
                "odd_lang",
                "diff_types",
                "figures_de",
                "figures_fr",
                "figures_it",
            ],
            "tierb_figures": figs_list,
            "tierb_refs_cols": ["lang", "eid", "ctx", "span", "target", "target_actid", "cls"],
            "tierb_refs": refs_list,
        }
        write_json(SITE_DATA / "acts" / f"{aid}.json", act_shard)

        # Update chapter stats
        cs = chapter_stats[meta["sr1"]]
        cs["acts"] += 1
        cs["nodes_max_sum"] += meta["nodes_max"]
        if hl_m + hl_r > 0:
            cs["acts_with_headline"] += 1
        cs["headline_missing"] += hl_m
        cs["headline_repealed_live"] += hl_r
        cs["kept_apart"] += len(ka_compact)
        if meta["dup_conflict"]:
            cs["dup_conflict_acts"] += 1
        cs["tierb_figures"] += len(figs_list)
        cs["tierb_refs_flagged"] += len(refs_list)

        sc = cs["subchapters"][meta["sr2"]]
        sc["acts"] += 1
        sc["nodes_max_sum"] += meta["nodes_max"]
        if hl_m + hl_r > 0:
            sc["acts_with_headline"] += 1
        sc["headline_missing"] += hl_m
        sc["headline_repealed_live"] += hl_r
        sc["kept_apart"] += len(ka_compact)

        # Chapter browse shard entry
        chapters_acts[meta["sr1"]].append(
            {
                "actid": aid,
                "sr": meta["sr"],
                "sr2": meta["sr2"],
                "titles": meta["titles"],
                "shorts": meta["shorts"],
                "nodes_max": meta["nodes_max"],
                "hl_m": hl_m,
                "hl_r": hl_r,
                "ka": len(ka_compact),
                "tb_fig": len(figs_list),
                "tb_ref": len(refs_list),
                "dup": meta["dup_conflict"],
                "cons_date": meta["consolidation_date"],
            }
        )

        # Corpus map row (compact array)
        corpus_map_rows.append(
            [
                aid,
                meta["sr"],
                meta["sr1"],
                meta["sr2"],
                meta["shorts"]["de"],
                meta["shorts"]["fr"],
                meta["shorts"]["it"],
                meta["titles"]["de"],
                meta["nodes_max"],
                hl_m,
                hl_r,
                len(ka_compact),
                1 if meta["dup_conflict"] else 0,
            ]
        )

        # Search index row (compact array)
        search_rows.append(
            [
                aid,
                meta["sr"],
                meta["sr1"],
                meta["shorts"]["de"],
                meta["shorts"]["fr"],
                meta["shorts"]["it"],
                meta["titles"]["de"],
                meta["titles"]["fr"],
                meta["titles"]["it"],
                meta["nodes_max"],
                hl_m,
                hl_r,
                len(ka_compact),
                1 if meta["dup_conflict"] else 0,
            ]
        )

    # 7. Write chapter shards and kept-apart shards
    for sr1 in sorted(chapter_stats.keys()):
        write_json(
            SITE_DATA / "chapters" / f"sr_{sr1}.json",
            {"sr1": sr1, "acts": chapters_acts[sr1]},
        )
        ka_rows_sr = sorted(
            ka_by_sr1.get(sr1, []),
            key=lambda x: (sr_sort_key(x[1], x[0]), x[9], x[2], x[5], x[3], x[4]),
        )
        write_json(
            SITE_DATA / "kept_apart" / f"sr_{sr1}.json",
            {
                "sr1": sr1,
                "cols": ["actid", "sr", "cls", "src", "dst", "eid", "kind", "des", "ctx", "reason", "link", "insts"],
                "rows": ka_rows_sr,
            },
        )

    # 8. Write corpus_map.json and search_index.json
    write_json(
        SITE_DATA / "corpus_map.json",
        {
            "cols": [
                "actid",
                "sr",
                "sr1",
                "sr2",
                "s_de",
                "s_fr",
                "s_it",
                "t_de",
                "nodes",
                "hl_m",
                "hl_r",
                "ka",
                "dup",
            ],
            "rows": corpus_map_rows,
        },
    )
    write_json(
        SITE_DATA / "search_index.json",
        {
            "cols": [
                "actid",
                "sr",
                "sr1",
                "s_de",
                "s_fr",
                "s_it",
                "t_de",
                "t_fr",
                "t_it",
                "nodes",
                "hl_m",
                "hl_r",
                "ka",
                "dup",
            ],
            "rows": search_rows,
        },
    )

    # 9. Write findings_headline.json (all 1,838 ordered-pair rows, sorted deterministically)
    hl_sorted = sorted(
        hl_rows,
        key=lambda r: (sr_sort_key(r["sr"], r["actid"]), r["class"], r["eid"], r["src"], r["dst"]),
    )
    hl_compact_rows = []
    for r in hl_sorted:
        aid = r["actid"]
        fid = make_finding_id(aid, r["class"], r["eid"])
        odd, odd_role = odd_by_key[(aid, r["class"], r["eid"])]
        sr1 = r["sr"].split(".")[0][0]
        hl_compact_rows.append(
            [
                fid,
                aid,
                r["sr"],
                sr1,
                r["class"],
                r["src"],
                r["dst"],
                odd,
                odd_role,
                r["eid"],
                r["kind"],
                r["des"],
                r["ctx"],
                r["fedlex_link"],
                act_insts[aid],
            ]
        )
    write_json(
        SITE_DATA / "findings_headline.json",
        {
            "cols": [
                "fid",
                "actid",
                "sr",
                "sr1",
                "cls",
                "src",
                "dst",
                "odd",
                "odd_role",
                "eid",
                "kind",
                "des",
                "ctx",
                "link",
                "insts",
            ],
            "rows": hl_compact_rows,
        },
    )

    # 10. Write examples.json (confirmed worked examples for landing page stepper)
    examples_out = []
    for spec in WORKED_EXAMPLES_SPEC:
        k = (spec["sr"], spec["cls"], spec["eid"])
        if k not in examples_lookup:
            fail(f"Worked example {spec} not found in headline findings")
        fobj = examples_lookup[k]
        meta = act_meta[fobj["actid"]]
        examples_out.append(
            {
                "key": spec["key"],
                "where": spec["where"],
                "fid": fobj["fid"],
                "actid": fobj["actid"],
                "sr": fobj["sr"],
                "shorts": meta["shorts"],
                "titles": meta["titles"],
                "cls": fobj["cls"],
                "eid": fobj["eid"],
                "pairs": fobj["pairs"],
                "odd": fobj["odd"],
                "odd_role": fobj["odd_role"],
                "theorem": fobj["theorem"],
                "fedlex_links": fobj["fedlex_links"],
                "excerpts": fobj["excerpts"],
            }
        )
    write_json(SITE_DATA / "examples.json", {"examples": examples_out})

    # 11. Build lazy-loaded authority shards under site/data/authorities/
    inst_checked_acts: dict[str, list[str]] = collections.defaultdict(list)
    unassigned_acts: list[str] = []
    for a in acts_rows:
        aid = a["actid"]
        iids = act_insts[aid]
        if iids:
            for iid in iids:
                inst_checked_acts[iid].append(aid)
        else:
            unassigned_acts.append(aid)

    checked_inst_ids = set(inst_checked_acts.keys())

    def resolve_ref_inst(iid: str) -> dict:
        m = auth_all_meta.get(iid)
        if not m:
            return {
                "id": iid,
                "uri": f"{auth_vocabulary}/{iid}",
                "labels": {},
                "alt_labels": {},
                "has_page": iid in checked_inst_ids,
            }
        return {
            "id": iid,
            "uri": m["uri"],
            "labels": m["labels"],
            "alt_labels": m["alt_labels"],
            "deprecated": m.get("deprecated", False),
            "has_page": iid in checked_inst_ids,
        }

    def build_authority_shard(
        auth_id: str,
        act_ids: list[str],
        inst_rec: dict | None,
        is_unassigned: bool = False,
    ) -> tuple[dict, dict, set[str]]:
        """Build shard + index entry + set of emitted headline fids for one authority."""
        acts_with_hl = []
        acts_without_hl = []
        ka_by_reason = collections.Counter()
        ka_acts = []
        dup_conflict_acts = 0
        tb_figs_total = 0
        tb_refs_total = 0
        tb_acts = []
        emitted_fids: set[str] = set()

        hl_missing_unique = 0
        hl_repealed_unique = 0
        hl_missing_pairs = 0
        hl_repealed_pairs = 0

        for aid in sorted(act_ids, key=lambda x: sr_sort_key(act_meta[x]["sr"], x)):
            meta = act_meta[aid]
            hl_groups = headline_groups_by_act.get(aid, [])
            hl_act_rows = hl_by_act.get(aid, [])
            m_pairs = sum(1 for r in hl_act_rows if r["class"] == "missing")
            r_pairs = sum(1 for r in hl_act_rows if r["class"] == "repealed_live")
            m_uniq = sum(1 for g in hl_groups if g["cls"] == "missing")
            r_uniq = sum(1 for g in hl_groups if g["cls"] == "repealed_live")

            hl_missing_unique += m_uniq
            hl_repealed_unique += r_uniq
            hl_missing_pairs += m_pairs
            hl_repealed_pairs += r_pairs

            ka_rows = ka_by_act.get(aid, [])
            act_ka_reasons = collections.Counter(x["reason"] for x in ka_rows)
            for rk, rv in act_ka_reasons.items():
                ka_by_reason[rk] += rv
            if ka_rows:
                ka_acts.append(
                    {
                        "actid": aid,
                        "sr": meta["sr"],
                        "titles": meta["titles"],
                        "shorts": meta["shorts"],
                        "total": len(ka_rows),
                        "by_reason": dict(sorted(act_ka_reasons.items())),
                        "dup_conflict": meta["dup_conflict"],
                    }
                )
            if meta["dup_conflict"]:
                dup_conflict_acts += 1

            n_tb_fig = len(tb_figs_by_act.get(aid, []))
            n_tb_ref = len(tb_refs_by_act.get(aid, []))
            tb_figs_total += n_tb_fig
            tb_refs_total += n_tb_ref
            if n_tb_fig or n_tb_ref:
                tb_acts.append(
                    {
                        "actid": aid,
                        "sr": meta["sr"],
                        "titles": meta["titles"],
                        "shorts": meta["shorts"],
                        "tierb_figures": n_tb_fig,
                        "tierb_refs_flagged": n_tb_ref,
                    }
                )

            if hl_groups:
                for g in hl_groups:
                    emitted_fids.add(g["fid"])
                other_auths = [
                    {
                        "id": oid,
                        "labels": auth_insts_map[oid]["labels"],
                        "alt_labels": auth_insts_map[oid]["alt_labels"],
                    }
                    for oid in act_insts[aid]
                    if oid != auth_id
                ]
                acts_with_hl.append(
                    {
                        "actid": aid,
                        "sr": meta["sr"],
                        "titles": meta["titles"],
                        "shorts": meta["shorts"],
                        "consolidation_date": meta["consolidation_date"],
                        "is_version_in_force": meta["is_version_in_force"],
                        "fedlex_act_urls": meta["fedlex_act_urls"],
                        "dup_conflict": meta["dup_conflict"],
                        "nodes_max": meta["nodes_max"],
                        "other_authorities": other_auths,
                        "hl_unique": len(hl_groups),
                        "hl_missing_unique": m_uniq,
                        "hl_repealed_unique": r_uniq,
                        "hl_pairs": m_pairs + r_pairs,
                        "kept_apart": len(ka_rows),
                        "tierb_figures": n_tb_fig,
                        "tierb_refs_flagged": n_tb_ref,
                        "findings": [
                            {
                                "fid": f["fid"],
                                "cls": f["cls"],
                                "eid": f["eid"],
                                "kind": f["kind"],
                                "des": f["des"],
                                "pairs": f["pairs"],
                                "odd": f["odd"],
                                "odd_role": f["odd_role"],
                                "present_langs": f["present_langs"],
                                "absent_langs": f["absent_langs"],
                                "stub_langs": f["stub_langs"],
                                "live_langs": f["live_langs"],
                                "fedlex_links": f["fedlex_links"],
                            }
                            for f in hl_groups
                        ],
                    }
                )
            else:
                acts_without_hl.append(
                    {
                        "actid": aid,
                        "sr": meta["sr"],
                        "titles": meta["titles"],
                        "shorts": meta["shorts"],
                        "consolidation_date": meta["consolidation_date"],
                        "is_version_in_force": meta["is_version_in_force"],
                        "fedlex_act_urls": meta["fedlex_act_urls"],
                        "dup_conflict": meta["dup_conflict"],
                        "kept_apart": len(ka_rows),
                        "tierb_figures": n_tb_fig,
                        "tierb_refs_flagged": n_tb_ref,
                    }
                )

        # Most affected acts first
        acts_with_hl.sort(key=lambda x: (-x["hl_unique"], -x["hl_pairs"], sr_sort_key(x["sr"], x["actid"])))
        ka_acts.sort(key=lambda x: (-x["total"], sr_sort_key(x["sr"], x["actid"])))
        tb_acts.sort(key=lambda x: sr_sort_key(x["sr"], x["actid"]))

        counts_obj = {
            "acts_checked": len(act_ids),
            "acts_with_headline": len(acts_with_hl),
            "acts_without_headline": len(acts_without_hl),
            "hl_unique": hl_missing_unique + hl_repealed_unique,
            "hl_missing_unique": hl_missing_unique,
            "hl_repealed_unique": hl_repealed_unique,
            "hl_pairs": hl_missing_pairs + hl_repealed_pairs,
            "hl_missing_pairs": hl_missing_pairs,
            "hl_repealed_pairs": hl_repealed_pairs,
            "kept_apart": sum(ka_by_reason.values()),
            "kept_apart_by_reason": {
                "generated_id": ka_by_reason["generated_id"],
                "dup_conflict": ka_by_reason["dup_conflict"],
                "non_body:annex": ka_by_reason["non_body:annex"],
                "non_body:transitional_final": ka_by_reason["non_body:transitional_final"],
                "non_body:amending": ka_by_reason["non_body:amending"],
                "non_body:preamble": ka_by_reason["non_body:preamble"],
            },
            "dup_conflict_acts": dup_conflict_acts,
            "tierb_figures": tb_figs_total,
            "tierb_refs_flagged": tb_refs_total,
            "acts_with_tierb": len(tb_acts),
        }

        if inst_rec is not None:
            resolved_inst = {
                "id": inst_rec["id"],
                "uri": inst_rec["uri"],
                "labels": inst_rec["labels"],
                "alt_labels": inst_rec["alt_labels"],
                "broader": [resolve_ref_inst(b) for b in inst_rec.get("broader", [])],
                "deprecated": bool(inst_rec.get("deprecated", False)),
                "status": inst_rec.get("status", ""),
                "start_date": inst_rec.get("start_date", ""),
                "end_date": inst_rec.get("end_date", ""),
                "history_notes": inst_rec.get("history_notes", []),
                "replaces": [resolve_ref_inst(r) for r in inst_rec.get("replaces", [])],
                "replaced_by": [resolve_ref_inst(r) for r in inst_rec.get("replaced_by", [])],
            }
        else:
            resolved_inst = None

        shard = {
            "id": auth_id,
            "is_unassigned": is_unassigned,
            "query_date": auth_query_date,
            "vocabulary": auth_vocabulary,
            "institution": resolved_inst,
            "counts": counts_obj,
            "acts_with_findings": acts_with_hl,
            "acts_without_findings": acts_without_hl,
            "kept_apart_acts": ka_acts,
            "tierb_acts": tb_acts,
        }

        idx_entry = {
            "id": auth_id,
            "is_unassigned": is_unassigned,
            "uri": inst_rec["uri"] if inst_rec else "",
            "labels": inst_rec["labels"] if inst_rec else {},
            "alt_labels": inst_rec["alt_labels"] if inst_rec else {},
            "broader": [
                {
                    "id": b["id"],
                    "labels": b["labels"],
                    "alt_labels": b["alt_labels"],
                }
                for b in (resolved_inst["broader"] if resolved_inst else [])
            ],
            "deprecated": bool(inst_rec.get("deprecated", False)) if inst_rec else False,
            "end_date": inst_rec.get("end_date", "") if inst_rec else "",
            "acts_checked": counts_obj["acts_checked"],
            "acts_with_headline": counts_obj["acts_with_headline"],
            "hl_unique": counts_obj["hl_unique"],
            "hl_missing_unique": counts_obj["hl_missing_unique"],
            "hl_repealed_unique": counts_obj["hl_repealed_unique"],
            "hl_pairs": counts_obj["hl_pairs"],
            "hl_missing_pairs": counts_obj["hl_missing_pairs"],
            "hl_repealed_pairs": counts_obj["hl_repealed_pairs"],
            "kept_apart": counts_obj["kept_apart"],
        }
        return shard, idx_entry, emitted_fids

    auth_index_rows: list[dict] = []
    fids_by_shard: dict[str, set[str]] = {}
    chancellery_groups: list[dict] = []

    def compact_act_for_chancellery(act_entry: dict) -> dict:
        return {
            "actid": act_entry["actid"],
            "sr": act_entry["sr"],
            "titles": act_entry["titles"],
            "shorts": act_entry["shorts"],
            "consolidation_date": act_entry["consolidation_date"],
            "is_version_in_force": act_entry["is_version_in_force"],
            "fedlex_act_urls": act_entry["fedlex_act_urls"],
            "hl_unique": act_entry["hl_unique"],
            "hl_missing_unique": act_entry["hl_missing_unique"],
            "hl_repealed_unique": act_entry["hl_repealed_unique"],
            "hl_pairs": act_entry["hl_pairs"],
            "findings": [
                {
                    "fid": f["fid"],
                    "cls": f["cls"],
                    "eid": f["eid"],
                    "kind": f["kind"],
                    "des": f["des"],
                    "pairs": f["pairs"],
                    "odd": f["odd"],
                    "odd_role": f["odd_role"],
                    "present_langs": f["present_langs"],
                    "absent_langs": f["absent_langs"],
                    "stub_langs": f["stub_langs"],
                    "live_langs": f["live_langs"],
                    "fedlex_links": f["fedlex_links"],
                }
                for f in act_entry["findings"]
            ],
        }

    for iid in sorted(inst_checked_acts.keys(), key=inst_sort_key):
        shard, idx_entry, emitted = build_authority_shard(
            iid, inst_checked_acts[iid], auth_insts_map[iid], is_unassigned=False
        )
        write_json(SITE_DATA / "authorities" / f"{iid}.json", shard)
        auth_index_rows.append(idx_entry)
        fids_by_shard[iid] = emitted
        if shard["acts_with_findings"]:
            chancellery_groups.append(
                {
                    "id": iid,
                    "is_unassigned": False,
                    "uri": shard["institution"]["uri"],
                    "labels": shard["institution"]["labels"],
                    "alt_labels": shard["institution"]["alt_labels"],
                    "deprecated": shard["institution"]["deprecated"],
                    "acts_checked": shard["counts"]["acts_checked"],
                    "acts_with_headline": shard["counts"]["acts_with_headline"],
                    "hl_unique": shard["counts"]["hl_unique"],
                    "hl_missing_unique": shard["counts"]["hl_missing_unique"],
                    "hl_repealed_unique": shard["counts"]["hl_repealed_unique"],
                    "hl_pairs": shard["counts"]["hl_pairs"],
                    "acts": [compact_act_for_chancellery(x) for x in shard["acts_with_findings"]],
                }
            )

    # Unassigned ("none") shard
    none_shard, none_idx, none_emitted = build_authority_shard(
        "none", unassigned_acts, None, is_unassigned=True
    )
    write_json(SITE_DATA / "authorities" / "none.json", none_shard)
    fids_by_shard["none"] = none_emitted

    # Verify strict finding coverage across authority shards
    for aid, hl_groups in headline_groups_by_act.items():
        expected_targets = act_insts[aid] if act_insts[aid] else ["none"]
        for g in hl_groups:
            fid = g["fid"]
            for target_id in expected_targets:
                if fid not in fids_by_shard.get(target_id, set()):
                    fail(f"Headline finding {fid} (act {aid}) missing from authority shard {target_id}")
    all_emitted_fids = set().union(*fids_by_shard.values()) if fids_by_shard else set()
    check_eq("authorities.all_headline_fids_covered", all_emitted_fids, unique_fids)

    # Sort index rows: most distinct provisions affected desc, then acts checked desc, then id
    auth_index_rows.sort(key=lambda r: (-r["hl_unique"], -r["hl_pairs"], -r["acts_checked"], inst_sort_key(r["id"])))

    write_json(
        SITE_DATA / "authorities" / "index.json",
        {
            "query_date": auth_query_date,
            "vocabulary": auth_vocabulary,
            "counts": {
                "acts_checked": counts["acts"]["checked"],
                "acts_with_institution": acts_with_inst,
                "acts_without_institution": acts_without_inst,
                "institutions_with_acts": len(auth_index_rows),
                "institutions_with_headline": sum(1 for r in auth_index_rows if r["hl_unique"] > 0),
                "acts_with_headline": len(hl_by_act),
                "hl_unique": len(unique_fids),
                "hl_pairs": counts["headline"]["missing"]["body"] + counts["headline"]["repealed_live"]["body"],
            },
            "institutions": auth_index_rows,
            "unassigned": none_idx,
        },
    )

    # Federal Chancellery publication overview shard (all headline findings grouped by responsible office)
    chancellery_groups.sort(
        key=lambda g: (-g["hl_unique"], -g["hl_pairs"], -g["acts_checked"], inst_sort_key(g["id"]))
    )
    if none_shard["acts_with_findings"]:
        chancellery_groups.append(
            {
                "id": "none",
                "is_unassigned": True,
                "uri": "",
                "labels": {},
                "alt_labels": {},
                "deprecated": False,
                "acts_checked": none_shard["counts"]["acts_checked"],
                "acts_with_headline": none_shard["counts"]["acts_with_headline"],
                "hl_unique": none_shard["counts"]["hl_unique"],
                "hl_missing_unique": none_shard["counts"]["hl_missing_unique"],
                "hl_repealed_unique": none_shard["counts"]["hl_repealed_unique"],
                "hl_pairs": none_shard["counts"]["hl_pairs"],
                "acts": [compact_act_for_chancellery(x) for x in none_shard["acts_with_findings"]],
            }
        )
    chanc_fids = {
        f["fid"]
        for grp in chancellery_groups
        for act_e in grp["acts"]
        for f in act_e["findings"]
    }
    check_eq("authorities.chancellery_all_headline_fids", chanc_fids, unique_fids)

    write_json(
        SITE_DATA / "authorities" / "federal-chancellery-publication.json",
        {
            "id": "federal-chancellery-publication",
            "is_chancellery_overview": True,
            "query_date": auth_query_date,
            "vocabulary": auth_vocabulary,
            "counts": {
                "acts_checked": counts["acts"]["checked"],
                "acts_with_institution": acts_with_inst,
                "acts_without_institution": acts_without_inst,
                "institutions_with_acts": len(auth_index_rows),
                "institutions_with_headline": sum(1 for r in auth_index_rows if r["hl_unique"] > 0),
                "acts_with_headline": len(hl_by_act),
                "hl_unique": len(unique_fids),
                "hl_missing_unique": sum(
                    1 for gs in headline_groups_by_act.values() for g in gs if g["cls"] == "missing"
                ),
                "hl_repealed_unique": sum(
                    1 for gs in headline_groups_by_act.values() for g in gs if g["cls"] == "repealed_live"
                ),
                "hl_pairs": counts["headline"]["missing"]["body"] + counts["headline"]["repealed_live"]["body"],
                "hl_missing_pairs": counts["headline"]["missing"]["body"],
                "hl_repealed_pairs": counts["headline"]["repealed_live"]["body"],
                "kept_apart": sum(disjoint_ka_counts.values()),
                "kept_apart_by_reason": {
                    "generated_id": disjoint_ka_counts["generated_id"],
                    "dup_conflict": disjoint_ka_counts["dup_conflict"],
                    "non_body:annex": disjoint_ka_counts["non_body:annex"],
                    "non_body:transitional_final": disjoint_ka_counts["non_body:transitional_final"],
                    "non_body:amending": disjoint_ka_counts["non_body:amending"],
                    "non_body:preamble": disjoint_ka_counts["non_body:preamble"],
                },
                "tierb_figures": len(tb_fig_rows),
                "tierb_refs_flagged": sum(len(v) for v in tb_refs_by_act.values()),
            },
            "groups": chancellery_groups,
        },
    )

    # 12. Copy downloadable result files into site/data/downloads/
    downloads_meta = []
    for src_rel, dst_name, tier, desc_key in DOWNLOAD_FILES:
        src = RESULTS / src_rel
        if not src.exists():
            fail(f"Expected download file missing: {src}")
        dst = SITE_DATA / "downloads" / dst_name
        shutil.copyfile(src, dst)
        downloads_meta.append(
            {
                "name": dst_name,
                "bytes": dst.stat().st_size,
                "tier": tier,
                "desc_key": desc_key,
            }
        )

    # 13. Build summary.json
    precision_out = []
    for p in counts["precision"]:
        tier = "heuristic" if p["class"].startswith("tierb") else "kernel"
        precision_out.append({**p, "tier": tier})

    chapters_list = []
    for sr1 in sorted(chapter_stats.keys()):
        cs = chapter_stats[sr1]
        subs = []
        for pref in sorted(cs["subchapters"].keys()):
            subs.append({"prefix": pref, **cs["subchapters"][pref]})
        chapters_list.append(
            {
                "sr1": sr1,
                "acts": cs["acts"],
                "nodes_max_sum": cs["nodes_max_sum"],
                "acts_with_headline": cs["acts_with_headline"],
                "headline_missing": cs["headline_missing"],
                "headline_repealed_live": cs["headline_repealed_live"],
                "kept_apart": cs["kept_apart"],
                "dup_conflict_acts": cs["dup_conflict_acts"],
                "tierb_figures": cs["tierb_figures"],
                "tierb_refs_flagged": cs["tierb_refs_flagged"],
                "subchapters": subs,
            }
        )

    nodes_total = sum(counts["lean"]["nodes"].values())
    summary = {
        "snapshot": snapshot,
        "git": ginfo,
        "authorities_meta": {
            "query_date": auth_query_date,
            "vocabulary": auth_vocabulary,
            "institutions_with_acts": len(auth_index_rows),
            "institutions_with_headline": sum(1 for r in auth_index_rows if r["hl_unique"] > 0),
            "acts_with_institution": acts_with_inst,
            "acts_without_institution": acts_without_inst,
        },
        "funnel": {
            "acts_in_force": counts["acts"]["corpus"],
            "downloaded_3_langs": counts["acts"]["selected"],
            "checked": counts["acts"]["checked"],
            "with_headline_finding": len(hl_by_act),
            "skipped": counts["acts"]["skipped"],
            "quarantined": counts["acts"]["quarantined"],
        },
        "headline": {
            "missing": counts["headline"]["missing"]["body"],
            "repealed_live": counts["headline"]["repealed_live"]["body"],
            "total_pairs": counts["headline"]["missing"]["body"] + counts["headline"]["repealed_live"]["body"],
            "unique_provisions": len(unique_fids),
            "unique_missing": sum(
                1 for gs in headline_groups_by_act.values() for g in gs if g["cls"] == "missing"
            ),
            "unique_repealed_live": sum(
                1 for gs in headline_groups_by_act.values() for g in gs if g["cls"] == "repealed_live"
            ),
            "missing_by_pair": counts["headline"]["missing"]["by_pair"],
            "repealed_live_by_pair": counts["headline"]["repealed_live"]["by_pair"],
            "odd_one_out": odd_summary,
        },
        "lean": {
            **counts["lean"],
            "nodes_total": nodes_total,
        },
        "kept_apart": {
            "disjoint": {
                "headline_missing": counts["headline"]["missing"]["body"],
                "headline_repealed_live": counts["headline"]["repealed_live"]["body"],
                "body_generated_id": disjoint_ka_counts["generated_id"],
                "body_dup_conflict": disjoint_ka_counts["dup_conflict"],
                "preamble": disjoint_ka_counts["non_body:preamble"],
                "transitional_final": disjoint_ka_counts["non_body:transitional_final"],
                "amending": disjoint_ka_counts["non_body:amending"],
                "annex": disjoint_ka_counts["non_body:annex"],
            },
            "total_kept_apart": sum(disjoint_ka_counts.values()),
            "total_all_structural": len(fault_rows),
            "generated_id": counts["generated_id"],
            "dup_conflict": counts["dup_conflict"],
            "classes": counts["classes"],
        },
        "links": counts["links"],
        "tierb": {
            **counts["tierb"],
            "figures_by_type": tb_fig_summary.get("by_figure_type", {}),
            "figures_by_odd_lang": tb_fig_summary.get("by_odd_lang", {}),
            "refs_summary_langs": {
                l: tb_refs_summary["languages"][l]["by_class"] for l in LANGS
            },
        },
        "precision": precision_out,
        "council_models": ["Claude Sonnet 5.5", "Gemini 4 Carbon", "Grok 4.7 Fast"],
        "chapters": chapters_list,
        "corrections": parse_corrections_md(),
        "skipped_acts": sorted(skipped_rows, key=lambda r: sr_sort_key(r["sr"], r["actid"])),
        "downloads": downloads_meta,
    }
    write_json(SITE_DATA / "summary.json", summary)

    # Final sanity report
    print(
        f"Built site/data/ successfully: "
        f"{counts['acts']['checked']} acts ({acts_with_inst} with office + {acts_without_inst} without, "
        f"{len(auth_index_rows)} institutions), "
        f"{counts['headline']['missing']['body']} headline missing + "
        f"{counts['headline']['repealed_live']['body']} headline repealed_live "
        f"({len(unique_fids)} unique provisions across {len(hl_by_act)} acts), "
        f"{sum(disjoint_ka_counts.values())} kept-apart rows, "
        f"git {ginfo['commit']} ({ginfo['commit_date']})."
    )

    # Build cantonal dashboard data into site/data/cantons/ (federal output above untouched)
    subprocess.run(
        [sys.executable, "-I", str(Path(__file__).resolve().parent / "build_site_cantons.py")],
        check=True,
    )
    # Numbering-consistency layer (all 26 cantons) into site/data/cantons/consistency.json
    subprocess.run(
        [sys.executable, "-I", str(Path(__file__).resolve().parent / "build_site_consistency.py")],
        check=True,
    )
    # Text checks (dates, references, official status) into site/data/cantons/textchecks.json
    subprocess.run(
        [sys.executable, "-I", str(Path(__file__).resolve().parent / "build_site_textchecks.py")],
        check=True,
    )
    # Federal numbering and duplicate designations into site/data/fedcons.json
    subprocess.run(
        [sys.executable, "-I", str(Path(__file__).resolve().parent / "build_site_fedcons.py")],
        check=True,
    )
    # Federal findings overview & per-class shards into site/data/federal/
    subprocess.run(
        [sys.executable, "-I", str(Path(__file__).resolve().parent / "build_site_federal.py")],
        check=True,
    )


if __name__ == "__main__":
    main()
