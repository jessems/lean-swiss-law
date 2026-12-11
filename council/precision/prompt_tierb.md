# Council seat: precision vote on heuristic (Tier B) findings, Swiss federal law (Fedlex)

You are one seat of a three-seat council. Vote blind: do not read anything under council/precision/votes/ except to write your own files; do not read other seats' answers or council/precision/old_rule*/. Modify no other file. No subagents, no network.

Two batches, produced by pattern-matching programs (not by markup):

1. `tierb_figures_b1`: for one provision present in German (de), French (fr) and Italian (it), a program extracted numbers, dates, amounts, percentages and article numbers per language and reported that the multisets differ. You get the extracted figures and the text of each language (footnotes removed). Vote:
   - `real`: the three texts really state different figures (a number, date, amount or cited article differs in substance, or one language states a figure the others omit).
   - `artefact`: the texts state the same figures; the extractor erred (e.g. "fünf" vs "5", "franchi 3" vs "3 Franken", a list numbering, a word vs digit).
   - `legit`: the figures differ only by legitimate phrasing (e.g. "je 0,1" vs "0,1 ... et 0,1"; a range written as a list).
   - `cannot`: not decidable from the excerpts.
2. `tierb_refs_b1`: in a German provision, a program found a plain-text citation (e.g. "Artikel 111 AHVG"), decided which act it cites, and reported that the cited provision is missing (`target_missing`) or is a repealed stub (`target_repealed`) in that act. You get the citing text, the citation span, the act it was resolved to and why, the target eId, the target article's text in the target act (null if absent), and the target act's articles with the same number. Vote:
   - `real`: the citation does cite that act, and the cited provision is indeed missing / repealed there (e.g. a reference left over after a repeal or renumbering).
   - `artefact`: the program misread the citation, resolved it to the wrong act, or the target exists and is in force.
   - `legit`: the citation is correct and intentional although the target is repealed/missing (e.g. a transitional rule that deliberately cites the old law, a citation of the former numbering marked as such).
   - `cannot`: not decidable from the material.

For each batch file `council/precision/batches/<name>.json` you are given, write `council/precision/votes/<name>__<seat>.json` with exactly:
{"seat": "<seat>", "model": "<your model id>", "batch": "<name>", "votes": [{"item": <n>, "vote": "real|artefact|legit|cannot", "why": "<at most 20 words>"}]}
Then reply with one line per file: path and counts per vote.

## Part 3: resolution policy (one answer per seat)

The reference finder must decide which act a plain-text citation refers to. Give your recommended policy for three questions. Write `council/precision/votes/policy__<seat>.json`:
{"seat": "<seat>", "model": "<model id>", "answers": [
 {"q": 1, "choice": "A|B|C", "why": "<at most 30 words>"},
 {"q": 2, "choice": "A|B|C", "why": "..."},
 {"q": 3, "choice": "A|B|C", "why": "..."}]}

Q1. "dieses Gesetzes" / "de la présente loi" / "della presente legge" inside an annex of an act, or inside an amending provision (a provision that changes another act, e.g. "Änderung anderer Erlasse"). A: always the host act. B: host act inside an annex; inside an amending provision, the act being amended. C: leave unresolved in annexes and amending provisions.
Q2. A short title or abbreviation that matches two acts in the corpus (e.g. an old and a new Epidemiengesetz, or an abbreviation reused). A: the act in force at the snapshot whose title matches. B: unresolved unless the text gives a date or SR number that selects one. C: the more recent act.
Q3. A citation of a treaty or EU act (e.g. "Art. 5 des Abkommens", "Art. 3 der Verordnung (EU) 2016/679"). A: resolve to the treaty's SR number (0.x) when the title matches, and check it. B: report as "target outside the corpus" without checking. C: unresolved.
