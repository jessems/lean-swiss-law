# CANTONS.md: the cantonal layer of lean-swiss-law (unattended run of 11 Dec 2026)

Branch `cantons`, local commits only (nothing pushed). Numbers in tables and in bold come from `results/counts_cantons.json`, `results/cantons/*.json` and `council/cantons/precision.json` via `tools/render_cantons.py`; this file is rendered from `tools/CANTONS.template.md`.

**Wording.** A cantonal finding is *a difference between the language versions as rendered in benjamin-arfa/swiss-law (snapshot {{snapshot.primary_date}}, commit `{{snapshot.primary_commit}}`)*. Only what was confirmed on a canton's official portal is called a difference in the official publication. Precision was judged by AI models, not by lawyers.

## Sources

- **Primary** (Lean data, kernel-checked theorems): [benjamin-arfa/swiss-law](https://github.com/benjamin-arfa/swiss-law), MIT, commit `{{snapshot.primary_commit}}` of {{snapshot.primary_date}}, shallow clone of 2026-12-11. Files `ch/<canton>/<lang>/<number>.md`. Origin per file from the front matter: `LexWork` and `LexFind+LexWork` = the canton's structured data; `LexFind` = text read from a PDF (page-break artefacts, no bold article lines). The extra files compared with swisslaw-git are acts not in force (`is_active: false`); where the flag is absent the act is taken to be in force (the data does not say more). Romansh is not in this source.
- **Second reader** (corroboration only, Python): [jonashertner/swisslaw-git](https://github.com/jonashertner/swisslaw-git), CC0 1.0, commit `{{snapshot.second_commit}}` (versions up to {{snapshot.second_date}}). Texts of acts are not protected by copyright (Art. 5 URG).
- **Official portals** (spot checks, GET only, 1 request/s, robots.txt read first; **{{derived.requests_used}}** of the 200 allowed requests used): belex.sites.be.ch, bdlf.fr.ch, lex.vs.ch, gr-lex.gr.ch. Each portal's JSON record of an act (`/api/<lang>/texts_of_law/<number>`) contains the official structured text (`xhtml_tol`), which `tools/portal_check.py` reads into the same keys as the parsers.
- **Canton boundaries**: BFS ThemaKart Set 2026 (cantons 2026-01-01, generalised), Swiss OGD OPEN-BY; simplified to 42 KB (`site/data/canton_map.json`).
- **Owner decisions during the run**: the two sources were swapped at 02:04 (benjamin-arfa/swiss-law became primary, swisslaw-git the second reader); a second-reader corroboration rule was added to the publication rule; cantonal authority pages were requested for the dashboard after the merge of `origin/main`.

## What built, what did not

Built and checked:
- **Kernel**: `crossL` (`ChLaw/Cantons/Basic.lean`) compares any list of language trees pairwise, reusing the federal `merge`; `ChLaw/Cantons/Correct.lean` proves for all inputs that it returns exactly the plain specification (`crossL_spec`, `crossL_eq_some`, `crossL_two`, `crossL_three`) and that on de, fr, it it equals the federal `cross` (`cross_eq_crossL`); `ChLaw/Cantons/Test.lean` proves and refutes fixtures. Axioms used: `propext`, `Classical.choice`, `Quot.sound` only. Federal theorems untouched.
- **Data and theorems**: **{{counts.lean.cross_theorems}}** acts as Lean data, one theorem each (`crossL [...] [...] = some [...] := by decide +kernel`), build green, nothing quarantined (see Quarantine).
- **Guards**: `check_federal_unchanged` (federal results byte-identical to the baseline; federal Lean and tools identical to `40bc63f`), `check_lean_source`, `check_keys_cantons`, `check_counts_cantons`, mutation test (flip a `live`, drop a node: the check fails), generator determinism (two runs byte-identical).
- **Parsers**: primary `tools/parse_md_arfa.py`, second reader `tools/parse_md_canton.py` (de/fr/it/rm), golden tests for at least three acts per canton each; rules in `docs/CANTONS_SPEC.md` sections 5 and 6.
- **Second reader**: corroboration per finding, version drift, reverse view, Romansh single-rendering report.
- **Portal**: pilot (keys of 3 acts per canton against the official structure), recall check (random acts per canton), confirmation of every finding of a structured act.
- **Council**: three blind seats on all non-PDF findings and on the PDF-derived classes (sample).
- **Dashboard**: canton map, Cantons page, canton pages, cantonal search, act and finding pages with the portal status of each finding (Gemini 4 Neon); after merging `origin/main` (federal authority pages), one authority page per canton (`#/authority/canton-be`, ...) for the body that publishes the systematic collection, as far as verified on the portal (`data/cantons/authorities.json`): Fribourg and Valais State Chancellery, Graubünden Standeskanzlei; for Bern the portal texts read do not name the publishing body, so the page is titled "Canton of Bern – systematic collection (BSG)" and says so. See `site/NOTES.md`.

## Scale ladder

1. **Pilot** (3 acts per canton): every pilot difference read against the Markdown and the portal (be/661.11, be/661.521.1, be/945.1-1; FR, VS and GR pilots had none). Primary keys against official keys:

{{> agreement_table}}

2. **Rung 2** (60 acts per canton, fixed seed): primary against second reader, both structured and same version (table above). Three parser gaps were fixed (CORRECTIONS.md, cantonal layer).
3. **All acts**: {{derived.compared_total_acts}} acts compared, build green.

Order, stated plainly: the generator was first run on all acts (to have the build and the guards) before the rung-2 sample was measured; the rung-2 measurement and the parser fixes it led to came after, and the full corpus was regenerated and rebuilt with the fixed parser (findings unchanged, CORRECTIONS.md). The pilot gate was passed before any full-corpus number was used.

## Per canton

{{> canton_table}}

All kernel-checked differences by group (everything except `candidate` is kept apart; a candidate enters the headline only when the second reader corroborates it):

{{> groups_table}}

The second reader on all {{derived.findings_total}} differences (reasons per row in `results/cantons/corroboration.csv`; for the PDF-derived acts of Fribourg and Graubünden the versions mostly differ between the two renderings, or the act is missing there):

{{> second_table}}

### Official portals

{{> portal_table}}

The portal confirmation rate of the headline cannot be computed: the headline is empty. The confirmation rate over all structured-act findings is in the table (Bern only, the other cantons have none).

### Council precision

{{> council_table}}

"Real" means the two Markdown renderings differ as reported. On the PDF-derived classes the seats split: Gemini 4 Carbon and Grok 4.7 Fast voted "real" where a paragraph number is missing from one PDF-derived text, while Claude Sonnet 5.5 voted "artefact" because the provision itself is present in both languages. The orchestrator read items 30, 31, 45 and 60 and agrees with "artefact" (the paragraph is present without its number). These classes are kept apart whatever the vote. Grok's votes match Carbon's on 71 of 74 items, but its reasons are worded independently.

### Version drift

{{> drift_table}}

## Numbering consistency (all cantons, one language at a time)

A second check works for every canton, including those with one official language: each act is compared with itself. Do its article numbers, paragraph numbers and list letters run without gaps? For each act version the kernel proves the exact list of jumps in these sequences (`ChLaw/Consistency/Basic.lean`: `jumps`, `check`, `jumps_spec`). **{{derived.cons_versions}}** act versions in **{{derived.cons_cantons}}** cantons were checked. Where the third-party rendering has no structured text, the act is read directly from the canton's official portal: one reader per publication system (`tools/official_reader.py`), with GET requests only, robots.txt respected (including Geneva's 5-second crawl delay), at most 1 request per second per host, and every response cached. **{{derived.cons_not_checkable}}** cantons cannot be checked. Zurich and Jura publish their consolidated texts only as PDF, and Schwyz's website asks AI crawlers not to fetch it: their structure is read from the layout of the PDFs (`tools/pdf_layout.py`: type size, bold type and position of each line; superscript paragraph numbers, article headings at the column's edge, list items; footnote calls, running heads, quoted amendments and annexes left out), the official PDFs for Zurich and Jura (each act's official page gives its status, `tools/act_pages.py`), LexFind's copies for Schwyz (no request to sz.ch; findings are facts about that copy until confirmed in the official text). Acts the other cantons publish only as PDF are read the same way from LexFind's copies (`tools/pdf_layout.py supplement`), and acts the rendering lacks or marks repealed while the canton's portal lists them in force from the portal's structured record (Bern and Graubünden, whose portals do not answer this server: from LexFind's copies of the portals' PDFs): **{{derived.cons_supplement}}** acts in {{derived.cons_supplement_cantons}} cantons, each added to its canton's module with its source in the docstring. An act that prints no article headings (a decision, an agreement, a tariff) is read by its numbered items ("1.", "2." or "I.", "II."), which stand in for its article numbers ({{derived.cons_items}} acts; a three-model council reading a sample of them blind found the same top-level items in {{items.items.agree}} of {{items.items.judged}}; a jump is an `item_gap`); {{derived.cons_nothing}} acts print neither and have nothing to check, and {{derived.cons_unreadable}} more are left out because their items do not read as one list (a table, a page read across). On the coverage page an act whose whole text is its title and a line (an annex that is a drawing, a tariff kept at an office) has nothing to check in any test, and a catalogue entry the official site shows no longer in force is outside the tests. The reader was calibrated on {{layout.acts}} acts that also have an official structured text: for {{layout.findings_equal}} it gives the same numbering findings; most of the rest are paragraphs one source prints and the other omits. Neuchâtel is read from the official pages of rsn.ne.ch (`ne-html`); its status, like Schwyz's, comes from LexFind (`tools/lexfind.py`), which agrees with the official indexes on {{lexfind.agree}} of {{lexfind.acts}} acts in the cantons where both are read. Neuchâtel was first read from the rendering, when rsn.ne.ch did not answer. Comparing the two readings of all {{neportal.acts}} acts (`tools/ne_portal.py`, every finding, not a sample), {{neportal.confirmed}} of the rendering's {{neportal.findings}} distinct findings show the same jump in the official text and {{neportal.artefact}} do not ({{neportal.precision}} %, 95 % interval {{neportal.wilson_low}}–{{neportal.wilson_high}} %). The rendering drops grouped repealed articles ("Art. 17 à Art. 18"), articles printed without a period ("Art 40") and an article set in a table (constitution, Art. 3), and reads articles quoted in amending provisions as its own. The official text has {{neportal.official_only}} jumps the rendering misses. The Neuchâtel theorems state the official sequences.

{{> consistency_sources}}

{{> consistency_table}}

The precision below is for the cantons read from the rendering; "same in the official text" means the canton's official structured text on its portal shows the same jump. Cantons read from their official portal show the official text itself; the readers were checked by hand on samples, and every reading rule that a sample showed to be wrong was fixed (CORRECTIONS.md). A gap is usually editorial practice, not a mistake: provisions are dropped after they took effect, or repealed articles are printed without a stub. Only the article-number check reaches the 90 % threshold.

Tools: `tools/consistency_pilot.py` (pilot and artefact filters), `tools/consistency_build.py` (sequences, findings, Lean modules), `tools/check_consistency.py` (guard), `tools/consistency_precision.py` (portal sample, fixed seed), `tools/build_site_consistency.py` (map data).

## Text checks: impossible dates, references to federal acts, references to acts of the same canton

Run of 11 Dec 2026 on branch `cantonal-dates-refs`. The same {{tc.act_versions}} act versions as the numbering check, read from the same sources and caches (`tools/cantonal_text.py`: body text and footnotes / editorial notes kept apart). Findings are facts about the text as rendered by the named source; only findings confirmed on, or read from, the official portal are facts about the official text. Precision of the reference checks was judged by AI language models ({{derived.seats}}), not by lawyers.

### Official status of the citing acts

`tools/cantonal_status.py`: for {{derived.st_lexwork}} LexWork cantons the portal's own act index with repealed acts shown (`/api/<lang>/texts_of_law/lightweight_index?show_abrogated=true`, one request per canton) and the record of each repealed act (`abrogated_dates_str`: the date the repeal takes effect); for GE and VD the official page already cached (acts in force only, no dates); for TI the official index of acts in force with its archived copies since 2013 (`tools/ti_history.py`, `results/cantons/ti_history/`): an act that left the index is repealed, with the window between the last copy that lists it and the first that does not, no exact date. GET only, robots.txt read and obeyed per host, at most 1 request per second per host, every response cached in `.cache/official/`. Of {{derived.st_compared}} acts present in both sources, the rendering's flag disagrees with the official status for {{derived.st_disagree_inforce}} acts (rendering: in force; official: repealed) and {{derived.st_disagree_repealed}} acts (rendering: repealed; official: in force). {{derived.st_checked_not_in_force}} of the checked act versions are not officially in force: their findings form their own class.

{{> status_table}}

### Check 1: impossible calendar dates

{{tc.dates.total.dates}} dates with a month name read in the cantonal acts; **{{tc.dates.impossible}}** impossible (kernel: `ChLaw/Dates/Basic.lean`, `validDate_iff`, `invalid_spec`; {{tc.lean.dates}} theorems including the federal acts); every one was checked on the official portal: {{tc.dates.portal_same}} of {{tc.dates.portal_judged}} same in the official text. Recall smoke test: the two impossible dates reported by a comparable project (BS 561.121 § 10 "31. Juni", GL IV G/5/10 Art. 9 "31. September") are both found. Federal corpus (separate, never added): {{tc.dates.federal.impossible}} impossible dates, all in SR 817.023.41 (one transitional provision, three languages). Acts with no structured text are read from the text extracted from their PDFs (text-only layer: Jura, Schwyz, most of Zurich and PDF-only acts in {{derived.to_cantons}} cantons; Schwyz from the LexFind copy, as the canton's website asks AI crawlers not to fetch it): {{textonly.total.acts}} acts, {{textonly.total.dates}} dates, **{{derived.to_impossible}}** impossible ({{textonly.theorems}} theorems, `ChLaw/Dates/C/T_*.lean`), kept apart from the numbers above. The date check and both reference checks run on this text; the numbering check needs the structure. A PDF-only act whose PDF prints article headings or numbered items is read from the PDF's layout instead (`tools/pdf_layout.py supplement`, LexFind's copy of the canton's PDF) and joins the numbering check and the reference checks of its canton, marked with its source; the text-only layer keeps the acts with neither.

{{> dates_items}}

### Check 2: references to federal acts

{{derived.fr_refs}} references, {{derived.fr_resolved}} resolved, {{derived.fr_unresolved}} unresolved. {{> fedrefs_age}}. On the text-only layer (kept apart, not judged by the council): {{derived.to_fr_refs}} references, {{derived.to_fr_ok}} to a provision or act in force, {{derived.to_fr_unresolved}} unresolved, **{{derived.to_fr_alerts}}** to a repealed federal act or article or an absent article in an act in force ({{derived.to_fr_theorems}} theorems, `ChLaw/Refs/C/T_*.lean`).

{{> fedrefs_table}}

{{> fedrefs_precision}}

### Check 3: references to acts of the same canton

{{derived.cr_refs}} references in {{derived.cr_cantons}} cantons, {{derived.cr_resolved}} resolved, {{derived.cr_unresolved}} unresolved. {{> canrefs_age}}. On the text-only layer (kept apart, not judged by the council): {{derived.to_cr_acts}} acts, {{derived.to_cr_refs}} references, {{derived.to_cr_ok}} to an act in force, {{derived.to_cr_unresolved}} unresolved, **{{derived.to_cr_alerts}}** to a repealed act of the canton ({{derived.to_cr_theorems}} theorems, `ChLaw/Refs/C/CRT_*.lean`, against the same canton index).

{{> canrefs_table}}

{{> canrefs_precision}}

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

**{{counts.cantons.BE.acts.quarantined}}** / **{{counts.cantons.FR.acts.quarantined}}** / **{{counts.cantons.VS.acts.quarantined}}** / **{{counts.cantons.GR.acts.quarantined}}** acts quarantined (BE / FR / VS / GR): under the 1 % gate.

## Providers and escalations

- Claude Sonnet 5.5: second-reader parser, primary parser, generator and guards, corroboration and Romansh report, parser fixes (rung 2), council seat. Gemini 4 Neon (medium): dashboard. Gemini 4 Carbon and Grok 4.7 Fast: council seats. Claude Opus 5.5 (orchestrator): kernel generalisation and lemmas, portal tooling, pilot reading, adjudication, docs.
- Escalations (Claude Fable 5.2): none. All providers were available.

## Build time and memory

See `results/cantons/generator_stats.json` and the build logs (`logs/build-cantons-*.log`, not committed): a clean cantonal build took about 10 minutes with `LEAN_NUM_THREADS=3`; the largest Lean process peaked at about 0.55 GB.

## What was not done

- Romansh is not kernel-checked (the primary has none). The Romansh comparison is a Python report on one rendering (swisslaw-git; **{{romansh.acts_with_differences}}** of **{{romansh.acts_considered}}** structured acts with a difference involving Romansh, unverified). On the official portal, the Romansh structure of **{{prm.summary.with_structured_text}}** Graubünden acts (the recall sample) was compared with German and Italian: **{{prm.summary.official_rm_diffs}}** differences.
- PDF-derived acts were not checked against the official PDFs (the portal has no structured text for them).
- Annex documents and old amendment tables are not read by the primary parser; unnumbered paragraphs and headings are not nodes.
- In-force status in the primary is inferred from `is_active`; acts with no flag are assumed in force. For the text checks the official status was read instead (see above); Zurich's and Jura's comes from each act's official page, Neuchâtel's and Schwyz's from LexFind (no official status index was read for them). The Bern and Graubünden portals no longer answer this server: their status tables and indexes are those of the last run that reached them (for every canton whose index is still cached, the table and the index are the same), and Graubünden's acts the rendering lacks or marks repealed could not be fetched.
- Acts without article headings are checked on their numbered items as read from the PDF's layout; no official structured text numbers such items, so the item reader was calibrated by a three-model council reading the PDF text blind (`tools/council_items.py`, round 2, seed 20261218): the same top-level items for **{{items.items.agree}} of {{items.items.judged}}** sampled acts read by their items ({{items.items.agreement}} %, Wilson 95 % {{items.items.wilson_low}}–{{items.items.wilson_high}} %); of {{items.nothing.judged}} sampled acts it found nothing to number in, the council found nothing in {{items.nothing.agree}} ({{items.nothing.agreement}} %, {{items.nothing.wilson_low}}–{{items.nothing.wilson_high}} %). Round 1 (council/items/round1/) led to the reader's present rules and is not scored again. Item jumps are kept as their own kind (`item_gap`).
- Text checks, residual resolver errors seen by the second council round and not fixed (a third round would be needed): abbreviations of cantonal or intercantonal acts that are also federal short titles and are not in any title line read here ("IKV" for the intercantonal diploma agreement read as the federal Instruktionskorps ordinance; Bern's "LFP", Vaud's "LCH"); an unqualified "Beamtengesetz" in a cantonal act read as the federal one; an ingress detected only when the segment starts with "gestützt auf" / "vu" / "visto"; removal and transitional clauses phrased in other words ("wird aus der Gesetzessammlung entfernt"). German `act_repealed` fell from 93 % (round 1, old rules) to 70 % (round 2): the second sample drew more of these cases after the round-1 artefacts were removed.
- Council seats: Gemini 4 Carbon was run through the orchestrator (the Gemini CLI on this machine has no credentials); Claude Sonnet 5.5 ran batch 1 of round 1 by CLI and the rest through the orchestrator after the CLI reached its usage limit; Grok 4.7 Build Fast by CLI. The Sonnet seat reported that, where the batch material was thin, it relied on its own knowledge of Swiss law.
- Text checks: numeric dates ("31.06.2004") are not read; cantonal-to-cantonal references to other cantons are out of scope; references to cantonal acts are checked at act level only (not the cited article); for Geneva, Vaud, Neuchâtel, Zurich, Jura and Schwyz the index of their own acts is the official list of acts in force completed by LexFind's repealed acts and their dates (a reference to a repealed act of these cantons rests on LexFind; the reason column says so); Ticino publishes an index of its acts in force only: the acts that left it since 2013 come from its archived states (Internet Archive copies of the official index, `tools/ti_history.py`, `results/cantons/ti_history/history.csv`), each with the window in which it left; acts that left the collection before 2013 are not known, so a reference to one stays unresolved or "not found".
- No per-directorate data: the primary source has no responsible directorate per act.
- No portal-confirmation sample of the headline: the headline is empty in all four cantons. Instead every structured-act finding was checked on the portal, plus a random recall sample of acts per canton.
- Scope was not cut: all four cantons, the Romansh side report and the EN/DE/FR/IT UI strings were done.
- No human (lawyer or linguist) review; no outreach to the cantons or to the maintainers of the two renderings.
