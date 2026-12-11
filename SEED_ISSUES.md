# Seed issues

Issues to open after v0. Each has a title, labels and a body that can be pasted as is. Numbers are
those in [`results/counts.json`](results/counts.json) at the snapshot of 2026-12-10. Each body states
its own context, so it can be read without the others.

---

## 1. (DONE 2026-12-10, `ChLaw/Correct.lean`) Prove that `merge` and `linkReport` compute the set difference by key

**Labels:** `kernel`, `proof`, `enhancement`

**Context.** The kernel evaluates `cross` (built on one-pass merges of key-sorted lists, `merge` and
`pairDiffs` in `ChLaw/Basic.lean`) and `linkReport` on the data, and the build checks the results.
The README says that these functions compute exactly the set difference by key and the link status,
but that this is argued in prose and tested on fixtures, not proved as a general Lean lemma. The
README's "What is not proved" list carries that caveat.

**Acceptance criteria**

- A general lemma, not a fixture: for any two lists `xs`, `ys` that are strictly increasing in `key`,
  `merge xs ys` returns exactly the nodes of `xs` whose key is absent from `ys` (the `missing` part),
  and the common keys whose `live` flag differs, in the stated direction (the `repealed` part).
- The same for `linkReport`: its status list and its count of status-3 links equal the specification
  of the link statuses, for any sorted index.
- `ChLaw/Basic.lean` compiles with no `sorry`, no `native_decide` and no new axiom (`check_lean_source.py`
  passes), and the lemmas are checked by the kernel or by `lake build`.
- The caveat is removed from the "What is not proved" list of `tools/README.template.md`, and `README.md`
  is regenerated with `python3 -I tools/render_readme.py`. Do not edit `README.md` by hand.
- Build time and peak memory of `lake build` are recorded in the issue before and after.

**Files to touch:** `ChLaw/Basic.lean`, `ChLaw/Test.lean` (if fixtures change), `tools/README.template.md`,
`docs/SPEC.md` (section 1).

---

## 2. Check `key = enc eid` in the kernel, cheaply

**Labels:** `kernel`, `proof`, `performance`

**Context.** The kernel compares keys, not strings. That every key is the encoding of its eId is
currently checked by `tools/check_keys.py` on every generated module, and by the kernel only on the
fixtures (`keysOk`, `entryKeysOk`, `linkKeysOk`). The README lists this as something the kernel does not
check. A strict check in the kernel would close that gap.

**Acceptance criteria**

- For every generated data module, a per-module theorem, `decide +kernel`, states that each `Node`,
  `Entry` and `Link` key equals the encoding of its string. Any compact encoding is acceptable if it is
  injective on eIds (the present encoding is injective because eIds never contain character 0).
- The measured cost is recorded: total build time and peak memory with and without the new theorems, on
  the full corpus. If the cost is more than 20 % of the full build time, the issue states that and proposes
  a cheaper alternative rather than merging the theorems.
- `check_keys.py` stays in place as an independent check; the two must agree on every module.
- The README "Keys" paragraph is updated through `tools/README.template.md` only if the claim changes.

**Files to touch:** `ChLaw/Basic.lean`, `tools/generate.py` (emission of the new theorem),
`tools/check_keys.py`, `tools/check_lean_source.py` (one-line theorem rule), `tools/README.template.md`.

---

## 3. Check parent links in the kernel at an acceptable cost

**Labels:** `kernel`, `performance`

**Context.** Each node records its parent as a heap code. The generator checks every parent link in
Python; the kernel checks them only on the fixtures (`parentsOk` in `ChLaw/Basic.lean`, `parents_de`
and `not_parents_dangling` in `ChLaw/Test.lean`). When the check was part of the per-act well-formedness
test, one act (SR 220) took 47 s and 5.5 GB; without it the same check takes about 5 s and 1.6 GB, so
the parent check was dropped from the kernel's well-formedness test (decision of 21:42 in the working log). The
README says that checking parent links at corpus scale costs about ten times the rest of the proof.

**Acceptance criteria**

- A kernel-checked statement that every parent code of an act resolves to a node of that act (or to the
  act itself), at a cost stated in the issue: time and peak memory on SR 220 and on the full corpus.
