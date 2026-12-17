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

A second check works for every canton, including those with one official language: each act is compared with itself. Do its article numbers, paragraph numbers and list letters run without gaps? For each act version the kernel proves the exact list of jumps in these sequences (`ChLaw/Consistency/Basic.lean`: `jumps`, `check`, `jumps_spec`). **19,319** act versions in **26** cantons were checked. Where the third-party rendering has no structured text, the act is read directly from the canton's official portal: one reader per publication system (`tools/official_reader.py`), with GET requests only, robots.txt respected (including Geneva's 5-second crawl delay), at most 1 request per second per host, and every response cached. **0** cantons cannot be checked. Zurich and Jura publish their consolidated texts only as PDF, and Schwyz's website asks AI crawlers not to fetch it: their structure is read from the layout of the PDFs (`tools/pdf_layout.py`: type size, bold type and position of each line; superscript paragraph numbers, article headings at the column's edge, list items; footnote calls, running heads, quoted amendments and annexes left out), the official PDFs for Zurich and Jura (each act's official page gives its status, `tools/act_pages.py`), LexFind's copies for Schwyz (no request to sz.ch; findings are facts about that copy until confirmed in the official text). Acts the other cantons publish only as PDF are read the same way from LexFind's copies when the PDF prints article headings (`tools/pdf_layout.py supplement`): **414** acts in 10 cantons, each added to its canton's module with its source in the docstring. The reader was calibrated on 332 acts that also have an official structured text: for 322 it gives the same numbering findings; most of the rest are paragraphs one source prints and the other omits. Neuchâtel is read from the official pages of rsn.ne.ch (`ne-html`); its status, like Schwyz's, comes from LexFind (`tools/lexfind.py`), which agrees with the official indexes on 18,622 of 18,701 acts in the cantons where both are read. Neuchâtel was first read from the rendering, when rsn.ne.ch did not answer. Comparing the two readings of all 795 acts (`tools/ne_portal.py`, every finding, not a sample), 45 of the rendering's 231 distinct findings show the same jump in the official text and 186 do not (19.5 %, 95 % interval 14.9–25.1 %). The rendering drops grouped repealed articles ("Art. 17 à Art. 18"), articles printed without a period ("Art 40") and an article set in a table (constitution, Art. 3), and reads articles quoted in amending provisions as its own. The official text has 16 jumps the rendering misses. The Neuchâtel theorems state the official sequences.

| Canton | Read from | Acts checked | Acts with an article-numbering gap |
|---|---|---:|---:|
| AG | benjamin-arfa/swiss-law rendering (portal-checked sample) | 433 | 1 |
| AI | official portal (LexWork) | 389 | 2 |
| AR | benjamin-arfa/swiss-law rendering (portal-checked sample) | 329 | 1 |
| BE | benjamin-arfa/swiss-law rendering (portal-checked sample) | 720 | 0 |
| BL | benjamin-arfa/swiss-law rendering (portal-checked sample) | 859 | 7 |
| BS | benjamin-arfa/swiss-law rendering (portal-checked sample) | 1,066 | 2 |
| FR | benjamin-arfa/swiss-law rendering (portal-checked sample) | 779 | 0 |
| GE | official portal (silgeneve.ch) | 831 | 4 |
| GL | benjamin-arfa/swiss-law rendering (portal-checked sample) | 470 | 0 |
| GR | benjamin-arfa/swiss-law rendering (portal-checked sample) | 361 | 0 |
| JU | official portal's PDF (structure read from the layout) | 829 | 8 |
| LU | benjamin-arfa/swiss-law rendering (portal-checked sample) | 621 | 0 |
| NE | official portal (rsn.ne.ch) | 795 | 14 |
| NW | official portal (LexWork) | 377 | 0 |
| OW | official portal (LexWork) | 458 | 2 |
| SG | benjamin-arfa/swiss-law rendering (portal-checked sample) | 723 | 3 |
| SH | official portal (LexWork) | 429 | 1 |
| SO | benjamin-arfa/swiss-law rendering (portal-checked sample) | 475 | 12 |
| SZ | LexFind's copy of the official PDF (structure read from the layout) | 361 | 7 |
| TG | benjamin-arfa/swiss-law rendering (portal-checked sample) | 456 | 2 |
| TI | official portal (Raccolta delle leggi) | 614 | 8 |
| UR | official portal (LexWork) | 373 | 2 |
| VD | official portal (BLV) | 1,988 | 14 |
| VS | benjamin-arfa/swiss-law rendering (portal-checked sample) | 680 | 2 |
| ZG | benjamin-arfa/swiss-law rendering (portal-checked sample) | 635 | 3 |
| ZH | official portal's PDF (structure read from the layout) | 831 | 15 |

| Check | Listed (kernel-checked) | Judged on the official portals | Same in the official text | Rendering only | Precision | 95 % interval | Published as |
|---|---:|---:|---:|---:|---:|---:|---|
| Article numbers skip (Art. 11 → Art. 14) | 25 | 24 | 22 | 2 | 91.7 % | 74.2–97.7 % | findings |
| Paragraph numbers skip (1, 2, 4) | 42 | 29 | 22 | 7 | 75.9 % | 57.9–87.8 % | unverified candidates |
| List letters or numbers skip (a, b, d) | 196 | 30 | 22 | 8 | 73.3 % | 55.6–85.8 % | unverified candidates |
| Article order breaks | 3 | 3 | 2 | 1 | 66.7 % | 20.8–93.9 % | unverified candidates |

The precision below is for the cantons read from the rendering; "same in the official text" means the canton's official structured text on its portal shows the same jump. Cantons read from their official portal show the official text itself; the readers were checked by hand on samples, and every reading rule that a sample showed to be wrong was fixed (CORRECTIONS.md). A gap is usually editorial practice, not a mistake: provisions are dropped after they took effect, or repealed articles are printed without a stub. Only the article-number check reaches the 90 % threshold.

Tools: `tools/consistency_pilot.py` (pilot and artefact filters), `tools/consistency_build.py` (sequences, findings, Lean modules), `tools/check_consistency.py` (guard), `tools/consistency_precision.py` (portal sample, fixed seed), `tools/build_site_consistency.py` (map data).

## Text checks: impossible dates, references to federal acts, references to acts of the same canton

Run of 11 Dec 2026 on branch `cantonal-dates-refs`. The same 19,319 act versions as the numbering check, read from the same sources and caches (`tools/cantonal_text.py`: body text and footnotes / editorial notes kept apart). Findings are facts about the text as rendered by the named source; only findings confirmed on, or read from, the official portal are facts about the official text. Precision of the reference checks was judged by AI language models (carbon (gemini-4-carbon), grok (grok-4.7), sonnet (claude-sonnet-5-5)), not by lawyers.

### Official status of the citing acts

`tools/cantonal_status.py`: for 19 LexWork cantons the portal's own act index with repealed acts shown (`/api/<lang>/texts_of_law/lightweight_index?show_abrogated=true`, one request per canton) and the record of each repealed act (`abrogated_dates_str`: the date the repeal takes effect); for GE and VD the official page already cached (acts in force only, no dates); for TI the official index of acts in force with its archived copies since 2013 (`tools/ti_history.py`, `results/cantons/ti_history/`): an act that left the index is repealed, with the window between the last copy that lists it and the first that does not, no exact date. GET only, robots.txt read and obeyed per host, at most 1 request per second per host, every response cached in `.cache/official/`. Of 20,683 acts present in both sources, the rendering's flag disagrees with the official status for 53 acts (rendering: in force; official: repealed) and 218 acts (rendering: repealed; official: in force). 45 of the checked act versions are not officially in force: their findings form their own class.

| Canton | Official status read from | Acts in the status table | In force | Repealed (with date) | Not in the official index | Rendering: in force, official: repealed | Rendering: repealed, official: in force | Checked act versions not officially in force |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| AG | LexWork portal index and records | 981 | 463 | 298 | 220 | 0 | 2 | 0 |
| AI | LexWork portal index and records | 508 | 421 | 73 | 14 | 0 | 3 | 0 |
| AR | LexWork portal index and records | 450 | 332 | 94 | 24 | 0 | 0 | 0 |
| BE | LexWork portal index and records | 1,089 | 712 | 124 | 253 | 11 | 2 | 11 |
| BL | LexWork portal index and records | 1,150 | 860 | 124 | 166 | 4 | 5 | 4 |
| BS | LexWork portal index and records | 1,539 | 1,066 | 358 | 115 | 2 | 1 | 1 |
| FR | LexWork portal index and records | 1,602 | 811 | 331 | 460 | 0 | 12 | 0 |
| GE | official page (in force only, no dates) | 831 | 831 | 0 | 0 | 0 | 8 | 0 |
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
| VD | official page (in force only, no dates) | 1,988 | 1,988 | 0 | 0 | 0 | 79 | 0 |
| VS | LexWork portal index and records | 916 | 693 | 67 | 156 | 0 | 13 | 0 |
| ZG | LexWork portal index and records | 915 | 690 | 142 | 83 | 0 | 2 | 0 |
| ZH | official page (in force only, no dates) | 944 | 936 | 8 | 0 | 7 | 15 | 0 |

### Check 1: impossible calendar dates

181,755 dates with a month name read in the cantonal acts; **2** impossible (kernel: `ChLaw/Dates/Basic.lean`, `validDate_iff`, `invalid_spec`; 24,671 theorems including the federal acts); every one was checked on the official portal: 2 of 2 same in the official text. Recall smoke test: the two impossible dates reported by a comparable project (BS 561.121 § 10 "31. Juni", GL IV G/5/10 Art. 9 "31. September") are both found. Federal corpus (separate, never added): 3 impossible dates, all in SR 817.023.41 (one transitional provision, three languages). Acts with no structured text are read from the text extracted from their PDFs (text-only layer: Jura, Schwyz, most of Zurich and PDF-only acts in 20 cantons; Schwyz from the LexFind copy, as the canton's website asks AI crawlers not to fetch it): 716 acts, 4,756 dates, **0** impossible (716 theorems, `ChLaw/Dates/C/T_*.lean`), kept apart from the numbers above. The date check and Check 2 run on this text; the numbering check and Check 3 need a structured text. A PDF-only act whose PDF prints article headings is read from the PDF's layout instead (`tools/pdf_layout.py supplement`, LexFind's copy of the canton's PDF) and joins the numbering check and the reference checks of its canton, marked with its source; the text-only layer keeps the acts without article headings.

- **BS 561.121**, § 10 (de, body): "31. Juni" — same in the official text (portal checked).
- **GL IV G/5/10**, Art. 9 (de, body): "31. September" — same in the official text (portal checked).
- **Federal SR 817.023.41**, `disp_u2/para` (de, body): "31. September 2008" — Fedlex XML (official publication).
- **Federal SR 817.023.41**, `disp_u2/para` (fr, body): "31 septembre 2008" — Fedlex XML (official publication).
- **Federal SR 817.023.41**, `disp_u1/para` (it, body): "31 settembre 2008" — Fedlex XML (official publication).

### Check 2: references to federal acts

84,910 references, 66,781 resolved, 18,129 unresolved. 2,011 references (all classes, kept-apart ones included) whose target was repealed on a known date: median age 4,361 days (10th–90th percentile 953–10,205 days); under 1 year 110, 1–5 years 365, 5–10 years 392, 10 years or more 1,144. On the text-only layer (kept apart, not judged by the council): 1,099 references, 743 to a provision or act in force, 303 unresolved, **22** to a repealed federal act or article or an absent article in an act in force (1,432 theorems, `ChLaw/Refs/C/T_*.lean`).

| Canton | Act versions | References | Resolved | Unresolved | Target in force | act no longer in force (Fedlex) | act no longer published in the SR (Fedlex) | provision is a repealed stub | provision absent from the current text | act in force, outside the corpus (treaty, no SR number, no XML) | repealed less than a year before the snapshot (consolidation lag) | Kept apart (notes, ingress, repeal/amendment/transitional clauses, citing act not in force) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AG | 433 | 2,392 | 2,125 | 267 | 2,026 | 13 | 0 | 18 | 13 | 7 | 6 | 42 |
| AI | 389 | 1,065 | 781 | 284 | 741 | 15 | 0 | 12 | 3 | 2 | 0 | 8 |
| AR | 329 | 1,907 | 1,572 | 335 | 1,449 | 14 | 0 | 11 | 16 | 2 | 0 | 80 |
| BE | 1,358 | 7,717 | 5,404 | 2,313 | 5,147 | 31 | 0 | 27 | 5 | 40 | 11 | 143 |
| BL | 859 | 2,662 | 2,276 | 386 | 2,130 | 36 | 0 | 23 | 15 | 3 | 3 | 66 |
| BS | 1,066 | 2,313 | 2,028 | 285 | 1,921 | 21 | 0 | 26 | 9 | 7 | 2 | 42 |
| FR | 1,553 | 6,121 | 3,389 | 2,732 | 3,091 | 63 | 1 | 23 | 16 | 22 | 4 | 169 |
| GE | 831 | 3,287 | 2,167 | 1,120 | 2,110 | 18 | 0 | 7 | 10 | 5 | 0 | 17 |
| GL | 470 | 1,825 | 1,374 | 451 | 1,325 | 11 | 0 | 19 | 2 | 2 | 1 | 14 |
| GR | 722 | 2,920 | 2,043 | 877 | 1,940 | 4 | 0 | 4 | 12 | 1 | 2 | 80 |
| JU | 829 | 3,525 | 2,331 | 1,194 | 2,097 | 97 | 0 | 33 | 21 | 2 | 3 | 78 |
| LU | 621 | 2,786 | 2,416 | 370 | 2,322 | 19 | 0 | 15 | 10 | 3 | 2 | 45 |
| NE | 795 | 2,970 | 2,303 | 667 | 2,176 | 0 | 0 | 0 | 0 | 0 | 0 | 127 |
| NW | 377 | 3,312 | 2,876 | 436 | 2,755 | 12 | 0 | 17 | 8 | 9 | 3 | 72 |
| OW | 458 | 2,832 | 2,388 | 444 | 2,267 | 34 | 0 | 22 | 6 | 8 | 3 | 48 |
| SG | 723 | 3,990 | 2,965 | 1,025 | 2,835 | 13 | 0 | 14 | 0 | 1 | 0 | 102 |
| SH | 429 | 2,170 | 1,688 | 482 | 1,550 | 40 | 0 | 29 | 12 | 20 | 2 | 35 |
| SO | 475 | 3,205 | 2,882 | 323 | 2,751 | 10 | 0 | 31 | 12 | 4 | 7 | 67 |
| SZ | 361 | 2,904 | 2,663 | 241 | 2,559 | 26 | 0 | 28 | 7 | 20 | 2 | 21 |
| TG | 456 | 1,737 | 1,462 | 275 | 1,407 | 10 | 0 | 9 | 3 | 2 | 3 | 28 |
| TI | 614 | 2,041 | 1,761 | 280 | 1,719 | 8 | 0 | 17 | 7 | 3 | 1 | 6 |
| UR | 373 | 1,989 | 1,738 | 251 | 1,624 | 30 | 0 | 13 | 11 | 20 | 0 | 35 |
| VD | 1,988 | 8,780 | 7,468 | 1,312 | 7,118 | 137 | 0 | 10 | 28 | 31 | 18 | 126 |
| VS | 1,344 | 5,131 | 4,044 | 1,087 | 3,906 | 23 | 0 | 33 | 21 | 8 | 6 | 47 |
| ZG | 635 | 2,424 | 2,200 | 224 | 2,101 | 16 | 0 | 20 | 6 | 3 | 0 | 54 |
| ZH | 831 | 2,905 | 2,437 | 468 | 2,326 | 24 | 0 | 18 | 2 | 22 | 3 | 42 |

| Class | Language | In class | Judged | Real | Artefact | Legitimate | Cannot tell | Split | Precision | 95 % interval | Published as |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| act no longer in force (Fedlex) | de | 413 | 25 | 21 | 2 | 2 | 0 | 0 | 84.0 % | 65.3–93.6 % | unverified candidates |
| act no longer in force (Fedlex) | fr | 301 | 25 | 21 | 1 | 3 | 0 | 1 | 84.0 % | 65.3–93.6 % | unverified candidates |
| act no longer in force (Fedlex) | it | 11 | 11 | 11 | 0 | 0 | 0 | 0 | 100.0 % | 74.1–100.0 % | findings |
| act no longer published in the SR (Fedlex) | de | 1 | 0 | 0 | 0 | 0 | 0 | 0 | – | – | unverified candidates |
| act without a Fedlex status | de | 5 | 5 | 0 | 5 | 0 | 0 | 0 | 0.0 % | 0.0–43.4 % | unverified candidates |
| provision is a repealed stub | de | 380 | 30 | 26 | 3 | 1 | 0 | 0 | 86.7 % | 70.3–94.7 % | unverified candidates |
| provision is a repealed stub | fr | 80 | 30 | 29 | 1 | 0 | 0 | 0 | 96.7 % | 83.3–99.4 % | findings |
| provision is a repealed stub | it | 19 | 19 | 18 | 1 | 0 | 0 | 0 | 94.7 % | 75.4–99.1 % | findings |
| provision absent from the current text | de | 160 | 30 | 23 | 7 | 0 | 0 | 0 | 76.7 % | 59.1–88.2 % | unverified candidates |
| provision absent from the current text | fr | 85 | 29 | 25 | 3 | 1 | 0 | 1 | 86.2 % | 69.4–94.5 % | unverified candidates |
| provision absent from the current text | it | 10 | 10 | 6 | 3 | 1 | 0 | 0 | 60.0 % | 31.3–83.2 % | unverified candidates |
| act in force, outside the corpus (treaty, no SR number, no XML) | de | 191 | 30 | 30 | 0 | 0 | 0 | 0 | 100.0 % | 88.6–100.0 % | findings |
| act in force, outside the corpus (treaty, no SR number, no XML) | fr | 53 | 30 | 27 | 3 | 0 | 0 | 0 | 90.0 % | 74.4–96.5 % | findings |
| act in force, outside the corpus (treaty, no SR number, no XML) | it | 3 | 3 | 3 | 0 | 0 | 0 | 0 | 100.0 % | 43.8–100.0 % | unverified candidates |
| repealed less than a year before the snapshot (consolidation lag) | de | 50 | 30 | 25 | 5 | 0 | 0 | 0 | 83.3 % | 66.4–92.7 % | unverified candidates |
| repealed less than a year before the snapshot (consolidation lag) | fr | 30 | 27 | 18 | 9 | 0 | 0 | 0 | 66.7 % | 47.8–81.4 % | unverified candidates |
| repealed less than a year before the snapshot (consolidation lag) | it | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 100.0 % | 34.2–100.0 % | unverified candidates |
| kept apart: in a provision that repeals, amends or transitionally keeps the target | de | 105 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in a provision that repeals, amends or transitionally keeps the target | fr | 173 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in a provision that repeals, amends or transitionally keeps the target | it | 4 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in the act's ingress (the law it was enacted under) | de | 259 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in the act's ingress (the law it was enacted under) | fr | 144 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in the act's ingress (the law it was enacted under) | it | 2 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: citing act officially not in force | de | 11 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: citing act's official status unknown | fr | 127 | – | – | – | – | – | – | – | – | kept apart (not sampled) |

### Check 3: references to acts of the same canton

114,043 references in 26 cantons, 89,440 resolved, 24,603 unresolved. 3,993 references (all classes, kept-apart ones included) whose target was repealed on a known date: median age 3,995 days (10th–90th percentile 892–6,552 days); under 1 year 258, 1–5 years 574, 5–10 years 997, 10 years or more 2,164.

| Canton | Act versions | References | Resolved | Unresolved | Target in force | target act repealed (official index) | target number not in the official index | target act no longer in the official index of acts in force (Ticino, archived index states since 2013) | repealed less than a year before the snapshot (consolidation lag) | Kept apart (notes, ingress, repeal/amendment/transitional clauses, citing act not in force) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AG | 433 | 1,640 | 1,399 | 241 | 1,279 | 5 | 0 | 0 | 0 | 115 |
| AI | 389 | 414 | 226 | 188 | 222 | 0 | 0 | 0 | 0 | 4 |
| AR | 329 | 1,609 | 1,283 | 326 | 1,114 | 1 | 0 | 0 | 0 | 168 |
| BE | 1,358 | 14,074 | 10,553 | 3,521 | 9,845 | 24 | 0 | 0 | 1 | 683 |
| BL | 859 | 5,390 | 4,185 | 1,205 | 3,914 | 8 | 0 | 0 | 0 | 263 |
| BS | 1,066 | 3,360 | 2,332 | 1,028 | 2,193 | 6 | 5 | 0 | 0 | 128 |
| FR | 1,553 | 13,238 | 10,183 | 3,055 | 9,079 | 39 | 12 | 0 | 4 | 1,049 |
| GE | 831 | 6,604 | 5,694 | 910 | 5,495 | 18 | 0 | 0 | 0 | 181 |
| GL | 470 | 1,377 | 1,143 | 234 | 1,101 | 3 | 0 | 0 | 0 | 39 |
| GR | 722 | 2,791 | 2,477 | 314 | 2,267 | 4 | 0 | 0 | 0 | 206 |
| JU | 829 | 4,576 | 3,655 | 921 | 3,226 | 80 | 2 | 0 | 1 | 346 |
| LU | 621 | 4,389 | 3,343 | 1,046 | 3,124 | 6 | 0 | 0 | 0 | 213 |
| NE | 795 | 4,475 | 3,738 | 737 | 3,473 | 19 | 0 | 0 | 0 | 246 |
| NW | 377 | 2,417 | 2,027 | 390 | 1,894 | 0 | 0 | 0 | 0 | 133 |
| OW | 458 | 2,232 | 1,674 | 558 | 1,566 | 5 | 0 | 0 | 0 | 103 |
| SG | 723 | 5,265 | 4,237 | 1,028 | 3,767 | 20 | 0 | 0 | 0 | 450 |
| SH | 429 | 1,178 | 713 | 465 | 684 | 0 | 1 | 0 | 0 | 28 |
| SO | 475 | 2,821 | 2,279 | 542 | 1,835 | 11 | 0 | 0 | 1 | 432 |
| SZ | 361 | 2,119 | 1,693 | 426 | 1,577 | 3 | 0 | 0 | 0 | 113 |
| TG | 456 | 938 | 808 | 130 | 795 | 0 | 0 | 0 | 0 | 13 |
| TI | 614 | 1,913 | 1,383 | 530 | 1,327 | 0 | 0 | 1 | 2 | 53 |
| UR | 373 | 2,368 | 2,110 | 258 | 2,085 | 0 | 16 | 0 | 0 | 9 |
| VD | 1,988 | 16,634 | 13,252 | 3,382 | 12,556 | 161 | 99 | 0 | 0 | 436 |
| VS | 1,344 | 4,960 | 3,066 | 1,894 | 3,045 | 5 | 0 | 0 | 0 | 16 |
| ZG | 635 | 2,769 | 2,300 | 469 | 2,202 | 5 | 0 | 0 | 0 | 93 |
| ZH | 831 | 4,492 | 3,687 | 805 | 3,476 | 13 | 1 | 0 | 23 | 174 |

| Class | Language | In class | Judged | Real | Artefact | Legitimate | Cannot tell | Split | Precision | 95 % interval | Published as |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| target act repealed (official index) | de | 120 | 30 | 12 | 2 | 16 | 0 | 0 | 40.0 % | 24.6–57.7 % | unverified candidates |
| target act repealed (official index) | fr | 313 | 29 | 20 | 4 | 5 | 0 | 0 | 69.0 % | 50.8–82.7 % | unverified candidates |
| target act repealed (official index) | it | 3 | 3 | 2 | 0 | 1 | 0 | 0 | 66.7 % | 20.8–93.9 % | unverified candidates |
| target number not in the official index | de | 29 | 25 | 19 | 0 | 6 | 0 | 3 | 76.0 % | 56.6–88.5 % | unverified candidates |
| target number not in the official index | fr | 107 | 6 | 1 | 0 | 5 | 0 | 0 | 16.7 % | 3.0–56.4 % | unverified candidates |
| target act no longer in the official index of acts in force (Ticino, archived index states since 2013) | it | 1 | 0 | 0 | 0 | 0 | 0 | 0 | – | – | unverified candidates |
| repealed less than a year before the snapshot (consolidation lag) | de | 27 | 4 | 2 | 1 | 1 | 0 | 0 | 50.0 % | 15.0–85.0 % | unverified candidates |
| repealed less than a year before the snapshot (consolidation lag) | fr | 3 | 2 | 2 | 0 | 0 | 0 | 0 | 100.0 % | 34.2–100.0 % | unverified candidates |
| repealed less than a year before the snapshot (consolidation lag) | it | 2 | 0 | 0 | 0 | 0 | 0 | 0 | – | – | unverified candidates |
| kept apart: in a provision that repeals, amends or transitionally keeps the target | de | 1,195 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in a provision that repeals, amends or transitionally keeps the target | fr | 1,659 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in a provision that repeals, amends or transitionally keeps the target | it | 100 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in the act's ingress (the law it was enacted under) | de | 66 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
| kept apart: in the act's ingress (the law it was enacted under) | fr | 60 | – | – | – | – | – | – | – | – | kept apart (not sampled) |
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
- In-force status in the primary is inferred from `is_active`; acts with no flag are assumed in force. For the text checks the official status was read instead (see above); Zurich's and Jura's comes from each act's official page, Neuchâtel's and Schwyz's from LexFind (no official status index was read for them).
- Text checks, residual resolver errors seen by the second council round and not fixed (a third round would be needed): abbreviations of cantonal or intercantonal acts that are also federal short titles and are not in any title line read here ("IKV" for the intercantonal diploma agreement read as the federal Instruktionskorps ordinance; Bern's "LFP", Vaud's "LCH"); an unqualified "Beamtengesetz" in a cantonal act read as the federal one; an ingress detected only when the segment starts with "gestützt auf" / "vu" / "visto"; removal and transitional clauses phrased in other words ("wird aus der Gesetzessammlung entfernt"). German `act_repealed` fell from 93 % (round 1, old rules) to 70 % (round 2): the second sample drew more of these cases after the round-1 artefacts were removed.
- Council seats: Gemini 4 Carbon was run through the orchestrator (the Gemini CLI on this machine has no credentials); Claude Sonnet 5.5 ran batch 1 of round 1 by CLI and the rest through the orchestrator after the CLI reached its usage limit; Grok 4.7 Build Fast by CLI. The Sonnet seat reported that, where the batch material was thin, it relied on its own knowledge of Swiss law.
- Text checks: numeric dates ("31.06.2004") are not read; cantonal-to-cantonal references to other cantons are out of scope; references to cantonal acts are checked at act level only (not the cited article); for Geneva, Vaud, Neuchâtel, Zurich, Jura and Schwyz the index of their own acts is the official list of acts in force completed by LexFind's repealed acts and their dates (a reference to a repealed act of these cantons rests on LexFind; the reason column says so); Ticino publishes an index of its acts in force only: the acts that left it since 2013 come from its archived states (Internet Archive copies of the official index, `tools/ti_history.py`, `results/cantons/ti_history/history.csv`), each with the window in which it left; acts that left the collection before 2013 are not known, so a reference to one stays unresolved or "not found".
- No per-directorate data: the primary source has no responsible directorate per act.
- No portal-confirmation sample of the headline: the headline is empty in all four cantons. Instead every structured-act finding was checked on the portal, plus a random recall sample of acts per canton.
- Scope was not cut: all four cantons, the Romansh side report and the EN/DE/FR/IT UI strings were done.
- No human (lawyer or linguist) review; no outreach to the cantons or to the maintainers of the two renderings.
