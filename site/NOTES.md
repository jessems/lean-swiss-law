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
   - Initial landing load (`index.html`, `favicon.svg`, `config.json`, `assets/*`, `data/summary.json`, `data/examples.json`) is ~278 KB uncompressed (excluding `corpus_map.json`, which loads asynchronously for the corpus map, and `language_map.json`, which lazy-loads via `IntersectionObserver` when scrolled near "Why three languages matter"). `search_index.json` loads lazily on first search focus; `findings_headline.json`, `chapters/sr_*.json`, `kept_apart/sr_*.json`, and `acts/<actid>.json` load on demand and are cached in memory.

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

7. **Swiss language regions map (`site/data/language_map.json`, `tools/build_map.py`)**
   - Illustrates Switzerland's four language regions inside the landing page's *"Why three languages matter"* section only — never findings by region, because federal law applies identically everywhere in Switzerland.
   - Built deterministically with Python 3 standard library only (`python3 -I tools/build_map.py`) using topology-preserving Douglas-Peucker simplification (450 m tolerance on language regions, 400 m on major lakes) so shared borders match cleanly and the committed JSON stays compact (~22.3 KB, well below 150 KB). Raw downloads are cached under `.cache/map/` and never committed.
   - **Geodata source:**
     - Dataset: *Kartengeometrien ThemaKart – Set 2026* (`mb-x-00.07.01.01-26`, BFS asset ID `36390072`), layers `K4sprg20220501gf_ch2007Poly` (language regions *Sprachgebiete*) and `k4seenyyyymmdd11_ch2007Poly` (major lakes).
     - Publisher: Swiss Federal Statistical Office (BFS / OFS).
     - Reference year: Set 2026 (language regions delineation: 2020 revision, state 2022-05-01).
     - Source URL: `https://www.bfs.admin.ch/asset/de/36390072` (master archive: `https://dam-api.bfs.admin.ch/hub/api/dam/assets/36390072/master`).
     - Licence: Swiss OGD `OPEN-BY` (*Open use – Must provide the source* / *Freie Nutzung – Quellenangabe ist Pflicht*).
     - Download date: `2026-12-11`.
   - **Population shares by language region (accessible table view):**
     - Dataset: *Permanent resident population by language area, citizenship (category), sex and age* (`DF_STATPOP_REGLING_PERM`, `36734372@bundesamt-fur-statistik-bfs`).
     - Publisher: Swiss Federal Statistical Office (BFS / OFS), STATPOP.
     - Reference year: 2025 definitive (9,127,125 total permanent residents: German 6,456,604 / 70.7%, French 2,274,155 / 24.9%, Italian 375,493 / 4.1%, Romansh 20,873 / 0.2%).
     - Source URL: `https://www.bfs.admin.ch/asset/en/DF_STATPOP_REGLING_PERM` (SDMX CSV: `https://disseminate.stats.swiss/rest/data/CH1.STATPOP,DF_STATPOP_REGLING_PERM,1.0.0/._T._T._T.A?startPeriod=2025&endPeriod=2025&dimensionAtObservation=AllDimensions`).
     - Licence: Swiss OGD `terms_by` (`https://opendata.swiss/terms-of-use#terms_by`, *Open use – Must provide the source*).
     - Download date: `2026-12-11`.
   - **Official legal sources cited for the map caption:**
     - Federal Constitution of the Swiss Confederation (SR 101, `https://www.fedlex.admin.ch/eli/cc/1999/404/en`): Art. 4 (German, French, Italian, and Romansh are the four national languages) and Art. 70 para. 1 (German, French, and Italian are the official languages of the Confederation; Romansh is also an official language when communicating with Romansh speakers).
     - Federal Act on the Compilations of Federal Legislation and the Federal Gazette (Publications Act, PublG, SR 170.512, `https://www.fedlex.admin.ch/eli/cc/2004/745/en`): Art. 14 para. 1 (simultaneous publication in German, French, and Italian, with all three versions of enactments equally binding) and Art. 14 para. 5 (publication in Romansh governed by Art. 11 Languages Act).
     - Federal Act on the National Languages and Understanding between the Linguistic Communities (Languages Act, SpG, SR 441.1, `https://www.fedlex.admin.ch/eli/cc/2009/821/en`): Art. 11 (texts of particular importance designated by the Federal Chancellery, plus federal vote and election documentation, are also published in Romansh).

