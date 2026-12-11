# lean-swiss-law v0: specification

Status: FROZEN 21:20 CET after council review (changes after freeze are logged at the end).
Snapshot date: the single line in `SNAPSHOT` (2026-12-10). Nothing else hard-codes it.

## 0. Pipeline

```
tools/fetch.py index   SPARQL  -> .cache/index/{abstracts,consolidations,all_consolidations}.csv
                               -> data/plan.json        (acts, chosen consolidation, file URLs, skipped acts)
tools/fetch.py files   GET XML -> .cache/xml/...        (+ .cache/manifest.jsonl: url, path, sha256, bytes)
tools/parse_akn.py     XML     -> .cache/parsed/<actid>/<lang>.json   (schema in section 2)
tools/generate.py      parsed  -> ChLaw/D/*.lean, ChLaw/C/*.lean, ChLaw/Index.lean, ChLaw.lean,
                                  results/*.csv(.gz), results/counts.json, data/manifest.json
tools/build.sh         lake build (LEAN_NUM_THREADS=3), quarantine loop -> results/quarantine.json
tools/check_lean_source.py, tools/check_keys.py, tools/check_counts.py   guards
tools/render_readme.py tools/README.template.md + results/counts.json -> README.md
tools/run-all.sh       everything above, in order
```
`actid` = the ELI path of the consolidation abstract with `/` replaced by `_`, e.g. `eli_cc_1999_404`
(SR 101). It is unique; SR numbers are not (some SR numbers are shared by two abstracts).
Lean module name: `A` + actid with non-alphanumerics mapped to `_`, e.g. `ChLaw.D.A_eli_cc_1999_404`.

Corpus: every `jolux:ConsolidationAbstract` whose `inForceStatus` is `enforcement-status/0` and whose
SR number (`historicalLegalId`) starts with a digit 1-9 (no `0.` treaties). Per act: the latest
`jolux:Consolidation` with `dateApplicability <= SNAPSHOT` that has XML in de, fr and it (if several
XML files exist for one language, the highest `-xml-N` suffix). `plan.json` records whether that is
the version in force at the snapshot; acts without such a consolidation are listed as skipped with
the reason. Any download that is not XML with an `akomaNtoso` root is rejected and logged.

## 1. Lean kernel (`ChLaw/Basic.lean`, hand-written, core only) — FROZEN 21:20

```lean
inductive T (α) | leaf | node (l : T α) (x : α) (r : T α)
structure Node where key : Nat; eid kind des : String; parent : Nat; live : Bool; ctx : Nat
structure Act where sr lang : String; nodes : T Node        -- sr holds the act id (ELI path)
structure Entry where key : Nat; id sr : String; inForce inCorpus : Bool
def Index := { ix : T Entry // indexOk ix = true }
structure Link where site id : String; key : Nat
structure Diff where src dst : String; missing repealed : List (Nat × String)   -- (ctx, eid)
```
* `ctx`: 0 body, 1 preamble, 2 transitional/final, 3 amending, 4 annex. Carried into every
  claim, so headline (`ctx = 0`) counts are recomputable from theorem claims alone.
* **Key-ordered trees.** In-order sequence strictly increasing in `key = enc eid` (eId characters
  as digits in base 0x110000; injective because eIds never contain character 0). Python:
  `n = 0; for c in s: n = n*1114112 + ord(c)`. Search tree => complete membership.
* **Heap codes**: root = 1; for a path b_0..b_{d-1} from the root (0 = left, 1 = right),
  code = sum(b_i << i) + (1 << d). `parent` = heap code of the parent node (0 = the act).
* `wfList`: non-empty, strictly increasing keys, every parent code resolves.
* `cross de fr it : Option (List Diff)`: `none` unless langs are de/fr/it in that order, the three
  `sr` fields are equal, and all three trees are well formed; otherwise the six ordered pairs in
  the order (de,fr), (fr,de), (de,it), (it,de), (fr,it), (it,fr), computed by three one-pass
  merges of the sorted in-order lists. `missing` of (X,Y) = nodes of X whose key is absent in Y;
  `repealed` of (X,Y) = common keys with `live = false` in X and `live = true` in Y. Lists in key
  order, entries `(ctx, eid)` with the ctx of the X node.
