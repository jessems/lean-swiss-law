# Council use 2: resolution policy for plain-text references (Tier B)

Seats: claude-sonnet-5-5 (`sonnet`), gemini-4-carbon (`carbon`), grok-4.7-build-fast (`grok`); blind, prompt in
`prompt_tierb.md` part 3, answers in `votes/policy__<seat>.json`.

| Question | sonnet | carbon | grok | Majority |
|---|---|---|---|---|
| Q1 "dieses Gesetzes" in an annex / amending provision | B | B | B | **B**: host act inside an annex; inside an amending provision, the act being amended |
| Q2 colliding short titles | A | A | B | **A**: the act in force at the snapshot whose title matches |
| Q3 citations of treaties / EU acts | A | A | A | **A**: resolve a treaty to its SR number (0.x) when the title matches, and check it |

Status (orchestrator, 2026-12-10 23:20): adopted as the policy, **not yet implemented** in
`tools/tierb_refs.py`. The current tool resolves "dieses Gesetzes" in annexes/amending provisions only
when attached (close to B for annexes, not for amending provisions), resolves colliding short titles only
when a date selects one (policy B, not A), and never resolves treaties (policy B/C, not A). The measured
Tier B reference precision (16/30 real) is for the current tool. Implementing the policy is a next step.
