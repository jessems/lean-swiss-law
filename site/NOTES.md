# Dashboard Notes (`site/`)

## Design & Architecture Decisions

1. **Deterministic build & git metadata (`tools/build_site.py`)**
   - Uses Python 3 standard library only (`python3 -I tools/build_site.py`).
   - Every aggregate count shown on the site is computed from `results/*.csv(.gz)` and cross-checked against `results/counts.json`. Any mismatch aborts the build with a non-zero exit code.
   - To guarantee byte-identical output across consecutive runs on the same commit, the build date recorded in `site/data/summary.json` is the git commit date (`git show -s --format=%cs HEAD`) alongside the short commit hash (`git rev-parse --short=12 HEAD`), rather than wall-clock time.

2. **Finding permalink IDs & on-demand sharding**
   - Headline findings in `results/faults_structure.csv.gz` are recorded per ordered language pair (1,804 `missing` + 34 `repealed_live` = 1,838 rows across 919 unique `(actid, class, eid)` provisions in 125 acts).
   - Each unique `(actid, class, eid)` gets a deterministic, ASCII-safe permalink ID `<actid>~<sha256(class + "\0" + eid)[:10]>`. Because the ID starts with `<actid>`, reloading `#/finding/<fid>` fetches only `./data/acts/<actid>.json` without requiring a global finding lookup table.
   - The Findings Explorer shows ordered-pair rows so every count and CSV export matches `results/counts.json` directly (e.g., filtering `class=missing`, `pair=de-fr` yields 366 rows).
   - Initial landing load (`index.html`, `config.json`, `assets/*`, `data/summary.json`, `data/examples.json`) is ~263 KB uncompressed (excluding `corpus_map.json`, which loads asynchronously for the corpus map). `search_index.json` loads lazily on first search focus; `findings_headline.json`, `chapters/sr_*.json`, `kept_apart/sr_*.json`, and `acts/<actid>.json` load on demand and are cached in memory.

3. **Disjoint kept-apart partition**
   - In `results/counts.json`, `classes.missing.total` (46,384) and `classes.repealed_live.total` (187) include body, generated-ID, and duplicate-eId rows. To prevent double-counting in the context chart, `tools/build_site.py` partitions all 46,571 rows of `faults_structure.csv.gz` into strictly disjoint buckets: headline body (1,804 `missing`, 34 `repealed_live`), body `generated_id` excluding `dup_conflict` (18,917), body `dup_conflict` (8,720), and non-body (`annex` 9,712, `transitional_final` 7,210, `amending` 162, `preamble` 12). Total kept-apart rows = 44,733.

4. **XML excerpt extraction**
   - Extracted from `.cache/xml/` for all 919 unique headline provisions (125 acts).
   - `<authorialNote>` elements are stripped from running text; repeal footnotes (or any footnote attached to a repealed stub node) are preserved and displayed in a dedicated callout where relevant.
   - On absent language sides, sibling order from a present language is used to place the explicit **"Not present in this language version"** box at the expected sibling position.
   - Fedlex deep links use `https://www.fedlex.admin.ch/<eli>/<lang>#<anchor>` with `#<anchor>` explicitly labelled as best effort.

5. **Neutrality, privacy, and configuration**
   - All wording describes differences in the published XML between language versions, never "errors in the law".
   - Kernel-checked classes (Tier A) and heuristic unverified candidates (Tier B) are never combined into a single total or chart band. Every precision figure explicitly notes that it was judged by a council of three AI language models voting blind, not by lawyers.
   - `site/config.json` ships with empty `repo_url`, `contact_url`, and `contact_label`. Report/false-positive links are hidden while empty and activate automatically once populated.

6. **Visuals & accessibility**
   - All charts are hand-written SVG/Canvas in vanilla ES modules (`site/assets/charts.js`) with zero dependencies and zero external network requests.
   - Colour-blind-safe palette (Okabe-Ito derived), WCAG AA contrast in both light and dark modes, `prefers-reduced-motion` support, accessible `<desc>` / `aria-label` text alternatives, and a **"Show as table"** toggle on every visual.
   - Full UI translation in EN, DE, FR, IT (`site/assets/i18n.js`); law text always renders in its original language. Theme and UI language persist in `localStorage`.

## Known Gaps

- **Kept-apart Explorer pagination by chapter:** Kept-apart structural differences (44,733 rows) are sharded by SR chapter (`site/data/kept_apart/sr_<1..9>.json`) to keep browser memory low, so filtering kept-apart rows works one SR chapter at a time rather than across all 9 chapters simultaneously.
- **No XML excerpts for kept-apart or Tier B rows:** By design (and size budget), kept-apart and Tier B rows render as compact tables without extracted XML context.
- **Act page table caps:** On acts with very large kept-apart or Tier B tables, the in-page table shows the first 500 kept-apart (or 300 Tier B) rows; the CSV download button on the act page exports all rows without truncation.
- **SR 2-digit sub-chapter labels:** Top-level SR chapters 1–9 have full localized names in EN/DE/FR/IT; 2-digit sub-levels are shown by SR prefix (`SR 31x`, `SR 22x`, etc.) rather than full localized sub-chapter titles.
- **Method page prose localization:** All headings, summaries, citation box, KPIs, charts, and navigation are localized in EN/DE/FR/IT; the detailed technical bullet lists on `#/method` (what was checked / proved / not proved / caveats) and `CORRECTIONS.md` table entries remain in English to stay faithful to the source documents.
- **No human legal review:** None of the headline findings or worked examples have been reviewed by a lawyer or Federal Chancellery linguist.

## How to Run Locally

From the repository root:

```sh
# Optional: rebuild site/data/ from results/, data/, and .cache/
python3 -I tools/build_site.py

# Serve at root
python3 -m http.server --directory site 8000
```

Open `http://127.0.0.1:8000/`.

To test sub-path hosting (as on GitHub Pages project sites, e.g. `/lean-swiss-law/`):

```sh
mkdir -p /tmp/gh-pages-test
ln -sfn "$(pwd)/site" /tmp/gh-pages-test/lean-swiss-law
python3 -m http.server --directory /tmp/gh-pages-test 8000
```

Open `http://127.0.0.1:8000/lean-swiss-law/`.

## How to Deploy (GitHub Pages)

1. `repo_url` and `contact_url` in `site/config.json` enable the repository and "Report a problem" links.
2. Push the branch containing `site/` and `.github/workflows/pages.yml` to the repository's default branch (`main`).
3. In repository settings → **Pages**, set **Source** to **GitHub Actions**.
4. The workflow `.github/workflows/pages.yml` uploads `site/` (including `site/.nojekyll`) using the official GitHub Pages actions (`configure-pages`, `upload-pages-artifact`, `deploy-pages`).