* `linkReport (ix : Index) (qs : List Link) : List (Nat × String × String) × Nat`: every link with
  status 0 (target not in index), 1 (not in force), 2 (in force, outside the corpus) as
  `(status, site, id)` in list order, plus the number of links with status 3 (in corpus).
  `Index` bundles the tree with the kernel proof `indexOk` (sorted), proved once.
* Recursive functions use `T.rec`/`List.rec` directly (`noncomputable`; kernel-only).
* Measured on M1 (synthetic, 3 x 9,000 nodes, full `cross`, incl. elaboration): 25 s, 2.3 GB.
* **Trust boundaries (stated in README):** (1) the kernel compares keys, not strings: `key = enc`
  of the string is checked for Node, Entry and Link by `tools/check_keys.py` on every generated
  module and by the kernel on fixtures (`keysOk`, `entryKeysOk`, `linkKeysOk`); (2) the theorems
  are about the parser's output: which XML elements become nodes, `live` (repeal-stub rule) and
  `ctx` are parser decisions, validated by golden tests and council precision sampling, not by
  the kernel; (3) Fedlex data itself is not checked.

Generated theorems (one line each, `:= by decide +kernel`):
```lean
-- ChLaw/Index.lean
theorem index_ok : indexOk ixTree = true := by decide +kernel
def ix : Index := ⟨ixTree, index_ok⟩
-- ChLaw/C/<Mod>.lean (imports ChLaw.D.<Mod>, ChLaw.Index)
theorem cross_ok : cross D.<Mod>.de D.<Mod>.fr D.<Mod>.it = some [⟨"de", "fr", [(0, "art_5")], []⟩, ...] := by decide +kernel
theorem links_de : linkReport Index.ix D.<Mod>.links_de = ([(1, "art_5/para_1", "eli/cc/...")], 17) := by decide +kernel
-- links_fr, links_it likewise (omitted when the language has no SR links)
```
`ChLaw/Test.lean` (hand-written, default build) proves the expected results on fixtures and
refutes wrong claims (left-out fault, extra fault, wrong ctx, swapped languages, other act,
unsorted tree, dangling parent, empty tree, wrong key, unsorted index). `tools/mutation_test.sh`
flips one `live` in a copy of a generated data module and requires that module's check to fail.

Council review (council/spec_review/): adopted ctx in kernel, Index subtype, Entry/Link key
guards, one-pass merge, non-empty/same-act/lang checks, one-pass linkReport with status-3
count, Index split into <= 256-node subtrees, duplicate-eId acts flagged and kept out of
headline counts when the dropped duplicate disagrees with the kept one. Rejected: `lake -j`
(Lake 5 has no -j; `LEAN_NUM_THREADS` bounds the job pool, as in lean-dutch-law); UTF-8 enc
(eIds contain no NUL; fixture values already tie Python and Lean).

## 2. Parser output (`.cache/parsed/<actid>/<lang>.json`), Python -> generator

```json
{ "actid": "eli_cc_1999_404", "abs": "https://fedlex.data.admin.ch/eli/cc/1999/404",
  "sr": "101", "lang": "de", "cons": ".../eli/cc/1999/404/20240303", "sha256": "...",
  "title": "...", "short": "BV",
  "nodes": [ {"eid": "art_5", "kind": "article", "des": "Art. 5", "parent": "chap_1",
              "live": true, "ctx": "body", "order": 17} ],
  "links": [ {"site": "art_5/para_1", "target": "eli/cc/2003/510", "rs": "171.10",
              "note": "fn_12", "ctx": "footnote"} ],
  "anomalies": [ {"type": "duplicate_eid", "eid": "...", "detail": "..."} ] }
```
* **Nodes**: every element with an `eId` that is a structural unit: `book part title chapter
  section subsection level article paragraph item point subparagraph blockList? hcontainer
  transitional preface preamble conclusions attachment annex`(exact allowlist chosen by the parser
  after inspecting the pilot, written in the parser as a constant and in section 5). Never a node:
  anything inside `authorialNote`, `num`, `heading`, `listIntroduction`, tables, `TLC*`, inline.
  `parent` is the eId of the nearest structural ancestor ("" = act). `order` = document position.
* **des**: text of the node's own `<num>` after removing every `authorialNote`, whitespace
  normalised; "" if none.
