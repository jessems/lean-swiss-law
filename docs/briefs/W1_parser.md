# W1 brief: Akoma Ntoso parser (tools/parse_akn.py) with golden tests

Repo: . (git branch overnight-v0). You are a child agent in an unattended overnight build. Nobody answers questions: decide, document your decision in your final report, continue. Do not start subagents.

## Hard rules (apply to you)
- Work only inside the repo folder. No sudo. Never push, never create a remote, never open a PR or issue. Do NOT commit (the orchestrator commits).
- No network access at all (the XML is already cached). Never edit generated files by hand.
- Python 3 standard library only (xml.etree.ElementTree / iterparse is fine). Run Python on cached XML with `python3 -I`.
- Models write code; code reads the law: do not read the corpus in bulk yourself. Inspect only the three pilot acts (and at most a handful of small other files) to design the rules.
- Deterministic output: sort explicitly; two runs give byte-identical files.

## Read first
- docs/SPEC.md, sections 0, 2, 5, 6 (item 7). Section 2 is the JSON output schema you must produce. Section 5 is yours to fill in.
- data/plan.json (list of planned acts: abs, sr, cons, files per language) and .cache/manifest.jsonl (one JSON line per downloaded file: sr, abs, cons, lang, url, path, sha256). Files under .cache/xml/.
- Pilot acts: SR 101 (BV, abs eli/cc/1999/404), SR 172.021 (VwVG), SR 220 (OR). Their de/fr/it XML is in the manifest.

## Facts (verified on the data, trust the data over this list)
- AKN 3.0, `<akomaNtoso><act>`. Structural elements carry `eId`, e.g. `art_190`, `art_191/para_1`, `art_5/para_1/lbl_a`, `art_3/para/lbl_d_bis`, `art_71_a_71_d` (range). VwVG de element counts with eId: paragraph 207, level 118, item 101, article 93, listIntroduction 27, chapter 5, TLC*, proviso 2.
- All `<ref>` sit inside `<authorialNote>` (footnotes). SR links carry attributes like `fedlex:rs-uri=".../eli/cc/2003/510"` and `fedlex:rs="171.10"` (namespaced attribute; check the actual namespace URI in the files) or an href to eli/cc/…; AS refs go to eli/oc/…, BBl refs to eli/fga/….
- Footnotes also sit inside `<num>` and `<heading>`: remove authorialNote before reading a designation.
- Repealed provisions survive as stubs whose only content is a footnote ("Aufgehoben durch …", "Abrogé par …", "Abrogato da …"), sometimes with "…" as text.
- Candidate cross-language differences in VwVG (unconfirmed): in IT, Art. 3 has `lbl_tab` where DE/FR have lit. e^bis; FR has "Art. 71a et 71d" where DE has a range; Art. 73 footnote history differs. Your golden tests should reproduce these or explain them (e.g. a parser artefact).

## Deliverables
1. `tools/parse_akn.py`:
   - `python3 -I tools/parse_akn.py [--sr 101 --sr 220 ...] [--all] [--limit N] [--jobs 4]` reads data/plan.json + .cache/manifest.jsonl, parses each planned act's de/fr/it file present in the manifest, writes `.cache/parsed/<actid>/<lang>.json` exactly per SPEC section 2 (actid = abstract ELI path from `eli/` on, `/`→`_`, e.g. `eli_cc_1999_404`). Skip acts whose three files are not all downloaded yet (print count). Idempotent: skip when output is newer than both input and parser script. Use multiprocessing for --all (max 4 processes). Memory-light.
   - A node allowlist constant, the ctx rules, the repeal (`live=false`) rule, as precise code with docstrings.
   - Also writes `.cache/parsed/summary.json`: per act-lang counts of nodes per kind, repealed, links, anomalies.
   - Robust: a file that fails to parse is logged to `.cache/parsed/errors.jsonl` and skipped; never crash the whole run.
2. `tests/test_parse.py` (plain `python3 -I -m unittest` style, or a script with asserts): golden tests on the pilot acts per SPEC 6.7. Include exact expected node counts per kind per language for the three pilot acts (computed once, then reviewed by you for plausibility against the XML — e.g. compare article counts with the numbers of `<article` elements), designations of a few known articles, at least one repealed stub per language with live=false, no footnote text in any `des`, ctx classification of the BV transitional provisions (Art. 196/197 "Übergangsbestimmungen") and OR final/transitional provisions.
3. Fill in docs/SPEC.md section 5 ("Parser rules appendix") with the exact rules you implemented (element allowlist, ctx rules, repeal rule, link extraction, anomaly types). Edit only section 5.
4. Run the parser on the three pilot acts and on all acts currently downloaded (`--all`), report timing.
5. Pilot cross-language preview: a small script `tools/pilot_diff.py` that, for the pilot acts, prints per ordered language pair the eIds missing and repealed-vs-live (same semantics as SPEC section 1 `cross`), with des and ctx. Run it and include its output (truncated to ~80 lines) in your final report, together with your own assessment of which listed differences look like parser artefacts vs real differences in the markup, after checking each pattern against the XML.

Final report (your last message): files written, rules chosen (short), test results, timing, pilot diff output and your artefact assessment, open problems. Keep it under 150 lines.
