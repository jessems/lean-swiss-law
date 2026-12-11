# W5 brief: Tier B plain-text references, German first (Python heuristic)

Repo: . (branch overnight-v0). You are a child agent in an unattended overnight build. Nobody answers questions: decide, document, continue. Do not start subagents. Do NOT commit.

## Hard rules
- Work only inside the repo folder. No sudo, no network, never push/remote/PR. Python 3 stdlib only, run with `python3 -I`.
- Models write code; code reads the law: do NOT read the corpus in bulk yourself. Look at a handful of provisions in the pilot acts (SR 101 BV, 172.021 VwVG, 220 OR) and a few others to design the grammar; let the program do the rest.
- Create only new files (listed below). Do not touch ChLaw/, docs/SPEC.md, the working log, other tools.
- Tier B is heuristic and never mixed into Tier A numbers: write only `results/tierb_refs*`.
- Deterministic output, explicit sorting.

## Inputs
- data/plan.json, .cache/manifest.jsonl (downloaded XML per act/lang), .cache/parsed/<actid>/<lang>.json (parser output: nodes with eid, kind, des, parent, live, ctx; title, short). XML: Akoma Ntoso; footnotes are `<authorialNote>` — remove them before reading text. Body text references are plain text (tagged `<ref>` only exist in footnotes).
- tools/parse_akn.py (reuse its helpers by import if convenient: `python3 -I` puts the script dir on sys.path? it does not — use `sys.path.insert(0, tools_dir)` explicitly).

## Warning from the Dutch sister project
Its plain-text reference finder measured 0/40, then 3/40 to 6/40 precision. Most false hits cited another law named earlier in the sentence ("Artikel 5 des Gesetzes X ... und Artikel 7" was resolved to the host). Therefore: a reference is resolved to the host act ONLY when the sentence contains an explicit host marker ("dieses Gesetzes", "dieser Verordnung", "dieses Erlasses", "der Bundesverfassung" inside the BV, "hiervor/hiernach", "vorstehend", or a bare "Absatz 2"/"Buchstabe a" relative reference inside the same article) or when no act name, abbreviation, SR number or "des/der <Noun>gesetzes/-verordnung/-ordnung/Bundesbeschlusses/Abkommens/Übereinkommens/Vertrags" phrase appears anywhere in the sentence before or after the citation. Otherwise: resolve to the named act if the name/abbreviation is found in the corpus index (titles and short forms from parsed JSON, e.g. "OR", "ZGB", "StGB", "BV", "VwVG", "Obligationenrecht", "Zivilgesetzbuch", "Strafgesetzbuch"; genitive forms like "des Strafgesetzbuches"); else `unresolved`. Never guess.

## Task
`tools/tierb_refs.py`:
1. Grammar (German): "Art. 41", "Artikel 41", "Art. 41 Abs. 1", "Art. 41 Abs. 1 Bst. a", "Art. 41 Abs. 1 Ziff. 2", "Art. 41a", "Art. 41bis"/"41<sup>bis</sup>" (text may contain "41bis"), "Art. 41–45", "Art. 41 und 43", "Art. 41, 43 und 45", "Artikel 292 des Strafgesetzbuches", "Art. 5 dieses Gesetzes", "Absatz 2" / "Abs. 2" alone (relative to current article), "Buchstabe a" alone, "Art. 41 OR", "Art. 41 SR 220"? (rare). Map designations to eIds the way the corpus builds them: `art_41`, `art_41_a`, `art_41_bis`, `art_41/para_1`, `art_41/para_1/lbl_a`, `.../lbl_2` for Ziff. Inspect the parsed JSON to confirm eId shapes (e.g. paragraphs may be `art_41/para` when single).
2. For every leaf provision text (own text, footnotes removed) in de, extract references with their span, the citing eId, and resolution: `host` | `named:<actid>` | `unresolved` (+ reason).
3. Check resolved references against the target act's de node set from .cache/parsed: classes `ok`, `target_missing` (no such eId), `target_repealed` (live=false), `target_act_not_in_corpus`. Ranges: check both ends. Report per class counts by ctx of the citing node (ctx body only is headline-eligible; but all of Tier B stays "unverified candidates" until the council measures precision).
4. Outputs: `results/tierb_refs_de.csv.gz` (gzip mtime=0) with actid, sr, citing eid, ctx, span text, parsed target, resolution, reason, class, 200-char excerpt; `results/tierb_refs_summary.json`; `--sample N --seed S` writes `council/precision/tierb_refs_de_sample.json` (N random rows of class target_missing or target_repealed, with excerpt and the target act/eid).
5. Pilot first; print 20 `target_missing` examples and judge from the excerpt whether each is a grammar/resolution error; iterate up to 3 times. Then `--all` (multiprocessing, max 4 processes, < 15 min).
6. Stretch if time remains (< 30 min of work): French ("art. 41, al. 1, let. a", "de la présente loi") and Italian ("art. 41 cpv. 1 lett. a", "della presente legge") in the same tool behind `--lang fr|it`, outputs `results/tierb_refs_<lang>.csv.gz`.

Final report (< 80 lines): file, grammar summary, resolution policy, pilot examples with your judgement, full-run counts and time, known failure modes, open policy questions (e.g. "dieses Gesetzes" inside an annex, colliding short titles, references into treaties).