* **live**: `false` iff the node is a repealed stub: after removing `authorialNote`, `num` and
  `heading`, its own text (including descendants) is empty or only dots/ellipsis, and at least one
  footnote attached to it (in its num, heading or content) contains a repeal word
  (`aufgehoben|abrogé|abrogée|abrogato|abrogata|abrogati|abrogate`, case-insensitive). A container
  is live iff it has at least one live descendant article or its own text is non-empty.
* **ctx**: `preamble` (preface/preamble/ingress), `body`, `transitional_final` (containers whose
  heading or eId marks transitional/final provisions, e.g. "Übergangsbestimmungen",
  "Schlussbestimmungen", "Dispositions transitoires/finales", "Disposizioni transitorie/finali",
  eIds starting `disp_`/`trans`), `amending` ("Änderung bisherigen Rechts", "Modification du droit
  en vigueur", "Modifica del diritto vigente", and similar), `annex` (attachments, eIds starting
  `annex`/`app`). Inherited by descendants. The exact rules live in the parser and section 5.
* **Links**: every `<ref>` inside an `authorialNote` that carries an SR target
  (`fedlex:rs-uri` or an `href` to `eli/cc/...`); `target` is the ELI path (`eli/cc/...`),
  normalised (no host, no trailing version date or language). `site` = eId of the nearest
  structural ancestor of the footnote. AS (`eli/oc`) and BBl (`eli/fga`) refs are counted, not
  checked.
* **anomalies**: duplicate eIds (kept: first), elements with empty eId, unparseable designations.
  Duplicates are dropped from the Lean tree and reported in `results/anomalies.csv`.
* Output JSON is written with `sort_keys=True, ensure_ascii=False, indent=0`, nodes in document
  order. The parser is deterministic and idempotent (skips if output newer than input and parser).

## 3. Generator and results

* Nodes sorted by `enc(eid)` (Python int); balanced tree by midpoint; subtrees of <= 256 nodes
  become separate `def`s (as in lean-dutch-law, keeps elaboration depth bounded).
* Data module per act: `def de : Act`, `def fr : Act`, `def it : Act`, `def links_de : List Link`
  (and fr, it). Header `set_option maxRecDepth 100000` and `set_option maxHeartbeats 0`.
* The generator computes every expected list in Python with the same semantics and writes it as
  the claim; the kernel confirms or the build fails. A failing claim is a generator bug, never
  something to edit by hand.
* Everything is sorted explicitly; two runs give byte-identical output (gate).
* `results/`: `faults_structure.csv.gz` (actid, sr, src, dst, class `missing|repealed_live`,
  eid, kind, des, ctx, fedlex link), `links.csv.gz` (actid, sr, lang, site, target, status),
  `anomalies.csv`, `acts.csv` (actid, sr, title, consolidation, is_version_in_force, nodes per
  lang), `skipped.csv`, `quarantine.json`, `theorems.csv.gz`, `counts.json`.
* `counts.json`: totals per class, split by `ctx` (headline classes use `ctx = body` only), per
  language pair, plus `precision` entries copied from `council/precision/*.json`.
* Acts with a duplicate eId whose dropped copy differs from the kept one (kind, des or live) are
  flagged `dup_conflict` in acts.csv and their faults are kept out of headline counts.

## 4. Fault classes

Tier A (kernel-checked, from markup):
* A1 `missing`: eId present in language X, absent in language Y (per ordered pair).
* A2 `repealed_live`: eId repealed stub in X, live in Y.
* A3 links: footnote link to SR act whose target is not in the index (0), not in force (1), in
  force but outside the corpus (2). Reported as counts, never as errors.
Kept apart, never headline: ctx `preamble`, `transitional_final`, `amending`, `annex`; all link
classes; parser anomalies; anything in quarantined acts.
A class is published as "faults" only if council precision >= 90% (60 items, fixed seed);
otherwise "unverified candidates" with the measured range.

Tier B (Python heuristics, separate files `results/tierb_*.csv`, never in Tier A numbers):
* B1 figures: per provision present in all three languages, multiset of numbers/dates/amounts/
  article numbers extracted per language; differences reported.
* B2 plain-text references (de first): grammar for "Art. 41 Abs. 1 Bst. a", "Artikel 292 des
  Strafgesetzbuches", ranges, lists, "dieses Gesetzes"; unresolved targets stay unresolved.

## 5. Parser rules appendix
Authoritative description of `tools/parse_akn.py` (written by W1 after inspecting the pilot acts SR 101,
172.021, 220; every rule below is a constant or function in the parser). Where this section is more
specific than section 2, this section is what the parser does.

