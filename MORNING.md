# MORNING.md — lean-swiss-law, overnight run of 10/11 Dec 2026

Branch `overnight-v0`, local commits only (nothing pushed). Snapshot date 2026-12-10 (file `SNAPSHOT`).
All numbers below are from `results/counts.json` and the logs; README.md is rendered from counts.json.

## What built, what did not

Built and checked:
- **Crawl**: 1,785 federal acts in force with SR 1–9 (treaties excluded); 1,784 had a consolidation with XML in de, fr and it; 5,352 files downloaded, 0 errors, rate limit 2 req/s, only GETs to fedlex.data.admin.ch.
- **Lean (Tier A)**: 1,761 acts as Lean data (1,223,353 nodes over three languages), 7,003 theorems, all `by decide +kernel`, `lake build` green, **0 quarantined**. 24 acts skipped: 23 whose XML has no structural element with an eId at all (short acts), 1 without XML in all three languages.
- **Correctness lemmas** (`ChLaw/Correct.lean`, hand-written, in the default build): it is proved, for all inputs, that the comparison `cross` returns exactly the plain set difference by key (and the stub/text mismatches) on the three trees, and that `linkReport` matches a plain `find?` specification on the checked index. So each generated theorem gives an exact list, not just a program's output.
- **Guards**: no `sorry`/`native_decide`/axioms of our own (theorems use only `propext`, `Classical.choice`, `Quot.sound`); every key re-checked against its eId; counts.json recomputed from the theorem claims; mutation test (flip one `live` in a data module) makes the build fail — PASS.
- **Determinism**: two generator runs byte-identical; `tools/run-all.sh` runs end to end from the cache (2.5 min plus build).
- **Tier B (heuristic, Python only)**: cross-language figures and plain-text references (de, fr, it). Both are published as *unverified candidates* (low measured precision, see below).
- Docs: README.md (rendered), REPRODUCE.md, CORRECTIONS.md, SEED_ISSUES.md (13 issues), LICENSE (MIT, credits), docs/SPEC.md, council/ (every prompt, raw vote and model id).

Not done:
- The council's resolution policy for plain-text references (Q1 B, Q2 A, Q3 A; `council/precision/policy_decision.md`) is recorded but **not implemented** in `tools/tierb_refs.py`.
- Number-word normalisation for Tier B figures (their main noise) — not done.
- The kernel does not check `key = enc(eId)` or parent links at corpus scale (a script and the generator do; the kernel does on fixtures). Measured cost reasons in README.
- No human (lawyer or linguist) review. No history, treaties, cantons (out of scope).

## Rung reached

**Rung 4 of 4**: pilot gate (all pilot faults read against the XML), 300-act gate, full corpus Tier A (green, 0 quarantine), Tier B figures and references written and measured.

## Counts per class, with measured precision

Headline = body provisions, excluding acts with conflicting duplicate eIds and generated identifiers.

| Class (Tier A, kernel-checked lists) | Count | Council precision | Published as |
|---|---:|---|---|
| `missing`: eId in one language, absent in another (per ordered pair) | 1,804 | round 1: 59/60, round 2 (fresh sample): 59/60 → 98.3 % each (Wilson 95 %: 91.1–99.7 %) | faults |
| `repealed_live`: empty stub in one language, text in another | 34 | whole population judged: 34/34 | faults |
| kept apart: same classes in preamble / transitional & final / amending / annex (all contexts incl. body) | 46,384 / 187 | not measured | never headline |
| kept apart: generated identifiers (`bull_uN`, `lbl_tab`, label-text eIds) and neighbours, body | 18,911 | not measured | never headline |
| kept apart: body differences in 42 acts with conflicting duplicate eIds | 8,715 | not measured | never headline |
| footnote links to SR acts: target not in Fedlex index / not in force / in force outside corpus / in corpus | 0 / 1,349 / 6,085 / 45,744 | counts, not errors | counts |

| Class (Tier B, heuristic) | Count | Council precision | Published as |
|---|---:|---|---|
| figures differ across languages (provisions) | 8,672 of 293,385 | 2/30 real (6.7 %, 95 %: 1.8–21.3 %) | unverified candidates |
| German plain-text reference to a missing/repealed provision (body) | 332 | 16/30 real (53.3 %, 95 %: 36.1–69.8 %) | unverified candidates |