- A design that is acceptable: for example one theorem per subtree, or a check of parent codes that runs
  in linear time over the sorted list. A design that costs more than the rest of the act's proof is not
  acceptable and must be reported as such.
- The fixtures keep refuting a dangling parent (`not_parents_dangling`).
- The README paragraph "Parent links" is updated through the template, and the statement in
  `docs/SPEC.md` section 1 is updated.

**Files to touch:** `ChLaw/Basic.lean`, `ChLaw/Test.lean`, `tools/generate.py`, `tools/README.template.md`,
`docs/SPEC.md`.

---

## 4. Implement the council resolution policy for Tier B references and re-measure precision

**Labels:** `tier-b`, `heuristic`, `enhancement`

**Context.** A council of three models voted on the policy questions for plain-text references
(`council/precision/policy_decision.md`). The majority answers are: Q1 (`dieses Gesetzes` in an annex or
amending provision) resolves to the host act inside an annex and to the act being amended inside an
amending provision; Q2 (colliding short titles) resolves to the act in force at the snapshot whose title
matches; Q3 (treaties and EU acts) resolves a treaty to its SR number (0.x) when the title matches, and
checks it. The current `tools/tierb_refs.py` does not implement this. The measured precision of the
current tool is 16 of 30 real (53.3 %, `council/precision/tierb_refs_de_sample.json`).

**Acceptance criteria**

- `tools/tierb_refs.py` implements Q1, Q2 and Q3 as written in `policy_decision.md`. Each rule has a test
  case under `tests/`.
- `python3 -I tools/tierb_refs.py --all --lang de` is re-run, and the counts per class in
  `results/tierb_refs_summary.json` are reported before and after.
- Precision is re-measured on a new sample drawn with a recorded seed, judged blind by the council in the
  same format as the existing samples, and the result is written to `council/precision/`.
- If precision does not reach the threshold in `docs/SPEC.md`, the class stays an unverified candidate.
  The issue does not change the published status by itself.

**Files to touch:** `tools/tierb_refs.py`, `council/precision/`, `tests/`, `docs/SPEC.md` (section 4 if the
class definitions change).

---

## 5. Tier B figures: normalise number words in de, fr and it

**Labels:** `tier-b`, `heuristic`, `bug`

**Context.** `tools/tierb_figures.py` compares the numbers, dates, amounts and percentages of each
provision across the three languages. The largest known source of noise is a number written as a word in
one language and as digits in another (for example "zwei" against "2", "deux" against "2", "due" against
"2"). In the council sample of 30 items, 26 were judged parser artefacts by majority, 2 were real and
2 were legitimate differences (`council/precision/tierb_figures_sample.json`). The figure class is
published as unverified candidates with a precision of 6.7 %.

**Acceptance criteria**

- Number words in de, fr and it (cardinal numbers up to at least twenty, and the words used for fractions
  and "per cent") are normalised to digits before the comparison. The list of words is in a constant and
  covered by tests in `tests/`.
- `python3 -I tools/tierb_figures.py --all` is re-run. The count of provisions with differences before and
  after is reported, with the count of those that differ only by a number word.
- A new sample of 30 items is judged blind by the council, and the precision is reported in `council/precision/`.
- No change is made to the Tier A numbers in `results/counts.json`.

**Files to touch:** `tools/tierb_figures.py`, `tests/`, `council/precision/`.

---

## 6. Match generated identifiers by position or designation instead of setting them apart

**Labels:** `parser`, `generator`, `enhancement`

**Context.** Some eIds are generated by the publishing markup rather than taken from a designation:
counters such as `bull_uN`, the placeholder `lbl_tab`, and labels made from translated words such as
`lbl_5mois` against `lbl_5mesi`. The generator puts the differences on these identifiers, and on their
siblings, into the class `generated_id`, which is kept out of the headline. In `results/counts.json` this
class holds 18,911 body `missing` differences. Before the class existed, a 300-act test showed 22,000 of
24,700 headline faults to be `bull_uN` counters in cantonal constitutions (working log, 21:42). The current
approach avoids those false faults. Its side effect, not yet measured, is that the siblings of such an
identifier are also set apart, and some of them may be real differences.