**5.1 Run.** `python3 -I tools/parse_akn.py (--all | --sr N ...) [--limit N] [--jobs 1..4] [--force]`.
Acts come from `data/plan.json`; an act is parsed only if the manifest has de, fr and it files whose `cons`
and `url` equal the plan's and that exist on disk (otherwise it is counted as "skipped"). Acts are processed
sorted by `actid`; `--limit` keeps the first N. A file is skipped when its output is newer than the XML and
than the parser script and its entry in `summary.json` is still valid. The manifest `sha256` is checked
against the file; a mismatch is an error. Every file is parsed in its own `try`: failures go to
`.cache/parsed/errors.jsonl` (`actid, lang, path, error`, sorted) and the run continues (exit code 1).
`.cache/parsed/summary.json` = `{"acts": {actid: {lang: stats}}, "totals": {de|fr|it|all: ...}}`; stats =
`nodes, kinds, ctx, repealed, links` (SR links), `refs_as, refs_bbl, refs_other, refs_outside_note,
footnotes, annex_docs, anomalies` (counts per type), `sr`. Output is written atomically, `sort_keys=True,
ensure_ascii=False, indent=0`, no timestamps: byte-identical across runs and `--jobs`.

**5.2 Node allowlist** (`NODE_KINDS`): `book part title chapter subchapter section subsection subdivision
level article paragraph item point subparagraph hcontainer transitional proviso preface preamble conclusions
attachment annex`, and only if the element has a non-empty `eId`. Kinds that must have an eId
(`EID_REQUIRED`: all but preface, preamble, conclusions, attachment, annex, hcontainer) raise `empty_eid`
without one. Not nodes: `blockList` and `listIntroduction` (list wrappers; their `item`s take the enclosing
node as parent), `mod` (amendment wrapper), `TLC*`, and anything inside `authorialNote`, `num`, `heading`,
`listIntroduction`, `table`, `inline`, `placeholder`. `meta` (also the `meta` of annex docs) is skipped.
Any other element with an `eId` is reported as `unknown_kind` and skipped. Annexes (`components/component/doc`)
have no `eId`; only their eId-bearing descendants are nodes (eIds start `annex_uN/`). `parent` = eId of the
nearest ancestor that is a node ("" if none). `order` = 0-based position among kept nodes in document order.

**5.3 des.** Text of the node's own direct `<num>` child with every `authorialNote` removed (its tail text
kept), `<br/>` read as a space, NFC, all whitespace collapsed and trimmed; "" without `<num>`. A `<num>` that
is only a `<placeholder>` (`[tab]`, `[FN]`) gives des `[tab]` etc. and anomaly `placeholder_designation`.
Superscripts are concatenated (`d<sup>bis</sup>.` -> `dbis.`).

**5.4 live** (the repeal rule). For a node N let `text(N)` = all text of N's subtree outside `authorialNote`,
`num` and `heading` elements (of N and of all descendants). `blank(s)` = only whitespace, `.`, `…` (U+2026,
U+2024, U+2025), `·`, zero-width characters. A footnote is a *repeal note* if its text (NFC, whole note)
contains, case-insensitively, `aufgehoben|abrogé|abrogée|abrogato|abrogata|abrogati|abrogate` as a substring
(so "Abrogés", "Aufgehobener" count).
* Leaf kinds (`article paragraph item point subparagraph`): `live = not (blank(text(N)) and some repeal note
  lies anywhere in N's subtree (its num, heading, content or descendants))`.
* All other kinds (containers): `live = (some article in the subtree is live) or not blank(text(N))`.
  No footnote is needed for containers (literal section 2). Constant `CONTAINER_NEEDS_REPEAL_NOTE`
  (default `False`) additionally requires a repeal note; switching it is a one-line change.
Repeal words in the footnote of a node that still has text do not matter (VwVG Art. 73 FR/IT, Art. 3 lit. d).

