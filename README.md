<!-- Generated from tools/README.template.md by tools/render_readme.py. Edit the template. -->
# lean-swiss-law

[![verify](https://github.com/jessems/lean-swiss-law/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/jessems/lean-swiss-law/actions/workflows/verify.yml)

Swiss federal legislation in force, as Lean data: the structure of each federal act in its German, French and Italian versions, and the footnote links between acts. The proof checker then checks the exact list of structural differences between the three language versions of each act, and the status of each footnote link to another act.

**Dashboard:** <https://jessems.github.io/lean-swiss-law/>

> [!IMPORTANT]
> **This is a checker beside the law. It is not an official publication of Swiss federal law, and not a Lean version of it.** It is a research project built from the open data of [Fedlex](https://www.fedlex.admin.ch), and it can contain errors. It is not legal advice. Precision of the findings was judged by AI language models, not by lawyers. The results describe the law as published at the snapshot of **2026-12-10**. For the texts themselves, use Fedlex.

Every number on this page is filled in by `tools/render_readme.py` from [`results/counts.json`](results/counts.json). None is typed by hand. A difference between language versions is a fact about the published texts. It is not a judgement on the legislator.

## In brief

- **1,785** federal acts in force with an SR number from 1 to 9 (treaties excluded), at the snapshot of **2026-12-10**. **1,761** of them were checked by the kernel; the others are listed under [Acts not in the corpus](#acts-not-in-the-corpus).
- Structural differences between the German, French and Italian versions of the same act, in the body of the acts (the headline; see [Precision](#precision) for how far each class has been checked):
  - **1,804** structural elements (article, paragraph, letter, chapter, ...) whose eId is present in one language version and absent from another (class `missing`, counted per ordered language pair).
  - **34** elements that are an empty stub in one language version (typically a repealed provision: a number and a footnote, no text) and have text in another (class `repealed_live`, per ordered pair).
- Kept apart, never in the headline:
  - differences in preambles, transitional and final provisions, amending provisions and annexes (all contexts together, body included, come to **46,384** `missing` and **187** `repealed_live`);
  - **18,911** body differences on identifiers that the markup generates rather than takes from a designation (counters like `bull_u3`, the placeholder `lbl_tab`, labels made from translated words like `lbl_5mois`) and on their neighbours;
  - **8,715** body differences in the **42** acts where one language version uses the same eId twice for different elements.
- Footnote links to other federal acts (reported as counts, not as errors): **0** to a target not in the Fedlex index, **1,349** to an act no longer in force, **6,085** to an act in force but outside the corpus (a treaty, an act without an SR number yet, or an act without XML in all three languages), and **45,744** to an act in the corpus.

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

| Class | In class | Judged | Genuine | Parser artefact | Legitimate | Cannot tell | Precision | 95 % interval | Published as |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| missing (eId absent in another language) (round 1) | 1,804 | 60 | 59 | 0 | 1 | 0 | 98.3 % | 91.1–99.7 % | faults |
| missing (eId absent in another language) (round 2) | 1,804 | 60 | 59 | 0 | 1 | 0 | 98.3 % | 91.1–99.7 % | faults |
| empty stub in one language, text in another | 34 | 34 | 34 | 0 | 0 | 0 | 100.0 % | 89.8–100.0 % | faults |
| Tier B: figures differ across languages | 8,672 | 30 | 2 | 26 | 2 | 0 | 6.7 % | 1.8–21.3 % | unverified candidates |
| Tier B: German plain-text reference to a missing or repealed provision (body) | 332 | 30 | 16 | 5 | 2 | 7 | 53.3 % | 36.1–69.8 % | unverified candidates |

Three language models (Claude Sonnet 5.5, Gemini 4 Carbon, Grok 4.7 Fast) voted blind on each sampled item, seeing the eId, the sibling eIds in each language and an excerpt of the XML in each language; the majority vote counts. "Genuine" means the published markup really differs as reported; it is not a judgement on the law. A sample is a fixed random draw (seed in `council/precision/`); when a class has at most 60 members, all of them are judged. The parser and class rules were changed after earlier council rounds on the same classes showed artefacts; those rounds, their samples and votes are kept in `council/precision/old_rule*/` and every changed number is in [CORRECTIONS.md](CORRECTIONS.md). The interval is a Wilson 95 % interval for the sample share. The columns are the council's verdicts: genuine difference, parser artefact, legitimate difference, and cannot tell. The method is in `council/precision/`. A class is published as faults only at or above the threshold set in [docs/SPEC.md](docs/SPEC.md), in the section on fault classes. Below it, the class is published as unverified candidates, with the measured figure.

## Tier B: heuristic findings (not proved)

These come from Python pattern matching on the text, not from the markup, and are not checked by Lean. They are never mixed into the numbers above. Their precision, where measured, is in the table above (classes starting with `tierb`); otherwise they are unverified candidates.

- **Figures across languages** ([`results/tierb_figures.csv.gz`](results/tierb_figures.csv.gz)): of **293,385** provisions present in all three languages, **8,672** state different numbers, dates, amounts, percentages or article numbers in at least one language (**7,364** in the body). The largest known source of noise is a number written as a word in one language and as digits in another.
- **Plain-text references** ([`results/tierb_refs_de.csv.gz`](results/tierb_refs_de.csv.gz), and `_fr`, `_it`): in the German texts, **83,191** citations such as "Art. 41 Abs. 1 Bst. a" or "Artikel 292 des Strafgesetzbuches" were found; **57,158** resolve to an existing provision, **175** point to a provision the cited act does not have, **321** to a repealed stub, **679** to an act outside the corpus, and **24,858** are left unresolved because the cited act cannot be determined safely. A citation is attributed to the act it sits in only when the sentence names no other act.

## Examples

- **SR 220 (OR)**, `Art. 644 para. 2` (missing (eId absent in another language)): German and French have paragraph art_644/para_2; the Italian XML encodes the same sentence as a heading-level container (lvl_2) outside the article. *(checked against the three XML files by the orchestrating model, not by a lawyer)*
- **SR 142.316 (VPGA)**, `Art. 25 para. 2 let. b and d` (empty stub in one language, text in another): German and French: let. b repealed, let. d in force. Italian: let. d repealed (footnote 'Abrogata ... 19 ago. 2020'), let. b in force with text. *(checked against the three XML files by the orchestrating model, not by a lawyer)*
- **SR 211.432.261 (GeomV)**, `Art. 4 para. 2` (missing (eId absent in another language)): German and Italian have paragraph 2 with letters a-d; the French XML nests it in paragraph 1 behind a [tab] placeholder, its letters reusing the eIds of paragraph 1's letters. *(checked against the three XML files by the orchestrating model, not by a lawyer)*
- **SR 173.41 (PatGG)**, `Art. 35 para. 2` (missing (eId absent in another language)): The German paragraph is numbered '22' (eId art_35/para_22); French and Italian have para_2. *(checked against the three XML files by the orchestrating model, not by a lawyer)*
- **SR 220 (OR)**, `Art. 1033` (missing (eId absent in another language)): German has two paragraphs (the second with items 1-3); French and Italian have one paragraph with the same content. *(checked against the three XML files by the orchestrating model, not by a lawyer)*

## Numbering and duplicate designations (each language version on its own)

A second check reads each language version of each federal act on its own, against itself: do the article numbers, the suffixes of inserted articles (28a, 28b; 5bis, 5ter), the paragraph numbers and the letters or numbers of lists run without jumps, and does a designation or an eId occur twice in the same context? For each of the **1,761** acts and each of German, French and Italian, one theorem states the exact list (**5,283** theorems, `decide +kernel`). The kernel reuses the functions of the cantonal numbering check unchanged (`ChLaw/Consistency/Basic.lean`: `jumps`, `checkAll`, `jumps_spec`); the only new function, `dups` in [`ChLaw/FedConsistency/Basic.lean`](ChLaw/FedConsistency/Basic.lean), is proved equal to its plain specification for every list (`dups_spec`). Which designations enter a sequence (ranges such as "Art. 37–39" or "Art. 301a à 301d", the different connectors per language, Latin suffixes, stubs) is decided by `tools/fedcons_build.py`, not by the kernel; the rules are in [docs/SPEC.md](docs/SPEC.md) section 8, and every rule changed after the pilot is in [CORRECTIONS.md](CORRECTIONS.md).

A jump is a fact about the published XML, not a judgement on the legislator. It is often editorial practice: a provision dropped without leaving a stub, or a range written differently in one language. None of these numbers is added to any number above.

| Class | Body (de / fr / it) | Not in all three languages | of which already a `missing` difference | Other contexts (kept apart) | Judged | Real / artefact / legit / cannot / split | Precision | 95 % interval | Published as |
|---|---:|---:|---:|---:|---:|---|---:|---:|---|
| article numbers skip (`article_gap`) | 16 (5 / 5 / 6) | 1 | 1 | 10 | 16 | 16 / 0 / 0 / 0 / 0 | 100.0 % | 80.6–100.0 % | findings |
| article sequence does not start at 1 (`article_start`) | 0 (0 / 0 / 0) | 0 | 0 | 47 | – | – | – | – | no body finding (other contexts only) |
| inserted-article suffixes skip (28a, 28c) (`article_suffix_gap`) | 2 (0 / 1 / 1) | 2 | 0 | 0 | 2 | 1 / 0 / 0 / 1 / 0 | 50.0 % | 9.5–90.5 % | unverified candidates |
| inserted-article suffixes start late (28b without 28a) (`article_suffix_start`) | 9 (3 / 3 / 3) | 0 | 0 | 0 | 9 | 6 / 0 / 0 / 0 / 3 | 66.7 % | 35.4–87.9 % | unverified candidates |
| paragraph numbers skip (`paragraph_gap`) | 28 (8 / 6 / 14) | 28 | 25 | 3 | 28 | 27 / 1 / 0 / 0 / 0 | 96.4 % | 82.3–99.4 % | findings |
| paragraphs do not start at 1 (`paragraph_start`) | 7 (1 / 4 / 2) | 7 | 5 | 13 | 7 | 6 / 1 / 0 / 0 / 0 | 85.7 % | 48.7–97.4 % | unverified candidates |
| paragraph order breaks (`paragraph_order`) | 57 (18 / 19 / 20) | 9 | 0 | 0 | 57 | 8 / 0 / 48 / 1 / 0 | 14.0 % | 7.3–25.3 % | unverified candidates |
| paragraph suffixes start late (`paragraph_suffix_start`) | 1 (1 / 0 / 0) | 1 | 0 | 0 | 1 | 0 / 1 / 0 / 0 / 0 | 0.0 % | 0.0–79.3 % | unverified candidates |
| list letters or numbers skip (`label_gap`) | 9 (2 / 1 / 6) | 9 | 5 | 111 | 9 | 5 / 0 / 4 / 0 / 0 | 55.6 % | 26.7–81.1 % | unverified candidates |
| a list does not start at a / 1 (`label_start`) | 23 (8 / 9 / 6) | 8 | 1 | 611 | 23 | 2 / 0 / 15 / 0 / 6 | 8.7 % | 2.4–26.8 % | unverified candidates |
| list order breaks (`label_order`) | 2 (0 / 1 / 1) | 2 | 0 | 70 | 2 | 2 / 0 / 0 / 0 / 0 | 100.0 % | 34.2–100.0 % | findings |
| list suffixes start late (`label_suffix_start`) | 0 (0 / 0 / 0) | 0 | 0 | 3 | – | – | – | – | no body finding (other contexts only) |
| paragraph number twice in one article (`dup_paragraph`) | 188 (61 / 60 / 67) | 14 | 0 | 1 | 60 | 7 / 0 / 53 / 0 / 0 | 11.7 % | 5.8–22.2 % | unverified candidates |
| list label twice in one list (`dup_label`) | 7 (0 / 1 / 6) | 7 | 0 | 2 | 7 | 7 / 0 / 0 / 0 / 0 | 100.0 % | 64.6–100.0 % | findings |
| same eId on two elements (same context) (`dup_eid`) | 307 (81 / 93 / 133) | 121 | 0 | 3 | 60 | 60 / 0 / 0 / 0 / 0 | 100.0 % | 94.0–100.0 % | findings |
| same eId where numbering restarts (body and final provisions, annexes) (`dup_eid_restart`) | – | – | – | 48 | – | – | – | – | kept apart |
| generated eId repeated (lbl_tab, *_uN) (`dup_eid_generated`) | – | – | – | 12,136 | – | – | – | – | kept apart |

- **Body only.** The table counts the body of the acts. Preambles, transitional and final provisions, amending provisions and annexes are counted apart ("other contexts"). Repeated generated eIds (`lbl_tab`, `*_uN`) and eIds repeated where the numbering legitimately restarts (an `art_1` in the body and another in the final provisions) are kept apart and not judged. Not checked at all: article contexts with a designation that is not a plain number (950 articles, for example dotted numbers such as "Art. 13.11a"), 13,460 lists with bullets, placeholders or dotted labels, and 11 paragraph groups with an unreadable number.
- **Across languages.** A finding that is not in all three language versions of the act is the strongest signal. Where the designation that the gap skips is already listed in the cross-language class `missing` (absent in this language, present in another), the finding refers to that entry and is not a new difference.
- **Precision.** The same three language models as above (Claude Sonnet 5.5, Gemini 4 Carbon, Grok 4.7 Fast) voted blind on a fixed random sample of the body findings of each class (every member when a class has 60 or fewer), seeing the designations in all three languages and an excerpt of the Fedlex XML; seed and votes are in [`council/fedcons/`](council/fedcons/). This is a judgement by AI models, not by lawyers. "Real" means the published markup has the jump or the duplicate as reported. A class is published as findings only at 90 % or more; below that it is published as unverified candidates, with the measured figure.
- **Files.** [`results/fedcons/findings.csv.gz`](results/fedcons/findings.csv.gz) (every finding, with its context, the languages that have the same finding, the `missing` entry it refers to, and a link to Fedlex), [`results/fedcons/acts.csv`](results/fedcons/acts.csv), [`results/fedcons/counts.json`](results/fedcons/counts.json). On the dashboard: the *Numbering* page.

Examples, read against the three XML files:

- **SR 172.021 (VwVG)**, Art. 71a–71d (repealed stub, eId art_71_a_71_d) (`article_suffix_gap`, fr): The German num reads "Art. 71a–71d" and the Italian "Art. 71a a 71d" (a range); the French reads "Art. 71a et 71d" (a list of two), so the French designations go from 71a to 71d. Only in French. *(checked against the three XML files by the orchestrating model, not by a lawyer)*
- **SR 131.211 (Constitution of the canton of Zurich)**, Art. 28 → Art. 30 (`article_gap`, de): In all three XML files the text "Art. 29" sits inside the last paragraph of Art. 28 instead of opening an article element; the paragraphs of Art. 29 follow as art_28/para_1 and art_28/para_2, so the article numbers jump from 28 to 30, the paragraphs of Art. 28 restart (3 → 1) and the eIds art_28/para_1 and para_2 occur twice. *(checked against the three XML files by the orchestrating model, not by a lawyer)*
- **SR 211.231 (PartG)**, Art. 4 → Art. 9 (chapter 2, section 2) (`article_gap`, it): German and French have a repealed stub article "Art. 5–8" (eId art_5_8); in the Italian XML "Art. 5 a 8" is plain text inside section 2, not an article, so the Italian article numbers jump from 4 to 9. Already listed in the class missing (art_5_8 absent in Italian), which the finding refers to. *(checked against the three XML files by the orchestrating model, not by a lawyer)*

## Acts not in the corpus

**24** acts were left out of the corpus or could not be checked. [`results/skipped.csv`](results/skipped.csv) gives the reason for each. An act is left out when no consolidation applicable on the snapshot date has XML in German, French and Italian, or when its XML contains no structural element with an eId at all (short acts without articles), so there is nothing to compare. International treaties (SR numbers beginning with a zero) are outside the corpus by design. **0** acts whose generated check module failed to build are listed in [`results/quarantine.json`](results/quarantine.json).

## Snapshot

The results describe the law as published on Fedlex at the snapshot date, **2026-12-10**, which is the single line in [`SNAPSHOT`](SNAPSHOT). The law changes; these results do not.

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

The check modules and the index together contain **7,003** theorems: 1,761 compare the language versions of an act, 5,241 state the link statuses of an act, and the index is checked once. Core Lean only: no Mathlib, no `native_decide`, no axioms of our own; the theorems use at most Lean's three standard axioms (`propext`, `Classical.choice`, `Quot.sound`).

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
## Cantonal layer

Four cantons publish their law in more than one official language: Bern and Fribourg (German, French), Valais (German, French) and Graubünden (German, Romansh, Italian). The cantonal layer applies the same kernel-checked comparison to them. **A cantonal finding is a difference between the language versions as rendered in [benjamin-arfa/swiss-law](https://github.com/benjamin-arfa/swiss-law) (snapshot of 2026-12-07, commit `c5f9137565b8520591492145a1c83c5fd6f1982b`).** It is not the cantons' official text. Only a finding that was confirmed on the canton's official portal may be called a difference in the official publication. Graubünden is compared in German and Italian only, because the primary source has no Romansh.

Every number in this section is filled in by `tools/render_cantons.py` from [`results/counts_cantons.json`](results/counts_cantons.json) and the files in [`results/cantons/`](results/cantons/). None is typed by hand, and none is ever added to a federal number.

| Canton | Languages compared | Acts in the primary | Not in force | Acts compared (structured / PDF-derived) | Compared provisions | Kernel-checked differences, all classes | Candidates (body, structured, designation keys) | Corroborated by the second reader | Headline | Headline per 1,000 provisions |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Bern (BE) | de–fr | 1,088 | 368 | 629 / 0 | 76,225 | 18 | 2 | 0 | 0 | 0.00 |
| Fribourg (FR) | de–fr | 1,598 | 799 | 707 / 64 | 71,603 | 234 | 0 | 0 | 0 | 0.00 |
| Valais (VS) | de–fr | 916 | 236 | 664 / 0 | 76,889 | 0 | 0 | 0 | 0 | 0.00 |
| Graubünden (GR) | de–it | 669 | 258 | 361 / 24 | 38,298 | 26 | 0 | 0 | 0 | 0.00 |

- **What was compared.** Per act, the kernel proves the exact list of differences between the language versions (`crossL` in [`ChLaw/Cantons/Basic.lean`](ChLaw/Cantons/Basic.lean), specified for all inputs in [`ChLaw/Cantons/Correct.lean`](ChLaw/Cantons/Correct.lean), which also proves that on de, fr, it it is the federal comparison). In all, 2,449 acts were checked, the build is green, and 278 differences were listed in all classes together.
- **Headline.** The headline counts a difference only if all of these hold: it is in the body; it comes from an act whose text came from the canton's structured data in every language; its keys come from designations; it is not in an act with conflicting duplicate identifiers; and the second rendering, [jonashertner/swisslaw-git](https://github.com/jonashertner/swisslaw-git) (snapshot of 2026-10-27), shows the same difference when it holds the same version of the act. The headline is **0** in all four cantons.
- **Why so few.** The cantons' structured data appear to hold one structure per act for all its languages. On the official portals the structured texts of 48 randomly drawn acts (fixed seed) showed 0 structural differences between languages. Almost all listed differences come from acts that the primary source read from PDF. These are kept apart. Where the second rendering read an act from PDF and the primary has it structured, the second rendering shows 516 differences that the structured rendering does not have (0 that it does). These differences come from reading structure out of a PDF; the structured renderings of the same acts do not have them.
- **Kept apart, never headline.** PDF-derived acts; preambles, transitional and final provisions, amending provisions and annexes; acts with conflicting duplicate identifiers; ranges and positional identifiers; "renderings disagree" (the second rendering contradicts the difference); "not comparable" (the second rendering lacks the act, the language or the version); acts not in force, with a missing language, or with different versions per language (not compared).

### Checked against the official portals

| Canton | Random acts checked on the portal | Acts whose official structure differs between languages | 95 % interval (share of acts) | Structured findings checked on the portal | Confirmed | Not confirmed | Not found | PDF-derived findings (portal has only PDF) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Bern | 12 | 0 | 0.0–24.3 % | 18 | 1 | 13 | 4 | 0 |
| Fribourg | 12 | 0 | 0.0–24.3 % | 0 | 0 | 0 | 0 | 234 |
| Valais | 12 | 0 | 0.0–24.3 % | 0 | 0 | 0 | 0 | 0 |
| Graubünden | 12 | 0 | 0.0–24.3 % | 0 | 0 | 0 | 0 | 26 |

### Precision (AI council)

| Class | In class | Judged | Real | Artefact | Legitimate | Cannot tell | Split | Precision | 95 % interval | Published as |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Bern, structured acts (all findings, all kept apart) | 18 | 18 | 1 | 17 | 0 | 0 | 0 | 5.6 % | 1.0–25.8 % | kept apart (no class member in the headline) |
| Fribourg, PDF-derived acts (kept apart) | 234 | 30 | 21 | 8 | 0 | 1 | 0 | 70.0 % | 52.1–83.3 % | kept apart (PDF-derived, never headline) |
| Graubünden, PDF-derived acts (kept apart) | 26 | 26 | 13 | 8 | 0 | 5 | 0 | 50.0 % | 32.1–67.9 % | kept apart (PDF-derived, never headline) |

Three language models (Claude Sonnet 5.5, Gemini 4 Carbon, Grok 4.7 Fast) voted blind on Markdown excerpts in each language; the majority counts. "Real" means the two Markdown renderings differ as reported. That is a fact about the renderings: it says nothing about the official text, which only the portal check above speaks to. A class is published as findings only at 90 % or more. None of the cantonal classes is published as findings; they are unverified candidates or kept apart.

### Numbering consistency (all cantons, one language at a time)

A second check works for every canton, including those with one official language: each act is compared with itself. Do its article numbers, paragraph numbers and list letters run without gaps? For each act version the kernel proves the exact list of jumps in these sequences (`ChLaw/Consistency/Basic.lean`: `jumps`, `check`, `jumps_spec`). **19,898** act versions in **26** cantons were checked. Where the third-party rendering has no structured text, the act is read directly from the canton's official portal: one reader per publication system (`tools/official_reader.py`), with GET requests only, robots.txt respected (including Geneva's 5-second crawl delay), at most 1 request per second per host, and every response cached. **0** cantons cannot be checked. Zurich and Jura publish their consolidated texts only as PDF, and Schwyz's website asks AI crawlers not to fetch it: their structure is read from the layout of the PDFs (`tools/pdf_layout.py`), the official PDFs for Zurich and Jura, LexFind's copies for Schwyz (no request to sz.ch; findings are facts about that copy until confirmed in the official text). The reader was calibrated on 332 acts that also have an official structured text: for 322 it gives the same numbering findings. Acts the other cantons publish only as PDF are read the same way, and acts the rendering lacks or marks repealed while the canton's portal lists them in force from the portal's structured record (Bern and Graubünden, whose portals do not answer this server: from LexFind's copies of the portals' PDFs): **993** acts in 26 cantons. An act without article headings (a decision, an agreement, a tariff) is read by its numbered items ("1.", "2." or "I.", "II."), which stand in for its article numbers (369 acts; a three-model council reading a sample of them blind found the same top-level items in 33 of 40); 186 acts print neither and have nothing to check. Neuchâtel is read from the official pages of rsn.ne.ch (`ne-html`); its status, like Schwyz's, comes from LexFind (`tools/lexfind.py`), which agrees with the official indexes on 18,622 of 18,701 acts in the cantons where both are read. Neuchâtel was first read from the rendering, when rsn.ne.ch did not answer. Comparing the two readings of all 795 acts (`tools/ne_portal.py`, every finding, not a sample), 45 of the rendering's 231 distinct findings show the same jump in the official text and 186 do not (19.5 %, 95 % interval 14.9–25.1 %). The rendering drops grouped repealed articles ("Art. 17 à Art. 18"), articles printed without a period ("Art 40") and an article set in a table (constitution, Art. 3), and reads articles quoted in amending provisions as its own. The official text has 16 jumps the rendering misses. The Neuchâtel theorems state the official sequences.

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

### Text checks: impossible dates and references (one language at a time)

Three more checks read the text of the same 19,898 act versions as the numbering check, from the same sources and caches. Each finding is a fact about the text as rendered by the named source; only a finding confirmed on the canton's official portal (or read from it) is called a fact about the official text. Precision of the reference checks was judged by AI language models (carbon (gemini-4-carbon), grok (grok-4.7), sonnet (claude-sonnet-5-5)), not by lawyers.

**Official status of the citing acts.** benjamin-arfa/swiss-law marks repealed acts only partly (`is_active`, rarely with a date). The official status (in force, or repealed with its date) was read for 26 cantons: for 19 cantons from the LexWork portal's own index of acts with repealed acts shown (one request per canton) and the record of each repealed act (its repeal date); for Geneva and Vaud from the official page already read (status of acts in force only, no dates); for Ticino from the official index of acts in force and its archived copies since 2013 (acts that left the index count as repealed, with a window instead of a date). Of 20,695 acts present in both, the rendering lists 53 as in force that the official source lists as repealed, and 218 as repealed that it lists as in force. 45 of the checked act versions are not in force according to the official source (or were not found in its index); findings in them are kept in a class of their own and never counted with the others.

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

**Check 1: impossible calendar dates.** Every date written with a month name ("31. Juni 2004", "1er mars", "29 febbraio 1900") is read as day, month and year; the kernel decides whether it exists (`ChLaw/Dates/Basic.lean`: `validDate`, Gregorian leap years, specified for all inputs by `validDate_iff`; `invalid_spec`), and for each act version a theorem states the exact list of impossible dates (25,250 theorems, federal acts included). Dates in footnotes and editorial notes, and dates inside the cited title of another act, are separate classes. 185,709 dates were read in the cantonal acts; **2** do not exist, and 2 of 2 are the same in the official text (100.0 %, 95 % interval 34.2–100.0 %; published as findings (each checked on the official portal)). The same check on the federal corpus (1,784 acts in three languages, 436,584 dates) finds 3 impossible dates, reported separately and never added to a cantonal number. Acts with no structured text are read from the text extracted from their PDFs (text-only layer: Jura, Schwyz, most of Zurich and PDF-only acts in 21 cantons; Schwyz from the LexFind copy, as the canton's website asks AI crawlers not to fetch it): 234 acts, 1,526 dates, **0** impossible (234 theorems, `ChLaw/Dates/C/T_*.lean`), kept apart from the numbers above. The date check and both reference checks run on this text; the numbering check needs the structure. A PDF-only act whose PDF prints article headings or numbered items is read from the PDF's layout instead (`tools/pdf_layout.py supplement`, LexFind's copy of the canton's PDF) and joins the numbering check and the reference checks of its canton, marked with its source; the text-only layer keeps the acts with neither.

- **BS 561.121**, § 10 (de, body): "31. Juni" — same in the official text (portal checked).
- **GL IV G/5/10**, Art. 9 (de, body): "31. September" — same in the official text (portal checked).
- **Federal SR 817.023.41**, `disp_u2/para` (de, body): "31. September 2008" — Fedlex XML (official publication).
- **Federal SR 817.023.41**, `disp_u2/para` (fr, body): "31 septembre 2008" — Fedlex XML (official publication).
- **Federal SR 817.023.41**, `disp_u1/para` (it, body): "31 settembre 2008" — Fedlex XML (official publication).

| Canton | Act versions read | Dates read | Impossible dates (kernel-checked) | Same in the official text |
|---|---:|---:|---:|---:|
| AG | 458 | 4,069 | 0 | 0 |
| AI | 418 | 1,391 | 0 | 0 |
| AR | 330 | 1,782 | 0 | 0 |
| BE | 1,361 | 14,491 | 0 | 0 |
| BL | 864 | 5,449 | 0 | 0 |
| BS | 1,067 | 8,937 | 1 | 1 |
| FR | 1,570 | 12,063 | 0 | 0 |
| GE | 842 | 12,130 | 0 | 0 |
| GL | 487 | 1,827 | 1 | 1 |
| GR | 825 | 4,060 | 0 | 0 |
| JU | 834 | 8,870 | 0 | 0 |
| LU | 630 | 5,819 | 0 | 0 |
| NE | 820 | 21,478 | 0 | 0 |
| NW | 400 | 2,142 | 0 | 0 |
| OW | 507 | 6,444 | 0 | 0 |
| SG | 727 | 7,486 | 0 | 0 |
| SH | 432 | 2,154 | 0 | 0 |
| SO | 535 | 5,519 | 0 | 0 |
| SZ | 423 | 10,871 | 0 | 0 |
| TG | 460 | 1,238 | 0 | 0 |
| TI | 622 | 5,993 | 0 | 0 |
| UR | 378 | 1,619 | 0 | 0 |
| VD | 1,989 | 14,705 | 0 | 0 |
| VS | 1,357 | 8,303 | 0 | 0 |
| ZG | 649 | 4,241 | 0 | 0 |
| ZH | 913 | 12,628 | 0 | 0 |

**Check 2: references to federal acts.** Citations such as "Art. 682 Abs. 3 ZGB", "art. 41 al. 1 let. a LAVS", "Bundesgesetz vom 20. Dezember 1946 über die AHV" or "SR 832.10" are found with the federal Tier B grammar and resolved against the whole Fedlex index, repealed acts included (titles, short titles and repeal dates from Fedlex). A name, abbreviation or SR number shared by several federal acts is decided by a date written after it, else by the act in force; one that is also the abbreviation, name or collection number of an act of the citing canton is left unresolved. For each act version the kernel proves the exact list of references whose target act is not in force or outside the corpus, or whose cited provision is absent or a repealed stub in the current federal text (`ChLaw/Refs/Basic.lean`: `refStatus`, `refReport`; `refStatus_eq_spec` for all inputs; the federal index and trees are those of the federal layer). 86,130 references were found, 67,769 resolved (64,294 to a provision or act in force) and 18,361 left unresolved. Age of breakage (snapshot 2026-12-10): 2,043 references (all classes, kept-apart ones included) whose target was repealed on a known date: median age 4,361 days (10th–90th percentile 953–10,205 days); under 1 year 110, 1–5 years 365, 5–10 years 402, 10 years or more 1,166. On the text-only layer (kept apart, not judged by the council): 394 references, 256 to a provision or act in force, 124 unresolved, **0** to a repealed federal act or article or an absent article in an act in force (468 theorems, `ChLaw/Refs/C/T_*.lean`).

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

**Check 3: references to acts of the same canton.** References by collection number ("BSG 661.11", "SG 371.100", "SRL Nr. 2"), by dated title ("Gesetz vom 18. Mai 2011 über ...", resolved by the enactment date and the words of the title) and by abbreviation after an article ("§ 5 EG ZGB") are resolved against the canton's official index; the kernel checks each against that index with the federal link-status function (`linkStatus`, `linkReport`; per canton an index module with `indexOk` proved). 26 cantons were checked; 0 are not checkable (see the table). Geneva, Vaud, Zurich and Jura publish the status of their acts in force only, Neuchâtel no status index, and Schwyz is not crawled: for these six the index is the official status table completed by the acts LexFind lists with no version in force, dated by the end of their last version (`tools/lexfind.py versions CT --inactive`); a reference to a repealed act of these cantons says in its reason that the repeal comes from LexFind. Their enactment dates for references by title come from each act's own heading and from LexFind's version history, and a title reference must name the same kind of act as the target's title ("loi" is not a "décret"). Ticino publishes an official index of its acts in force only. The acts that left it are taken from archived copies of that index (Internet Archive: 46 states since December 2018 and the volume pages of the earlier numbering since July 2013; `tools/ti_history.py`, `results/cantons/ti_history/history.csv`): a reference to one is class target_not_in_force, dated by the window in which it left the index (the window's end counts for "less than a year"). Acts that left before 2013 are not known. Bern's and Graubünden's portals no longer answer this server: their index is the status table of the last run that reached them (the same as the portal index for every canton whose index is still cached). 115,436 references were found, 90,526 resolved (84,098 to an act in force) and 24,910 left unresolved. Age of breakage: 4,102 references (all classes, kept-apart ones included) whose target was repealed on a known date: median age 3,995 days (10th–90th percentile 708–6,552 days); under 1 year 309, 1–5 years 573, 5–10 years 1,000, 10 years or more 2,220. On the text-only layer (kept apart, not judged by the council): 849 references in 234 acts, 615 to an act in force, 155 unresolved, **2** to a repealed act of the canton (468 theorems, `ChLaw/Refs/C/CRT_*.lean`).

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

A class is published as findings only at 90 % or more measured precision and with at least 10 members (the rule of the numbering check); the others are unverified candidates, with the measured figure. Classes are never merged. The tables give the second council round: a first round on earlier rules showed systematic resolver errors (for example the 2019 public-procurement agreement IVöB/AIMP read as its 1994 predecessor in the SR, a bare "ordinanza" read as an act title); the rules were changed, the first round is kept in `council/textrefs/round1/` and every change is in CORRECTIONS.md. A reference in a provision that repeals or amends the cited act, in a footnote or editorial note, or in an act that is not officially in force, is kept apart and never published as a finding. Lists: `results/cantons/dates/findings.csv`, `results/cantons/fedrefs/findings.csv`, `results/cantons/canrefs/findings.csv` (and `refs.csv.gz` with every reference), `results/cantons/status/`.

### Version drift between the two renderings

| Canton | Acts compared in both sources | Primary newer than second reader | Second reader newer | Only in the primary | Only in the second reader |
|---|---:|---:|---:|---:|---:|
| Bern | 636 | 8 | 0 | 2 | 1 |
| Fribourg | 788 | 8 | 31 | 6 | 1 |
| Valais | 662 | 48 | 0 | 2 | 0 |
| Graubünden | 403 | 43 | 27 | 0 | 0 |

The full report, with what was not done, is [`CANTONS.md`](CANTONS.md). The method and the rules of the parsers are in [`docs/CANTONS_SPEC.md`](docs/CANTONS_SPEC.md).
<!-- cantons:end -->

## VLRS

[`vlrs/`](vlrs/README.md) gives the 496 German plain-text references of classes `target_repealed` and `target_missing` in [`results/tierb_refs_de.csv.gz`](results/tierb_refs_de.csv.gz) as rows of [VLRS](https://github.com/checkablelaw/vlrs), a draft standard for dated, checkable references in law. Where Fedlex's German versions give them, a row adds the day the citing provision took its present words (388 rows), the day the cited provision ended (222) and the sha256 of the version of the citing act read (433). That dates 222 of them: 170 broke after the citing text was written, 52 before or on that day. The rows are checkable by schema with [Checkable CLI](https://github.com/checkablelaw/checkable-cli): `check law vlrs`. They claim no conformance level and can reach Level 1 only once VLRS has an annex for Fedlex. Like the rest of this repository, they are not an official publication.

## Credits and licence

- Modelled on lean-dutch-law, and with the method of [lean-us-law](https://github.com/lexifina/lean-us-law) and [lean-canadian-law](https://github.com/richardsondx/lean-canadian-law), which apply the same approach to US and Canadian law. This repository is independent work from the Swiss official sources.
- **Code:** MIT licence, see [`LICENSE`](LICENSE).
- **Data:** Fedlex, the publication platform of the Swiss Federal Chancellery, at [fedlex.admin.ch](https://www.fedlex.admin.ch). The terms of use of the data are not restated here. Check them on Fedlex before reuse.
- **Cantonal data:** the Markdown renderings of [benjamin-arfa/swiss-law](https://github.com/benjamin-arfa/swiss-law) (MIT licence; primary source of the cantonal layer) and [jonashertner/swisslaw-git](https://github.com/jonashertner/swisslaw-git) (CC0 1.0; second reader), both made from the cantons' official collections; the texts of acts themselves are not protected by copyright (Art. 5 URG). Spot checks against the official portals of the cantons (belex.sites.be.ch, bdlf.fr.ch, lex.vs.ch, gr-lex.gr.ch).
- **Canton boundaries:** Swiss Federal Statistical Office (BFS), Kartengeometrien ThemaKart, Set 2026 (asset 36390072), Swiss OGD OPEN-BY (open use, source must be cited).
