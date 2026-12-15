## Cantonal layer

Four cantons publish their law in more than one official language: Bern and Fribourg (German, French), Valais (German, French) and Graubünden (German, Romansh, Italian). The cantonal layer applies the same kernel-checked comparison to them. **A cantonal finding is a difference between the language versions as rendered in [benjamin-arfa/swiss-law](https://github.com/benjamin-arfa/swiss-law) (snapshot of {{snapshot.primary_date}}, commit `{{snapshot.primary_commit}}`).** It is not the cantons' official text. Only a finding that was confirmed on the canton's official portal may be called a difference in the official publication. Graubünden is compared in German and Italian only, because the primary source has no Romansh.

Every number in this section is filled in by `tools/render_cantons.py` from [`results/counts_cantons.json`](results/counts_cantons.json) and the files in [`results/cantons/`](results/cantons/). None is typed by hand, and none is ever added to a federal number.

{{> canton_table}}

- **What was compared.** Per act, the kernel proves the exact list of differences between the language versions (`crossL` in [`ChLaw/Cantons/Basic.lean`](ChLaw/Cantons/Basic.lean), specified for all inputs in [`ChLaw/Cantons/Correct.lean`](ChLaw/Cantons/Correct.lean), which also proves that on de, fr, it it is the federal comparison). In all, {{counts.lean.cross_theorems}} acts were checked, the build is green, and {{derived.findings_total}} differences were listed in all classes together.
- **Headline.** The headline counts a difference only if all of these hold: it is in the body; it comes from an act whose text came from the canton's structured data in every language; its keys come from designations; it is not in an act with conflicting duplicate identifiers; and the second rendering, [jonashertner/swisslaw-git](https://github.com/jonashertner/swisslaw-git) (snapshot of {{snapshot.second_date}}), shows the same difference when it holds the same version of the act. The headline is **{{derived.headline_total}}** in all four cantons.
- **Why so few.** The cantons' structured data appear to hold one structure per act for all its languages. On the official portals the structured texts of {{derived.recall_acts}} randomly drawn acts (fixed seed) showed {{derived.recall_acts_with_diffs}} structural differences between languages. Almost all listed differences come from acts that the primary source read from PDF. These are kept apart. Where the second rendering read an act from PDF and the primary has it structured, the second rendering shows {{derived.reverse_pdf_absent}} differences that the structured rendering does not have ({{derived.reverse_pdf_also}} that it does). These differences come from reading structure out of a PDF; the structured renderings of the same acts do not have them.
- **Kept apart, never headline.** PDF-derived acts; preambles, transitional and final provisions, amending provisions and annexes; acts with conflicting duplicate identifiers; ranges and positional identifiers; "renderings disagree" (the second rendering contradicts the difference); "not comparable" (the second rendering lacks the act, the language or the version); acts not in force, with a missing language, or with different versions per language (not compared).

### Checked against the official portals

{{> portal_table}}

### Precision (AI council)

{{> council_table}}

Three language models (Claude Sonnet 5.5, Gemini 4 Carbon, Grok 4.7 Fast) voted blind on Markdown excerpts in each language; the majority counts. "Real" means the two Markdown renderings differ as reported. That is a fact about the renderings: it says nothing about the official text, which only the portal check above speaks to. A class is published as findings only at 90 % or more. None of the cantonal classes is published as findings; they are unverified candidates or kept apart.

### Numbering consistency (all cantons, one language at a time)

A second check works for every canton, including those with one official language: each act is compared with itself. Do its article numbers, paragraph numbers and list letters run without gaps? For each act version the kernel proves the exact list of jumps in these sequences (`ChLaw/Consistency/Basic.lean`: `jumps`, `check`, `jumps_spec`). **{{derived.cons_versions}}** act versions in **{{derived.cons_cantons}}** cantons were checked. Where the third-party rendering has no structured text, the act is read directly from the canton's official portal: one reader per publication system (`tools/official_reader.py`), with GET requests only, robots.txt respected (including Geneva's 5-second crawl delay), at most 1 request per second per host, and every response cached. **{{derived.cons_not_checkable}}** cantons cannot be checked. Zurich and Jura publish their consolidated texts only as PDF. Schwyz's website asks AI crawlers not to fetch it, so it was not crawled. Neuchâtel was read from the rendering because rsn.ne.ch did not answer; the portal answers now, and the {{neportal.findings}} distinct findings of the rendering were checked against the official pages of all {{neportal.acts}} acts (`tools/ne_portal.py`, every finding, not a sample): {{neportal.confirmed}} show the same jump in the official text and {{neportal.artefact}} do not ({{neportal.precision}} %, 95 % interval {{neportal.wilson_low}}–{{neportal.wilson_high}} %). The rendering drops grouped repealed articles ("Art. 17 à Art. 18"), articles printed without a period ("Art 40") and an article set in a table (constitution, Art. 3), and reads articles quoted in amending provisions as its own. The official text has {{neportal.official_only}} jumps the rendering misses. The Neuchâtel theorems still state the rendering's sequences.

