# Reproduce from scratch

Everything about the law comes from the Fedlex open data: the list of acts, their consolidations and the Akoma Ntoso XML of each language version. Nothing about the law is typed by hand. Only the conversion and checking code is.

What you need:

- macOS or Linux, with `elan` (the Lean version manager). Lean is pinned in [`lean-toolchain`](lean-toolchain), currently `leanprover/lean4:v4.36.0`. No Mathlib.
- Python 3, standard library only. Every script is run as `python3 -I tools/<script>.py`. Nothing is installed with pip.
- Network access for the two download steps only. All other steps run offline.
- The submodule [`vendor/swiss-law-corpus`](https://github.com/jessems/swiss-law-corpus): `git submodule update --init vendor/swiss-law-corpus` (or clone with `--recurse-submodules`). It is the standalone corpus of Swiss federal and cantonal law (every version, scrapers on a schedule, a git history dated to each law's amendments). The download tools (`tools/fetch.py`, `tools/fedlex_meta.py`, `tools/lexfind.py`) send every request through its client `swisslaw.net`, and `tools/corpus.py` makes its package importable (`swisslaw.corpus.text("ZH", "131.1", "de", on="2015-06-30")` reads a dated text from its `laws` branch). The guard `tools/check_corpus.py` checks the link offline.
- Disk: at least 20 GB free. `tools/run-all.sh` and `tools/build.sh` stop below that. After a full run on the development machine the working tree used about 2 GB: `.cache/` 723 MB, `.lake/` 1.0 GB, `ChLaw/` 243 MB, `results/` 15 MB.
- Memory: the full build peaked at 2.11 GB resident per Lean process with `LEAN_NUM_THREADS=3` (the variable bounds how many jobs Lake runs at once). The peak of the whole build was not measured.

The snapshot date is the single line in [`SNAPSHOT`](SNAPSHOT). It selects which consolidation of each act is in force. Change it only together with a new full run.

## 1. Toolchain

```sh
curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -o /tmp/elan-init.sh
sh /tmp/elan-init.sh -y --default-toolchain none --no-modify-path
export PATH="$HOME/.elan/bin:$PATH"
elan toolchain install "$(cat lean-toolchain)"
```

## 2. Check the kernel and the guards without any download

The kernel and its fixtures need no data:

```sh
lake build ChLaw.Basic ChLaw.Test                  # the kernel and the fixtures in Test.lean
python3 -I tools/check_lean_source.py              # no sorry, native_decide, axioms, escape hatches
```

`ChLaw/Test.lean` proves the expected results on small fixtures and refutes wrong claims. A failing fixture means the kernel is broken. The fixture build was not timed on its own; it is part of every full build (section 6).

## 3. Download

```sh
python3 -I tools/fetch.py index     # SPARQL: consolidations, in chunks of 40 acts -> .cache/index/, data/plan.json
python3 -I tools/fetch.py files     # the XML of each planned act and language -> .cache/xml/
```

`python3 -I tools/fetch.py all` (the default) runs both in that order. `fetch.py` has no option to select acts; it downloads the whole plan, with the three pilot acts first.

Measured on the build day: the index is 45 SPARQL chunks; the files step fetched 5,352 XML files with no errors, from about 20:47 to about 21:40 CET, roughly 55 minutes at the rate limit of 2 requests per second.

Both commands are resumable: run the same command again and it skips what is already cached. Downloads are written to a temporary file and renamed, so an interrupted download is never mistaken for a complete one.

Rate limit and identity: `tools/fetch.py` sends at most two requests per second (at least 0.5 seconds between requests). It backs off on HTTP 429 and 5xx responses, honours a `Retry-After` header, and gives up on a URL after six tries, logging it to `.cache/logs/fetch_errors.log`. It sends only HTTP GET requests, and only to `fedlex.data.admin.ch`. The User-Agent is `lean-swiss-law research client (max 2 req/s)`. It carries no contact address.

Or `sh tools/run-all.sh`, which runs these and every later step in order (section 7 says what it leaves out).

## 4. Parse and generate

```sh
python3 -I tools/parse_akn.py --all        # XML -> .cache/parsed/<actid>/<lang>.json, 4 processes by default
python3 -I tools/generate.py --all         # -> ChLaw/D, ChLaw/C, ChLaw/Index.lean, ChLaw.lean, results/
```

Measured: parsing all acts takes about 15 seconds with the default 4 processes; `generate.py --all` takes about 1 minute.

To work on the three pilot acts only (SR 101, 172.021 and 220), pass `--sr 101 --sr 172.021 --sr 220` to `parse_akn.py`, or use `python3 -I tools/generate.py --pilot` for generation. `--help` lists the other options.

Generation is deterministic. The generated files (`ChLaw/C/`, `ChLaw/D/`, `ChLaw/Index.lean`, `ChLaw.lean`, `results/`) are committed, so after a full run `git status` should show no change to them. Two runs from the same cache must give byte-identical output (SPEC section 6, item 3). To check it yourself, copy `ChLaw/` and `results/` aside after one run, run `generate.py --all` again, and compare the two trees with `diff -r`.

## 5. Tier B: heuristics (not proved)

Tier B is Python pattern matching on the text: figures compared across languages, and plain-text citations. It is never part of the Lean claims. `tools/run-all.sh` runs them after the parse step and before `generate.py --all`, because the generator reads their summaries into `results/counts.json`; to run them by hand:

```sh
python3 -I tools/tierb_figures.py --all                  # results/tierb_figures.csv.gz, results/tierb_figures_summary.json
python3 -I tools/tierb_refs.py --all --lang de           # results/tierb_refs_de.csv.gz, results/tierb_refs_summary.json
python3 -I tools/tierb_refs.py --all --lang fr           # results/tierb_refs_fr.csv.gz (summary merged)
python3 -I tools/tierb_refs.py --all --lang it           # results/tierb_refs_it.csv.gz (summary merged)
```

Measured: the figures step takes about 40 seconds and each reference language about 12 seconds.

## 6. Build and check

```sh
sh tools/build.sh                                  # lake build of every generated module, with the quarantine loop
python3 -I tools/check_lean_source.py              # the forbidden-token and one-line-theorem rules
python3 -I tools/check_keys.py                     # every key is the encoding of its eId
python3 -I tools/check_counts.py                   # counts.json agrees with the proved claims and the CSVs
python3 -I tools/render_readme.py                  # README.md from tools/README.template.md and counts.json
sh tools/mutation_test.sh                          # one flipped fact must make the build fail
```

`lake build` passes only if every `decide +kernel` theorem holds, that is, if every stated list of differences is exactly right. A failing claim is a bug in the generator, not something to edit by hand.

`tools/build.sh` sets `LEAN_NUM_THREADS` to 3 unless you set it yourself. Lake 5 has no `-j` flag. Each round writes `logs/build-<timestamp>-r<n>.log` and prints the elapsed time and the peak memory. If a generated act fails to build, the act is added to `results/quarantine.json`, the generator is rerun without it, and the build is repeated, at most `MAX_ROUNDS` (default 5) times. On the full corpus no act was quarantined.

Measured on the development machine (`logs/`):

| Step | Time | Note |
|---|---|---|
| Full build from scratch | 574 s (about 9.6 min) | `LEAN_NUM_THREADS=3`, peak 2.11 GB per Lean process |
| Incremental rebuilds | 9 s to 311 s | the range over the rebuilds logged in `logs/` |

`tools/mutation_test.sh` copies the build into `.cache/mutation/`, builds one act, flips one `live` field from true to false in a copy of its data module, and requires that build to fail. Its log is in `.cache/mutation/`. It is not part of `run-all.sh`.

## 7. What `tools/run-all.sh` runs, and what it does not

`tools/run-all.sh` runs, in order: `fetch.py index`, `fetch.py files`, `parse_akn.py --all`, `tierb_figures.py --all`, `tierb_refs.py --all --lang de|fr|it`, `generate.py --all`, `build.sh` (after a disk check), `check_lean_source.py`, `check_keys.py`, `check_counts.py`, and `render_readme.py`. Each step logs to `logs/<step>.log`, and the script stops at the first failure.

It does not run:

- the Tier B scripts (section 5). Without them, `generate.py` reads the Tier B summaries already in `results/`, so the Tier B figures are the committed ones and not re-measured from the cache;
- `tools/mutation_test.sh` (section 6);
- the council steps. The council precision samples (`council/precision/tierA_*_sample.json`, `tierb_*_sample.json`) were judged by three language models voting blind, in batches under `council/precision/batches/`, with the prompts in `council/precision/prompt*.md`. Those votes need model calls and cannot be run by a script here. The votes are kept in `council/precision/votes/`.

To re-tally the council votes without running the models again:

```sh
python3 -I tools/council_tally.py                  # writes council/precision/precision.json
python3 -I tools/generate.py --all                 # copies the precision entries into results/counts.json
python3 -I tools/check_counts.py
python3 -I tools/render_readme.py
```

The claims in `ChLaw/` do not depend on the precision figures, so this needs no rebuild. Splits between council seats are settled by the orchestrator in `council/precision/adjudication.json`; the tally reads that file.

## Cache and output layout

| Path | Contents | In git |
|---|---|---|
| `SNAPSHOT` | the snapshot date | yes |
| `data/plan.json` | the planned acts, the chosen consolidation of each, and the skipped acts with their reasons | yes |
| `data/manifest.json` | per generated act: its consolidation, the SHA-256 of its XML in each language, its module and node counts (written by `generate.py`) | yes |
| `.cache/index/` | SPARQL results: `abstracts.csv` (abstracts with an SR number), `abstracts_nosr.csv` (4,728 abstracts without an SR number, used to resolve footnote links to them), `consolidations.csv`, `all_consolidations.csv` | no |
| `.cache/xml/filestore/fedlex.data.admin.ch/` | the downloaded XML, one file per consolidation and language | no |
| `.cache/manifest.jsonl` | one line per download: URL, local path, SHA-256, bytes | no |
| `.cache/logs/fetch_errors.log` | failed requests | no |
| `.cache/parsed/` | parser output, one JSON file per act and language, `summary.json`, and `errors.jsonl` if any file failed | no |
| `.cache/mutation/` | the copy used by the mutation test | no |
| `ChLaw/D/`, `ChLaw/C/`, `ChLaw/Index.lean`, `ChLaw.lean` | generated Lean data and claims (`ChLaw/Basic.lean` and `ChLaw/Test.lean` are hand-written) | yes |
| `results/` | generated CSV and JSON results, `counts.json`, Tier B outputs, `quarantine.json` | yes |
| `council/precision/` | the council samples, prompts, votes, `precision.json` and the adjudication | yes |
| `logs/` | the log of each step and each build round | no |
| `README.md` | rendered from the template and `results/counts.json` | yes |

## Limits of the process

- The query asks for the version in force on the snapshot date, so a later run with the same `SNAPSHOT` should select the same consolidations. This has not been tested yet.
- The XML cache lives only on the machine that downloaded it. No shared copy is set up.
- The Tier B reference tool implements the rules it had when it was measured. The council resolution policy in [`council/precision/policy_decision.md`](council/precision/policy_decision.md) is recorded but not yet implemented, so re-running the Tier B reference step gives the same figures as the council was measured on, not the policy's.
- `tools/fetch.py` has no option to select acts (section 3). Selecting acts is only possible at the parse and generate steps.

## Dashboard

The static dashboard under `site/` is generated from `results/`, `data/`, and `.cache/` using only the Python 3 standard library:

```sh
python3 -I tools/build_site.py
```

The builder cross-checks every computed count against `results/counts.json` (exiting non-zero on any mismatch), extracts three-language XML excerpts for headline findings, copies the result files into `site/data/downloads/`, and writes deterministic, sorted JSON shards under `site/data/`. Two consecutive runs on the same commit produce byte-identical output.

The "From source to finding" section of the Method page reads `site/data/pipeline.json`, which collects the
numbers of each stage (ingest, parse, status, proofs, results) from the committed results and the atlas and
coverage files. Rebuild it last, after `build_site_atlas.py` and `build_site_coverage.py`:

```sh
python3 -I tools/build_site_pipeline.py            # site/data/pipeline.json
python3 -I tools/build_site_pipeline.py --check    # exit 1 if it is out of date
```

To open the dashboard locally (no network requests required):

```sh
python3 -m http.server --directory site 8000
```

Then open `http://127.0.0.1:8000/` in a browser. All paths are relative and routing is hash-based, so the site also works when hosted under a sub-path (such as GitHub Pages `/<repo>/`).


## Cantonal layer (Bern, Fribourg, Valais, Graubünden)

Separate from the federal pipeline; it never changes a federal file (guard: `tools/check_federal_unchanged.py`,
baseline `data/federal_baseline.sha256`). Sources, commits and dates are in `SNAPSHOT_CANTONS`; the interface and the
parser rules in [`docs/CANTONS_SPEC.md`](docs/CANTONS_SPEC.md).

```sh
# 1. sources (shallow clones, GET only; record the commit in SNAPSHOT_CANTONS)
git clone --depth 1 https://github.com/benjamin-arfa/swiss-law .cache/swiss-law-arfa        # primary
git clone --depth 1 https://github.com/jonashertner/swisslaw-git .cache/swisslaw-git        # second reader
# 2. plans and parsers
python3 -I tools/parse_md_arfa.py plan && python3 -I tools/parse_md_arfa.py parse --all --jobs 4
python3 -I tools/canton_plan.py && python3 -I tools/parse_md_canton.py --all --jobs 4
python3 -I tests/test_parse_md_arfa.py && python3 -I tests/test_parse_md_canton.py
# 3. Lean data and theorems, build with quarantine loop (LEAN_NUM_THREADS=3)
python3 -I tools/generate_cantons.py --all
sh tools/build_cantons.sh
# 4. second reader, counts, guards
python3 -I tools/corroborate_cantons.py
python3 -I tools/romansh_report.py
python3 -I tools/second_reader_diffs.py
python3 -I tools/rung2_cantons.py
python3 -I tools/counts_cantons.py
python3 -I tools/check_counts_cantons.py && python3 -I tools/check_keys_cantons.py
python3 -I tools/check_lean_source.py && python3 -I tools/check_federal_unchanged.py
sh tools/mutation_test_cantons.sh
# 5. official portals (network: at most 1 request/s, 200 requests in total, cached in .cache/portal/)
python3 -I tools/pilot_cantons.py
python3 -I tools/portal_recall.py --per-canton 12
python3 -I tools/portal_confirmation.py
# 6. council (votes are written by the three seats from council/cantons/prompt.md), then
python3 -I tools/council_cantons.py tally
python3 -I tools/counts_cantons.py
# 7. canton map, documents, dashboard
python3 -I tools/build_canton_map.py
python3 -I tools/render_readme.py && python3 -I tools/render_cantons.py
python3 -I tools/build_site.py
```

The portal steps read cached records when they exist, so a rerun makes no new requests. Romansh (Graubünden) is
not in the primary source: `tools/romansh_report.py` compares it in the second reader only, in Python, and its output
is a list of unverified candidates, never kernel-checked.

### Numbering consistency (all cantons)

```sh
python3 -I tools/consistency_build.py            # sequences, findings, ChLaw/Consistency/{D,C}
LEAN_NUM_THREADS=3 lake build ChLawConsistency
python3 -I tools/check_consistency.py
python3 -I tools/consistency_precision.py         # official portals, cached in .cache/portal/
python3 -I tools/build_site_consistency.py        # also run by tools/build_site.py
```
# official portals for cantons without a structured rendering (GET only, robots.txt respected, cached)
python3 -I tools/official_reader.py fetch --canton ur ow nw sh ai ti ge vd
python3 -I tools/official_reader.py read --canton ur ow nw sh ai ti ge vd ne
python3 -I tools/consistency_build.py            # rerun to include them

### Zurich, Jura, Schwyz from PDF layout; status of Zurich, Jura, Neuchâtel, Schwyz

Zurich and Jura publish their consolidated texts as PDF only; Schwyz's website asks AI crawlers not
to fetch it. The structure of a PDF is read from its layout (`tools/pdf_layout.py`: type size, bold
type and position of each run from `mutool draw -F stext`; superscript paragraph numbers, article
headings at the column's edge, list items, footnote calls told apart by their position; quoted
amendments and annexes left out). It is calibrated on acts that also have an official structured
text: LexFind's PDF of a sample of 40 acts per canton against the official sequences
(`results/cantons/pdf_layout/calibration.json`).

```sh
# Zurich and Jura: each act's official page (status) and PDF, GET only, max 1 req/s per host
python3 -I tools/act_pages.py fetch ZH JU
python3 -I tools/act_pages.py table ZH JU          # results/cantons/status/{ZH,JU}.csv, results/cantons/pdf/
# LexFind (lexfind.ch, the joint index of the cantonal collections; robots.txt allows everything)
python3 -I tools/lexfind.py index                  # results/cantons/lexfind/<CT>.csv, all 26 cantons
python3 -I tools/lexfind.py pdf SZ --active        # Schwyz's PDFs from LexFind (no request to sz.ch)
python3 -I tools/lexfind.py versions SZ --inactive && python3 -I tools/lexfind.py versions NE --inactive
python3 -I tools/lexfind.py status NE SZ           # results/cantons/status/{NE,SZ}.csv
python3 -I tools/lexfind.py agreement              # LexFind vs the official indexes, per canton
python3 -I tools/cantonal_status.py merge          # rendering flags and summary.json for ZH, JU, NE, SZ
# structure from the PDFs -> .cache/official/sequences/{ZH_de,JU_fr,SZ_de}.json
python3 -I tools/pdf_layout.py read ZH && python3 -I tools/pdf_layout.py read JU && python3 -I tools/pdf_layout.py read SZ
python3 -I tools/pdf_layout.py calibrate --sample <canton -> numbers json>   # needs `lexfind.py pdf <CT> --number ...`
python3 -I tools/consistency_build.py
python3 -I tools/textonly_acts.py
python3 -I tools/cantonal_dates.py only ZH_de JU_fr SZ_de && python3 -I tools/cantonal_dates.py textonly
python3 -I tools/cantonal_fedrefs.py only ZH_de JU_fr SZ_de && python3 -I tools/cantonal_fedrefs.py textonly
```

Schwyz's findings are facts about LexFind's copy of its PDFs until confirmed in the official text.
Neuchâtel's and Schwyz's status comes from LexFind, not from the canton.

PDF-only acts of the other cantons (in the text-only layer because their rendering is text extracted
from a PDF) join the numbering check: LexFind's copy of the canton's PDF (Zurich and Jura: the official PDF)
is read from its layout and added to the canton's module, each act marked with its source
(`/-- CT number [lexfind-pdf] -/`). An act that prints no article headings is read by its numbered items
("1.", "2." or "I.", "II." at the start of a row, at one or two positions across the act; "1. Januar" is a
date), which stand in for its article numbers (`/-- ZH 173.41 [pdf-layout, items] -/`, a jump is an
`item_gap`); a list of items that does not start at 1, jumps over more than two items or jumps more than once
is a table or a page read across and the act is not read (`ziffern_unreadable`). Acts with neither are listed
in `results/cantons/consistency/not_numbered.csv` (reason `no_articles`) and the coverage table shows
"nothing to check" for their numbering. Acts the arfa snapshot lacks or marks repealed while the LexWork
portal lists them in force are read from the portal's structured record (reader `lexwork`, fetched by
`tools/missing_official.py`); when the portal does not answer this server (Bern, Graubünden), from LexFind's
copy of the portal's PDF (`lexfind-pdf`, byte-identical where both were compared). Neuchâtel acts the main
reader's list lacks are read from their rsn.ne.ch page (reader `ne-html`). Only acts the canton's status
table lists in force are added; Geneva's and Vaud's tables list the acts with an official page, so an act
they publish only as PDF is added when LexFind lists it in force and the official catalogue lists it
(`cantonal_status.py pages` then writes its row, source `lexfind`). Bern and
Graubünden do not answer this server: their portal index is the committed status table
(`cantonal_status.portal_index(ct, table_fallback=True)`; for every canton whose index is cached the two are
the same), `cantonal_status.py table` keeps their tables as they are, and the reference check reads the date
of a repealed act from its rendering's heading where the portal record is not cached. The candidates are the
text-only list as it is without any supplement (`textonly_acts.build(main_only=True)`, which also leaves out
the acts listed in the supplement files), so the command gives the same result when run again. The
calibration leaves out sequences that were themselves read from a PDF.

