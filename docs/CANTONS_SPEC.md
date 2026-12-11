# Cantonal layer: specification (frozen interface, 2026-12-11)

Scope: Bern (BE: de, fr), Fribourg (FR: de, fr), Valais (VS: de, fr), Graubünden (GR: de, rm, it).
**Sources (swapped by the owner at 02:04 CET; this section overrides anything below that says otherwise).**
PRIMARY (Lean data, kernel-checked theorems): benjamin-arfa/swiss-law (MIT), shallow clone in
`.cache/swiss-law-arfa/`, files `ch/<ct>/<lang>/<number>.md`; parser `tools/parse_md_arfa.py`, plan
`data/cantons/primary_plan.json`, parsed JSON `.cache/cantons/primary/<ct>/<slug>/<lang>.json` (schema of
section 2). Graubünden is compared de–it (the primary has no Romansh).
SECOND READER (corroboration only, Python, never in Lean): jonashertner/swisslaw-git (CC0; texts of acts not
protected, Art. 5 URG), `.cache/swisslaw-git/`; parser `tools/parse_md_canton.py` (plan `data/cantons/plan.json`,
parsed JSON `.cache/cantons/parsed/`, same schema and key scheme). Commits and dates in `SNAPSHOT_CANTONS`.
Romansh: a separate Python-only report from swisslaw-git (de/rm/it), "single rendering, unverified candidates".

Every cantonal finding is "a difference between the language versions as rendered in
benjamin-arfa/swiss-law (snapshot ...)". Only findings confirmed on the canton's official portal may be called differences in the
official publication.

## 0. Pipeline
```
tools/canton_plan.py           index.csv -> data/cantons/plan.json
tools/parse_md_canton.py       plan + Markdown -> .cache/cantons/parsed/<ct>/<slug>/<lang>.json
tools/generate_cantons.py      parsed -> ChLaw/Cantons/D/*.lean, ChLaw/Cantons/C/*.lean, ChLaw/Cantons/All.lean,
                               results/cantons/*.csv(.gz), results/counts_cantons.json
tools/build_cantons.sh         lake build ChLaw.Cantons.All (+ quarantine loop) -> results/cantons/quarantine.json
tools/parse_md_arfa.py         second reader -> .cache/cantons/arfa/<ct>/<slug>/<lang>.json
tools/corroborate_cantons.py   findings x second reader -> results/cantons/corroboration.csv
tools/check_federal_unchanged.py  federal results byte-identical to the committed baseline hashes
```

## 1. Plan (`data/cantons/plan.json`)
One entry per act directory `cantons/<ct>/<x>/<number>` of `index.csv` with jurisdiction in BE, FR, VS, GR:
`actid` = `"<ct>/<number>"` (ct lower case, number as in index.csv), `slug` = path-safe form, `canton`,
`number`, `expected_langs` (BE/FR/VS: de, fr; GR: de, rm, it), per language present:
`file` (repo-relative path inside swisslaw-git), `text` (html|pdf), `version`, `url`, `title`, `short`.
Act classes (exactly one, first match wins):
`missing_language` (an expected language file is absent), `version_mismatch` (languages carry different
`version`), `pdf` (any language has text = pdf), `html` (headline candidate).
Only `html`, `pdf` acts are compared; the first two are listed only.

## 2. Parsed JSON (`.cache/cantons/parsed/<ct>/<slug>/<lang>.json`)
```json
{"actid": "be/101.1", "canton": "BE", "number": "101.1", "lang": "de", "version": "2026-01-01",
 "text_source": "html", "url": "...", "title": "...", "short": "KV", "sha256": "<of the .md file>",
 "nodes": [{"eid": "art_93/para_5", "kind": "paragraph", "des": "5", "parent": "art_93",
            "live": false, "ctx": "body", "order": 812, "text": "…", "heading": "",
            "fn": ["..."], "line": 1062, "id_kind": "designation"}],
 "anomalies": [{"type": "duplicate_eid", "eid": "...", "detail": "..."}]}
```
* `eid` is a stable key derived from designations only (never from position), so the same provision
  gets the same key in every language: article `art_<n>` (flat, not nested under headings; `n` normalised:
  lower case, no spaces/dots, `Article premier`/`1er` -> `1`, `3 a` -> `3a`, `12bis`; `§ 3` -> `art_3`;
  BE `T1-1` -> `art_t1-1`, `A1-1` -> `art_a1-1`), paragraph `<article>/para_<n>` from `<sup>n</sup>`,
  list item `<parent>/let_<label>` (`a.`, `a)`, `1.`, `1\.` -> `a`, `1`), nested list items below their
  item. Numbered headings (`##`, `###`, ... with a leading number like `1`, `3.2.`, `II.`, `T1`, `A`):
  `hd_<normalised number>` (flat), kind `heading`. Unnumbered headings and unnumbered paragraphs are NOT
  nodes (their text belongs to the enclosing node). Article ranges (`Art. 3–5`): `art_3-5`, `id_kind`
  `range`. Any key that had to be made from position or a counter: `id_kind` `positional` (kept apart).