"Precision" = share of items a three-model council (Claude Sonnet 5.5, Gemini 4 Carbon, Grok 4.7 Fast, blind, majority) judged a genuine difference in the published markup. Models, not lawyers. Important caveat: the `missing` and stub rules were changed several times after council rounds exposed artefacts (all in CORRECTIONS.md; old rounds kept in `council/precision/old_rule*/`). In one round two seats voted "real" on four items that the third seat correctly called artefacts — the majority can be wrong, so treat the precision figures as a model-judged estimate.

## Five findings (each checked by me against the three XML files; not checked by a lawyer)

1. **OR (SR 220) Art. 644 para. 2** — DE and FR have paragraph 2; the Italian XML puts the same sentence in a heading-level container (`lvl_2`) outside the article. Confirmed. https://www.fedlex.admin.ch/eli/cc/27/317_321_377/it#art_644
2. **VPGA (SR 142.316) Art. 25 para. 2** — DE/FR: let. b repealed, let. d in force. IT: let. d repealed (footnote "Abrogata … 19 ago. 2020"), let. b in force with text. The repeal looks attached to the wrong letter in one version. Confirmed. https://www.fedlex.admin.ch/eli/cc/2017/687/it#art_25
3. **GeomV (SR 211.432.261) Art. 4 para. 2** — DE/IT have paragraph 2 with letters a–d; the French XML nests it inside paragraph 1 behind a `[tab]` placeholder, and its letters reuse the eIds of paragraph 1's letters. Confirmed. https://www.fedlex.admin.ch/eli/cc/2008/387/fr#art_4
4. **PatGG (SR 173.41) Art. 35** — the German second paragraph is numbered "22" (eId `art_35/para_22`); FR/IT have paragraph 2. Confirmed. https://www.fedlex.admin.ch/eli/cc/2010/72/de#art_35
5. **AHVV (SR 831.101) Art. 214 para. 1** (Tier B) — cites "Artikel 111 AHVG"; AHVG Art. 111 is a repealed stub (footnote: repealed by AHV 21). Confirmed against both XML files; whether the reference is still meaningful is a legal question. https://www.fedlex.admin.ch/eli/cc/63/1185_1183_1185/de#art_214

Also confirmed in the pilot: OR Art. 1033 (DE two paragraphs, FR/IT one) and VwVG Art. 3 lit. e^bis (IT has a `[tab]` placeholder instead of the label). The `#…` anchors in the links are best effort; the act part of each link is correct.

## Quarantine

None (`results/quarantine.json` is empty). The quarantine loop was tested on a scratch copy with an injected wrong claim: it isolated the act and the next round was green.

## Providers and escalations

- All providers were available all night; no rate limits hit. One Grok council call was cancelled by me because its sample was superseded by a rule fix (wasted, not a provider problem).
- Escalations (Claude Fable 5.2, Gemini 4 Neon as escalation): **none used**. Gemini 4 Neon was used once, as the brief specifies, for the spec review.
- Council calls: spec review (Gemini 4 Neon, gpt-6-luna), precision (Sonnet, Carbon, Grok; Tier A in several rounds, Tier B once), resolution policy (same three seats, once), final wording (gpt-6-luna: one minor overclaim, fixed).

## Build time and memory (Apple M1, 16 GB, `LEAN_NUM_THREADS=3`)

- Clean `lake build` of everything: **628 s**; largest single Lean process **2.11 GB**; all Lean processes together peaked at **2.6 GB** (sampled every 5 s).
- Incremental rebuilds after data changes: 6–310 s. Kernel design note: checking parent links in the kernel cost ~10× (SR 220: 47 s / 5.5 GB with, 5.5 s / 1.6 GB without), so it is done by the generator instead.
- Disk: ~2 GB used in the working tree; ~300 GB free throughout.

## Next three steps

1. Have a person (lawyer or Swiss-law linguist) review a sample of the 1,804 + 34 headline items and the five findings above, and decide which are worth reporting to the Fedlex maintainers (a neutral list is SEED_ISSUES #9; no outreach was done).
2. Make Tier B usable: implement the council's reference-resolution policy and number-word normalisation, then re-measure (SEED_ISSUES #4, #5).
3. Shrink the trust base: check `key = enc(eId)` and parent links in the kernel at acceptable cost, and match generated identifiers (18,911 kept-apart differences) by position instead of setting them apart (SEED_ISSUES #2, #3, #6).
