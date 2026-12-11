# W2 brief: Lean generator and results (tools/generate.py)

Repo: . (branch overnight-v0). You are a child agent in an unattended overnight build. Nobody answers questions: decide, document, continue. Do not start subagents. Do NOT commit.

## Hard rules (apply to you)
- Work only inside the repo folder. No sudo, no network, never push/remote/PR.
- Never edit generated files by hand; fix the generator.
- Lean: core only. No Mathlib, no `sorry`, `admit`, `native_decide`, `axiom`, `unsafe`, `partial`, `opaque`, `implemented_by`, `extern` in any generated file. Every generated theorem is ONE line ending `:= by decide +kernel`.
- Do NOT modify ChLaw/Basic.lean or ChLaw/Test.lean (the orchestrator owns them). If you need a kernel change, describe it in your report.
- Build with `export PATH="$HOME/.elan/bin:$PATH"; LEAN_NUM_THREADS=3 lake build` (Lake has no -j). Stop if free disk < 20 GB. If a Lean process exceeds ~4 GB RSS, use LEAN_NUM_THREADS=2.
- Python 3 stdlib only; run with `python3 -I`. Deterministic: sort everything explicitly; two runs must give byte-identical output.

## Read first
- docs/SPEC.md (all; sections 1-4 are your contract; section 2 is the parser JSON you consume).
- ChLaw/Basic.lean (types and checks: Node, Act, Entry, Link, Diff, cross, linksWith, indexOk, enc) and ChLaw/Test.lean (a hand-written example of exactly the data/theorem shapes you must generate, incl. heap codes).
- reference/lean-dutch-law/tools/generate.py (functions `heap_codes`, `emit_tree`, `lean_str`, `cmd_emit`, `write_results`) for the pattern you are adapting. Do not copy its BWB-specific logic.
- Inputs: .cache/parsed/<actid>/<lang>.json (written by tools/parse_akn.py, may still be in progress: generate only acts with all three languages parsed), data/plan.json (acts, skipped acts), .cache/index/abstracts.csv (all consolidation abstracts: abs, sr, status, eif; status ending `enforcement-status/0` = in force).

