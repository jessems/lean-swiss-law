You are a single reviewer (council use 4, "final wording"). Read-only: modify no file except the one answer file named below. No subagents, no network.

Read in .:
- README.md (the public description; rendered from tools/README.template.md)
- ChLaw/Basic.lean (all definitions used by the theorems)
- ChLaw/Test.lean (fixtures)
- ChLaw/C/A_eli_cc_11_529_488_529.lean (one generated check module; every act has one like it) and the first 30 lines of ChLaw/Index.lean
- tools/check_keys.py docstring (first 40 lines)

Question: does every claim in README.md that something is "proved", "checked by the kernel", "exact", or otherwise guaranteed by Lean match what the theorem statements and definitions actually establish? List every overclaim (README says more than the theorems give), every underclaim that matters, and every place where a reader could misunderstand what is proved. Ignore style.

Write your answer to council/final_wording/answer__gpt-6-luna.json as exactly one JSON object:
{"seat": "gpt-6-luna", "verdict": "accurate|minor_issues|overclaims", "findings": [{"id": "W1", "severity": "overclaim|underclaim|ambiguity", "readme_quote": "<short quote>", "problem": "<1-2 sentences>", "suggested_wording": "<replacement text>"}]}
At most 10 findings. Then reply with the verdict and the number of findings.