**5.5 ctx** (`classify_ctx`, evaluated at node creation; first match wins, else inherited from the parent;
base context: children of `preface`/`preamble` = `preamble`, of `components` = `annex`, all else `body`):
1. kind `preface`/`preamble` -> `preamble`.
2. kind `transitional`/`proviso`, or first eId segment starts `disp_` or `trans` -> `transitional_final`.
3. kind `attachment`/`annex`, or first eId segment matches `^(annex|app)(_|$)` -> `annex`.
4. heading text (own `<heading>`, else `des`; a leading `1.`/`A.`/`IV)` enumeration removed) that STARTS with
   (case-insensitive, anchored) `Übergangs…`, `Schluss-`/`Schlussbestimmung…`/`Schlussvorschrift…`/`Schlusstitel`
   /`Schlussartikel`/`Schlussteil`; `Disposition(s) transitoire(s)|finale(s)`, `Droit|Régime|Règle(s)|Mesure(s)
   transitoire(s)|finale(s)`; `Disposizione|i transitoria|e|i|o|finale|i`, `Diritto|Regime|Norma|e|Misure
   transitori…|finali` -> `transitional_final`.
5. heading that STARTS with `[Aufhebung [und Änderung]|Änderung [und Aufhebung]|Änderungen]` +
   `[des|von] bisherigen|geltenden Rechts` / `anderer|weiterer|bisheriger Erlasse` / `von Erlassen` / `eines
   anderen Erlasses`; the FR equivalents (`Abrogation|Modification [et ...] du droit en vigueur|actuel|existant
   |antérieur`, `d'autres actes`, `des autres actes`, `d'un autre acte`) and IT (`Abrogazione|Modifica [e ...]
   del diritto vigente|previgente|in vigore`, `di altri atti`, `degli altri atti`, `di un altro atto`) -> `amending`.
`annex` and `preamble` are sticky (descendants keep them, no heading override); other contexts are overridden
by a descendant's own marker. Anchoring at the start keeps "Revision der Bundesverfassung und
Übergangsbestimmungen" (BV title 6) `body` while its chapter 2 "Übergangsbestimmungen" (Art. 196, 197) is
`transitional_final`. Deliberately NOT transitional/final: articles titled "Inkrafttreten"/"Entrée en vigueur".

**5.6 Links.** Every `ref` inside an `authorialNote`, in document order. Target = `fedlex:rs-uri` if present,
else `href`; reduced to the first match of `eli/(cc|oc|fga)/<year>/<number>` (host, version date, language,
fragment dropped; the year part may be non-numeric, e.g. `eli/cc/27/317_321_377`). `cc` -> link
`{site, target, rs (fedlex:rs or ""), note: "fn_<n>" (n-th authorialNote of the file, 1-based), ctx: "footnote"}`;
`oc` (AS) and `fga` (BBl) are only counted (`refs_as`, `refs_bbl`); other targets (external web pages) go to
`refs_other`. `site` = eId of the nearest node ancestor of the footnote, `""` for footnotes in
preface/preamble or outside any node. A ref with `fedlex:rs` but no ELI (old SR volume "RS 1", `[tab]`...) is
`ref_without_target` and no link. Refs outside footnotes (a few in headings/nums) are only counted
(`refs_outside_note`).

**5.7 Anomalies** (`{type, eid, detail}`, sorted by type, eid, detail): `duplicate_eid` (second and later
element with the same eId; first kept; detail `kind=<k> repeats kind=<k0>; first kept; agrees=true|false;
differs=<comma list of kind,des,parent,live,ctx or ->` - the comparison of the dropped record with the kept
one, so the generator can tell harmless repeats from disagreeing ones), `empty_eid` (node
kind with missing/empty eId; detail has kind, `fedlex:role` and parent), `unknown_kind`, `placeholder_designation`,
`unparseable_designation` (an article whose des is empty or does not start `Art.|Artikel|Article|Articolo|§`
+ digit or roman numeral), `ref_without_target`, `lang_mismatch` (file's `FRBRlanguage` differs from the
manifest language).

**5.8 Known limits** (observed on the pilots and the first ~1,100 downloaded acts):
(a) `lbl_tab`: items whose `<num>` is a `[tab]` placeholder get the eId `lbl_tab`, not unique within a list
(`duplicate_eid`, many in IT) and unrelated to the labelled eIds in the other languages; the label is then part
of the item text, so such an item is `live` even when it is a repealed combination such as "e. und f. …".
(b) Combined repeal stubs like paragraph text "und 3 …" are `live=true` (text is not only dots): a few dozen
in the corpus. (c) The literal container rule also marks containers that are merely empty (heading-only
levels, empty index letters, "…" annex placeholders with an AS footnote) as repealed: about 0.6% of
containers have no repeal note. (d) BV `disp_u2` (Sachverzeichnis, an index) is `transitional_final` by its
eId and differs by language; ctx keeps it out of the headline. (e) Obsolete provisions with a non-repeal
footnote ("Gegenstandslose UeB.", "hat eine neue Fassung") stay `live`.