```sh
python3 -I tools/missing_official.py fetch         # acts the snapshot lacks or marks repealed (LexWork: in force)
python3 -I tools/textonly_acts.py
python3 -I tools/lexfind.py pdf <CT> --number ...  # the PDFs of the text-only acts (results/cantons/textonly/acts.csv)
python3 -I tools/pdf_layout.py supplement          # -> .cache/official/sequences/supplement/<CT>_<lang>.json
python3 -I tools/consistency_build.py
python3 -I tools/textonly_acts.py
python3 -I tools/cantonal_status.py pages          # Geneva's and Vaud's tables with the PDF-only acts added
python3 -I tools/cantonal_dates.py all && python3 -I tools/cantonal_fedrefs.py all && python3 -I tools/cantonal_canrefs.py all
```

The items reader (acts without article headings, `units: "ziffern"`) has no official structured text to be
calibrated against. A three-model council reads a fixed-seed sample blind from the PDF text instead: 40 acts
read by their items and 20 acts the reader found nothing in (`council/items/prompt.md`; seats claude-sonnet-5-5,
gemini-4-carbon and gpt-6.3-astra, the last two through the orchestrator; round 1 had grok-4.7-build-fast in
place of astra). Round 1 (`council/items/round1/`)
was judged before the reader's present rules; round 2 draws a new sample (seed 20261218) and leaves out the
acts round 1 judged. The votes need model calls; the tally does not:

