# W7 brief: prove that `merge` computes the set difference by key (core Lean 4.36)

Repo: . (branch overnight-v0). Child agent in an unattended build. Nobody answers questions: decide and continue. No subagents. Do NOT commit. No network.

## Hard rules
- Lean core only (toolchain pinned in lean-toolchain, elan in ~/.elan/bin; `export PATH="$HOME/.elan/bin:$PATH"`). No Mathlib, no `sorry`, `admit`, `native_decide`, `axiom`, `unsafe`, `partial`, `opaque`, `implemented_by`, `extern`. Standard axioms (propext, Classical.choice, Quot.sound) are fine.
- Do NOT modify ChLaw/Basic.lean definitions, ChLaw/Test.lean, anything under ChLaw/D, ChLaw/C, ChLaw/Index.lean, or tools/. Create only ChLaw/Correct.lean (and scratch files under .cache/scratch/).
- Do not run a full `lake build` of the whole project (7,000 modules, 10 minutes). Check your file with `lake env lean ChLaw/Correct.lean` (after `lake build ChLaw.Basic`, which is fast). Keep each Lean process under ~4 GB.
- Time box: stop after about 2.5 hours of work. If the full goal is not reached, deliver whatever is proved (no sorry anywhere) and report precisely what remains.

## Goal
Read ChLaw/Basic.lean (`Node`, `sortedAbove`, `merge`, `sel`, `pairDiffs`, `cross`, `wfList`, `T.toList`, `T.find`, `T.findE`, `indexOk`, `linkStatus`, `linkReport`). All recursive functions there are defined with `List.rec`/`T.rec` directly (noncomputable); you can state "unfolding" lemmas by `rfl`, e.g. `merge [] ys = ...` and `merge (x :: xs) ys = ...`.

Prove in ChLaw/Correct.lean (namespace ChLaw.Correct), in this order of priority:
1. For all `xs ys : List Node` and `lo lo' : Nat` with `sortedAbove xs lo = true` and `sortedAbove ys lo' = true`:
   - `sel 0 (merge xs ys) = (xs.filter (fun x => !(ys.any (fun y => y.key == x.key)))).map (fun x => (x.ctx, x.eid))`
   - `sel 1 (merge xs ys) = (ys.filter (fun y => !(xs.any (fun x => x.key == y.key)))).map (fun y => (y.ctx, y.eid))`
   - `sel 2 (merge xs ys) = (xs.filter (fun x => !x.live && ys.any (fun y => y.key == x.key && y.live))).map (fun x => (x.ctx, x.eid))`
   - `sel 3 (merge xs ys) = (ys.filter (fun y => !y.live && xs.any (fun x => x.key == y.key && x.live))).map (fun y => (y.ctx, y.eid))`
   (Adjust the exact phrasing of the spec if needed, but it must be a plain specification that does not mention `merge`, and the hypotheses must be only sortedness.) Hint: strengthen the induction to arbitrary lower bounds; strict sortedness gives that a key below the head of the other list cannot occur later in it.
2. A corollary for `cross`: if `cross de fr it = some ds` then `ds` equals the list of six `Diff`s whose fields are the specifications above applied to `de.nodes.toList`, `fr.nodes.toList`, `it.nodes.toList`, in the order (de,fr),(fr,de),(de,it),(it,de),(fr,it),(it,fr). Then any generated theorem `cross_ok : cross D.de D.fr D.it = some L` combined with this corollary gives that `L` is exactly the spec.
3. Stretch: for `T.findE` on an index with `indexOk ix = true`: `(ix.findE k).isSome = true ↔ ∃ e ∈ ix.toList, e.key = k` (needs a BST invariant from in-order sortedness), and the matching spec for `linkReport`.

Add `import ChLaw.Correct` to ChLaw.lean? NO — do not edit ChLaw.lean (it is generated). Instead report the line to add; the orchestrator will wire it into the generator.

Write a module docstring at the top of ChLaw/Correct.lean explaining in plain English what is proved. Final message (< 60 lines): what is proved (exact theorem names and statements), what is not, time to check the file, any issue.