{{> consistency_sources}}

{{> consistency_table}}

The precision below is for the cantons read from the rendering; "same in the official text" means the canton's official structured text on its portal shows the same jump. Cantons read from their official portal show the official text itself; the readers were checked by hand on samples, and every reading rule that a sample showed to be wrong was fixed (CORRECTIONS.md). A gap is usually editorial practice, not a mistake: provisions are dropped after they took effect, or repealed articles are printed without a stub. Only the article-number check reaches the 90 % threshold.

### Text checks: impossible dates and references (one language at a time)

Three more checks read the text of the same {{tc.act_versions}} act versions as the numbering check, from the same sources and caches. Each finding is a fact about the text as rendered by the named source; only a finding confirmed on the canton's official portal (or read from it) is called a fact about the official text. Precision of the reference checks was judged by AI language models ({{derived.seats}}), not by lawyers.

**Official status of the citing acts.** benjamin-arfa/swiss-law marks repealed acts only partly (`is_active`, rarely with a date). The official status (in force, or repealed with its date) was read for {{derived.st_cantons}} cantons: for {{derived.st_lexwork}} cantons from the LexWork portal's own index of acts with repealed acts shown (one request per canton) and the record of each repealed act (its repeal date); for Geneva, Vaud and Ticino from the official page or index already read (status of acts in force only, no dates). Of {{derived.st_compared}} acts present in both, the rendering lists {{derived.st_disagree_inforce}} as in force that the official source lists as repealed, and {{derived.st_disagree_repealed}} as repealed that it lists as in force. {{derived.st_checked_not_in_force}} of the checked act versions are not in force according to the official source (or were not found in its index); findings in them are kept in a class of their own and never counted with the others.

{{> status_table}}