**Acceptance criteria**

- A rule matches a generated identifier with its counterpart in the other language by position among the
  siblings with the same designation (for example the same paragraph number or the same article), and the
  eIds of matched pairs are compared as the same element.
- A difference that remains after matching is reported as a real `missing` difference, and the class
  `generated_id` shrinks accordingly. The change in each class is recorded in `CORRECTIONS.md` with the old
  and the new value, as the file's header requires.
- A sample of at least 30 items from the new headline, judged blind by the council, shows a precision
  at or above the threshold in `docs/SPEC.md`, or the class is published as unverified candidates.
- The parser golden tests in `tests/test_parse.py` still pass, and new golden cases cover the matching rule.

**Files to touch:** `tools/parse_akn.py`, `tools/generate.py`, `tests/test_parse.py`, `CORRECTIONS.md`,
`docs/SPEC.md` (section 4, fault classes).

---

## 7. Report acts with duplicate eIds as their own markup-defect class

**Labels:** `generator`, `classification`

**Context.** Some acts contain the same eId more than once for different elements. The parser keeps the
first element and drops the others, and records each one as a `duplicate_eid` anomaly. When the dropped
copy disagrees with the kept one (kind, designation, parent, live or context), the act is flagged
`dup_conflict` and its faults are kept out of the headline. In `results/counts.json`, 42 acts are flagged,
with 8,715 body `missing` differences among them. These differences are kept out of the headline, but they
are not reported as a class of their own, so a reader cannot see them as a markup defect separate from the
other kept-apart differences.

**Acceptance criteria**

- `dup_conflict` acts are reported as a separate class, `duplicate_eid`, in `results/faults_structure.csv.gz`
  and `results/counts.json`, with the count of dropped duplicates per act and per language.
- Each duplicate is classified as harmless (the dropped copy agrees with the kept one) or conflicting, and
  the two counts are reported separately.
- A sample of 30 conflicting duplicates is judged blind by the council, and the result is written to
  `council/precision/`.
- The headline counts do not change in this issue.

**Files to touch:** `tools/generate.py`, `tools/parse_akn.py` (anomaly detail), `tools/check_counts.py`,
`results/`, `council/precision/`.

---

## 8. Run the comparison on every consolidation, not only the latest one (history)

**Labels:** `enhancement`, `scope`

**Context.** v0 compares, for each act, the latest consolidation applicable on the snapshot date that has
XML in all three languages. The history of the act is not compared. The index query result
(`.cache/index/all_consolidations.csv`) already lists the consolidations of each act, so part of the data needed is on disk. This is out
of scope for v0 and recorded here so that it is not lost.

**Acceptance criteria**

- A written plan, in `docs/`, that states: which consolidations are compared (for example every
  consolidation with a date of applicability on or before the snapshot), how a consolidation is chosen as
  the reference for "in force", and how many acts and files this adds (measured from the index).
- The output keys each result by consolidation, so that the v0 results are unchanged and can be recovered
  as the subset for the latest consolidation.
- A cost estimate for the download, the parse and the build, from the numbers measured in `REPRODUCE.md`.
- No change to the v0 headline numbers in this issue.

**Files to touch:** `docs/` (new plan), `tools/fetch.py` (index only), `data/plan.json` (format, if extended).

---

## 9. Prepare a neutral, reproducible list of markup differences that a maintainer could check

**Labels:** `documentation`, `review`, `data`

**Context.** The project has verified some examples of differences between the language versions of an act
(`council/precision/examples.json`, and the Examples section of the README). These are checked against the
three XML files by the orchestrating model, not by a lawyer, and nobody outside the project has been asked
to check them. This issue is about making the list easy for a maintainer of the published texts to check,
if they wish to. It does not include any contact with the publisher.

**Acceptance criteria**

- A script writes a file in `results/` that lists the differences in the headline classes with, for each,
  the act's SR number and title, the eId, the element's designation in each language, the context, and a
  link to the provision on Fedlex. The list is sorted and byte-identical on each run.
