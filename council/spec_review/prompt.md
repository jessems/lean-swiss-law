You are one seat of a blind design-review council. Do NOT modify any file in the repository; read only. Do not start subagents.

Read these two files in .:
- docs/SPEC.md (the design spec for a Lean 4 project that encodes Swiss federal law structure as data and proves cross-language fault lists with `decide +kernel`)
- ChLaw/Basic.lean (the hand-written kernel definitions; core Lean 4.36, no Mathlib)

Task: find KERNEL DESIGN FLAWS: places where a theorem `cross D.de D.fr D.it = some [...] := by decide +kernel` (or the link theorems) could be proved while the English claim "this is the exact list of eIds present in one language and absent in another / repealed in one and live in another / links to targets not in force" is false, or where the claim relies on something not checked by the kernel; plus serious performance or scalability risks for ~1,800 acts x 3 languages (~1.6M nodes total, largest act ~25k nodes over 3 languages) on a 16 GB machine. Constraints that are fixed and not flaws: no Mathlib, no native_decide, every theorem one line `:= by decide +kernel`, strings are not compared by the kernel (measured too slow).

Answer ONLY with one JSON object, no prose outside it, schema:
{"seat": "<your model id>", "findings": [{"id": "F1", "severity": "critical|major|minor", "where": "<file:function or spec section>", "flaw": "<one or two sentences>", "fix": "<one or two sentences>"}], "overall": "<one sentence>"}
At most 8 findings, most severe first.