8. **Authority pages (`tools/fetch_authorities.py`, `data/authorities.json`, `site/data/authorities/`, `site/data/reports.json`)**
   - **Data provenance & offline build:** `tools/fetch_authorities.py` (Python 3 standard library, GET only, User-Agent `lean-swiss-law research client (max 2 req/s)`, cached under `.cache/authorities/`) queries the Fedlex SPARQL endpoint (`https://fedlex.data.admin.ch/sparqlendpoint`) in chunks for every in-force SR 1–9 act's `jolux:basicAct` → `jolux:responsibilityOf` (`https://fedlex.data.admin.ch/vocabulary/legal-institution/<id>`) and writes the deterministic, sorted file `data/authorities.json`. `tools/build_site.py` reads `data/authorities.json` offline (zero network access at site build time) and emits lazy-loaded JSON shards under `site/data/authorities/`.
   - **Fedlex vocabulary fields used (no invented mappings):** Beyond `skos:prefLabel` (`de`/`fr`/`it`/`en`/`rm`), the Fedlex `legal-institution` vocabulary provides `skos:altLabel` (multilingual abbreviations), `skos:broader` (parent department/unit), `owl:deprecated` and `euvoc:status` (`CURRENT`/`DEPRECATED`), `euvoc:startDate` / `euvoc:endDate`, `skos:historyNote`, and `dct:replaces` (only 2 triples in the vocabulary; e.g. `17` → `3504` → `275`). Contact/address triples (`jolux:address`) are intentionally omitted; authority pages link solely to the Fedlex vocabulary entry.
   - **Coverage & invariants:** Of the 1,785 in-force SR 1–9 acts in `data/plan.json`, 1,350 have a responsible institution recorded (104 distinct institutions). Among the 1,761 checked acts, 1,334 have a recorded office (103 distinct institutions, 31 marked deprecated/former) and 427 have none (`#/authority/none`, covering 44 acts with headline findings and 283 distinct provisions). `tools/build_site.py` asserts `acts_with_institution + acts_without_institution == acts_checked` and verifies that every headline finding appears on each shard of its act's institutions or on `none.json` (and that `federal-chancellery-publication.json` covers all 919 distinct headline provisions).
   - **SR 311.0 (Swiss Criminal Code, `eli_cc_54_757_781_799`):** Verified via Fedlex SPARQL that neither its `basicAct` (`eli/oc/54/757_781_799`) nor its consolidation carries a `jolux:responsibilityOf` entry in Fedlex. Accordingly, SR 311.0 (including `art_213/para_3`) is listed under `#/authority/none` rather than Bundesamt für Justiz (`#/authority/5`), without inventing a mapping.
   - **Lazy loading & landing budget:** `site/data/authorities/index.json` (~100 KB), individual institution shards `site/data/authorities/<id>.json`, `none.json`, `federal-chancellery-publication.json`, and `site/data/reports.json` are never fetched on initial landing page load. To keep authority shards compact (~3.6 MB total across all 106 files), XML excerpts are not duplicated in authority shards; expanding a provision's three-column DE | FR | IT comparison lazy-loads `./data/acts/<actid>.json` (cached per act).
   - **Hand-maintained reporting log (`site/data/reports.json`):** Maps institution ID → list of `{"date": "YYYY-MM-DD", "note": "..."}` entries. Initialised to `{}` so every page displays "Not yet reported". `tools/build_site.py` validates its JSON structure without modifying or overwriting it.
   - **Federal Chancellery overview (`#/authority/federal-chancellery-publication`):** Groups all 919 headline provisions across the corpus by responsible office. Legal basis verified directly against SR 170.512 (PublG / LPubl / LPubb, `eli/cc/2004/745`): Art. 1 let. a (publication of AS/RO/RU and SR/RS by the Federal Chancellery), Art. 10 and Art. 12 (formal corrections in AS and informal corrections/adaptations in SR; Art. 58 Parliament Act for enactments of the Federal Assembly), and Art. 19b para. 1 (operation of the Fedlex publication platform).
   - **Language deep links (`?lang=de|fr|it|en`):** Authority URLs accept `?lang=<code >` in the hash query (e.g. `#/authority/116?lang=fr`) so links sent to offices open directly in the recipient's language, with per-language copy-link buttons, neutral plain-text summary copy, CSV export, and a clean print stylesheet including snapshot date, query date, commit hash, and page URL in the footer.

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

# Optional: rebuild site/data/language_map.json from .cache/map/ (add --fetch to download BFS sources)
python3 -I tools/build_map.py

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
