# W6 brief: SEED_ISSUES.md and REPRODUCE.md (Haiku)

Repo: . (branch overnight-v0). Child agent in an unattended build. Nobody answers questions: decide and continue. No subagents. Do NOT commit. No network. Write only SEED_ISSUES.md and REPRODUCE.md (repo root). Never put a number in README.md (you do not touch README.md at all).

Read first: README.md, the working log, CORRECTIONS.md, docs/SPEC.md (sections 0, 1, 6), council/precision/policy_decision.md, council/precision/tally_report.json, results/counts.json, REPRODUCE.md (current draft with TBD placeholders), reference/lean-dutch-law/SEED_ISSUES.md (for the format only).

1. SEED_ISSUES.md: 10-14 ready-to-file issue texts (title, context, acceptance criteria, files to touch), each self-contained and neutral in tone. Must include at least:
   - Prove a general Lean lemma that `merge` on strictly key-sorted lists returns exactly the set difference by key (and the stub/text mismatches on common keys); same for `linkReport`, so the README can drop the "comparison function not proved" caveat.
   - Check `key = enc eid` in the kernel cheaply (e.g. per-module theorem on a compact encoding) instead of only in tools/check_keys.py.
   - Kernel check of parent links at acceptable cost (currently generator-only; `parentsOk` cost ~10x).
   - Implement the council resolution policy (policy_decision.md: Q1 B, Q2 A, Q3 A) in tools/tierb_refs.py and re-measure precision.
   - Tier B figures: number-word normalisation (de/fr/it) — the dominant noise (council: 2/30 real).
   - Generated identifiers (`bull_uN`, `lbl_tab`, label-text eIds): match siblings by position/designation instead of setting them apart.
   - Duplicate eIds (dup_conflict acts): report them as their own markup-defect class.
   - History: run the comparison on every consolidation (out of scope for v0).
   - Report the verified examples to Fedlex? NO — instead: "prepare a neutral, reproducible list of markup differences that a maintainer could check" (no outreach).
   - Treaties (SR 0.x) and English versions as further languages.
   - A second council round with a different sample and seed for the missing class; human (lawyer/linguist) review of a sample.
2. REPRODUCE.md: replace every TBD with measured values from the working log and logs (crawl: 5,352 files, about 55 minutes at 2 requests/s, started 20:47 and finished ~21:40 CET; parse all: about 15 s with 4 processes; generate --all: about 1 minute; full lake build from scratch: 574 s with LEAN_NUM_THREADS=3, peak RSS 2.1 GB per Lean process; incremental rebuilds 10–310 s; Tier B figures ~40 s; Tier B refs ~12 s per language). Keep it accurate to the actual commands in tools/run-all.sh; check each command name exists. Mention `.cache/index/abstracts_nosr.csv` (abstracts without SR number) in the cache layout. Mention the scheduled council steps are not part of run-all.sh (they need model calls) and how to re-tally (`python3 -I tools/council_tally.py`).

Final message: list of files written and a 5-line summary.