- The wording of the file is neutral: it states what the three versions contain, and does not characterise
  any difference as an error, a defect or a fault of the legislator. The README's "not a judgement" wording
  applies.
- The file is reproducible from the repository alone, and its checksum is recorded in `results/counts.json`.
- Nothing in this issue sends the list or any message to Fedlex, the Federal Chancellery or any other
  person. Publishing the file in the repository is the only output.

**Files to touch:** `tools/` (new export script), `results/`, `tools/check_counts.py`.

---

## 10. Add the treaties (SR 0.x) and the English versions as further languages

**Labels:** `scope`, `enhancement`

**Context.** The corpus is federal acts in force with an SR number from 1 to 9. International treaties
(SR numbers beginning with zero) are outside it by design, and only German, French and Italian are
compared. Treaties and English versions were named as possible extensions. Neither is in the corpus now.
Adding either changes the corpus, and so the headline numbers. This is a separate scope and is not part of
v0.

**Acceptance criteria**

- For treaties: a written decision on whether they form a separate corpus, with their own counts, and how
  a treaty is matched to the SR number that footnotes cite (`docs/SPEC.md` section 0 gives the current
  corpus rule).
- For English: the ordered language pairs that involve `en`, the availability of an English consolidation
  for each act (measured from the index), and the acts for which all three languages are then available.
- The v0 headline numbers are unchanged, and the new counts are reported as separate classes.

**Files to touch:** `tools/fetch.py`, `tools/parse_akn.py`, `tools/generate.py`, `docs/SPEC.md` (section 0
and section 3), `lakefile.toml` (if new modules are added).

---

## 11. A second council round for the `missing` class, and a human review sample

**Labels:** `precision`, `review`, `help wanted`

**Context.** The `missing` class was judged once: a fixed sample of 60 from the population of 1,849 when it was drawn
(seed 20261210; 1,804 now), with 59 judged real (98.3 %, 95 % interval 91.1–99.7 %, `council/precision/precision.json`).
The sample is a single draw, and the council is three language models. Two things would strengthen the
measure: a different sample with a different seed, and a judgement by a lawyer or a linguist on a sample
of the same class.

**Acceptance criteria**

- A second sample of at least 60 items from the current headline `missing` class, drawn with a new,
  recorded seed, and judged by the council with the same prompt (`council/precision/prompt.md`). The
  result is written to `council/precision/`, and `tools/council_tally.py` tallies it.
- A human sample of 30 items, judged by a lawyer or a linguist who can read at least two of the three
  languages. The reviewer's answers and the instructions they were given are kept in `council/precision/`,
  with the reviewer's name omitted unless the reviewer agrees to it.
- The two results are reported side by side. The class is published as faults only if both meet the
  threshold in `docs/SPEC.md`.

**Files to touch:** `council/precision/`, `tools/council_tally.py`, `tools/generate.py` (precision copy into
`results/counts.json`).

---

## 12. Make `tools/run-all.sh` run the council re-tally (the Tier B steps were added on 2026-12-10)

**Labels:** `ci`, `reproducibility`, `bug`

**Context.** `tools/run-all.sh` runs the whole pipeline from an empty cache to `README.md`. It does not run
`tools/tierb_figures.py` or `tools/tierb_refs.py`. `tools/generate.py` reads the Tier B summaries that are
already in `results/` into `results/counts.json`, so a run of `run-all.sh` leaves the Tier B figures as they
were committed, not re-measured from the cache. `REPRODUCE.md` section 5 describes the manual steps.

**Acceptance criteria**

- `tools/run-all.sh` runs the two Tier B scripts after the parse step and before `generate.py --all`,
  with the same arguments as `REPRODUCE.md` section 5, and stops at the first failure like the other steps.
- A run from an empty `.cache/` reproduces `results/counts.json` byte for byte, or the differences are listed.
- The council re-tally (`council/precision/` through `tools/council_tally.py`) is not run by the script,
  because it needs the votes, but the script checks that `council/precision/precision.json` is present and
  newer than the votes.
- `REPRODUCE.md` section 7 is updated to match.