## Kernel API (frozen; read ChLaw/Basic.lean and ChLaw/Test.lean, which is the exact template)
- Node literal: `⟨key, "eid", "kind", "des", parent, live, ctx⟩` (ctx Nat: 0 body, 1 preamble, 2 transitional_final, 3 amending, 4 annex; map from the parser's ctx strings).
- Act literal: `⟨"<actid>", "de", <tree>⟩` (the `sr` field holds the actid; all three languages must carry the same string).
- Check module theorems: `theorem cross_ok : cross D.<Mod>.de D.<Mod>.fr D.<Mod>.it = some [six Diffs in order (de,fr),(fr,de),(de,it),(it,de),(fr,it),(it,fr)] := by decide +kernel` with Diff entries `(ctx, "eid")` in src key order; and per language with >= 1 SR link: `theorem links_de : linkReport Index.ix D.<Mod>.links_de = ([(status, "site", "id"), ...], count3) := by decide +kernel` (one theorem per language, no blocks). Link literal `⟨"site", "eli/cc/...", key⟩`.
- ChLaw/Index.lean: `def ixTree : T Entry` (split into <= 256-entry subtree defs), `theorem index_ok : indexOk ixTree = true := by decide +kernel`, `def ix : Index := ⟨ixTree, index_ok⟩`. Entry literal `⟨key, "eli/cc/...", "sr", inForce, inCorpus⟩`.
- Duplicate eIds: keep the first; if a dropped duplicate differs from the kept one in kind, des or live, flag the act `dup_conflict` in acts.csv and keep its faults out of headline counts (counts.json reports them separately).

## Key facts
- Python enc must equal Lean enc: `n = 0; for c in eid: n = n*1114112 + ord(c)`. Nodes of a tree are sorted by enc(eid) ascending (NOT by document order), duplicates dropped (first kept, reported as anomaly).
- Balanced tree: midpoint recursion over the sorted list. Heap code of a node: root = 1; for a path of left/right moves b_0..b_{d-1} (0 = left, 1 = right) from the root, code = sum(b_i << i) + (1 << d). So left child of root = 2, right = 3, right-then-left = 5. `T.at` in Basic.lean is the spec. `parent` = heap code of the parent eId's node in the SAME language tree, 0 if parent is "" or the parent eId is not a node (record that as anomaly).
- Subtrees of <= 256 nodes become separate `def`s (keeps elaboration depth bounded), as in the Dutch emit_tree.
- Lean string literals: escape backslash, double quote, newlines, and any control char (\n, \t, \x..); keep non-ASCII as is.

## Deliverables
1. `tools/generate.py`:
   - `python3 -I tools/generate.py [--sr 101 --sr 220 ...] [--limit N] [--all]` — act selection; `--pilot` = SR 101, 172.021, 220.
   - Emits `ChLaw/D/<Mod>.lean` per act (namespace `ChLaw.D.<Mod>`; defs `de fr it : Act`, `links_de links_fr links_it : List Link`), `ChLaw/C/<Mod>.lean` per act (imports its D module and ChLaw.Index; theorem `cross_ok` and link theorems per SPEC section 1), `ChLaw/Index.lean` (def `ix : T Entry` from all abstracts in abstracts.csv keyed by ELI path `eli/cc/...`; one entry per ELI path; `inForce` = status in force; `inCorpus` = act is in the generated set; theorem `index_ok : indexOk ix = true`), and the root `ChLaw.lean` importing ChLaw.Basic, ChLaw.Test, ChLaw.Index and every C module (sorted). Module name per SPEC section 0. Delete stale D/C modules not in the current selection.
   - Header of each generated file: a comment saying it is generated, by which command, from which consolidation + sha256; `set_option maxRecDepth 100000` and `set_option maxHeartbeats 0`.
   - The expected claim lists are computed in Python with exactly the semantics of Basic.lean (see `merge`, `pairDiffs`, `cross`, `linkReport`).
   - Results per SPEC section 3: results/faults_structure.csv.gz, links.csv.gz, anomalies.csv, acts.csv, skipped.csv, theorems.csv.gz, counts.json (split by ctx; headline = ctx body only; per pair; links per status). Fedlex link per fault: `https://www.fedlex.admin.ch/eli/cc/<...>/<lang>#<eid with / replaced by _>` (best effort; document the format). Gzip with mtime=0 for determinism.
   - Option `--quarantine results/quarantine.json`: acts listed there are not emitted (and reported as quarantined in counts.json).
2. `tools/build.sh`: runs `LEAN_NUM_THREADS=${LEAN_NUM_THREADS:-3} lake build` under `/usr/bin/time -l`, logs to logs/build-<timestamp>.log, prints elapsed time and peak RSS. Then a quarantine loop: if the build fails, parse the failing module names from the log (lines `✖ ... Building ChLaw.C.X` / `error: ChLaw/C/X.lean:...` or D modules), add the act to results/quarantine.json (with the first error line), regenerate without it, rebuild; max 5 rounds. Never abort the whole run on a single bad module.
3. Run on the pilot (`--pilot`) as soon as the pilot JSON exists (check .cache/parsed/eli_cc_1999_404, the VwVG and OR act ids from data/plan.json); build; report build time and peak memory per module (use `lake env lean ChLaw/C/<Mod>.lean` under /usr/bin/time -l for the OR module). Then run twice and diff to show byte-identical output.
4. If parsed JSON for more acts exists, run `--limit 300` (first 300 acts in plan order that are fully parsed), build with tools/build.sh, report time, memory, theorem count, quarantine.

Final report (last message, < 120 lines): files, commands, pilot counts (per pair, missing/repealed, by ctx), build times and peak memory, idempotence result, 300-act result if done, problems and any kernel change you need.