## 6. Acceptance tests
1. `lake build` green; `ChLaw/Test.lean` proves and refutes as expected.
2. Mutation test: removing one node from a data module makes the build fail.
3. Generator idempotence: two runs, byte-identical `ChLaw/` and `results/`.
4. `check_lean_source.py`: no forbidden tokens; every theorem one line ending `:= by decide +kernel`.
5. `check_keys.py`: every `key` equals `enc(eid)`.
6. `check_counts.py`: counts.json equals the counts recomputed from the theorems' claims.
7. Parser golden tests (`tests/test_parse.py`, pilot acts): node counts per kind and language,
   specific eIds and designations, at least one repealed stub per language with `live=false`,
   no `authorialNote` text in any `des`, the VwVG candidates (Art. 3 `lbl_tab` in it; Art. 71a/71d)
   reproduced or explained.
8. README numbers only via `render_readme.py` from counts.json.

## 7. Workstreams (children)
* W1 parser (Sonnet): `tools/parse_akn.py`, `tests/test_parse.py`, section 5 of this spec.
* W2 generator (Sonnet): `tools/generate.py`, `ChLaw/Index.lean` emission, results, idempotence.
* W3 guards and docs (Haiku): `check_lean_source.py`, `check_keys.py`, `check_counts.py`,
  `render_readme.py`, `build.sh`, `run-all.sh`, `mutation_test.sh`, README template, REPRODUCE.md.
* W4 Tier B figures (Gemini Carbon), W5 Tier B references de (Sonnet), fr/it grammars (Gemini Carbon).
* Kernel (`ChLaw/Basic.lean`, `ChLaw/Test.lean`): orchestrator.

## Changes after freeze
- 21:42 `parentsOk` removed from `wfList` (cost ~10x on SR 220); parents checked by the generator and on fixtures.
- 21:55-23:00 parser stub rule made text-based (see CORRECTIONS.md); class `repealed_live` now means "stub without text in X, text in Y".
- 22:30 link index includes consolidation abstracts without SR number.
- 23:59 `ChLaw/Correct.lean` (hand-written, part of the default build) proves that `merge`/`cross` compute the set difference by key and the stub/text mismatches (`cross_spec`, `sel0_merge`..`sel3_merge`), and that `findE`/`linkStatus`/`linkReport` meet a plain `find?` specification on a checked index.

## 8. Federal numbering consistency and duplicate designations (added 2026-12-11)

Each language version of each act of the federal corpus (the 1,761 checked acts of `results/acts.csv`; de, fr
and it each on its own) is checked against itself. Nothing here changes a number of sections 1-7.

**8.1 Pipeline.** `tools/fedcons_extract.py` runs the parser's own walker (`parse_akn.Walker`, unchanged) over
the cached XML and records every structural element in document order, *including* the repeats of an eId that
the parser drops (SPEC 5.7), with the position of its nearest structural ancestor and, for articles, the heading
text -> `.cache/fedcons/<actid>/<lang>.json` (the kept elements are byte-for-byte the parser's nodes; checked on
all 5,283 files). `tools/fedcons_build.py` builds the sequences and groups, computes the findings, writes
`ChLaw/FedConsistency/D/F00..F47.lean` (data), `C/F00..F47.lean` (one theorem per act and language), `All.lean`,
and `results/fedcons/{findings.csv.gz,acts.csv,counts.json}`. `tools/check_fedcons.py` checks the CSV and
counts against the claims; `tools/mutation_test_fedcons.sh` plants a wrong fact. Deterministic.

**8.2 Kernel** (`ChLaw/FedConsistency/Basic.lean`, hand-written, core only). The numbering findings reuse the
cantonal functions unchanged: `ChLaw.Consistency.checkAll` (each sequence read with a leading 0) and `jumps`
(consecutive pairs `(x, y)` with `y ≠ x + 1`), specified by `jumps_spec`; `checkAll_spec` restates `checkAll`
with `jumpsSpec`. New: `dups` (each element that already occurred earlier in its group; one pass with a
running maximum, membership test only when the element is not above every earlier one), proved equal to the
plain `dupsRef` for every list (`dups_spec`); `dupsAll` decodes group keys and codes through a names table.
`report a = (checkAll a.seqs, dupsAll a.names a.des, dupsAll a.names a.eids)`. Generated theorem:
`theorem a_<actid>_<lang>_ok : report D.Fk.a_<actid>_<lang> = (...) := by decide +kernel`.

