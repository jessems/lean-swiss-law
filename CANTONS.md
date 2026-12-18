<!-- Generated from tools/CANTONS.template.md by tools/render_cantons.py. Edit the template. -->
# CANTONS.md: the cantonal layer of lean-swiss-law (unattended run of 11 Dec 2026)

Branch `cantons`, local commits only (nothing pushed). Numbers in tables and in bold come from `results/counts_cantons.json`, `results/cantons/*.json` and `council/cantons/precision.json` via `tools/render_cantons.py`; this file is rendered from `tools/CANTONS.template.md`.

**Wording.** A cantonal finding is *a difference between the language versions as rendered in benjamin-arfa/swiss-law (snapshot 2026-12-07, commit `c5f9137565b8520591492145a1c83c5fd6f1982b`)*. Only what was confirmed on a canton's official portal is called a difference in the official publication. Precision was judged by AI models, not by lawyers.

## Sources

- **Primary** (Lean data, kernel-checked theorems): [benjamin-arfa/swiss-law](https://github.com/benjamin-arfa/swiss-law), MIT, commit `c5f9137565b8520591492145a1c83c5fd6f1982b` of 2026-12-07, shallow clone of 2026-12-11. Files `ch/<canton>/<lang>/<number>.md`. Origin per file from the front matter: `LexWork` and `LexFind+LexWork` = the canton's structured data; `LexFind` = text read from a PDF (page-break artefacts, no bold article lines). The extra files compared with swisslaw-git are acts not in force (`is_active: false`); where the flag is absent the act is taken to be in force (the data does not say more). Romansh is not in this source.
- **Second reader** (corroboration only, Python): [jonashertner/swisslaw-git](https://github.com/jonashertner/swisslaw-git), CC0 1.0, commit `0a064cfad1954d929c88bc08009d1b77ce0ae0d7` (versions up to 2026-10-27). Texts of acts are not protected by copyright (Art. 5 URG).
- **Official portals** (spot checks, GET only, 1 request/s, robots.txt read first; **154** of the 200 allowed requests used): belex.sites.be.ch, bdlf.fr.ch, lex.vs.ch, gr-lex.gr.ch. Each portal's JSON record of an act (`/api/<lang>/texts_of_law/<number>`) contains the official structured text (`xhtml_tol`), which `tools/portal_check.py` reads into the same keys as the parsers.
- **Canton boundaries**: BFS ThemaKart Set 2026 (cantons 2026-01-01, generalised), Swiss OGD OPEN-BY; simplified to 42 KB (`site/data/canton_map.json`).
- **Owner decisions during the run**: the two sources were swapped at 02:04 (benjamin-arfa/swiss-law became primary, swisslaw-git the second reader); a second-reader corroboration rule was added to the publication rule; cantonal authority pages were requested for the dashboard after the merge of `origin/main`.

## What built, what did not

Built and checked:
- **Kernel**: `crossL` (`ChLaw/Cantons/Basic.lean`) compares any list of language trees pairwise, reusing the federal `merge`; `ChLaw/Cantons/Correct.lean` proves for all inputs that it returns exactly the plain specification (`crossL_spec`, `crossL_eq_some`, `crossL_two`, `crossL_three`) and that on de, fr, it it equals the federal `cross` (`cross_eq_crossL`); `ChLaw/Cantons/Test.lean` proves and refutes fixtures. Axioms used: `propext`, `Classical.choice`, `Quot.sound` only. Federal theorems untouched.
- **Data and theorems**: **2,449** acts as Lean data, one theorem each (`crossL [...] [...] = some [...] := by decide +kernel`), build green, nothing quarantined (see Quarantine).
- **Guards**: `check_federal_unchanged` (federal results byte-identical to the baseline; federal Lean and tools identical to `40bc63f`), `check_lean_source`, `check_keys_cantons`, `check_counts_cantons`, mutation test (flip a `live`, drop a node: the check fails), generator determinism (two runs byte-identical).
- **Parsers**: primary `tools/parse_md_arfa.py`, second reader `tools/parse_md_canton.py` (de/fr/it/rm), golden tests for at least three acts per canton each; rules in `docs/CANTONS_SPEC.md` sections 5 and 6.
- **Second reader**: corroboration per finding, version drift, reverse view, Romansh single-rendering report.
- **Portal**: pilot (keys of 3 acts per canton against the official structure), recall check (random acts per canton), confirmation of every finding of a structured act.
- **Council**: three blind seats on all non-PDF findings and on the PDF-derived classes (sample).
- **Dashboard**: canton map, Cantons page, canton pages, cantonal search, act and finding pages with the portal status of each finding (Gemini 4 Neon); after merging `origin/main` (federal authority pages), one authority page per canton (`#/authority/canton-be`, ...) for the body that publishes the systematic collection, as far as verified on the portal (`data/cantons/authorities.json`): Fribourg and Valais State Chancellery, Graubünden Standeskanzlei; for Bern the portal texts read do not name the publishing body, so the page is titled "Canton of Bern – systematic collection (BSG)" and says so. See `site/NOTES.md`.

## Scale ladder

1. **Pilot** (3 acts per canton): every pilot difference read against the Markdown and the portal (be/661.11, be/661.521.1, be/945.1-1; FR, VS and GR pilots had none). Primary keys against official keys:

| Canton | Pilot: official keys found by the primary parser | Rung 2: keys shared with the second reader (of the primary's) | Rung 2 files compared |
|---|---:|---:|---:|
| Bern | 99.7 % | 99.2 % | 116 |
| Fribourg | 100.0 % | 99.9 % | 118 |
| Valais | 100.0 % | 100.0 % | 64 |
| Graubünden | 90.1 % | 99.8 % | 84 |

2. **Rung 2** (60 acts per canton, fixed seed): primary against second reader, both structured and same version (table above). Three parser gaps were fixed (CORRECTIONS.md, cantonal layer).
3. **All acts**: 2,449 acts compared, build green.

Order, stated plainly: the generator was first run on all acts (to have the build and the guards) before the rung-2 sample was measured; the rung-2 measurement and the parser fixes it led to came after, and the full corpus was regenerated and rebuilt with the fixed parser (findings unchanged, CORRECTIONS.md). The pilot gate was passed before any full-corpus number was used.

## Per canton

| Canton | Languages compared | Acts in the primary | Not in force | Acts compared (structured / PDF-derived) | Compared provisions | Kernel-checked differences, all classes | Candidates (body, structured, designation keys) | Corroborated by the second reader | Headline | Headline per 1,000 provisions |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Bern (BE) | de–fr | 1,088 | 368 | 629 / 0 | 76,225 | 18 | 2 | 0 | 0 | 0.00 |
| Fribourg (FR) | de–fr | 1,598 | 799 | 707 / 64 | 71,603 | 234 | 0 | 0 | 0 | 0.00 |
| Valais (VS) | de–fr | 916 | 236 | 664 / 0 | 76,889 | 0 | 0 | 0 | 0 | 0.00 |
| Graubünden (GR) | de–it | 669 | 258 | 361 / 24 | 38,298 | 26 | 0 | 0 | 0 | 0.00 |

All kernel-checked differences by group (everything except `candidate` is kept apart; a candidate enters the headline only when the second reader corroborates it):

| Canton | Group | missing | repealed_live |
|---|---|---:|---:|
| Bern | candidate (body, structured, designation keys) | 2 | 0 |
| Bern | transitional/final provisions | 0 | 1 |
| Bern | act with conflicting duplicate identifiers | 13 | 2 |
| Fribourg | PDF-derived act | 231 | 3 |
| Valais | (none) | 0 | 0 |
| Graubünden | PDF-derived act | 26 | 0 |

The second reader on all 278 differences (reasons per row in `results/cantons/corroboration.csv`; for the PDF-derived acts of Fribourg and Graubünden the versions mostly differ between the two renderings, or the act is missing there):

| Canton | Corroborated | Contradicted (renderings disagree) | Not comparable |
|---|---:|---:|---:|
| Bern | 0 | 14 | 4 |
| Fribourg | 0 | 0 | 234 |
| Valais | 0 | 0 | 0 |
| Graubünden | 0 | 0 | 26 |

### Official portals

| Canton | Random acts checked on the portal | Acts whose official structure differs between languages | 95 % interval (share of acts) | Structured findings checked on the portal | Confirmed | Not confirmed | Not found | PDF-derived findings (portal has only PDF) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Bern | 12 | 0 | 0.0–24.3 % | 18 | 1 | 13 | 4 | 0 |
| Fribourg | 12 | 0 | 0.0–24.3 % | 0 | 0 | 0 | 0 | 234 |
| Valais | 12 | 0 | 0.0–24.3 % | 0 | 0 | 0 | 0 | 0 |
| Graubünden | 12 | 0 | 0.0–24.3 % | 0 | 0 | 0 | 0 | 26 |

The portal confirmation rate of the headline cannot be computed: the headline is empty. The confirmation rate over all structured-act findings is in the table (Bern only, the other cantons have none).

### Council precision

| Class | In class | Judged | Real | Artefact | Legitimate | Cannot tell | Split | Precision | 95 % interval | Published as |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Bern, structured acts (all findings, all kept apart) | 18 | 18 | 1 | 17 | 0 | 0 | 0 | 5.6 % | 1.0–25.8 % | kept apart (no class member in the headline) |
| Fribourg, PDF-derived acts (kept apart) | 234 | 30 | 21 | 8 | 0 | 1 | 0 | 70.0 % | 52.1–83.3 % | kept apart (PDF-derived, never headline) |
| Graubünden, PDF-derived acts (kept apart) | 26 | 26 | 13 | 8 | 0 | 5 | 0 | 50.0 % | 32.1–67.9 % | kept apart (PDF-derived, never headline) |

"Real" means the two Markdown renderings differ as reported. On the PDF-derived classes the seats split: Gemini 4 Carbon and Grok 4.7 Fast voted "real" where a paragraph number is missing from one PDF-derived text, while Claude Sonnet 5.5 voted "artefact" because the provision itself is present in both languages. The orchestrator read items 30, 31, 45 and 60 and agrees with "artefact" (the paragraph is present without its number). These classes are kept apart whatever the vote. Grok's votes match Carbon's on 71 of 74 items, but its reasons are worded independently.

### Version drift

| Canton | Acts compared in both sources | Primary newer than second reader | Second reader newer | Only in the primary | Only in the second reader |
|---|---:|---:|---:|---:|---:|
| Bern | 636 | 8 | 0 | 2 | 1 |
| Fribourg | 788 | 8 | 31 | 6 | 1 |
| Valais | 662 | 48 | 0 | 2 | 0 |
| Graubünden | 403 | 43 | 27 | 0 | 0 |

## Numbering consistency (all cantons, one language at a time)

A second check works for every canton, including those with one official language: each act is compared with itself. Do its article numbers, paragraph numbers and list letters run without gaps? For each act version the kernel proves the exact list of jumps in these sequences (`ChLaw/Consistency/Basic.lean`: `jumps`, `check`, `jumps_spec`). **19,898** act versions in **26** cantons were checked. Where the third-party rendering has no structured text, the act is read directly from the canton's official portal: one reader per publication system (`tools/official_reader.py`), with GET requests only, robots.txt respected (including Geneva's 5-second crawl delay), at most 1 request per second per host, and every response cached. **0** cantons cannot be checked. Zurich and Jura publish their consolidated texts only as PDF, and Schwyz's website asks AI crawlers not to fetch it: their structure is read from the layout of the PDFs (`tools/pdf_layout.py`: type size, bold type and position of each line; superscript paragraph numbers, article headings at the column's edge, list items; footnote calls, running heads, quoted amendments and annexes left out), the official PDFs for Zurich and Jura (each act's official page gives its status, `tools/act_pages.py`), LexFind's copies for Schwyz (no request to sz.ch; findings are facts about that copy until confirmed in the official text). Acts the other cantons publish only as PDF are read the same way from LexFind's copies (`tools/pdf_layout.py supplement`), and acts the rendering lacks or marks repealed while the canton's portal lists them in force from the portal's structured record (Bern and Graubünden, whose portals do not answer this server: from LexFind's copies of the portals' PDFs): **993** acts in 26 cantons, each added to its canton's module with its source in the docstring. An act that prints no article headings (a decision, an agreement, a tariff) is read by its numbered items ("1.", "2." or "I.", "II."), which stand in for its article numbers (369 acts; a three-model council reading a sample of them blind found the same top-level items in 33 of 40; a jump is an `item_gap`); 186 acts print neither and have nothing to check, and 10 more are left out because their items do not read as one list (a table, a page read across). On the coverage page an act whose whole text is its title and a line (an annex that is a drawing, a tariff kept at an office) has nothing to check in any test, and a catalogue entry the official site shows no longer in force is outside the tests. The reader was calibrated on 332 acts that also have an official structured text: for 322 it gives the same numbering findings; most of the rest are paragraphs one source prints and the other omits. Neuchâtel is read from the official pages of rsn.ne.ch (`ne-html`); its status, like Schwyz's, comes from LexFind (`tools/lexfind.py`), which agrees with the official indexes on 18,622 of 18,701 acts in the cantons where both are read. Neuchâtel was first read from the rendering, when rsn.ne.ch did not answer. Comparing the two readings of all 795 acts (`tools/ne_portal.py`, every finding, not a sample), 45 of the rendering's 231 distinct findings show the same jump in the official text and 186 do not (19.5 %, 95 % interval 14.9–25.1 %). The rendering drops grouped repealed articles ("Art. 17 à Art. 18"), articles printed without a period ("Art 40") and an article set in a table (constitution, Art. 3), and reads articles quoted in amending provisions as its own. The official text has 16 jumps the rendering misses. The Neuchâtel theorems state the official sequences.

| Canton | Read from | Acts checked | Acts with an article-numbering gap |
|---|---|---:|---:|
| AG | benjamin-arfa/swiss-law rendering (portal-checked sample) | 458 | 1 |
| AI | official portal (LexWork) | 418 | 2 |
| AR | benjamin-arfa/swiss-law rendering (portal-checked sample) | 330 | 1 |
| BE | benjamin-arfa/swiss-law rendering (portal-checked sample) | 723 | 0 |
| BL | benjamin-arfa/swiss-law rendering (portal-checked sample) | 864 | 7 |
| BS | benjamin-arfa/swiss-law rendering (portal-checked sample) | 1,067 | 2 |
| FR | benjamin-arfa/swiss-law rendering (portal-checked sample) | 793 | 0 |
| GE | official portal (silgeneve.ch) | 842 | 4 |
| GL | benjamin-arfa/swiss-law rendering (portal-checked sample) | 487 | 0 |
| GR | benjamin-arfa/swiss-law rendering (portal-checked sample) | 417 | 0 |
| JU | official portal's PDF (structure read from the layout) | 834 | 8 |
| LU | benjamin-arfa/swiss-law rendering (portal-checked sample) | 630 | 0 |
| NE | official portal (rsn.ne.ch) | 820 | 14 |
| NW | official portal (LexWork) | 400 | 0 |
| OW | official portal (LexWork) | 507 | 2 |
| SG | benjamin-arfa/swiss-law rendering (portal-checked sample) | 727 | 3 |
| SH | official portal (LexWork) | 432 | 1 |
| SO | benjamin-arfa/swiss-law rendering (portal-checked sample) | 535 | 12 |
| SZ | LexFind's copy of the official PDF (structure read from the layout) | 423 | 7 |
| TG | benjamin-arfa/swiss-law rendering (portal-checked sample) | 460 | 2 |
| TI | official portal (Raccolta delle leggi) | 622 | 8 |
| UR | official portal (LexWork) | 378 | 2 |
| VD | official portal (BLV) | 1,989 | 14 |
| VS | benjamin-arfa/swiss-law rendering (portal-checked sample) | 693 | 2 |
| ZG | benjamin-arfa/swiss-law rendering (portal-checked sample) | 649 | 3 |
| ZH | official portal's PDF (structure read from the layout) | 913 | 15 |

| Check | Listed (kernel-checked) | Judged on the official portals | Same in the official text | Rendering only | Precision | 95 % interval | Published as |
|---|---:|---:|---:|---:|---:|---:|---|
| Article numbers skip (Art. 11 → Art. 14) | 25 | 24 | 22 | 2 | 91.7 % | 74.2–97.7 % | findings |
| Paragraph numbers skip (1, 2, 4) | 42 | 29 | 22 | 7 | 75.9 % | 57.9–87.8 % | unverified candidates |
| List letters or numbers skip (a, b, d) | 196 | 30 | 22 | 8 | 73.3 % | 55.6–85.8 % | unverified candidates |
| Article order breaks | 3 | 3 | 2 | 1 | 66.7 % | 20.8–93.9 % | unverified candidates |

The precision below is for the cantons read from the rendering; "same in the official text" means the canton's official structured text on its portal shows the same jump. Cantons read from their official portal show the official text itself; the readers were checked by hand on samples, and every reading rule that a sample showed to be wrong was fixed (CORRECTIONS.md). A gap is usually editorial practice, not a mistake: provisions are dropped after they took effect, or repealed articles are printed without a stub. Only the article-number check reaches the 90 % threshold.

Tools: `tools/consistency_pilot.py` (pilot and artefact filters), `tools/consistency_build.py` (sequences, findings, Lean modules), `tools/check_consistency.py` (guard), `tools/consistency_precision.py` (portal sample, fixed seed), `tools/build_site_consistency.py` (map data).

## Text checks: impossible dates, references to federal acts, references to acts of the same canton

Run of 11 Dec 2026 on branch `cantonal-dates-refs`. The same 19,898 act versions as the numbering check, read from the same sources and caches (`tools/cantonal_text.py`: body text and footnotes / editorial notes kept apart). Findings are facts about the text as rendered by the named source; only findings confirmed on, or read from, the official portal are facts about the official text. Precision of the reference checks was judged by AI language models (carbon (gemini-4-carbon), grok (grok-4.7), sonnet (claude-sonnet-5-5)), not by lawyers.

### Official status of the citing acts

`tools/cantonal_status.py`: for 19 LexWork cantons the portal's own act index with repealed acts shown (`/api/<lang>/texts_of_law/lightweight_index?show_abrogated=true`, one request per canton) and the record of each repealed act (`abrogated_dates_str`: the date the repeal takes effect); for GE and VD the official page already cached (acts in force only, no dates); for TI the official index of acts in force with its archived copies since 2013 (`tools/ti_history.py`, `results/cantons/ti_history/`): an act that left the index is repealed, with the window between the last copy that lists it and the first that does not, no exact date. GET only, robots.txt read and obeyed per host, at most 1 request per second per host, every response cached in `.cache/official/`. Of 20,695 acts present in both sources, the rendering's flag disagrees with the official status for 53 acts (rendering: in force; official: repealed) and 218 acts (rendering: repealed; official: in force). 45 of the checked act versions are not officially in force: their findings form their own class.

| Canton | Official status read from | Acts in the status table | In force | Repealed (with date) | Not in the official index | Rendering: in force, official: repealed | Rendering: repealed, official: in force | Checked act versions not officially in force |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| AG | LexWork portal index and records | 981 | 463 | 298 | 220 | 0 | 2 | 0 |
| AI | LexWork portal index and records | 508 | 421 | 73 | 14 | 0 | 3 | 0 |
| AR | LexWork portal index and records | 450 | 332 | 94 | 24 | 0 | 0 | 0 |
| BE | LexWork portal index and records | 1,089 | 712 | 124 | 253 | 11 | 2 | 11 |
| BL | LexWork portal index and records | 1,150 | 860 | 124 | 166 | 4 | 5 | 4 |
| BS | LexWork portal index and records | 1,539 | 1,066 | 358 | 115 | 2 | 1 | 1 |
| FR | LexWork portal index and records | 1,602 | 811 | 331 | 460 | 0 | 12 | 0 |
| GE | official page (in force only, no dates) | 842 | 842 | 0 | 0 | 0 | 8 | 0 |
| GL | LexWork portal index and records | 732 | 489 | 143 | 100 | 1 | 13 | 1 |
| GR | LexWork portal index and records | 669 | 419 | 172 | 78 | 0 | 8 | 0 |
| JU | official page (in force only, no dates) | 855 | 838 | 0 | 0 | 0 | 7 | 0 |
| LU | LexWork portal index and records | 1,019 | 630 | 177 | 212 | 0 | 9 | 0 |
| NE | official page (in force only, no dates) | 1,656 | 823 | 833 | 0 | 0 | 13 | 0 |
| NW | LexWork portal index and records | 730 | 401 | 36 | 293 | 0 | 1 | 0 |
| OW | LexWork portal index and records | 873 | 517 | 83 | 273 | 0 | 5 | 0 |
| SG | LexWork portal index and records | 1,406 | 731 | 347 | 328 | 0 | 2 | 0 |
| SH | LexWork portal index and records | 621 | 432 | 4 | 185 | 0 | 3 | 0 |
| SO | LexWork portal index and records | 1,520 | 540 | 951 | 29 | 28 | 0 | 28 |
| SZ | official page (in force only, no dates) | 582 | 430 | 152 | 0 | 0 | 4 | 0 |
| TG | LexWork portal index and records | 609 | 461 | 59 | 89 | 0 | 4 | 0 |
| TI | official index of acts in force and its archived copies since 2013 (repeal window, no exact date) | 882 | 623 | 259 | 0 | 0 | 3 | 0 |
| UR | LexWork portal index and records | 484 | 379 | 0 | 105 | 0 | 4 | 0 |
| VD | official page (in force only, no dates) | 1,989 | 1,989 | 0 | 0 | 0 | 79 | 0 |
| VS | LexWork portal index and records | 916 | 693 | 67 | 156 | 0 | 13 | 0 |
| ZG | LexWork portal index and records | 915 | 690 | 142 | 83 | 0 | 2 | 0 |
| ZH | official page (in force only, no dates) | 944 | 936 | 8 | 0 | 7 | 15 | 0 |

### Check 1: impossible calendar dates

185,709 dates with a month name read in the cantonal acts; **2** impossible (kernel: `ChLaw/Dates/Basic.lean`, `validDate_iff`, `invalid_spec`; 25,250 theorems including the federal acts); every one was checked on the official portal: 2 of 2 same in the official text. Recall smoke test: the two impossible dates reported by a comparable project (BS 561.121 § 10 "31. Juni", GL IV G/5/10 Art. 9 "31. September") are both found. Federal corpus (separate, never added): 3 impossible dates, all in SR 817.023.41 (one transitional provision, three languages). Acts with no structured text are read from the text extracted from their PDFs (text-only layer: Jura, Schwyz, most of Zurich and PDF-only acts in 21 cantons; Schwyz from the LexFind copy, as the canton's website asks AI crawlers not to fetch it): 234 acts, 1,526 dates, **0** impossible (234 theorems, `ChLaw/Dates/C/T_*.lean`), kept apart from the numbers above. The date check and both reference checks run on this text; the numbering check needs the structure. A PDF-only act whose PDF prints article headings or numbered items is read from the PDF's layout instead (`tools/pdf_layout.py supplement`, LexFind's copy of the canton's PDF) and joins the numbering check and the reference checks of its canton, marked with its source; the text-only layer keeps the acts with neither.

- **BS 561.121**, § 10 (de, body): "31. Juni" — same in the official text (portal checked).
- **GL IV G/5/10**, Art. 9 (de, body): "31. September" — same in the official text (portal checked).
- **Federal SR 817.023.41**, `disp_u2/para` (de, body): "31. September 2008" — Fedlex XML (official publication).
- **Federal SR 817.023.41**, `disp_u2/para` (fr, body): "31 septembre 2008" — Fedlex XML (official publication).
- **Federal SR 817.023.41**, `disp_u1/para` (it, body): "31 settembre 2008" — Fedlex XML (official publication).

### Check 2: references to federal acts

86,130 references, 67,769 resolved, 18,361 unresolved. 2,043 references (all classes, kept-apart ones included) whose target was repealed on a known date: median age 4,361 days (10th–90th percentile 953–10,205 days); under 1 year 110, 1–5 years 365, 5–10 years 402, 10 years or more 1,166. On the text-only layer (kept apart, not judged by the council): 394 references, 256 to a provision or act in force, 124 unresolved, **0** to a repealed federal act or article or an absent article in an act in force (468 theorems, `ChLaw/Refs/C/T_*.lean`).

| Canton | Act versions | References | Resolved | Unresolved | Target in force | act no longer in force (Fedlex) | act no longer published in the SR (Fedlex) | provision is a repealed stub | provision absent from the current text | act in force, outside the corpus (treaty, no SR number, no XML) | repealed less than a year before the snapshot (consolidation lag) | Kept apart (notes, ingress, repeal/amendment/transitional clauses, citing act not in force) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AG | 458 | 2,401 | 2,135 | 266 | 2,036 | 13 | 0 | 18 | 13 | 7 | 6 | 42 |
| AI | 418 | 1,092 | 804 | 288 | 763 | 16 | 0 | 12 | 3 | 2 | 0 | 8 |
| AR | 330 | 1,909 | 1,572 | 337 | 1,449 | 14 | 0 | 11 | 16 | 2 | 0 | 80 |
| BE | 1,361 | 7,752 | 5,438 | 2,314 | 5,181 | 31 | 0 | 27 | 5 | 40 | 11 | 143 |
| BL | 864 | 2,683 | 2,294 | 389 | 2,146 | 36 | 0 | 23 | 15 | 3 | 3 | 68 |
| BS | 1,067 | 2,313 | 2,028 | 285 | 1,921 | 21 | 0 | 26 | 9 | 7 | 2 | 42 |
| FR | 1,570 | 6,221 | 3,425 | 2,796 | 3,121 | 68 | 1 | 23 | 16 | 22 | 4 | 170 |
| GE | 842 | 3,297 | 2,175 | 1,122 | 2,118 | 18 | 0 | 7 | 10 | 5 | 0 | 17 |
| GL | 487 | 1,924 | 1,461 | 463 | 1,410 | 11 | 0 | 19 | 2 | 4 | 1 | 14 |
| GR | 825 | 3,290 | 2,369 | 921 | 2,213 | 9 | 0 | 4 | 12 | 20 | 2 | 109 |
| JU | 834 | 3,540 | 2,335 | 1,205 | 2,100 | 98 | 0 | 33 | 21 | 2 | 3 | 78 |
| LU | 630 | 2,838 | 2,468 | 370 | 2,373 | 17 | 0 | 15 | 10 | 3 | 2 | 48 |
| NE | 820 | 3,011 | 2,312 | 699 | 2,185 | 23 | 0 | 6 | 7 | 2 | 0 | 89 |
| NW | 400 | 3,378 | 2,930 | 448 | 2,809 | 12 | 0 | 17 | 8 | 9 | 3 | 72 |
| OW | 507 | 2,881 | 2,422 | 459 | 2,300 | 34 | 0 | 22 | 6 | 9 | 3 | 48 |
| SG | 727 | 3,999 | 2,974 | 1,025 | 2,843 | 14 | 0 | 14 | 0 | 1 | 0 | 102 |
| SH | 432 | 2,171 | 1,689 | 482 | 1,551 | 40 | 0 | 29 | 12 | 20 | 2 | 35 |
| SO | 535 | 3,253 | 2,929 | 324 | 2,791 | 17 | 0 | 31 | 12 | 4 | 7 | 67 |
| SZ | 423 | 2,962 | 2,718 | 244 | 2,607 | 32 | 0 | 29 | 7 | 20 | 2 | 21 |
| TG | 460 | 1,737 | 1,462 | 275 | 1,407 | 10 | 0 | 9 | 3 | 2 | 3 | 28 |
| TI | 622 | 2,042 | 1,762 | 280 | 1,720 | 8 | 0 | 17 | 7 | 3 | 1 | 6 |
| UR | 378 | 2,028 | 1,774 | 254 | 1,658 | 30 | 0 | 13 | 11 | 22 | 0 | 35 |
| VD | 1,989 | 8,781 | 7,468 | 1,313 | 7,118 | 137 | 0 | 10 | 28 | 31 | 18 | 126 |
| VS | 1,357 | 5,230 | 4,133 | 1,097 | 3,993 | 25 | 0 | 33 | 21 | 8 | 6 | 47 |
| ZG | 649 | 2,448 | 2,219 | 229 | 2,120 | 16 | 0 | 20 | 6 | 3 | 0 | 54 |
| ZH | 913 | 2,949 | 2,473 | 476 | 2,361 | 24 | 0 | 18 | 2 | 22 | 3 | 43 |

| Class | Language | In class | Judged | Real | Artefact | Legitimate | Cannot tell | Split | Precision | 95 % interval | Published as |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| act no longer in force (Fedlex) | de | 432 | 25 | 21 | 2 | 2 | 0 | 0 | 84.0 % | 65.3–93.6 % | unverified candidates |
| act no longer in force (Fedlex) | fr | 330 | 25 | 21 | 1 | 3 | 0 | 1 | 84.0 % | 65.3–93.6 % | unverified candidates |
| act no longer in force (Fedlex) | it | 12 | 11 | 11 | 0 | 0 | 0 | 0 | 100.0 % | 74.1–100.0 % | findings |
| act no longer published in the SR (Fedlex) | de | 1 | 0 | 0 | 0 | 0 | 0 | 0 | – | – | unverified candidates |
| act without a Fedlex status | de | 5 | 5 | 0 | 5 | 0 | 0 | 0 | 0.0 % | 0.0–43.4 % | unverified candidates |
| provision is a repealed stub | de | 381 | 30 | 26 | 3 | 1 | 0 | 0 | 86.7 % | 70.3–94.7 % | unverified candidates |
| provision is a repealed stub | fr | 86 | 30 | 29 | 1 | 0 | 0 | 0 | 96.7 % | 83.3–99.4 % | findings |
| provision is a repealed stub | it | 19 | 19 | 18 | 1 | 0 | 0 | 0 | 94.7 % | 75.4–99.1 % | findings |
| provision absent from the current text | de | 160 | 30 | 23 | 7 | 0 | 0 | 0 | 76.7 % | 59.1–88.2 % | unverified candidates |
| provision absent from the current text | fr | 92 | 29 | 25 | 3 | 1 | 0 | 1 | 86.2 % | 69.4–94.5 % | unverified candidates |
| provision absent from the current text | it | 10 | 10 | 6 | 3 | 1 | 0 | 0 | 60.0 % | 31.3–83.2 % | unverified candidates |
| act in force, outside the corpus (treaty, no SR number, no XML) | de | 213 | 30 | 30 | 0 | 0 | 0 | 0 | 100.0 % | 88.6–100.0 % | findings |
| act in force, outside the corpus (treaty, no SR number, no XML) | fr | 55 | 30 | 27 | 3 | 0 | 0 | 0 | 90.0 % | 74.4–96.5 % | findings |
| act in force, outside the corpus (treaty, no SR number, no XML) | it | 5 | 3 | 3 | 0 | 0 | 0 | 0 | 100.0 % | 43.8–100.0 % | unverified candidates |
| repealed less than a year before the snapshot (consolidation lag) | de | 50 | 30 | 25 | 5 | 0 | 0 | 0 | 83.3 % | 66.4–92.7 % | unverified candidates |
| repealed less than a year before the snapshot (consolidation lag) | fr | 30 | 27 | 18 | 9 | 0 | 0 | 0 | 66.7 % | 47.8–81.4 % | unverified candidates |
| repealed less than a year before the snapshot (consolidation lag) | it | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 100.0 % | 34.2–100.0 % | unverified candidates |
| kept apart: in a provision that repeals, amends or transitionally keeps the target | de | 102 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in a provision that repeals, amends or transitionally keeps the target | fr | 207 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in a provision that repeals, amends or transitionally keeps the target | it | 23 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in the act's ingress (the law it was enacted under) | de | 260 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in the act's ingress (the law it was enacted under) | fr | 157 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in the act's ingress (the law it was enacted under) | it | 2 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: citing act officially not in force | de | 11 | – | – | – | – | – | – | – | – | kept apart (not sampled) |

### Check 3: references to acts of the same canton

115,436 references in 26 cantons, 90,526 resolved, 24,910 unresolved. 4,102 references (all classes, kept-apart ones included) whose target was repealed on a known date: median age 3,995 days (10th–90th percentile 708–6,552 days); under 1 year 309, 1–5 years 573, 5–10 years 1,000, 10 years or more 2,220. On the text-only layer (kept apart, not judged by the council): 234 acts, 849 references, 615 to an act in force, 155 unresolved, **2** to a repealed act of the canton (468 theorems, `ChLaw/Refs/C/CRT_*.lean`, against the same canton index).

| Canton | Act versions | References | Resolved | Unresolved | Target in force | target act repealed (official index) | target number not in the official index | target act no longer in the official index of acts in force (Ticino, archived index states since 2013) | repealed less than a year before the snapshot (consolidation lag) | Kept apart (notes, ingress, repeal/amendment/transitional clauses, citing act not in force) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AG | 458 | 1,678 | 1,422 | 256 | 1,302 | 5 | 0 | 0 | 0 | 115 |
| AI | 418 | 460 | 253 | 207 | 247 | 0 | 0 | 0 | 0 | 6 |
| AR | 330 | 1,609 | 1,283 | 326 | 1,114 | 1 | 0 | 0 | 0 | 168 |
| BE | 1,361 | 14,101 | 10,572 | 3,529 | 9,864 | 24 | 0 | 0 | 1 | 683 |
| BL | 864 | 5,438 | 4,229 | 1,209 | 3,957 | 8 | 0 | 0 | 0 | 264 |
| BS | 1,067 | 3,361 | 2,333 | 1,028 | 2,194 | 6 | 5 | 0 | 0 | 128 |
| FR | 1,570 | 13,392 | 10,316 | 3,076 | 9,205 | 39 | 12 | 0 | 4 | 1,056 |
| GE | 842 | 6,629 | 5,716 | 913 | 5,517 | 18 | 0 | 0 | 0 | 181 |
| GL | 487 | 1,424 | 1,182 | 242 | 1,140 | 3 | 0 | 0 | 0 | 39 |
| GR | 825 | 3,000 | 2,619 | 381 | 2,388 | 4 | 0 | 0 | 2 | 225 |
| JU | 834 | 4,619 | 3,691 | 928 | 3,261 | 80 | 2 | 0 | 1 | 347 |
| LU | 630 | 4,455 | 3,398 | 1,057 | 3,178 | 6 | 0 | 0 | 0 | 214 |
| NE | 820 | 4,527 | 3,781 | 746 | 3,517 | 18 | 0 | 0 | 0 | 246 |
| NW | 400 | 2,496 | 2,088 | 408 | 1,950 | 0 | 0 | 0 | 0 | 138 |
| OW | 507 | 2,395 | 1,806 | 589 | 1,658 | 5 | 0 | 0 | 18 | 125 |
| SG | 727 | 5,286 | 4,254 | 1,032 | 3,784 | 20 | 0 | 0 | 0 | 450 |
| SH | 432 | 1,185 | 720 | 465 | 691 | 0 | 1 | 0 | 0 | 28 |
| SO | 535 | 2,885 | 2,313 | 572 | 1,866 | 11 | 0 | 0 | 1 | 435 |
| SZ | 423 | 2,190 | 1,745 | 445 | 1,612 | 4 | 0 | 0 | 0 | 129 |
| TG | 460 | 946 | 816 | 130 | 803 | 0 | 0 | 0 | 0 | 13 |
| TI | 622 | 1,919 | 1,387 | 532 | 1,331 | 0 | 0 | 1 | 2 | 53 |
| UR | 378 | 2,380 | 2,122 | 258 | 2,097 | 0 | 16 | 0 | 0 | 9 |
| VD | 1,989 | 16,634 | 13,252 | 3,382 | 12,556 | 161 | 99 | 0 | 0 | 436 |
| VS | 1,357 | 4,988 | 3,095 | 1,893 | 3,074 | 5 | 0 | 0 | 0 | 16 |
| ZG | 649 | 2,791 | 2,321 | 470 | 2,223 | 5 | 0 | 0 | 0 | 93 |
| ZH | 913 | 4,648 | 3,812 | 836 | 3,569 | 23 | 11 | 0 | 28 | 181 |

| Class | Language | In class | Judged | Real | Artefact | Legitimate | Cannot tell | Split | Precision | 95 % interval | Published as |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| target act repealed (official index) | de | 131 | 30 | 12 | 2 | 16 | 0 | 0 | 40.0 % | 24.6–57.7 % | unverified candidates |
| target act repealed (official index) | fr | 312 | 29 | 20 | 4 | 5 | 0 | 0 | 69.0 % | 50.8–82.7 % | unverified candidates |
| target act repealed (official index) | it | 3 | 3 | 2 | 0 | 1 | 0 | 0 | 66.7 % | 20.8–93.9 % | unverified candidates |
| target number not in the official index | de | 39 | 25 | 19 | 0 | 6 | 0 | 3 | 76.0 % | 56.6–88.5 % | unverified candidates |
| target number not in the official index | fr | 107 | 6 | 1 | 0 | 5 | 0 | 0 | 16.7 % | 3.0–56.4 % | unverified candidates |
| target act no longer in the official index of acts in force (Ticino, archived index states since 2013) | it | 1 | 0 | 0 | 0 | 0 | 0 | 0 | – | – | unverified candidates |
| repealed less than a year before the snapshot (consolidation lag) | de | 51 | 4 | 2 | 1 | 1 | 0 | 0 | 50.0 % | 15.0–85.0 % | unverified candidates |
| repealed less than a year before the snapshot (consolidation lag) | fr | 3 | 2 | 2 | 0 | 0 | 0 | 0 | 100.0 % | 34.2–100.0 % | unverified candidates |
| repealed less than a year before the snapshot (consolidation lag) | it | 3 | 0 | 0 | 0 | 0 | 0 | 0 | – | – | unverified candidates |
| kept apart: in a provision that repeals, amends or transitionally keeps the target | de | 1,195 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in a provision that repeals, amends or transitionally keeps the target | fr | 1,664 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in a provision that repeals, amends or transitionally keeps the target | it | 100 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in the act's ingress (the law it was enacted under) | de | 67 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in the act's ingress (the law it was enacted under) | fr | 62 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in the act's ingress (the law it was enacted under) | it | 5 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: citing act officially not in force | de | 50 | – | – | – | – | – | – | – | – | kept apart (not sampled) |

The tables give the second council round; the first round, on earlier resolver rules, is kept in `council/textrefs/round1/` (its systematic artefacts and the rule changes they led to are in CORRECTIONS.md).

Tools: `tools/cantonal_text.py`, `tools/cantonal_status.py`, `tools/fedlex_meta.py` (titles, short titles and repeal dates of every federal act, cached SPARQL; the federal index files are untouched), `tools/cantonal_dates.py`, `tools/cantonal_fedrefs.py`, `tools/cantonal_canrefs.py`, `tools/council_textrefs.py` (sample, tally; prompt and votes in `council/textrefs/`), `tools/counts_textchecks.py`, `tools/build_site_textchecks.py`, `tools/mutation_test_textchecks.py`.

## Five findings (each read by the orchestrating model against both renderings and the portal; not checked by a lawyer)

1. **BE 945.1-1 (Interkantonale Vereinbarung zum Abbau technischer Handelshemmnisse), Art. 12 para. 3**: **confirmed on the official portal.** The German text has a paragraph number 3 with no text; its paragraph 1 holds two sentences that the French text splits into paragraphs 1 and 2, so the French paragraph 3 ("La dénonciation devient effective …") is the German paragraph 2. Kept apart (the article sits under "7 Schlussbestimmungen", context transitional/final), so it is not in the headline. https://www.belex.sites.be.ch/app/de/texts_of_law/945.1-1 · https://www.belex.sites.be.ch/app/fr/texts_of_law/945.1-1
2. **BE 661.11 (Steuergesetz), transitional articles T4-1 and T4-2** (15 differences): **not confirmed** — the official structure is identical in both languages; the primary rendering places a quoted amending heading ("Art. 16") under a different transitional article in French. The second reader agrees with the portal (renderings disagree). https://www.belex.sites.be.ch/app/de/texts_of_law/661.11 · https://www.belex.sites.be.ch/app/fr/texts_of_law/661.11
3. **BE 661.521.1, "5a"**: **not confirmed** — a heading "5a" in German and a numbered paragraph "5a" without text in French in the primary rendering; the portal has neither difference. https://www.belex.sites.be.ch/app/de/texts_of_law/661.521.1
4. **FR 559.4 (PTI Schweiz convention), 88 differences** (PDF-derived): **not checkable on the portal** (PDF only). In the German PDF text the paragraph numbers are lost, so French paragraphs have no German counterpart by key; the provisions themselves are present in both. Council seats split on whether this is "real" (renderings differ) or an artefact. https://bdlf.fr.ch/app/de/texts_of_law/559.4
5. **GR 803.110, Art. 21 para. 2** (Romansh report, second reader only): in swisslaw-git the Italian paragraph 2 is empty while German and Romansh have text; **not confirmed** — the official Italian text has the paragraph. https://www.gr-lex.gr.ch/app/it/texts_of_law/803.110

Also read: VS 112.1 — swisslaw-git (PDF-derived German) has no article where the French has "Article unique"; the portal has Art. 1 in both languages (not confirmed).

## Quarantine

**0** / **0** / **0** / **0** acts quarantined (BE / FR / VS / GR): under the 1 % gate.

## Providers and escalations

- Claude Sonnet 5.5: second-reader parser, primary parser, generator and guards, corroboration and Romansh report, parser fixes (rung 2), council seat. Gemini 4 Neon (medium): dashboard. Gemini 4 Carbon and Grok 4.7 Fast: council seats. Claude Opus 5.5 (orchestrator): kernel generalisation and lemmas, portal tooling, pilot reading, adjudication, docs.
- Escalations (Claude Fable 5.2): none. All providers were available.

## Build time and memory

See `results/cantons/generator_stats.json` and the build logs (`logs/build-cantons-*.log`, not committed): a clean cantonal build took about 10 minutes with `LEAN_NUM_THREADS=3`; the largest Lean process peaked at about 0.55 GB.

## What was not done

- Romansh is not kernel-checked (the primary has none). The Romansh comparison is a Python report on one rendering (swisslaw-git; **1** of **284** structured acts with a difference involving Romansh, unverified). On the official portal, the Romansh structure of **12** Graubünden acts (the recall sample) was compared with German and Italian: **0** differences.
- PDF-derived acts were not checked against the official PDFs (the portal has no structured text for them).
- Annex documents and old amendment tables are not read by the primary parser; unnumbered paragraphs and headings are not nodes.
- In-force status in the primary is inferred from `is_active`; acts with no flag are assumed in force. For the text checks the official status was read instead (see above); Zurich's and Jura's comes from each act's official page, Neuchâtel's and Schwyz's from LexFind (no official status index was read for them). The Bern and Graubünden portals no longer answer this server: their status tables and indexes are those of the last run that reached them (for every canton whose index is still cached, the table and the index are the same), and Graubünden's acts the rendering lacks or marks repealed could not be fetched.
- Acts without article headings are checked on their numbered items as read from the PDF's layout; no official structured text numbers such items, so the item reader was calibrated by a three-model council reading the PDF text blind (`tools/council_items.py`, round 2, seed 20261218): the same top-level items for **33 of 40** sampled acts read by their items (82.5 %, Wilson 95 % 68.0–91.3 %); of 20 sampled acts it found nothing to number in, the council found nothing in 18 (90.0 %, 69.9–97.2 %). Round 1 (council/items/round1/) led to the reader's present rules and is not scored again. Item jumps are kept as their own kind (`item_gap`).
- Text checks, residual resolver errors seen by the second council round and not fixed (a third round would be needed): abbreviations of cantonal or intercantonal acts that are also federal short titles and are not in any title line read here ("IKV" for the intercantonal diploma agreement read as the federal Instruktionskorps ordinance; Bern's "LFP", Vaud's "LCH"); an unqualified "Beamtengesetz" in a cantonal act read as the federal one; an ingress detected only when the segment starts with "gestützt auf" / "vu" / "visto"; removal and transitional clauses phrased in other words ("wird aus der Gesetzessammlung entfernt"). German `act_repealed` fell from 93 % (round 1, old rules) to 70 % (round 2): the second sample drew more of these cases after the round-1 artefacts were removed.
- Council seats: Gemini 4 Carbon was run through the orchestrator (the Gemini CLI on this machine has no credentials); Claude Sonnet 5.5 ran batch 1 of round 1 by CLI and the rest through the orchestrator after the CLI reached its usage limit; Grok 4.7 Build Fast by CLI. The Sonnet seat reported that, where the batch material was thin, it relied on its own knowledge of Swiss law.
- Text checks: numeric dates ("31.06.2004") are not read; cantonal-to-cantonal references to other cantons are out of scope; references to cantonal acts are checked at act level only (not the cited article); for Geneva, Vaud, Neuchâtel, Zurich, Jura and Schwyz the index of their own acts is the official list of acts in force completed by LexFind's repealed acts and their dates (a reference to a repealed act of these cantons rests on LexFind; the reason column says so); Ticino publishes an index of its acts in force only: the acts that left it since 2013 come from its archived states (Internet Archive copies of the official index, `tools/ti_history.py`, `results/cantons/ti_history/history.csv`), each with the window in which it left; acts that left the collection before 2013 are not known, so a reference to one stays unresolved or "not found".
- No per-directorate data: the primary source has no responsible directorate per act.
- No portal-confirmation sample of the headline: the headline is empty in all four cantons. Instead every structured-act finding was checked on the portal, plus a random recall sample of acts per canton.
- Scope was not cut: all four cantons, the Romansh side report and the EN/DE/FR/IT UI strings were done.
- No human (lawyer or linguist) review; no outreach to the cantons or to the maintainers of the two renderings.
