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

A second check works for every canton, including those with one official language: each act is compared with itself. Do its article numbers, paragraph numbers and list letters run without gaps? For each act version the kernel proves the exact list of jumps in these sequences (`ChLaw/Consistency/Basic.lean`: `jumps`, `check`, `jumps_spec`). **{{derived.cons_versions}}** act versions in **{{derived.cons_cantons}}** cantons were checked. Where the third-party rendering has no structured text, the act is read directly from the canton's official portal: one reader per publication system (`tools/official_reader.py`), with GET requests only, robots.txt respected (including Geneva's 5-second crawl delay), at most 1 request per second per host, and every response cached. **{{derived.cons_not_checkable}}** cantons cannot be checked. Zurich and Jura publish their consolidated texts only as PDF. Schwyz's website asks AI crawlers not to fetch it, so it was not crawled.

{{> consistency_sources}}

{{> consistency_table}}

The precision below is for the cantons read from the rendering; "same in the official text" means the canton's official structured text on its portal shows the same jump. Cantons read from their official portal show the official text itself; the readers were checked by hand on samples, and every reading rule that a sample showed to be wrong was fixed (CORRECTIONS.md). A gap is usually editorial practice, not a mistake: provisions are dropped after they took effect, or repealed articles are printed without a stub. Only the article-number check reaches the 90 % threshold.

### Version drift between the two renderings

{{> drift_table}}

The full report, with what was not done, is [`CANTONS.md`](CANTONS.md). The method and the rules of the parsers are in [`docs/CANTONS_SPEC.md`](docs/CANTONS_SPEC.md).