**Check 1: impossible calendar dates.** Every date written with a month name ("31. Juni 2004", "1er mars", "29 febbraio 1900") is read as day, month and year; the kernel decides whether it exists (`ChLaw/Dates/Basic.lean`: `validDate`, Gregorian leap years, specified for all inputs by `validDate_iff`; `invalid_spec`), and for each act version a theorem states the exact list of impossible dates ({{tc.lean.dates}} theorems, federal acts included). Dates in footnotes and editorial notes, and dates inside the cited title of another act, are separate classes. {{tc.dates.total.dates}} dates were read in the cantonal acts; **{{tc.dates.impossible}}** do not exist, and {{tc.dates.portal_same}} of {{tc.dates.portal_judged}} are the same in the official text ({{tc.dates.precision}} %, 95 % interval {{tc.dates.wilson_low}}–{{tc.dates.wilson_high}} %; published as {{tc.dates.published_as}}). The same check on the federal corpus ({{tc.dates.federal.acts}} acts in three languages, {{tc.dates.federal.dates}} dates) finds {{tc.dates.federal.impossible}} impossible dates, reported separately and never added to a cantonal number. Acts with no structured text are read from the text extracted from their PDFs (text-only layer: Jura, Schwyz, most of Zurich and PDF-only acts in {{derived.to_cantons}} cantons; Schwyz from the LexFind copy, as the canton's website asks AI crawlers not to fetch it): {{textonly.total.acts}} acts, {{textonly.total.dates}} dates, **{{derived.to_impossible}}** impossible ({{textonly.theorems}} theorems, `ChLaw/Dates/C/T_*.lean`), kept apart from the numbers above. Only the date check runs on this text.

{{> dates_items}}

{{> dates_table}}

**Check 2: references to federal acts.** Citations such as "Art. 682 Abs. 3 ZGB", "art. 41 al. 1 let. a LAVS", "Bundesgesetz vom 20. Dezember 1946 über die AHV" or "SR 832.10" are found with the federal Tier B grammar and resolved against the whole Fedlex index, repealed acts included (titles, short titles and repeal dates from Fedlex). A name, abbreviation or SR number shared by several federal acts is decided by a date written after it, else by the act in force; one that is also the abbreviation, name or collection number of an act of the citing canton is left unresolved. For each act version the kernel proves the exact list of references whose target act is not in force or outside the corpus, or whose cited provision is absent or a repealed stub in the current federal text (`ChLaw/Refs/Basic.lean`: `refStatus`, `refReport`; `refStatus_eq_spec` for all inputs; the federal index and trees are those of the federal layer). {{derived.fr_refs}} references were found, {{derived.fr_resolved}} resolved ({{derived.fr_ok}} to a provision or act in force) and {{derived.fr_unresolved}} left unresolved. Age of breakage (snapshot {{tc.fedrefs.snapshot}}): {{> fedrefs_age}}.

{{> fedrefs_table}}

{{> fedrefs_precision}}

**Check 3: references to acts of the same canton.** References by collection number ("BSG 661.11", "SG 371.100", "SRL Nr. 2"), by dated title ("Gesetz vom 18. Mai 2011 über ...", resolved by the enactment date and the words of the title) and by abbreviation after an article ("§ 5 EG ZGB") are resolved against the canton's official index; the kernel checks each against that index with the federal link-status function (`linkStatus`, `linkReport`; per canton an index module with `indexOk` proved). {{derived.cr_cantons}} cantons were checked; {{derived.cr_not_checkable}} are not checkable (see the table). {{derived.cr_refs}} references were found, {{derived.cr_resolved}} resolved ({{derived.cr_ok}} to an act in force) and {{derived.cr_unresolved}} left unresolved. Age of breakage: {{> canrefs_age}}.

{{> canrefs_table}}

{{> canrefs_precision}}

A class is published as findings only at 90 % or more measured precision and with at least 10 members (the rule of the numbering check); the others are unverified candidates, with the measured figure. Classes are never merged. The tables give the second council round: a first round on earlier rules showed systematic resolver errors (for example the 2019 public-procurement agreement IVöB/AIMP read as its 1994 predecessor in the SR, a bare "ordinanza" read as an act title); the rules were changed, the first round is kept in `council/textrefs/round1/` and every change is in CORRECTIONS.md. A reference in a provision that repeals or amends the cited act, in a footnote or editorial note, or in an act that is not officially in force, is kept apart and never published as a finding. Lists: `results/cantons/dates/findings.csv`, `results/cantons/fedrefs/findings.csv`, `results/cantons/canrefs/findings.csv` (and `refs.csv.gz` with every reference), `results/cantons/status/`.

### Version drift between the two renderings

{{> drift_table}}

The full report, with what was not done, is [`CANTONS.md`](CANTONS.md). The method and the rules of the parsers are in [`docs/CANTONS_SPEC.md`](docs/CANTONS_SPEC.md).