**8.3 Designations** (`tools/fedcons_desig.py`). An article designation (`Art.`, `Art`, `Artikel`, `Article`,
`Articolo`, `§`; "Article premier", "1er" = 1; roman numerals read as numbers) is read into tokens
`(number, letter, latin)`: letter suffix a=1 ... z=26, aa=27, ab=28 ... (SR 641.711 Art. 146aa-146ai); Latin
suffix bis=1, ter=2, ... (nonies = novies, tredecies = terdecies). Connectors: ranges `–`, `-`, `−`, `bis`
(de), `à` (fr), `a` (it); lists `und`, `et`, `e`, `,`. A range covers every designation in it ("Art. 130–142c" =
130 ... 142, 142a ... 142c). When the heading starts with the rest of the designation (`<num>Art. 697l</num>
<heading>e Art. 697m`, `Art. 80d` + `novies…`, `Art. 66` + `a– 66e`), the start of the heading is read with
it. Dotted numbers ("Art. 13.11a") and unreadable designations are not a plain sequence: the whole article
context is kept apart. Paragraph numbers: "1", "1bis", "2a" (one letter at most: "3te", "4et" are unreadable;
the paragraph group is kept apart), ranges and lists as for articles; unnumbered paragraphs are skipped. List
labels: letters (`a.`, `a)`, `abis.`, doubled `aa.`), numbers (`1.`, `2bis.`, `1a.`), roman numerals (a list
starting `i` with a multi-letter roman label); any other label (bullets, `[tab]`, `1.1`, `A1`) makes the list
not checkable (kept apart). Letters: a list (or the suffixes of one article number) that has `k` and no `j` is
read in the alphabet without j (older acts: OR Art. 266i, 266k).

**8.4 Sequences and groups.** Articles that sit inside another article (quoted amendments) are not in any
sequence. An article's numbering context is its eId prefix (`""` = the main sequence, `disp_u1`, `annex_u1`,
...); within it a new context starts where the context label changes and the designation is not after the
previous one (Art. 1 again in final provisions). Per context: the article numbers in document order,
consecutive repeats collapsed; per article number, the letter suffixes and the Latin suffixes (also after a
letter: 66abis). Per element, the paragraph numbers of its paragraphs (and their suffixes). Per element, its
lists: items under another list wrapper or after another structural child continue the list unless their label
restarts it (a, 1, i) - Fedlex splits one list around a table into several wrappers. Groups for duplicates: the
canonical designations of each article context, each paragraph group and each list; the last eId segment of
every element under each eId prefix.

**8.5 Classes** (never merged; each with its own precision). Numbering, per kind (article, article suffix,
paragraph, paragraph suffix, label, label suffix): `_gap` (`y > x + 1`, `x > 0`), `_start` (`x = 0`, `y > 1`),
`_order` (`y ≤ x`). Duplicates: `dup_article`, `dup_paragraph`, `dup_label` (a designation twice in one group);
`dup_eid` (one eId on two elements in the same context); `dup_eid_restart` (one eId in two contexts - body and
final provisions or annex - where the numbering legitimately restarts: kept apart); `dup_eid_generated` (a
generated eId such as `lbl_tab` or `*_uN`: kept apart). Main figure: context `body` only (the context of the
element at the right of the jump, or of the group's element); preambles, transitional/final provisions,
amending provisions and annexes are counted apart. A finding is *language-specific* when the same finding (same
key and values) is not in all three languages; a language-specific gap whose missing eId is an existing
`missing` entry (results/faults_structure.csv.gz, absent in this language, present in another) references that
entry (`missing_ref`) and is not a new cross-language difference. Precision: council of three blind seats on
the body findings (`tools/council_fedcons.py`, seed 20261211, all members up to 60, else 60), threshold 90 %
(section 4).

**8.6 Trust boundaries.** As for the other layers: the kernel proves the lists from the generated sequences
and groups; which designations enter them (8.3, 8.4) is decided in Python, not by the kernel.