```sh
python3 -I tools/council_items.py sample           # after the supplement: council/items/{sample.json,batches/}
sh council/items/run_seat.sh sonnet b01 b02 b03 b04 b05 b06   # carbon and astra via the orchestrator
python3 -I tools/council_items.py tally            # -> council/items/precision.json (site, CANTONS.md)
```

References to acts of the same canton in Geneva, Vaud, Neuchâtel, Zurich, Jura and Schwyz: the index
of targets is the canton's status table completed by the acts LexFind lists with no version in force,
dated by the end of their last version.

```sh
python3 -I tools/lexfind.py versions GE --inactive   # likewise VD, ZH, JU (NE and SZ above)
python3 -I tools/cantonal_canrefs.py only GE_fr VD_fr NE_fr ZH_de JU_fr SZ_de
```

### Text-only layer: dates and references in acts published as PDF (all cantons)

Acts whose benjamin-arfa/swiss-law file is text extracted from a PDF and that no structured or
PDF-layout reader covers (acts with neither article headings nor numbered items, acts whose PDF we do not
hold) are not in the numbering check. The date check and both reference checks read words, not numbering
sequences, and run on that text (`pdf_segments` in `tools/cantonal_text.py` removes page furniture, side
headings and footnote calls, and joins words hyphenated across lines): modules `T_<CT>_<lang>` (dates,
federal references) and `CRT_<CT>_<lang>` (references to the canton's own acts, against the same canton
index as the numbering corpus), results in `results/cantons/textonly/{dates,fedrefs,canrefs}_*`.

