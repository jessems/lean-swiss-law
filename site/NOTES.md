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
9. **Cantonal layer & Swiss cantons map (`tools/build_site_cantons.py`, `site/data/cantons/`, `site/data/canton_map.json`, `site/assets/cantons.js`)**
   - **Separation from federal law:** Federal and cantonal figures never share a total, a KPI, or a chart. On the landing page, the cantonal choropleth sits in its own clearly demarcated section at the bottom and lazy-loads (`site/data/canton_map.json` + `site/data/cantons/summary.json`) via `IntersectionObserver` so the initial landing page load budget is untouched. The full cantonal UI lives in a dynamically imported ES module (`site/assets/cantons.js`) loaded only when visiting `#/cantons`, `#/canton/<ct>`, `#/cact/<ct>/<number>`, `#/cfinding/<ct>/<number>/<fid>`, or `#/method`.
   - **Deterministic build & cross-checking (`tools/build_site_cantons.py`):** Python 3 standard library only (`python3 -I tools/build_site_cantons.py`, also invoked at the end of `tools/build_site.py`). Reads `results/counts_cantons.json`, `results/cantons/{acts.csv,not_compared.csv,findings.csv.gz,corroboration.csv,version_drift_summary.json,romansh_summary.json,pilot_portal_agreement.json}`, optional `results/cantons/portal_confirmation.json` and `council/cantons/precision.json`, `SNAPSHOT_CANTONS`, and `.cache/cantons/primary/<ct>/<number>/<lang>.json`. Recounts every per-canton metric from the CSVs and aborts non-zero on any mismatch against `results/counts_cantons.json`. Writes `site/data/cantons/summary.json`, `acts_<ct>.json`, `search_index.json`, and per-act `findings/<ct>/<slug>.json` (only for acts with at least one finding; 33 acts currently).
   - **Two layers of truth & source attribution:**
     - Primary rendering: `benjamin-arfa/swiss-law` (MIT licence; commit and snapshot date read from `SNAPSHOT_CANTONS`). Every cantonal finding is described as a difference between the language versions *as rendered* in this snapshot.
     - Second reader (corroboration): `jonashertner/swisslaw-git` (CC0; texts of official acts are not protected by copyright, Art. 5 URG). Headline cantonal findings require a kernel-checked finding in group `candidate` AND `second_status == corroborated`.
     - Official cantonal portals: BE (`belex.sites.be.ch`), FR (`bdlf.fr.ch`), VS (`lex.vs.ch`), GR (`gr-lex.gr.ch`). Only findings confirmed directly on the canton's official portal may be called differences in the official publication.
   - **Canton map design & geodata source (`site/data/canton_map.json`):**
     - Hand-written SVG built from `site/data/canton_map.json` (`tools/build_canton_map.py`), with zero external libraries.
     - Colours the four multilingual cantons (`BE`: de/fr, `FR`: de/fr, `VS`: de/fr, `GR`: de/it) by headline corroborated findings per 1,000 compared provisions on a sequential colour scale whose `0.0` stop is a visible light tint, with each canton's code and rate printed in a pill label (`GR` also notes `de/it`, with tooltip/callout stating that Romansh is not in the primary source).
     - The 22 cantons with one official language (including `SZ` and `TI`, which are present in the primary source but single-language and not in the second reader) use a neutral diagonal hatch pattern labelled *"one official language: nothing to compare"* so the map never suggests hatched cantons are fault-free.
     - Includes colour + hatch legend, `<desc>` and accessible text summary sentence, *"Show as table"* toggle, keyboard-reachable tooltips (`focus`/`blur`/`Escape`), and click-through to `#/canton/<ct>`.
     - **Geodata source:**
       - Dataset: *Kartengeometrien ThemaKart - Set 2026, cantons 2026-01-01 (generalised)* (BFS asset ID `36390072`).
       - Publisher: Swiss Federal Statistical Office (BFS/OFS).
       - Reference year: `2026`.
       - Source URL: `https://www.bfs.admin.ch/asset/de/36390072`.
       - Licence: Swiss OGD `OPEN-BY` (*open use, must provide the source*).
   - **Side-by-side cantonal views & search:**
     - Global search lazily loads `site/data/cantons/search_index.json` alongside the federal index on first search focus/input, matching canton code + number (e.g. `BE 101.1`, `GR 110.100`) and titles in every language.
     - `#/cact/<ct>/<number>` and `#/cfinding/<ct>/<number>/<fid>` display two side-by-side language columns (`DE | FR` for BE/FR/VS, `DE | IT` for GR), showing the provision together with its parent article, an explicit *"Not present in this language version"* box when absent, and per-language links to the official cantonal portal.

