# W4 brief: Tier B cross-language figures (Python heuristic)

Repo: . (branch overnight-v0). You are a child agent in an unattended overnight build. Nobody answers questions: decide, document, continue. Do not start subagents. Do NOT commit.

## Hard rules
- Work only inside the repo folder. No sudo, no network, never push/remote/PR. Python 3 stdlib only, run with `python3 -I`.
- Models write code; code reads the law: do NOT read the corpus in bulk yourself. Look at a handful of provisions in the pilot acts (SR 101, 172.021, 220) to design rules; let the program do the rest.
- Do not modify any existing file except the ones you create. Do not touch ChLaw/, docs/SPEC.md, the working log.
- Deterministic output: sort explicitly. Tier B is heuristic and never mixed into Tier A numbers: write only to `results/tierb_figures*.{csv.gz,json}`.

## Inputs
- data/plan.json (planned acts: abs, sr, cons, files per lang) and .cache/manifest.jsonl (one JSON per downloaded file: sr, abs, cons, lang, url, path). XML is Akoma Ntoso 3.0 (`<akomaNtoso><act>`), structural elements carry `eId` (e.g. `art_5/para_1/lbl_a`). Footnotes are `<authorialNote>` elements (also inside `<num>` and `<heading>`): REMOVE them before extracting text. Repealed stubs contain only a footnote.
- If present, .cache/parsed/<actid>/<lang>.json (parser output; nodes with eid, kind, ctx, live) — use its `ctx` (body / preamble / transitional_final / amending / annex) when available; otherwise classify ctx as `unknown`.

## Task
Write `tools/tierb_figures.py`: for each act with de, fr and it XML downloaded, align the *leaf provisions* across languages by eId (the deepest elements with an eId that hold text: paragraphs, items/letters, or articles without paragraphs), take each one's own text (without footnotes and without the text of child provisions that have their own eId), extract figures, and report provisions whose figures differ between languages.
- Figures: integers and decimals (handle thousand separators: space, thin/narrow no-break space U+202F/U+00A0, apostrophe ’ ', and dot in Italian/German "1.000" when followed by exactly 3 digits; decimal comma vs point), percentages, amounts (CHF/Fr./franchi/francs + number), dates (DE "1. Januar 2000", FR "1er janvier 2000", IT "1° gennaio 2000"/"1 gennaio 2000" → normalise to ISO), and article/paragraph numbers in cross-references ("Art. 41", "art. 41", "Abs. 2", "al. 2", "cpv. 2", "Bst. a"/"let. a"/"lett. a" → numbers only, letters ignored). Ordinals ("1.", "1er", "1°", "erster/première/primo") are a known source of noise: normalise "1er"/"1°" to 1, and ignore number words entirely.
- Compare the multisets of normalised figures per provision across de/fr/it. Output a row per provision with a difference: actid, sr, eid, ctx, figures_de, figures_fr, figures_it, which language is the odd one out (if two agree), and short text excerpts (max 200 chars each). Classify each row: `odd_one_out` (two languages agree, one differs) vs `all_differ`.
- Outputs: `results/tierb_figures.csv.gz` (gzip mtime=0), `results/tierb_figures_summary.json` (counts: provisions compared, with differences, by class, by ctx, by figure type; acts processed; time). Also a `--sample N --seed S` mode that writes `council/precision/tierb_figures_sample.json` with N random rows (fixed seed) including the three excerpts, for later precision voting.
- Use multiprocessing (max 4 processes). Must run over ~1,800 acts in under 15 minutes.
- Test on the pilot first; print 15 example differences and judge, from the excerpts only, which are noise from your extractor; iterate on the rules at most 3 times to cut obvious noise (e.g. footnote numbers leaking, ordinal days, list numbering). Then run on all downloaded acts.

Final report (< 80 lines): file, rules, pilot examples with your noise judgement, full-run counts and time, known noise sources.