```sh
# Zurich acts whose rendering is the ZHLex page only: the official PDF (GET only, max 1 req/s,
# pdftotext -layout; URL, size and SHA-256 in results/cantons/textonly/zh_pdf.csv)
python3 -I tools/zh_pdf.py fetch
python3 -I tools/textonly_acts.py                 # results/cantons/textonly/acts.csv
python3 -I tools/cantonal_dates.py textonly       # ChLaw/Dates/{D,C}/T_<CT>_<lang>.lean, results/cantons/textonly/dates_*
python3 -I tools/cantonal_fedrefs.py textonly     # ChLaw/Refs/{D,C}/T_<CT>_<lang>.lean, results/cantons/textonly/fedrefs_*
python3 -I tools/cantonal_canrefs.py textonly     # ChLaw/Refs/{D,C}/CRT_<CT>_<lang>.lean, results/cantons/textonly/canrefs_*
LEAN_NUM_THREADS=3 lake build ChLawDates
python3 -I tools/check_textchecks.py
python3 -I tools/build_site_coverage.py           # fills the dates cell of those acts on the dashboard
```

### Stale references: cantonal acts in force citing long-repealed federal law

`tools/stale_refs.py` takes the federal reference check's findings (`results/cantons/fedrefs/findings.csv`,
acts of the numbering check) of class `act_repealed` in acts in force, to federal acts repealed at least
ten years before the snapshot, and keeps a federal act when acts of three or more cantons cite it. Every
citing act is looked up on LexFind (in force today, current version since, cited words still in the current
official PDF; cached under `.cache/lexfind/stale/<date>/`). Each reference was then read in context and
given a verdict by hand in `results/cantons/stale/verdicts.csv` (confirmed, shared_agreement, not_an_error,
our_misreading); a candidate without a verdict stops the build.

