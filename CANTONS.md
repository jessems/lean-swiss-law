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

A second check works for every canton, including those with one official language: each act is compared with itself. Do its article numbers, paragraph numbers and list letters run without gaps? For each act version the kernel proves the exact list of jumps in these sequences (`ChLaw/Consistency/Basic.lean`: `jumps`, `check`, `jumps_spec`). **16,882** act versions in **23** cantons were checked. Where the third-party rendering has no structured text, the act is read directly from the canton's official portal: one reader per publication system (`tools/official_reader.py`), with GET requests only, robots.txt respected (including Geneva's 5-second crawl delay), at most 1 request per second per host, and every response cached. **3** cantons cannot be checked. Zurich and Jura publish their consolidated texts only as PDF. Schwyz's website asks AI crawlers not to fetch it, so it was not crawled.

| Canton | Read from | Acts checked | Acts with an article-numbering gap |
|---|---|---:|---:|
| AG | benjamin-arfa/swiss-law rendering (portal-checked sample) | 401 | 1 |
| AI | official portal (LexWork) | 389 | 2 |
| AR | benjamin-arfa/swiss-law rendering (portal-checked sample) | 266 | 0 |
| BE | benjamin-arfa/swiss-law rendering (portal-checked sample) | 720 | 0 |
| BL | benjamin-arfa/swiss-law rendering (portal-checked sample) | 859 | 7 |
| BS | benjamin-arfa/swiss-law rendering (portal-checked sample) | 1,065 | 2 |
| FR | benjamin-arfa/swiss-law rendering (portal-checked sample) | 707 | 0 |
| GE | official portal (silgeneve.ch) | 831 | 4 |
| GL | benjamin-arfa/swiss-law rendering (portal-checked sample) | 470 | 0 |
| GR | benjamin-arfa/swiss-law rendering (portal-checked sample) | 361 | 0 |
| JU | not checkable: official consolidated text is published as PDF only | – | – |
| LU | benjamin-arfa/swiss-law rendering (portal-checked sample) | 583 | 0 |
| NE | benjamin-arfa/swiss-law only (portal unreachable): unverified | 793 | 56 |
| NW | official portal (LexWork) | 377 | 0 |
| OW | official portal (LexWork) | 390 | 1 |
| SG | benjamin-arfa/swiss-law rendering (portal-checked sample) | 719 | 3 |
| SH | official portal (LexWork) | 429 | 1 |
| SO | benjamin-arfa/swiss-law rendering (portal-checked sample) | 416 | 1 |
| SZ | not checkable: the canton's website asks AI crawlers not to fetch it (robots.txt); not crawled | – | – |
| TG | benjamin-arfa/swiss-law rendering (portal-checked sample) | 456 | 2 |
| TI | official portal (Raccolta delle leggi) | 611 | 8 |
| UR | official portal (LexWork) | 373 | 2 |
| VD | official portal (BLV) | 1,988 | 14 |
| VS | benjamin-arfa/swiss-law rendering (portal-checked sample) | 680 | 2 |
| ZG | benjamin-arfa/swiss-law rendering (portal-checked sample) | 628 | 3 |
| ZH | not checkable: official consolidated text is published as PDF only | – | – |

| Check | Listed (kernel-checked) | Judged on the official portals | Same in the official text | Rendering only | Precision | 95 % interval | Published as |
|---|---:|---:|---:|---:|---:|---:|---|
| Article numbers skip (Art. 11 → Art. 14) | 25 | 24 | 22 | 2 | 91.7 % | 74.2–97.7 % | findings |
| Paragraph numbers skip (1, 2, 4) | 42 | 29 | 22 | 7 | 75.9 % | 57.9–87.8 % | unverified candidates |
| List letters or numbers skip (a, b, d) | 196 | 30 | 22 | 8 | 73.3 % | 55.6–85.8 % | unverified candidates |
| Article order breaks | 3 | 3 | 2 | 1 | 66.7 % | 20.8–93.9 % | unverified candidates |

The precision below is for the cantons read from the rendering; "same in the official text" means the canton's official structured text on its portal shows the same jump. Cantons read from their official portal show the official text itself; the readers were checked by hand on samples, and every reading rule that a sample showed to be wrong was fixed (CORRECTIONS.md). A gap is usually editorial practice, not a mistake: provisions are dropped after they took effect, or repealed articles are printed without a stub. Only the article-number check reaches the 90 % threshold.

Tools: `tools/consistency_pilot.py` (pilot and artefact filters), `tools/consistency_build.py` (sequences, findings, Lean modules), `tools/check_consistency.py` (guard), `tools/consistency_precision.py` (portal sample, fixed seed), `tools/build_site_consistency.py` (map data).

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
- In-force status in the primary is inferred from `is_active`; acts with no flag are assumed in force.
- No per-directorate data: the primary source has no responsible directorate per act.
- No portal-confirmation sample of the headline: the headline is empty in all four cantons. Instead every structured-act finding was checked on the portal, plus a random recall sample of acts per canton.
- Scope was not cut: all four cantons, the Romansh side report and the EN/DE/FR/IT UI strings were done.
- No human (lawyer or linguist) review; no outreach to the cantons or to the maintainers of the two renderings.