* `live`: false iff the node is a repealed stub (rules in section 5, tested).
* `ctx`: body | preamble | transitional_final | amending | annex (rules in section 5).
* `text`: own text with footnote calls removed (for excerpts and the site, not for Lean);
  `fn`: footnote texts called from this node; `line`: 1-based line in the .md file.
* duplicate eids: first kept, later ones reported as `duplicate_eid` with `agrees=true|false`.
Output: `sort_keys=True, ensure_ascii=False, indent=0`, deterministic.

## 3. Lean (cantonal namespace)
`ChLaw/Cantons/Basic.lean` (hand-written): `crossL (ls : List String) (as : List Act) : Option (List Diff)`,
pairs (i<j) in list order, both directions. Per act a data module `ChLaw/Cantons/D/<Mod>.lean`
(`def de : Act`, `def fr : Act`, ... with `sr` = actid) and a check module `ChLaw/Cantons/C/<Mod>.lean`:
`theorem cross_ok : crossL ["de", "fr"] [D.<Mod>.de, D.<Mod>.fr] = some [...] := by decide +kernel`
(GR: `["de", "rm", "it"]`). Node/Act/Diff/enc are the federal types, unchanged. ctx codes as federal
(0 body, 1 preamble, 2 transitional_final, 3 amending, 4 annex).

## 4. Classes (results/cantons/findings.csv.gz, per ordered language pair)
`missing`, `repealed_live` as federal. Kept apart (never headline): ctx != body; `id_kind` != designation on
either side or a range/positional sibling; acts with conflicting duplicate eids; act class `pdf`;
`version_mismatch` / `missing_language` acts (not compared). Then the second reader:
headline = body, html, designation keys, kernel-checked AND `corroborated`; `contradicted` -> kept apart
"renderings disagree"; `not_comparable` -> own class (count shown).

### 4.1 `results/cantons/findings.csv.gz` columns (frozen)
`actid,canton,number,src,dst,class,eid,kind,des,ctx,id_kind,act_class,version,url_src,url_dst,group`
(`class` = missing | repealed_live; `ctx` as text; `act_class` = html | pdf; `group` = the kept-apart
group or `candidate` before corroboration). One row per kernel-checked entry, sorted by actid, src, dst, class, eid.

### 4.2 Second reader (`tools/parse_md_arfa.py`, `tools/corroborate_cantons.py`)
Output `.cache/cantons/arfa/<ct>/<slug>/<lang>.json`: `{"actid","lang","version_date","source","sha256",
"keys": {eid: {"kind", "live": true|false|null}}, "anomalies": [...]}` with eids in the SAME key scheme as the
primary parser (`art_<n>`, `art_<n>/para_<m>`, `.../let_<x>` where reliable). `live` null = not determinable.
`results/cantons/corroboration.csv` adds to each findings row: `arfa_status` = corroborated | contradicted |
not_comparable, `arfa_reason` (act_missing | lang_missing | version_differs | arfa_newer | arfa_older |
key_absent_both | live_unknown | ok). Rules: compare only when the act and both languages exist in the second
source and its `version_date` equals the primary `version` in both languages. `missing` (src has key, dst lacks):
corroborated iff arfa src has the key and arfa dst lacks it; contradicted iff arfa dst has the key; else
not_comparable. `repealed_live` (stub in src, live in dst): corroborated iff arfa has the key in both with
live false in src and true in dst; contradicted iff both present with determinable live and not (false, true);
else not_comparable. Version drift per act and canton: `results/cantons/version_drift.csv`.