```sh
python3 -I tools/stale_refs.py clusters   # results/cantons/stale/candidates.csv
python3 -I tools/stale_refs.py verify     # results/cantons/stale/verify.csv (LexFind, 1 request/s)
python3 -I tools/stale_refs.py build      # site/data/stale.json, site/data/downloads/stale_references.csv
```

### Wrong dates in citations

`tools/cited_dates.py` takes every reference of the federal reference check (`results/cantons/fedrefs/refs.csv.gz`)
in an act in force that was resolved to a federal act whose title carries a date, where the citation writes a
date in the name or right after it and that date is not the act's. Federal acts of any status that carry the
written date and share two title words are listed as possible predecessors. Every citing act is looked up on
LexFind (cached under `.cache/lexfind/cited_dates/<date>/`), and each citation was read in context and given a
verdict by hand in `results/cantons/cited_dates/verdicts.csv`: wrong_date (the cantonal text gives the right act
a wrong date), predecessor (it cites the earlier federal act, since repealed), and four verdicts that are
misreadings of the reference reader, not findings about the cantonal text (successor, cantonal_act, unclear,
not_an_error). The reader itself is not changed by this step.

```sh
python3 -I tools/cited_dates.py candidates  # results/cantons/cited_dates/candidates.csv
python3 -I tools/cited_dates.py verify      # results/cantons/cited_dates/verify.csv (LexFind, 1 request/s)
python3 -I tools/cited_dates.py build       # site/data/cited_dates.json, site/data/downloads/cited_dates.csv
```