**Files to touch:** `tools/run-all.sh`, `REPRODUCE.md`.

---

## 13. Known parser limits: combined repeal stubs and containers marked repealed

**Labels:** `parser`, `classification`, `known limit`

**Context.** `docs/SPEC.md` section 5.8 lists three known limits of the repeal rule (`live`). (b) Combined
repeal stubs such as a paragraph text "und 3 …" are read as live, a few dozen in the corpus. (c) A
container that is merely empty (a heading-only level, an empty index letter, an annex placeholder with an
AS footnote) is read as repealed. About 0.6 % of containers have no repeal note; the switch
`CONTAINER_NEEDS_REPEAL_NOTE` exists but is off. (e) An obsolete provision with a non-repeal footnote
("Gegenstandslose UeB.") stays live. The repeal class is a headline class, so these limits matter for it.

**Acceptance criteria**

- For each of (b), (c) and (e): a golden test in `tests/test_parse.py` with a concrete eId, the current
  result, and the expected result.
- A decision, recorded in `CORRECTIONS.md`, on whether `CONTAINER_NEEDS_REPEAL_NOTE` is switched on, with
  the old and new counts of `repealed_live` and of stubs per language.
- A sample of 30 items from the changed population, judged blind by the council, reported in
  `council/precision/`.

**Files to touch:** `tools/parse_akn.py`, `tests/test_parse.py`, `CORRECTIONS.md`, `docs/SPEC.md` (section 5.8).

---

## 14. Cantonal layer: Romansh in the kernel

**Labels:** `cantons`, `data source`

**Context.** The primary cantonal source (benjamin-arfa/swiss-law) has no Romansh, so Graubünden is kernel-checked
in German and Italian only. Romansh is compared only in the second reader (swisslaw-git), in Python
(`tools/romansh_report.py`, `results/cantons/romansh_summary.json`), as unverified candidates of a single rendering.

**Acceptance criteria**
- A Romansh source with a second, independent rendering, or the official portal's structured text (`/api/rm/texts_of_law/<nr>`) read under the portal's rate limit, as the basis of `crossL ["de", "rm", "it"]`.
- Graubünden theorems over three languages; `crossL_three` in `ChLaw/Cantons/Correct.lean` already states what they mean.

**Files to touch:** `tools/parse_md_arfa.py` or a new reader, `tools/generate_cantons.py`, `docs/CANTONS_SPEC.md`.

---

## 15. Cantonal layer: PDF-derived acts

**Labels:** `cantons`, `parser`, `kept apart`

**Context.** Every cantonal difference outside Bern comes from acts whose text the primary source read from a PDF
(`source: LexFind`). These are kept apart. The portals publish these acts as PDF only, so the portal check cannot
reach them by code. Where the second reader read an act from a PDF and the primary has it structured, the PDF-derived
differences are absent from the structured rendering (`results/cantons/second_reader_diffs.json`).

**Acceptance criteria**
- A sample of the PDF-derived differences (`group = act_pdf` in `results/cantons/findings.csv.gz`) read against the official PDF of each language, with the result recorded per item.
- A decision on whether this class should be listed at all.

---

## 16. Cantonal layer: "renderings disagree" list for the two maintainers

**Labels:** `cantons`, `outreach`

**Context.** `results/cantons/corroboration.csv` lists the differences in which the two Markdown renderings
disagree (`second_status = contradicted`), together with the official portal's answer (`results/cantons/portal_confirmation.json`).
These are likely conversion artefacts in one of the two renderings. No outreach was done.

**Acceptance criteria**
- A neutral list per repository, each item with the portal link, the two renderings' lines and the portal's structure.

---

## 17. Cantonal layer: annex articles and remaining parser gaps

**Labels:** `cantons`, `parser`

**Context.** The pilot against the official portal (`results/cantons/pilot_portal_agreement.json`) found annex
articles (`A1-1`, ...) and some item rows that the primary parser does not read. See `docs/CANTONS_SPEC.md` section 6 (known limits) and `CORRECTIONS.md` (cantonal layer).

**Acceptance criteria**
- Golden tests for each gap; the pilot rerun from the cached portal records with the agreement per canton.
