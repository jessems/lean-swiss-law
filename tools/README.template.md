# lean-swiss-law

[![verify](https://github.com/jessems/lean-swiss-law/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/jessems/lean-swiss-law/actions/workflows/verify.yml)

Swiss federal legislation in force, as Lean data: the structure of each federal act in its German, French and Italian versions, and the footnote links between acts. The proof checker then checks the exact list of structural differences between the three language versions of each act, and the status of each footnote link to another act.

**Dashboard:** <https://jessems.github.io/lean-swiss-law/>

> [!IMPORTANT]
> **This is a checker beside the law. It is not an official publication of Swiss federal law, and not a Lean version of it.** It is a research project built from the open data of [Fedlex](https://www.fedlex.admin.ch), and it can contain errors. It is not legal advice. Precision of the findings was judged by AI language models, not by lawyers. The results describe the law as published at the snapshot of **{{snapshot}}**. For the texts themselves, use Fedlex.

Every number on this page is filled in by `tools/render_readme.py` from [`results/counts.json`](results/counts.json). None is typed by hand. A difference between language versions is a fact about the published texts. It is not a judgement on the legislator.

## In brief

- **{{acts.corpus}}** federal acts in force with an SR number from 1 to 9 (treaties excluded), at the snapshot of **{{snapshot}}**. **{{acts.checked}}** of them were checked by the kernel; the others are listed under [Acts not in the corpus](#acts-not-in-the-corpus).
- Structural differences between the German, French and Italian versions of the same act, in the body of the acts (the headline; see [Precision](#precision) for how far each class has been checked):
  - **{{headline.missing.body}}** structural elements (article, paragraph, letter, chapter, ...) whose eId is present in one language version and absent from another (class `missing`, counted per ordered language pair).
  - **{{headline.repealed_live.body}}** elements that are an empty stub in one language version (typically a repealed provision: a number and a footnote, no text) and have text in another (class `repealed_live`, per ordered pair).
- Kept apart, never in the headline:
  - differences in preambles, transitional and final provisions, amending provisions and annexes (all contexts together, body included, come to **{{classes.missing.total}}** `missing` and **{{classes.repealed_live.total}}** `repealed_live`);
  - **{{generated_id.missing_body}}** body differences on identifiers that the markup generates rather than takes from a designation (counters like `bull_u3`, the placeholder `lbl_tab`, labels made from translated words like `lbl_5mois`) and on their neighbours;
  - **{{dup_conflict.missing_body}}** body differences in the **{{dup_conflict.acts}}** acts where one language version uses the same eId twice for different elements.
- Footnote links to other federal acts (reported as counts, not as errors): **{{links.0}}** to a target not in the Fedlex index, **{{links.1}}** to an act no longer in force, **{{links.2}}** to an act in force but outside the corpus (a treaty, an act without an SR number yet, or an act without XML in all three languages), and **{{links.3}}** to an act in the corpus.

## What is Lean, and why use it here?

[Lean](https://lean-lang.org) is a programming language and proof assistant: definitions and claims written in it are checked by a small trusted program, the kernel. Here each claim states an exact list of differences in the generated data, and the kernel accepts the claim only if it recomputes exactly that list: nothing missing, nothing extra.

### What is proved

For each act, for the latest consolidation applicable on the snapshot date that has XML in all three languages (`results/acts.csv` says whether that is the version in force):

1. For each ordered pair of the three language versions (de to fr, fr to de, de to it, it to de, fr to it, it to fr), the exact list of structural nodes (articles, paragraphs, chapters and so on) that are present in the first and absent from the second, and the exact list of nodes that are an empty stub in the first and have text in the second. Each entry carries its context: body, preamble, transitional or final provisions, amending provisions, or annex.
2. For each tagged footnote link in the act that cites another federal act: the exact list of links whose target is not in the index, not in force, or in force but outside the corpus, and the number of links whose target is in the corpus.

The Lean kernel recomputes each list from the data and compares it with the list stated in the theorem. A list with one entry too many or too few, or with a wrong context label, makes the build fail.

What the computed lists mean is itself proved, once, for all inputs, in [`ChLaw/Correct.lean`](ChLaw/Correct.lean): `cross_spec` shows that whenever `cross` returns a list, the three trees are search trees, the languages and the act agree, and the list is exactly the plain specification (for each ordered pair: the nodes of the first whose key does not occur in the second, and the stubs of the first whose key occurs in the second as a node with text, in key order). `linkReport_eq_spec` and the `linkStatus_*_iff` lemmas do the same for the link statuses against the index. So each generated theorem, together with these lemmas, gives the exact list by key, not just the output of a program.

### What is not proved

- **Meaning.** A structural difference says nothing about intent, legal effect, or whether the difference matters.
- **The data.** The kernel proves claims about the data it is given. That data comes from Fedlex, and its correctness is not checked here. The parser decides which XML elements become nodes, when a node counts as an empty stub, and in which context it sits; the generator decides which differences are kept apart (generated identifiers, duplicate eIds). The parser rules are tested by golden tests on three pilot acts ([`tests/test_parse.py`](tests/test_parse.py)); the council sample below measures how often a reported difference reflects the published markup. Neither the parser nor the generator is proved by the kernel.
- **Parent links.** Each node records its parent; the generator checks every parent link, the kernel checks them only on the test fixtures (checking them at corpus scale cost ten times the rest of the proof).
- **Keys.** The kernel compares keys, not strings. That every key is the encoding of its eId is checked by a script, [`tools/check_keys.py`](tools/check_keys.py), on every generated module. The kernel does not check it.
- **Heuristics (Tier B).** Anything that is a pattern match rather than markup, such as figures compared across languages or plain-text references, is kept in separate files. It is not part of the proved results and is not in any headline number.
- **Precision.** Precision was judged by a council of three language models voting blind on a fixed random sample, not by lawyers.

## Precision

{{> precision_table}}

Three language models (Claude Sonnet 5.5, Gemini 4 Carbon, Grok 4.7 Fast) voted blind on each sampled item, seeing the eId, the sibling eIds in each language and an excerpt of the XML in each language; the majority vote counts. "Genuine" means the published markup really differs as reported; it is not a judgement on the law. A sample is a fixed random draw (seed in `council/precision/`); when a class has at most 60 members, all of them are judged. The parser and class rules were changed after earlier council rounds on the same classes showed artefacts; those rounds, their samples and votes are kept in `council/precision/old_rule*/` and every changed number is in [CORRECTIONS.md](CORRECTIONS.md). The interval is a Wilson 95 % interval for the sample share. The columns are the council's verdicts: genuine difference, parser artefact, legitimate difference, and cannot tell. The method is in `council/precision/`. A class is published as faults only at or above the threshold set in [docs/SPEC.md](docs/SPEC.md), in the section on fault classes. Below it, the class is published as unverified candidates, with the measured figure.

## Tier B: heuristic findings (not proved)

These come from Python pattern matching on the text, not from the markup, and are not checked by Lean. They are never mixed into the numbers above. Their precision, where measured, is in the table above (classes starting with `tierb`); otherwise they are unverified candidates.

- **Figures across languages** ([`results/tierb_figures.csv.gz`](results/tierb_figures.csv.gz)): of **{{tierb.figures.provisions_compared}}** provisions present in all three languages, **{{tierb.figures.with_differences}}** state different numbers, dates, amounts, percentages or article numbers in at least one language (**{{tierb.figures.body}}** in the body). The largest known source of noise is a number written as a word in one language and as digits in another.
- **Plain-text references** ([`results/tierb_refs_de.csv.gz`](results/tierb_refs_de.csv.gz), and `_fr`, `_it`): in the German texts, **{{tierb.refs.de.refs}}** citations such as "Art. 41 Abs. 1 Bst. a" or "Artikel 292 des Strafgesetzbuches" were found; **{{tierb.refs.de.by_class.ok}}** resolve to an existing provision, **{{tierb.refs.de.by_class.target_missing}}** point to a provision the cited act does not have, **{{tierb.refs.de.by_class.target_repealed}}** to a repealed stub, **{{tierb.refs.de.by_class.target_act_not_in_corpus}}** to an act outside the corpus, and **{{tierb.refs.de.by_class.unresolved}}** are left unresolved because the cited act cannot be determined safely. A citation is attributed to the act it sits in only when the sentence names no other act.

## Examples

{{> findings}}

## Numbering and duplicate designations (each language version on its own)

A second check reads each language version of each federal act on its own, against itself: do the article numbers, the suffixes of inserted articles (28a, 28b; 5bis, 5ter), the paragraph numbers and the letters or numbers of lists run without jumps, and does a designation or an eId occur twice in the same context? For each of the **{{fedcons.acts}}** acts and each of German, French and Italian, one theorem states the exact list (**{{fedcons.theorems}}** theorems, `decide +kernel`). The kernel reuses the functions of the cantonal numbering check unchanged (`ChLaw/Consistency/Basic.lean`: `jumps`, `checkAll`, `jumps_spec`); the only new function, `dups` in [`ChLaw/FedConsistency/Basic.lean`](ChLaw/FedConsistency/Basic.lean), is proved equal to its plain specification for every list (`dups_spec`). Which designations enter a sequence (ranges such as "Art. 37–39" or "Art. 301a à 301d", the different connectors per language, Latin suffixes, stubs) is decided by `tools/fedcons_build.py`, not by the kernel; the rules are in [docs/SPEC.md](docs/SPEC.md) section 8, and every rule changed after the pilot is in [CORRECTIONS.md](CORRECTIONS.md).

A jump is a fact about the published XML, not a judgement on the legislator. It is often editorial practice: a provision dropped without leaving a stub, or a range written differently in one language. None of these numbers is added to any number above.

{{> fedcons_table}}

- **Body only.** The table counts the body of the acts. Preambles, transitional and final provisions, amending provisions and annexes are counted apart ("other contexts"). Repeated generated eIds (`lbl_tab`, `*_uN`) and eIds repeated where the numbering legitimately restarts (an `art_1` in the body and another in the final provisions) are kept apart and not judged. Not checked at all: article contexts with a designation that is not a plain number ({{fedcons.kept_apart.articles_unreadable_scope}} articles, for example dotted numbers such as "Art. 13.11a"), {{fedcons.kept_apart.list_not_checkable}} lists with bullets, placeholders or dotted labels, and {{fedcons.kept_apart.paragraph_group_unreadable}} paragraph groups with an unreadable number.
- **Across languages.** A finding that is not in all three language versions of the act is the strongest signal. Where the designation that the gap skips is already listed in the cross-language class `missing` (absent in this language, present in another), the finding refers to that entry and is not a new difference.
- **Precision.** The same three language models as above (Claude Sonnet 5.5, Gemini 4 Carbon, Grok 4.7 Fast) voted blind on a fixed random sample of the body findings of each class (every member when a class has 60 or fewer), seeing the designations in all three languages and an excerpt of the Fedlex XML; seed and votes are in [`council/fedcons/`](council/fedcons/). This is a judgement by AI models, not by lawyers. "Real" means the published markup has the jump or the duplicate as reported. A class is published as findings only at 90 % or more; below that it is published as unverified candidates, with the measured figure.
- **Files.** [`results/fedcons/findings.csv.gz`](results/fedcons/findings.csv.gz) (every finding, with its context, the languages that have the same finding, the `missing` entry it refers to, and a link to Fedlex), [`results/fedcons/acts.csv`](results/fedcons/acts.csv), [`results/fedcons/counts.json`](results/fedcons/counts.json). On the dashboard: the *Numbering* page.

Examples, read against the three XML files:

{{> fedcons_examples}}

## Acts not in the corpus

**{{acts.skipped}}** acts were left out of the corpus or could not be checked. [`results/skipped.csv`](results/skipped.csv) gives the reason for each. An act is left out when no consolidation applicable on the snapshot date has XML in German, French and Italian, or when its XML contains no structural element with an eId at all (short acts without articles), so there is nothing to compare. International treaties (SR numbers beginning with a zero) are outside the corpus by design. **{{acts.quarantined}}** acts whose generated check module failed to build are listed in [`results/quarantine.json`](results/quarantine.json).

## Snapshot

The results describe the law as published on Fedlex at the snapshot date, **{{snapshot}}**, which is the single line in [`SNAPSHOT`](SNAPSHOT). The law changes; these results do not.

## Files

- [`results/faults_structure.csv.gz`](results/faults_structure.csv.gz): every structural difference, with its class, context and link to the provision on Fedlex.
- [`results/links.csv.gz`](results/links.csv.gz): every tagged footnote link, with its status.
- [`results/counts.json`](results/counts.json): all the numbers on this page.
- [`results/acts.csv`](results/acts.csv), [`results/anomalies.csv`](results/anomalies.csv), [`results/skipped.csv`](results/skipped.csv), [`results/quarantine.json`](results/quarantine.json): the corpus, parser anomalies, skipped acts and quarantined acts.

## How it works

1. **Download.** `tools/fetch.py` asks the Fedlex SPARQL endpoint for the acts and their consolidations, then downloads the XML of each language version. The requests are rate-limited and cached.
2. **Parse.** `tools/parse_akn.py` reads each XML file and writes its structure: which elements are nodes, their designations, their parents, whether they are empty stubs (typically repealed), and each footnote link.
3. **Generate.** `tools/generate.py` writes one Lean data module per act (`ChLaw/D/`), one check module per act (`ChLaw/C/`), and the index of acts (`ChLaw/Index.lean`). Each check module states the claims.
4. **Prove.** `tools/build.sh` runs `lake build`. The kernel recomputes every claim.
5. **Guard.** `tools/check_lean_source.py` rejects escape hatches such as `sorry` and `native_decide`. `tools/check_keys.py` checks the keys. `tools/check_counts.py` checks that `counts.json` matches the claims. `tools/mutation_test.sh` checks that a changed fact makes the build fail.
6. **Render.** `tools/render_readme.py` fills this page from `results/counts.json`.

The check modules and the index together contain **{{lean.theorems}}** theorems: {{lean.cross_theorems}} compare the language versions of an act, {{lean.link_theorems}} state the link statuses of an act, and the index is checked once. Core Lean only: no Mathlib, no `native_decide`, no axioms of our own; the theorems use at most Lean's three standard axioms (`propext`, `Classical.choice`, `Quot.sound`).

## Continuous verification

Every push and pull request is kernel-checked from a clean checkout on a GitHub-hosted runner by [`.github/workflows/verify.yml`](.github/workflows/verify.yml) (the badge at the top shows the result for `main`). The workflow installs the Lean toolchain pinned in `lean-toolchain` (core Lean only), runs `lake build` for each layer (federal, cantonal, cantonal numbering consistency, federal numbering, impossible dates, cantonal references) so that the kernel re-checks every generated theorem, runs the guards that need no network and no source cache (`check_lean_source.py`, `check_keys.py`, `check_keys_cantons.py`, `check_counts.py`, `check_counts_cantons.py`, `check_consistency.py`, `check_federal_unchanged.py`, `check_fedcons.py`, `check_textchecks.py`, and the unit tests that need no cache), and runs the mutation tests (a wrong fact planted in a copy of a data module must make the build fail). The summary of each run lists, per layer, the modules, the theorems, the result, the build time and the peak memory. When a layer's Lean sources are byte-identical to sources already checked green (for example a commit that only changes the dashboard), the run says so instead of rebuilding; a failed check is never reused as a pass.

**What the green check means:** every claim stated in the Lean files (each exact list of differences, link statuses and numbering jumps) was accepted by the Lean kernel; no proof uses `sorry`, `native_decide` or an axiom of our own; and the published counts and CSV files agree with the claims. **What it does not mean:** it proves the lists against the generated data, not that the parser read the Fedlex XML (or the cantonal sources) correctly. The parser, the generator and the source data are not checked by the kernel, and nothing is fetched from Fedlex in CI; the parser's golden tests need the XML cache and are run locally. It is not a judgement on the law.

## Reproduce

See [`REPRODUCE.md`](REPRODUCE.md). The whole pipeline, from an empty cache to this page, is `tools/run-all.sh`.

## Limits

- One consolidation per act: the latest applicable on the snapshot date that has XML in all three languages (`results/acts.csv` marks the acts where that is not the version in force). No history.
- Only tagged footnote links are checked. Citations in the running text are not checked by the kernel.
- A link whose target is in the corpus shows that the target exists in the corpus, not that it is the act meant.
- The three language versions are compared as published. The data does not say which version is authoritative.
- The sections above cover federal acts only. Four multilingual cantons are covered separately, with their own numbers, in [Cantonal layer](#cantonal-layer); no cantonal number is ever added to a federal one.

<!-- cantons:start -->
<!-- cantons:end -->

## VLRS

[`vlrs/`](vlrs/README.md) gives the 496 German plain-text references of classes `target_repealed` and `target_missing` in [`results/tierb_refs_de.csv.gz`](results/tierb_refs_de.csv.gz) as rows of [VLRS](https://github.com/checkablelaw/vlrs), a draft standard for dated, checkable references in law. Where Fedlex's German versions give them, a row adds the day the citing provision took its present words (388 rows), the day the cited provision ended (222) and the sha256 of the version of the citing act read (433). That dates 222 of them: 170 broke after the citing text was written, 52 before or on that day. The rows are checkable by schema with [Checkable CLI](https://github.com/checkablelaw/checkable-cli): `check law vlrs`. They claim no conformance level and can reach Level 1 only once VLRS has an annex for Fedlex. Like the rest of this repository, they are not an official publication.

## Credits and licence

- Modelled on lean-dutch-law, and with the method of [lean-us-law](https://github.com/lexifina/lean-us-law) and [lean-canadian-law](https://github.com/richardsondx/lean-canadian-law), which apply the same approach to US and Canadian law. This repository is independent work from the Swiss official sources.
- **Code:** MIT licence, see [`LICENSE`](LICENSE).
- **Data:** Fedlex, the publication platform of the Swiss Federal Chancellery, at [fedlex.admin.ch](https://www.fedlex.admin.ch). The terms of use of the data are not restated here. Check them on Fedlex before reuse.
- **Cantonal data:** the Markdown renderings of [benjamin-arfa/swiss-law](https://github.com/benjamin-arfa/swiss-law) (MIT licence; primary source of the cantonal layer) and [jonashertner/swisslaw-git](https://github.com/jonashertner/swisslaw-git) (CC0 1.0; second reader), both made from the cantons' official collections; the texts of acts themselves are not protected by copyright (Art. 5 URG). Spot checks against the official portals of the cantons (belex.sites.be.ch, bdlf.fr.ch, lex.vs.ch, gr-lex.gr.ch).
- **Canton boundaries:** Swiss Federal Statistical Office (BFS), Kartengeometrien ThemaKart, Set 2026 (asset 36390072), Swiss OGD OPEN-BY (open use, source must be cited).