Schwyz is read from the LexFind copy in benjamin-arfa/swiss-law only: www.sz.ch's robots.txt asks AI
crawlers not to fetch it, and no request is made to it. Findings from a copy are facts about that copy
until confirmed in the official text. `tools/cantonal_dates.py all` runs the text-only layer as well.

Acts the arfa snapshot lacks are read from the official site when it shows them in force:
catalogue-only acts of Jura, Neuchâtel, Geneva and Vaud (listed by the second reader's index, absent
from the snapshot or marked inactive there; Jura: the RSJU page says "Texte en vigueur actuellement";
Vaud: BLV status EN_VIGUEUR; Geneva and Neuchâtel: the page exists), and acts a LexWork canton's
official index lists in force without a snapshot file or with one marked repealed (the portal API; an
act published there as PDF only is read from that PDF; a host that times out is not asked again in the
same run). GET only, at most 1 request per second, Geneva 5 s apart:

    python3 -I tools/missing_official.py fetch   # -> results/cantons/textonly/missing_official.csv
    python3 -I tools/textonly_acts.py && python3 -I tools/cantonal_dates.py textonly

Neuchâtel read from the official portal (rsn.ne.ch answers again; robots.txt allows /DATA/). GET only,
1 request per second, every page cached. The numbering, dates and federal references of NE are redone
alone and merged into the other cantons' results; `ne_portal.py` records how far the earlier rendering
reading agrees with the official one:

    python3 -I tools/official_reader.py fetch --canton ne    # .cache/official/raw/ne/fr/<number>.htm
    python3 -I tools/official_reader.py read --canton ne     # .cache/official/sequences/NE_fr.json
    python3 -I tools/consistency_build.py
    python3 -I tools/cantonal_dates.py only NE_fr
    python3 -I tools/cantonal_fedrefs.py only NE_fr
    python3 -I tools/ne_portal.py                            # results/cantons/consistency/ne_portal.json
    python3 -I tools/build_site_consistency.py && python3 -I tools/build_site_atlas.py