## Known Gaps

- **Kept-apart Explorer pagination by chapter:** Kept-apart structural differences (44,733 rows) are sharded by SR chapter (`site/data/kept_apart/sr_<1..9>.json`) to keep browser memory low, so filtering kept-apart rows works one SR chapter at a time rather than across all 9 chapters simultaneously.
- **No XML excerpts for federal kept-apart or Tier B rows:** By design (and size budget), federal kept-apart and Tier B rows render as compact tables without extracted XML context. (Cantonal findings across all 33 acts with findings do include extracted two-column side-by-side excerpts from `.cache/cantons/primary/`.)
- **Act page table caps:** On federal acts with very large kept-apart or Tier B tables, the in-page table shows the first 500 kept-apart (or 300 Tier B) rows; on canton pages, the collapsed kept-apart findings table shows up to 300 rows; the CSV download buttons export all rows without truncation.
- **Cantonal portal confirmation & council precision:** When `results/cantons/portal_confirmation.json` and `council/cantons/precision.json` are present, `tools/build_site_cantons.py` incorporates their per-canton confirmation rates, recall samples, and AI-council precision intervals into `site/data/cantons/summary.json`; if either file is absent in a future snapshot, canton pages fall back gracefully to *"Not measured yet"*.
- **Romansh in Graubünden:** Romansh (`rm`) is not in the primary source (`benjamin-arfa/swiss-law`), so GR is compared on `de`/`it` only. The separate Romansh report (`results/cantons/romansh_summary.json`) is Python-only unverified candidates from a single rendering and cannot be corroborated.
- **SR 2-digit sub-chapter labels:** Top-level SR chapters 1–9 have full localized names in EN/DE/FR/IT; 2-digit sub-levels are shown by SR prefix (`SR 31x`, `SR 22x`, etc.) rather than full localized sub-chapter titles.
- **Method page prose localization:** All headings, summaries, citation box, KPIs, charts, and navigation are localized in EN/DE/FR/IT; the detailed technical bullet lists on `#/method` (what was checked / proved / not proved / caveats) and `CORRECTIONS.md` table entries remain in English to stay faithful to the source documents.
- **No human legal review:** None of the headline findings or worked examples (federal or cantonal) have been reviewed by a lawyer or chancellery linguist.

## How to Run Locally

From the repository root:

```sh
# Optional: rebuild federal + cantonal site/data/ from results/, data/, and .cache/
python3 -I tools/build_site.py

# Optional: rebuild only cantonal site/data/cantons/
python3 -I tools/build_site_cantons.py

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

10. **Interactive map on the landing page (`site/assets/exploremap.js`)**
   - Full-width section below the hero, lazy-loaded when scrolled near (module, `canton_map.json`, `language_map.json` and `cantons/summary.json` are not part of the initial load).
   - Two views of the 26 cantons: *Cantons compared* (BE, FR, VS, GR filled; the 22 cantons with one official language hatched and labelled "nothing to compare", never "fault-free") and *Language regions* (BFS language regions under the canton borders, with resident shares).
   - Hover/focus tooltip; click or Enter selects a canton, zooms to it (animated `viewBox`, static under `prefers-reduced-motion`) and fills the side panel with its numbers from `cantons/summary.json` and links (canton page, authority page, official portal). Zoom buttons, Ctrl/⌘ + wheel, drag to pan when zoomed, Escape resets. "Show as table" gives the same content as a table.
   - Official languages per canton are a constant in the module (cantonal constitutions).
   - `tools/build_canton_map.py` now projects the cantons with the same bounding box as `tools/build_map.py` (union of language regions and lakes), so both layers overlay exactly. The previous bottom-of-page canton map section was replaced by this one; the Cantons page keeps its own map.

## Law map

The main navigation and the homepage lead to [the law map](https://jessems.github.io/lean-swiss-law/map/). The earlier language-region and zoomable maps remain under Explore → Overview.

- `#/map` shows the whole collection. For example, `#/map?canton=BE&layer=coverage` opens Bern with the coverage layer active. `#/map?canton=GL&list=GL&filter=dates` opens the Glarus evidence. The copy button uses `map/index.html` for a dedicated link preview and restores the selected language, layer and canton.
- The countrywide collection appears by SR subject. Every square is an act, including acts skipped during structural comparison. The highlighted category forms a subset of parsed acts. Review leads can include scheduled versions. The language, numbering and review categories may overlap.
- Selecting a canton highlights the federal acts it cites. A link requires an `ok` result and a match on both the target SR number and the Fedlex act identifier. A repeated citation counts once per target act. The list gives one example of the citing act. The figures include all checked versions, including sources whose official status was unknown or later found to be repealed.
- The map uses the Swiss Federal Statistical Office’s [ThemaKart 2026](https://www.bfs.admin.ch/asset/de/36390072) boundaries and lakes. Colour represents the selected cantonal measure. The red date annotations refer to the entire canton. The marker is placed at its map label, with no implication about a town or enforcement location.

### Counting rules

The geographic unit is the canton and the record key is its act number. The table and [CSV](data/atlas/cantons.csv) use the same definitions. Empty cells mean the measure is unavailable.

| Field | Meaning |
| --- | --- |
| scope | `index` for an independent portal index, `subset` for status on the acts read, `unverified` for a third-party copy, `pdf` or `blocked` where the pipeline could not read structured text |
| listed | Act numbers marked in force in the independent index |
| matched | Listed act numbers also read for numbering checks. Coverage is matched divided by listed |
| parsed | Distinct act numbers read for numbering checks, including any found subsequently to have been repealed |
| versions | Individual act and language combinations in those checks |
| gaps | Acts with at least one detected article-numbering jump |
| official | Acts with a jump found in or confirmed against the official text. A jump can be intentional |
| dates | Distinct acts with an impossible date also present in the portal excerpt |
| compared | Acts from the separate multilingual comparison, which includes some PDFs |
| refs | Acts with at least one main-text citation alert for a repealed act, a repealed article or a missing article. Local targets require an independent status index. Check the context before interpreting an alert |
| targets | Distinct matching federal acts cited from this canton |

The four multilingual corpora include different inputs from the numbering checks. An act can therefore have a language comparison even if it lacks a numbering parse. The official gap layer excludes unverified readings. References, dates and language comparisons measure different phenomena and should be inspected separately.

### Refresh and verify

After updating the dashboard and review data, run these commands from the repository root with Python 3 and Node 22. The builder reads the checked-in sources and results offline. Commit the generated `site/data/atlas/` files with the source changes.

```sh
python3 -I tools/build_site_atlas.py
python3 -I tools/build_site_atlas.py --check
node --experimental-default-type=module --test tests/atlas.test.mjs
```

The builder verifies the recorded portal excerpts for the two cantonal dates and checks the inventory joins. If the set of date findings or the geography changes, review the map annotation positions in `site/assets/atlasGeo.js` and refresh `site/assets/atlas-card.png` alongside the map.

## Coverage overview

[Coverage](https://jessems.github.io/lean-swiss-law/coverage/) joins the inventory to the recorded test runs. The number of known records is a count of distinct jurisdiction–act number pairs in these sources. It includes catalogue entries whose current status is unknown, and a few that the official site shows no longer in force (marked repealed and outside the tests). It is unsuitable as an estimate of how many laws are in force in Switzerland.

- Federal law uses the domestic SR 1–9 plan. The two records with earlier XML retain that warning. An empty structural tree can still have XML and text checks. The unavailable SR 432.303.2 entry links the planned 2010 abstract and a [related Fedlex edition](https://www.fedlex.admin.ch/eli/cc/2015/869/it).
- The 24 cantons with a status index (19 LexWork portals, Bern's and Graubünden's as last read because those portals no longer answer the build server; the Ticino index; the official act pages of Zurich and Jura; LexFind for Neuchâtel and Schwyz) use their in-force numbers. The map measures numbering coverage. The coverage tiles measure at least one check, which also includes comparisons that ran without a numbering parse. Unmatched tested records remain searchable outside the register counts.
- For GE and VD, which have status only for the acts read, the tile gives the count of acts with runs and no percentage. An unmatched catalogue entry gets no positive run evidence and no language claim; its legal status is inferred only when the official site shows it no longer in force.
- “Nothing to check” means the test ran and had no input: an act that prints neither article headings nor numbered items has nothing to number; an act whose whole text is its title and a line (an annex that is a drawing, a tariff kept at an office) has nothing to check in any test.
- For a record with no run, “file listed” means the rendering inventory contains the number. It says nothing about parseability. “No matching file” means that inventory lacks the number, or that the federal plan lacked trilingual XML. “Catalogue only” refers to supplementary metadata.
- Each test row counts a checked act once even across multiple languages. The signals column uses the unit described by that row's disclosure. Only the date check groups its language occurrences as one impossible date per affected act in this edition. The correction register covers a separate review that also considered scheduled versions. Its total must stay separate.

### Inputs and reproducibility

After rebuilding the atlas, run the following from the project root. These commands need no private cache, network connection or third-party packages.

```sh
python3 -I tools/build_site_coverage.py
python3 -I tools/build_site_coverage.py --check
node --experimental-default-type=module --test tests/atlas.test.mjs tests/coverage.test.mjs
```

The [JSON file](data/coverage.json) declares the row columns and test order. Each test cell is a non-negative signal count if the check ran. The three reserved values are –1 for a missing run, –2 for a test outside the collection's scope, and –3 for an act without tagged footnote links. The downloadable CSV spells out these values as `not_run`, `outside_scope` and `no_input`. The export contains every filtered result across pages. Import act numbers as text to preserve zeros.

The builder checks the federal plan, date and reference logs, theorem list and published finding counts. Both cantonal reference scans iterate `cantonal_text.act_list()`, the same inputs as the numbering checker. The builder reconciles their per-language totals and checks coverage against the date and comparison records.

Three small input files preserve evidence beyond the atlas.

* `data/coverage/wording_coverage.csv` records snapshot consolidations, aligned parts, five types of wording alerts and the separate negation filter. The scan import verifies the review identifiers, includes only snapshot counts, and treats zero alignments as missing comparisons. Refresh it with `python3 -I tools/build_site_coverage.py --import-scan PATH/TO/register.json` after updating the review register.
* `data/coverage/skipped_titles.json` preserves metadata for skipped acts. Titles for 23 entries come from `parse_akn.parse_bytes` on the German, French and Italian files named in the federal plan. The remaining title comes from the Fedlex metadata query for the planned abstract. The builder checks every identifier against the plan.
* `data/coverage/coverage_catalogues.csv.gz` retains titles, identifiers, language, source and links only. The [second reader's index](https://github.com/jonashertner/swisslaw-git/blob/0a064cfad1954d929c88bc08009d1b77ce0ae0d7/index.csv) supplies cantonal rows marked in force for GE, JU, NE, VD and ZH. [Ticino's index](https://m3.ti.ch/CAN/RLeggi/public/index.php/raccolta-leggi/elenco-atti/) supplies the numbers and titles captured on 13 December 2026. The builder checks the official page matches for GE, VD and TI. The [primary archive](https://github.com/benjamin-arfa/swiss-law/tree/c5f9137565b8520591492145a1c83c5fd6f1982b) supplies NE 766.402 and the numbered entries of the SZ catalogue. Those 578 SZ records have a corresponding archived file. The source includes historical texts. Four unnumbered entries were excluded. No request was made to the Schwyz portal.