Without the other cantons' raw official pages, `python3 -I tools/sequences_from_lean.py` rebuilds
.cache/official/sequences/ from the committed ChLaw/Consistency/D modules (byte-identical rebuild).

Ticino references to its own acts (check 3), against the official index of acts in force (RLeggi "elenco
atti"; the portal has no list of repealed acts). The official pages are fetched again (GET only, 1 request
per second); the numbering sequences are kept as committed (only TI 212.150 changed on the portal since the
snapshot, and its numbering is not redone). The sequence file rebuilt by `sequences_from_lean.py` lacks most
page URLs: take them from the official index before the merge runs, then redo the Ticino dates, federal and
cantonal references alone and merge them into the other cantons' results:

    python3 -I tools/official_reader.py fetch --canton ti    # .cache/official/raw/ti/it/<number>.html
    python3 -I -c "import sys,json; sys.path.insert(0,'tools'); import official_reader as O; \
      p=O.OFF/'sequences'/'TI_it.json'; d=json.loads(p.read_text()); \
      u={nr: O.TI_ACT.format(num=n) for n, nr, _ in O.ti_index()}; [a.update(page=u[a['number']]) for a in d['acts']]; \
      p.write_text(json.dumps(d, ensure_ascii=False, sort_keys=True) + '\n')"
    python3 -I tools/cantonal_dates.py only TI_it
    python3 -I tools/cantonal_fedrefs.py only TI_it
    python3 -I tools/ti_history.py fetch      # archived copies of the official index -> .cache/official/raw/ti/wayback/
    python3 -I tools/ti_history.py build      # results/cantons/ti_history/{index,history,oldnumbers}.csv, summary.json
    python3 -I tools/cantonal_canrefs.py only TI_it              # ChLaw/Refs/Cantons/IX_TI.lean, ChLaw/Refs/{D,C}/CR_TI_it.lean

The acts that left Ticino's collection come from the Internet Archive's copies of the official index (GET only,
one request every 2 seconds): the "elenco atti" since 2018 (one copy per month and host, dated by its own
"data ultimo Bollettino ufficiale" line) and the volume pages ("libro/id/<n>") of the numbering used before
2019, archived from 2013 to 2017. The archive can change: `snapshots.json` and `volumes.json` in the cache
record the copies used.
