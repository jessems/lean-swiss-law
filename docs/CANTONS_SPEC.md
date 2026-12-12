# Cantonal layer: specification (frozen interface, 2026-12-11)

Scope: Bern (BE: de, fr), Fribourg (FR: de, fr), Valais (VS: de, fr), Graubünden (GR: de, rm, it).
**Sources (swapped by the owner at 02:04 CET; this section overrides anything below that says otherwise).**
PRIMARY (Lean data, kernel-checked theorems): benjamin-arfa/swiss-law (MIT), shallow clone in
`.cache/swiss-law-arfa/`, files `ch/<ct>/<lang>/<number>.md`; parser `tools/parse_md_arfa.py`, plan
`data/cantons/primary_plan.json`, parsed JSON `.cache/cantons/primary/<ct>/<slug>/<lang>.json` (schema of
section 2). Graubünden is compared de–it (the primary has no Romansh).
SECOND READER (corroboration only, Python, never in Lean): jonashertner/swisslaw-git (CC0; texts of acts not
protected, Art. 5 URG), `.cache/swisslaw-git/`; parser `tools/parse_md_canton.py` (plan `data/cantons/second_plan.json`,
parsed JSON `.cache/cantons/parsed/`, same schema and key scheme). Commits and dates in `SNAPSHOT_CANTONS`.
Romansh: a separate Python-only report from swisslaw-git (de/rm/it), "single rendering, unverified candidates".

Every cantonal finding is "a difference between the language versions as rendered in
benjamin-arfa/swiss-law (snapshot ...)". Only findings confirmed on the canton's official portal may be called differences in the
official publication.

## 0. Pipeline
```
tools/canton_plan.py           index.csv -> data/cantons/plan.json
tools/parse_md_canton.py       plan + Markdown -> .cache/cantons/parsed/<ct>/<slug>/<lang>.json
tools/generate_cantons.py      parsed -> ChLaw/Cantons/D/*.lean, ChLaw/Cantons/C/*.lean, ChLaw/Cantons/All.lean,
                               results/cantons/*.csv(.gz), results/counts_cantons.json
tools/build_cantons.sh         lake build ChLaw.Cantons.All (+ quarantine loop) -> results/cantons/quarantine.json
tools/parse_md_arfa.py         second reader -> .cache/cantons/arfa/<ct>/<slug>/<lang>.json
tools/corroborate_cantons.py   findings x second reader -> results/cantons/corroboration.csv
tools/check_federal_unchanged.py  federal results byte-identical to the committed baseline hashes
```

## 1. Plan (`data/cantons/plan.json`)
One entry per act directory `cantons/<ct>/<x>/<number>` of `index.csv` with jurisdiction in BE, FR, VS, GR:
`actid` = `"<ct>/<number>"` (ct lower case, number as in index.csv), `slug` = path-safe form, `canton`,
`number`, `expected_langs` (BE/FR/VS: de, fr; GR: de, rm, it), per language present:
`file` (repo-relative path inside swisslaw-git), `text` (html|pdf), `version`, `url`, `title`, `short`.
Act classes (exactly one, first match wins):
`missing_language` (an expected language file is absent), `version_mismatch` (languages carry different
`version`), `pdf` (any language has text = pdf), `html` (headline candidate).
Only `html`, `pdf` acts are compared; the first two are listed only.

## 2. Parsed JSON (`.cache/cantons/parsed/<ct>/<slug>/<lang>.json`)
```json
{"actid": "be/101.1", "canton": "BE", "number": "101.1", "lang": "de", "version": "2026-01-01",
 "text_source": "html", "url": "...", "title": "...", "short": "KV", "sha256": "<of the .md file>",
 "nodes": [{"eid": "art_93/para_5", "kind": "paragraph", "des": "5", "parent": "art_93",
            "live": false, "ctx": "body", "order": 812, "text": "…", "heading": "",
            "fn": ["..."], "line": 1062, "id_kind": "designation"}],
 "anomalies": [{"type": "duplicate_eid", "eid": "...", "detail": "..."}]}
```
* `eid` is a stable key derived from designations only (never from position), so the same provision
  gets the same key in every language: article `art_<n>` (flat, not nested under headings; `n` normalised:
  lower case, no spaces/dots, `Article premier`/`1er` -> `1`, `3 a` -> `3a`, `12bis`; `§ 3` -> `art_3`;
  BE `T1-1` -> `art_t1-1`, `A1-1` -> `art_a1-1`), paragraph `<article>/para_<n>` from `<sup>n</sup>`,
  list item `<parent>/let_<label>` (`a.`, `a)`, `1.`, `1\.` -> `a`, `1`), nested list items below their
  item. Numbered headings (`##`, `###`, ... with a leading number like `1`, `3.2.`, `II.`, `T1`, `A`):
  `hd_<normalised number>` (flat), kind `heading`. Unnumbered headings and unnumbered paragraphs are NOT
  nodes (their text belongs to the enclosing node). Article ranges (`Art. 3–5`): `art_3-5`, `id_kind`
  `range`. Any key that had to be made from position or a counter: `id_kind` `positional` (kept apart).
* `live`: false iff the node is a repealed stub (rules in section 5, tested).
* `ctx`: body | preamble | transitional_final | amending | annex (rules in section 5).
* `text`: own text with footnote calls removed (for excerpts and the site, not for Lean);
  `fn`: footnote texts called from this node; `line`: 1-based line in the .md file.
* duplicate eids: first kept, later ones reported as `duplicate_eid` with `agrees=true|false`.
Output: `sort_keys=True, ensure_ascii=False, indent=0`, deterministic.

## 3. Lean (cantonal namespace)
`ChLaw/Cantons/Basic.lean` (hand-written): `crossL (ls : List String) (as : List Act) : Option (List Diff)`,
pairs (i<j) in list order, both directions. Per act a data module `ChLaw/Cantons/D/<Mod>.lean`
(`def de : Act`, `def fr : Act`, ... with `sr` = actid) and a check module `ChLaw/Cantons/C/<Mod>.lean`:
`theorem cross_ok : crossL ["de", "fr"] [D.<Mod>.de, D.<Mod>.fr] = some [...] := by decide +kernel`
(GR: `["de", "rm", "it"]`). Node/Act/Diff/enc are the federal types, unchanged. ctx codes as federal
(0 body, 1 preamble, 2 transitional_final, 3 amending, 4 annex).

## 4. Classes (results/cantons/findings.csv.gz, per ordered language pair)
`missing`, `repealed_live` as federal. Kept apart (never headline): ctx != body; `id_kind` != designation on
either side or a range/positional sibling; acts with conflicting duplicate eids; act class `pdf`;
`version_mismatch` / `missing_language` acts (not compared). Then the second reader:
headline = body, html, designation keys, kernel-checked AND `corroborated`; `contradicted` -> kept apart
"renderings disagree"; `not_comparable` -> own class (count shown).

### 4.1 `results/cantons/findings.csv.gz` columns (frozen)
`actid,canton,number,src,dst,class,eid,kind,des,ctx,id_kind,act_class,version,url_src,url_dst,group`
(`class` = missing | repealed_live; `ctx` as text; `act_class` = html | pdf; `group` = the kept-apart
group or `candidate` before corroboration). One row per kernel-checked entry, sorted by actid, src, dst, class, eid.

### 4.2 Second reader (`tools/parse_md_canton.py`, `tools/corroborate_cantons.py`)
Input: the second reader's parsed JSON `.cache/cantons/parsed/<ct>/<slug>/<lang>.json` (section 2: `version`, nodes with
`eid`, `live`, `rule`; the same key scheme as the primary parser). `live` is null = not determinable for a node with
live false and `rule` `blank` or `blank_note` (weak evidence). Acts are mapped by canton + number (both plans carry them).
`results/cantons/corroboration.csv` adds to each findings row `second_status` = corroborated | contradicted |
not_comparable and `second_reason` (act_missing | lang_missing | version_differs | arfa_newer | arfa_older |
key_absent_both | key_absent_one | live_unknown | ok). The columns were called `arfa_status` / `arfa_reason` in the
older text of this section; after the swap of the sources the second reader is swisslaw-git, so they are named
`second_status` / `second_reason`. In the reason values `arfa_newer` / `arfa_older` "arfa" is the primary: the primary's
`version_date` is newer / older than the second reader's `version` (the primary is the fresher snapshot);
`version_differs` is a difference whose direction is not determinable (a version is null, or one language is newer and the
other older). `key_absent_one` (new value): `repealed_live` finding whose eid is in one language of the second reader only.
Rules: compare only when the act and both languages exist in the second reader and its `version` equals the primary
`version_date` in both languages. `missing` (src has key, dst lacks): corroborated iff the second reader has the key in
src and lacks it in dst; contradicted iff it has the key in dst; else not_comparable. `repealed_live` (stub in src,
live in dst): corroborated iff the second reader has the key in both with live false in src and true in dst;
contradicted iff both present with determinable live and not (false, true); else not_comparable. Version drift per act
and canton: `results/cantons/version_drift.csv` (+ `version_drift_summary.json`: per canton the acts in both sources by
relation equal | primary_newer | second_newer | mixed | unknown, and the acts present in one source only).
Romansh (second reader only, never Lean): `tools/romansh_report.py` -> `results/cantons/romansh_single_rendering.csv`,
`romansh_summary.json`, "single rendering (swisslaw-git), unverified candidates".

## 5. Parser rules
Authoritative description of `tools/parse_md_canton.py` (plan: `tools/canton_plan.py`). Every rule below is a
constant or function of the parser; the counts are from the full run on the snapshot of `SNAPSHOT_CANTONS`
(5,679 files = 2,631 `html`/`pdf` acts; 0 errors). Where this section is more specific than sections 1-2, this
section is what the parser does. Tests: `tests/test_parse_md_canton.py` (51 tests: unit tests on the literal
strings below, snippets, and 35 golden act/language files with pinned sha256).

**5.1 Plan and run.** `python3 -I tools/canton_plan.py` writes `data/cantons/plan.json` (`{"source":
{index_csv_sha256, index_rows}, "acts": [...]}`; per act: `actid`, `slug` (= number; characters outside
`[A-Za-z0-9._-]` -> `_`, none occur), `canton`, `number`, `expected_langs`, `class`, `langs{lang: file, text,
version, url, title, short}`; sorted by actid; relative paths only). Classes, first match wins:
`missing_language`, `version_mismatch`, `pdf` (any language `text: pdf`), `html`. Counts: BE 711 html; FR 722 html + 90
pdf; VS 367 html + 324 pdf; GR 284 html + 133 pdf + 2 missing_language (a German `pdf` file without Italian and
Romansh twin); no `version_mismatch` anywhere. `python3 -I tools/parse_md_canton.py (--all | --act be/101.1 ...)
[--canton BE] [--limit N] [--jobs N]` parses the `html` and `pdf` acts in actid order; every file in its own `try`
(failures -> `.cache/cantons/parsed/errors.jsonl`, sorted, exit code 1); `summary.json` = `{"acts": {actid: {lang:
stats}}, "totals": {...}}` with stats `nodes, kinds, ctx, repealed, repeal_rules, id_kind, anomalies, text_source,
class, preamble_lines, loose_lines, fn_defs, fn_calls, fn_unused, tables, list_unlabelled, sup_letter_item,
headings_unnumbered`. Output files are written atomically with `sort_keys=True, ensure_ascii=False, indent=0`, no
timestamps; the whole tree is byte-identical across runs and across `--jobs 1|4`.
Additions to the section-2 node record: `rule` (string, `""` for live nodes, else the repeal rule of 5.5, so the
generator can keep the weak rules `blank`/`blank_note` apart from the strong ones).

**5.2 Lines.** Front matter (`---` ... `---`) is read as flat `key: value`. Then, line by line: blank (skipped);
HTML table (`<table` ... `</table>`: tags stripped, cells joined by spaces, appended to the text of the current node,
never a node); footnote definition `^\[\^([^\]\s]+)\]:\s?(.*)$` (continuation lines indented by 4 spaces are joined;
stored by id, never node text); `> ` notice (first one before the title is the swisslaw-git notice, any other is
anomaly `blockquote_other`); `#` title (first one; further ones `title_extra`); `##`..`######` headings; bold article
heading; list items; `<sup>` paragraphs; any other line is loose text. Text is cleaned by `clean()`: footnote calls
`[^id]` removed, `[text](url)` -> text, tags `sup sub br b i em strong span a u p div table tr th td ...` removed
(content kept), HTML entities unescaped, markdown escapes `\.` undone, `**` removed, NFC, whitespace collapsed.
Footnote calls (`[^id]`) of a node are collected in order; `fn` = the definition texts (a call without definition:
anomaly `fn_undefined`). `fn_unused` (definitions never called from a node, e.g. from the preamble or from unnumbered
headings) is a statistic, not an anomaly.

**5.3 Nodes and keys** (`eid`, flat, from designations only).
* *Article* = a `####` line whose text matches `^(Art(ikel|icle|icolo)?\.?\s*)+ <d>` or `^§ <p>` (case-insensitive;
  `Art.5`, `Art 7`, `Artikel 57`, `Article 12`, `Art. Art. 56b` all give the same key as `Art. 7`). Key `art_<n>`,
  parent `""` (not nested under headings). `n` = lower case, spaces removed, `.` -> `_`, `'` -> `prime`, a trailing
  `.` and a trailing parenthesis (`(nouveau)`) dropped: `12bis`, `12 bis`, `12bis` -> `12bis`; `3 a` -> `3a`;
  `5b bis` -> `5bbis`; `§ 3` -> `3`; `Article premier`, `1er`, `unique`, `einziger` -> `1`; prefixed annex/transitional
  articles keep their prefix: `T1-1` -> `t1-1`, `A1-1` -> `a1-1`, `A1-1.2` -> `a1-1_2` (regex `^[at]\d+[a-z]?-\d+...`
  is a single provision, never a range). A `####` line that is not an article, or has no key, is anomaly
  `unparseable_designation` (0 in the corpus).
* *Range* = `3-5`, `3–5`, `3 à 5`, `3 au 5`, `3 bis 5` (digit right of `bis`), `3a–3c`, `3bis-3quater`,
  `A1-1–A1-3`: key `art_<a>-<b>`, `id_kind` `range` (BE 407 nodes per language incl. paragraph and list ranges, FR 17,
  GR 0, VS 0).
* *Paragraph* = a line starting with `<sup>LABEL</sup>` (nested `<sup>1<sup>bis</sup></sup>` allowed); LABEL with tags and
  spaces removed, lower case: `1`, `1a`, `1bis`, `1 <sup>quater</sup>` -> `1quater`, `1.` -> `1`, `1.1` -> `1_1`, `3'` ->
  `3prime`; `2–3`, `3 & 4` -> `2-3`, `3-4` (range); a label that ends in `…` (`<sup>3 …</sup>`) is the paragraph `3`
  with the text `…`. Key `<article>/para_<n>`. A label that is none of these (`2,3`, `1,2,3`, `1)`, `-`, `und`, `\*)`,
  ...) is a footnote-number artefact of the PDF/HTML rendering: no node, text goes to the enclosing node, anomaly
  `sup_label_not_paragraph`. `<sup>d)</sup>` (one or two letters + `)`) is read as list item `d`.
* *List item* = `^(\s*)-\s+(.*)$` inside an article. Labels (`split_list_label`): `1\.`, `10\.`, `1\.1.`, `1\.1`,
  `4\.<sup>bis</sup>`; `a)`, `aa)`, `a1)`, `b<sup>bis</sup>)`, `c)<sup>bis</sup>`; `a.`, `ii.`, `a.1.`, upper-case
  roman `I.`, `IV.`, `I.1.` (key lower-cased, dots -> `_`: `i`, `iv`, `i_1`). Bern only (it writes the label without
  punctuation): bare `a`, `a1`, `1`, and ranges `b–d` (-> `b-d`, range). Key `<parent>/let_<label>`; indentation
  (a stack of indents) gives nesting: an item below a less indented item is its child, otherwise it hangs below the
  current paragraph (or the article if there is none). Unlabelled bullets (`- die Kantone`) are not nodes: their
  text is appended to the parent (`list_unlabelled`: BE 34, FR 437/443, GR 31/32/31, VS 794/811 per language).
* *Heading* (`##`..`######`, i.e. every `#` line except the title and the article level) is a node only if its text
  starts with a designation (`HEADING_NUM_RE`): `A1`, `A1.1`, `A1-1`, `T1`, `T10` (BE/FR/VS/GR annex and
  transitional prefixes), `1`, `3.2.`, `4a.1`, `1981`, `II.`, `A.` -> `hd_<lower case, trailing dot dropped>`
  (`hd_1`, `hd_3.2`, `hd_ii`, `hd_t1`, `hd_a1-1`), kind `heading`, flat (`parent` `""`), `heading` = the title text,
  `text` = `""`. Unnumbered headings are not nodes. For acts of class `pdf` of canton VS only (`KEYWORD_HEADING_CANTONS`; layout-inferred headings read
  `1. Abschnitt: X` in German and `Section 1: X` in French; missing keys in VS pdf acts 1,046 -> 538, but FR 653 -> 737 and GR
  1,094 -> 1,120 where the other language has no such heading, hence VS only) the structural keyword forms are mapped first:
  Kapitel/Chapitre/Capitolo/Chapitel -> `kap`, Abschnitt/Section/Sezione/Secziun -> `abs`, Titel/Titre/Titolo -> `tit`,
  Teil/Partie/Parte -> `teil`, key `hd_<class>_<n>` (`hd_abs_1`, `hd_kap_ii`; `premier`/`erste`/`primo` -> 1).
  `html` acts carry the same plain number in every language and must not use this rule (it would turn BE de
  `## 5 Abschnitt: Schlussbestimmungen` into a different key than fr `## 5 Dispositions finales`).
* *Bold article heading*: the first non-blank line after an article heading, if it is `**...**` (the whole line), is
  `heading` of the article (`**[^3-1]**` = a footnote call only: empty heading); it is not part of `text`.
* Unnumbered prose in an article (no `<sup>`, not a list) is own text of the current paragraph, else of the article.
  A heading line (any `##`+ or a non-article `####`) closes the article: later loose text, lists and tables outside an
  article are not nodes (`loose_lines`, `list_outside_article` statistics); the preamble (lines before the first
  heading or article) is counted in `preamble_lines` and is not a node, so no node ever has ctx `preamble`.
* `order` = 0-based position among kept nodes, `line` = 1-based line in the `.md`, `des` = designation as written
  (`Art. 93`, `§ 3`, `5`, `a`, `3.2.`).
* *Duplicates*: nodes are emitted in document order; a repeated `eid` is dropped together with its whole subtree and
  reported as `duplicate_eid` with detail `kind=<k> repeats kind=<k0>; first kept; agrees=true|false; differs=<kind,des,
  live,ctx or ->; dropped_children=N; children_differing=M; line=L`; `agrees=false` iff the dropped node differs from
  the kept one in kind/des/live/ctx or any of its descendants has no counterpart or differs.
  Counts, all parsed files: BE 5, FR 131/158, GR 109/104/103, VS 581/582 (de/fr, it, rm); html acts only: BE 10 over both
  languages, FR 108, GR 6, VS 0 (repeated labels in nested lists; the same in every language).

**5.4 ctx** (heading-based; evaluated on the cleaned heading text; first match wins). A stack of `(level, ctx)` follows the
headings: a heading of level L removes entries of level >= L, takes the ctx of its own text if it matches, else the
ctx of the entry below (else `body`), and nodes take the ctx on top of the stack; `annex` is sticky (nothing
overrides it below an annex heading). A bold article heading sets the ctx of that article and its paragraphs and
items only (it does not change the stack), with all rules except `annex`. Candidates tried: the heading, the heading
without its enumeration (`^(\d+[a-z]?(\.\d+[a-z]?)*\.?|[IVXLC]+\.|[A-Z]\.|[a-z]\))\s+`), and that without a leading
keyword (`Abschnitt:`, `Kapitel`, `Titel`, `Teil`, `Section`, `Chapitre`, `Titre`, `Partie`, `Sezione`, `Capitolo`,
`Titolo`, `Parte`, `Chapitel`, `Secziun`, optionally followed by a number and `:`/`.`/`-`).
1. `transitional_final`: heading token `T<n>` (BE/VS `## T1 Übergangsbestimmungen der Änderung vom ...`); text starting
   (case-insensitive) with `Übergangs…`, `Schluss-`/`Schlussbestimmung…`/`Schlussvorschrift…`/`Schlusstitel`/
   `Schlussartikel`/`Schlussteil`, `Abschliessende Bestimmung…`; `Disposition(s) transitoire(s)|finale(s)`,
   `Droit|Régime|Règle(s)|Mesure(s) transitoire(s)|finale(s)`; `Disposizione|i transitoria|e|i|o|finale|i`,
   `Diritto|Regime|Norma|e|Misure transitori…|finali`, `Titolo|Parte|Capitolo finale`; `Disposiziun(s)`/`Dretg`/
   `Reglaziun(s)`/`Mesiras transitoric(as)|finala(s)`, `Titel|Part|Chapitel final(a|s)`; an ellipsis followed by a
   bracket remark about transitional law (`… (gegenstandslos gewordenes Übergangsrecht)`). Articles titled
   `Inkrafttreten`, `Entrée en vigueur`, `Entrata in vigore`, `Entrada en vigur` stay `body`.
2. `amending`: `Aufhebung|Änderung(en) [und Aufhebung|Änderung] ` + `[des|von] bisherigen|geltenden|bestehenden
   Rechts` | `[eines anderen] Erlass…` | `von Erlassen` | `anderer|weiterer|bisheriger Erlasse`; `Abrogation(s)|
   Modification(s) [et ...]` + `du droit en vigueur|actuel|existant|antérieur` | `d'un acte|texte [législatif]` |
   `d'actes|textes législatifs` | `d'autres actes`; `Abrogazione|i|Modifica|Modifiche [e ...]` + `del diritto
   vigente|previgente|in vigore|finora vigente` | `di altri atti` | `di atti normativi|legislativi` | `di un altro
   atto`; `Aboliziun|Midada(s) [e ...]` + `dal dretg vertent` | `da relaschs` | `dals relaschs` | `d'in relasch`. Also
   the bare words (whole heading, optionally followed by ` – suffix`): `Aufhebung(en)`, `Änderung(en)`,
   `Abrogation(s)`, `Modification(s)`, `Abrogazione|i`, `Modifica|Modifiche`, `Aboliziun`, `Midada(s)`: the French
   versions say `Abrogation` where the German says `Aufhebung bisherigen Rechts` (before this rule: 3,174
   ordered-pair ctx differences in FR html acts, 1,247 of them `amending` vs `transitional_final`).
3. `annex` (container headings only, never the bold heading of an article: `Annexes à la minute` is an article about
   attachments): token `A<n>[.-<m>]` (all cantons: `## A1 Anhang 1 zu Artikel 7`, `### A1.1`, BE `## A1` with `Art. A1-1`
   holding the signature block), `Anhang|Anhänge`, `Annexe(s)`, `Allegato|i`, `Agiunta|as`.
Anchored at the start (`Revision und Übergangsbestimmungen` stays `body`). Not classified: `Dispositions abrogatoires`,
`Clause abrogatoire`, `Droit antérieur`, bare `Abrogation et ...` (they inherit).
Counts (all parsed files; body / transitional_final / amending / annex / preamble): BE de 88,532 / 5,416 / 2,100 /
1,822 / 0, BE fr 88,502 / 5,429 / 2,117 / 1,822 / 0; FR de 79,829 / 2,922 / 1,931 / 1,484, fr 79,823 / 2,932 / 1,912 /
1,468; GR de 40,468 / 1,582 / 368 / 457, it 40,533 / 1,554 / 372 / 457, rm 40,699 / 1,584 / 378 / 457; VS de 75,780 /
3,372 / 500 / 1,217, fr 75,950 / 3,320 / 549 / 1,236. In `html` acts the languages still disagree on ctx for some nodes because the
heading words differ (BE 166, FR 238, VS 212, GR 60 ordered-pair node differences in 20/17/18/7 acts: e.g. German
`Aufhebung bisherigen Rechts` vs French `Droit antérieur`); ctx != body nodes are kept apart anyway (section 4).

**5.5 live = false (repeal rules).** `text` of a node = its own text (not the children's, never footnote text). Tested
on the cleaned text `t`:
* `ellipsis`: `t` is only whitespace, `.`, `…`, `·`, `;`, `,`, `:`, brackets, `*`, dashes, with at least one `…` or `.`:
  `…`, `...`, `(…)`, `[…]`, `. . .`, `… -`. Also covers `<sup>3 …</sup>` and `**…**` as the only content of an article.
* `ellipsis_remark`: `…`/`...` + a bracket remark of at most 80 characters: `… (gegenstandslos gewordenes
  Übergangsrecht)`, `... (droit transitoire devenu sans objet)` (FR article headings).
* `repeal_word`: `t` is exactly one repeal word, optionally in `()` or `[]`, optionally followed by `.` or `;`
  (case-insensitive): de `aufgehoben(e|er|es|em|en)`; fr `abrogé`, `abrogée`, `abrogés`, `abrogées`; it `abrogato|a|i|e`;
  rm `abolì`, `abolida(s)`, `abolids` (and the loan forms `abrogà`, `abrogada(s)`, `abrogads`, not seen).
* `repeal_word_fnnum`: the same, followed by a glued footnote number from the PDF text: `Aufgehoben.3`, `Abrogé2`,
  `Aufgehoben 1,3`.
* `blank_note`: the node has no text and no children (and, for an article, no bold heading) and one of its footnotes
  contains `aufgehoben|abrogé|abrogée|abrogato|abrogata|abrogati|abrogate|abolì|abolid`.
* `blank`: the node has no text, no children and no heading and no repeal note (anomaly `empty_node`). Weak evidence
  (an empty `<sup>3</sup>` line may also be text the rendering lost): the generator should keep these apart.
* `container_dead`: a node with children: not live iff no child is live and its own text is blank or a repeal form
  (`Art. 6` with all paragraphs `…`; a paragraph whose items are all `…`). Article with children: its bold heading is ignored;
  an article without children and without text is judged by its bold heading (`**…**`, `**Aufgehoben**`: repealed;
  `**Zweck**`: live).
* Headings (container rule over the flat structure): a numbered heading is live iff some article in its span (up to the
  next heading of the same or a higher level, unnumbered headings included) is live; with no article in the span it
  is repealed only if its title is a repeal form (`…`, `Aufgehoben`), else live. Rule name `container_dead` or the
  title rule.
* Everything else is live. A node with real text is live even if its footnote says `Aufgehoben ...`. Combined stubs
  are single nodes with `id_kind` `range` (`art_19-21`, `para_2-3`, `let_b-d`, `art_34-39`).
Counts per canton/language (all parsed files; in brackets the `html` acts only):

| | BE de | BE fr | FR de | FR fr | GR de | GR it | GR rm | VS de | VS fr |
|---|---|---|---|---|---|---|---|---|---|
| repealed nodes | 1,800 | 1,801 | 1,566 (1,545) | 1,570 (1,546) | 1,094 (985) | 1,092 (986) | 1,090 (985) | 1,651 (1,509) | 1,661 (1,511) |
| `ellipsis` | 1,646 | 1,647 | 1,454 (1,434) | 1,465 (1,441) | 1,005 (957) | 1,004 (955) | 1,003 (955) | 1,456 (1,452) | 1,459 (1,453) |
| `ellipsis_remark` | 0 | 0 | 35 | 35 | 0 | 0 | 0 | 0 | 0 |
| `repeal_word` | 0 | 0 | 1 (0) | 0 | 11 (0) | 8 (0) | 10 (0) | 91 (0) | 98 (0) |
| `repeal_word_fnnum` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 22 (0) | 22 (0) |
| `blank_note` | 1 | 1 | 1 | 1 | 41 (0) | 1 (0) | 39 (0) | 0 | 0 |
| `blank` | 23 | 23 | 7 | 1 | 6 (3) | 48 (6) | 7 (5) | 15 (13) | 15 (14) |
| `container_dead` | 130 | 130 | 68 | 68 | 31 (25) | 31 (25) | 31 (25) | 67 (44) | 67 (44) |

Reading: Bern repeals only with `…` (no repeal word anywhere in the 711 acts); in the `html` acts no canton uses a
repeal word as the whole text of a node; the words (`Aufgehoben`, `Abrogé`, `Abrogato`, `abolì`) occur only in `pdf`
acts (GR, VS, one FR). All `html` repealed nodes are `…` stubs, blank nodes or containers of them.

**5.6 Anomalies** (`{type, eid, detail}`, sorted): `duplicate_eid` (5.3), `empty_node` (rule `blank`/`blank_note`),
`no_nodes` (file without article or numbered heading: BE 11, FR 21/16, GR 31/31/32, VS 4/2 — acts without `####`,
e.g. be/153.411.101), `sup_label_not_paragraph` (FR 26/27, GR 16/19/27, VS 66/67; 5.3), `unparseable_designation`
(0), `fn_undefined`, `fn_duplicate_def`, `blockquote_other`, `title_extra`, `lang_mismatch` (front matter language
differs from the plan; 0). Counts, all parsed files (de/fr; GR de/it/rm): `empty_node` BE 23/23, FR 7/1, GR 6/48/7,
VS 15/15; totals over the run: `duplicate_eid` 1,778, `empty_node` 145, `no_nodes` 159, `sup_label_not_paragraph` 248.

**5.7 Key-set result for `html` acts.** For all 2,084 `html` acts (BE 711, FR 722, VS 367, GR 284) the key sets of the
language versions are identical (0 missing in every ordered language pair). This is not an artefact of the parser:
in every `html` act the language files have the same number of `####` lines, `<sup>` lines, list lines and
numbered headings (checked by `test_html_acts_parallel_in_markdown` for the golden acts and over all acts by a
script: 0 acts differ). The only cross-language differences in `html` acts are therefore `live` (BE 3 nodes in 2 acts,
FR 1, VS 2 in 1 act, GR 2 in 1 act; ordered pairs; see the report of the run) and `ctx` (wording of headings). In
`pdf` acts (layout-inferred structure) the key sets differ widely (FR 653, VS 538, GR 1,094 ordered missing
keys); they are never headline.

**5.8 Known limits.**
(a) Unlabelled paragraphs, unlabelled bullets and unnumbered headings are not nodes, so a difference in them is
invisible. (b) `blank` (rule 5.5) is weak evidence: an empty `<sup>n</sup>` line in one language and text in the
other (be/945.1-1 art. 12 para. 3 de; vs/935.53 art. 22 para. 3 and art. 33 para. 4 fr; gr/803.110 art. 21 para. 2 it)
is reported as `live` vs not live. (c) Articles that carry only a bold title and an `Obsolet`/`Hinfällig` footnote are
live in one language and `blank` in the other (be/211.1 art. 174, 175). (d) ctx follows heading wording and is not
language neutral (5.4). (e) PDF acts: paragraph numbers can be footnote numbers (`<sup>2</sup> Besoldung des
Personals` is read as paragraph 2), headings are inferred (`### 2012` for a date line), lists lose labels, text of an
article can sit in a neighbouring node; `sup_label_not_paragraph` and `duplicate_eid` are mostly from there. (f)
Duplicated labels in nested lists (a series `a)` repeated below `I.`, `II.`) give `duplicate_eid` in every language
(first kept). (g) `A1`-style headings and `Art. A1-1` articles are annex only by their token; `Anhang` headings
without token are matched by word. (h) A numbered heading such as `### 1 00 VERWALTUNG` (FR 122.72.21) is read as
`hd_1` (repeated: 96 duplicates in both languages). (i) The 2 GR acts with a German-only `pdf` file are
`missing_language` and not parsed. (j) `python3 -I -m unittest tests.test_parse_md_canton` cannot import `tests`
(`-I` removes the working directory from `sys.path`); use `python3 -I -m unittest discover -s tests -p
'test_parse_md_canton.py'` or `python3 -I tests/test_parse_md_canton.py`.

## 6. Primary parser rules (benjamin-arfa/swiss-law)
Authoritative description of `tools/parse_md_arfa.py` (subcommands `plan`, `parse`); tests `tests/test_parse_md_arfa.py`
(32 tests: unit tests on the literal strings below, snippets, and 18 golden acts with pinned sha256; the last six acts were added with the rung-2 fixes of 6.12). Counts are from the full
run on the snapshot of `SNAPSHOT_CANTONS` (benjamin-arfa/swiss-law `c5f9137`, files `ch/<ct>/<lang>/<number>.md`; BE 1,088 de /
1,005 fr, FR 1,598 / 1,598, VS 916 / 900, GR 669 de / 669 it). The input is untrusted third-party data: the parser only reads it.
Run `python3 -I tools/parse_md_arfa.py plan`, then `python3 -I tools/parse_md_arfa.py parse --all [--jobs N]` (or `--act be/101.1
...`, `--canton BE`). Output `.cache/cantons/primary/<ct>/<slug>/<lang>.json` (schema of section 2; extra fields `source`, `text_source`
= html|pdf), `summary.json`, `errors.jsonl` (0 errors); atomic writes, `sort_keys=True, ensure_ascii=False, indent=0`, no timestamps:
byte-identical across runs and `--jobs 1|4` (checked). Tests: `python3 -I tests/test_parse_md_arfa.py` or `python3 -I -m
unittest discover -s tests -p test_parse_md_arfa.py` (`python3 -I -m unittest tests.test_parse_md_arfa` cannot import `tests`: `-I`
removes the working directory from `sys.path`; plain `python3 -m unittest tests.test_parse_md_arfa` works).

**6.1 Front matter and plan (`data/cantons/primary_plan.json`).** Front matter is a flat YAML subset: `canton, systematic_number,
language, title, abbreviation, version_date, version_dates (history, not used), source, is_active, status_source, repealed_date,
enactment_date, category_*`. One file per act number and language (no duplicates, no older versions: `version_dates` only lists the
history the file does not contain). The plan has one entry per `<ct>/<number>` over the union of the languages present: `actid`,
`slug`, `canton`, `number`, `expected_langs` (BE/FR/VS de, fr; GR de, it), per present language `file` (relative to the clone), `source`,
`text` (html|pdf, 6.2), `version_date`, `is_active`, `repealed_date`, `status_source`, `title`, `short`, `url`, `url_origin`
(`swisslaw-git` when the act and language exist in `index.csv`: 5,173 language files; else `pattern`: 3,270, the portal pattern of the
canton, `belex.sites.be.ch/app/<l>/texts_of_law/<n>`, `bdlf.fr.ch/app/<l>/texts_of_law/<n>`, `lex.vs.ch/app/<l>/texts_of_law/<n>`,
`gr-lex.gr.ch/app/<l>/texts_of_law/<n>`; they are the only patterns in `index.csv`), `in_swisslaw_git`, `swisslaw_git_version`,
`swisslaw_git_text`; per act `class`, `in_swisslaw_git`, `in_force_conflict`. Classes, first match wins: `not_in_force` (any language
`is_active: false` or `repealed_date` set), `missing_language`, `version_mismatch` (`version_date` differs between the two languages;
`None` vs a date counts as different), `pdf` (any expected language has `text: pdf`), `html`. Counts (acts; compared = html + pdf):

| | acts | not_in_force | missing_language | version_mismatch | pdf | html | compared |
|---|---|---|---|---|---|---|---|
| BE | 1,088 | 368 | 82 | 0 | 0 | 638 | 638 |
| FR | 1,598 | 799 | 0 | 5 | 87 | 707 | 794 |
| VS | 916 | 236 | 16 | 0 | 0 | 664 | 664 |
| GR | 669 | 258 | 0 | 6 | 44 | 361 | 405 |

(`missing_language`: BE 82 and VS 16 acts have a German file only; swisslaw-git has 72 BE and 16 VS French files that are absent from this
clone. GR/FR `version_mismatch`: one language has `version_date` null or another date, e.g. gr/421.150 de null, it 1972-10-02.)

**6.2 Source origin: which `source` values mean PDF-derived text.** `source: LexFind` = text taken from the LexFind PDF/plain
rendering; `source: LexWork` and `source: LexFind+LexWork` = structured LexWork (portal) data with `**Art. n**`, paragraph and
list structure (the LexFind part contributes only metadata). Evidence (all files, counting in the body before the amendment table):
(a) structure: of the 5,638 `LexWork`/`LexFind+LexWork` files 5,612 have `**Art.` lines (24 have no article, e.g. be/153.411.101, 2 only
plain `Art. n` lines); of the 2,805 `LexFind` files none has a bold article line, 1,906 have plain `Art. n` lines, 899 no article. (b) page-break and hyphenation
artefacts per canton, `LexFind` vs `LexWork*`: form feeds BE 1,545 vs 0, FR 5,311 vs 0, GR 1,798 vs 0, VS 1,289 vs 0; lines ending
`<letter>-` (hyphenation) BE 175 vs 0, FR 2,729 vs 3, GR 8,052 vs 0, VS 4,215 vs 0; page-number lines `-N-`: VS 1,482, FR 6 vs 0. (c)
cross-tab with swisslaw-git's `text` column (acts in both): `LexFind` -> swisslaw-git `pdf` for 178 FR and 99 GR files, never `html`;
`LexWork`/`LexFind+LexWork` -> `html` for 4,091 files (BE 1,349, FR 1,444, GR 568, VS 730), **but also `pdf` for GR 169 and VS 636 files**: for these acts the LexWork
portal data is structured although swisslaw-git only had the PDF, which is why the primary source has more `html`-class acts
than the second reader (VS 664 vs 367, GR 361 vs 284). Class `html` = structured origin in every language, class `pdf` = some language
`LexFind`. Per canton, `LexFind` files: BE 505 and VS 312 (all of them acts with `is_active: false`: class not_in_force), FR 1,492 (the active ones: 87
acts of class pdf, 5 `version_mismatch`), GR 496 (44 pdf, 6 `version_mismatch`). Class `pdf` is never headline (section 4).

**6.3 In force and the extra files.** Evidence is `is_active` and `repealed_date` (the clone has no other status field):
`is_active: false` is present in 368/367 (BE de/fr), 799/799 (FR), 236/236 (VS), 258/258 (GR) files and always together with
`status_source: lexfind_catalog`; where it is absent nothing is stated (it is not `true`). `repealed_date` (16 BE, 35 FR, 16 VS, 20
GR acts) occurs only on `is_active: false` files and on no file that swisslaw-git lists. The extra files over swisslaw-git are
therefore **acts that are not in force, one file per act (no duplicates, no older versions)**: BE de 1,088 = 710 in swisslaw-git + 365
`is_active:false` not in git + 13 unmarked not in git; FR 1,598 = 811 + 781 + 6; VS de 916 = 691 + 223 + 2; GR de 669 = 419 + 250 (the
in-git parts include 3 BE, 18 FR, 13 VS, 8 GR files flagged `false`, see below). The 365-781 `is_active:false` acts are older (median `version_date` year 2000, 91% before 2021,
vs median 2022 and 43% for unmarked acts), are more often decrees (`Verordnung des Parlaments (Dekret)`: 192 of 1,661 inactive vs 61 of 2,610
unmarked) and miscellaneous (`Anderes`: 471 vs 445). Unmarked acts not in swisslaw-git (BE 13, FR 6, VS 2, GR 2 per first language): new acts in force from 2026-11-01 (BE 152.09, 152.091; VS 170.21, 170.210; FR 481.0.11) after swisslaw-git's
snapshot (2026-10-27), concordats, and FR acts without text. The catalog flag is not reliable: 3 BE, 18 FR, 13 VS, 8 GR acts have
`is_active: false` but are listed in force by swisslaw-git (e.g. gr/320.100 EG zur ZPO, version 2026-01-01); they stay
`not_in_force` here (conservative: they only shrink the compared corpus) and carry `in_force_conflict: true` in the plan, as do
2 BE, 1 FR, 2 VS `html` acts that are unmarked but absent from swisslaw-git. **Where the data does not tell**: an unmarked act is
assumed in force; there is no `is_active: true`, no `valid_until`, and swisslaw-git's list is 6 weeks older than this clone.
The compared corpus is restricted to acts without `is_active: false` / `repealed_date`.

**6.4 Lines** (structured files). The body is cut at the first heading `#  Änderungstabelle…` / `Tableau des modifications…` /
`Tabella modifiche…` (the amendment tables, never read) and the footnote definitions (`  N. [N] text`, continuation lines joined; a
trailing block, indexed by number) are cut at the end. Then line by line: `#`/`##` title lines before the first article (head; a later
`##  Anhänge` line is the list of annex documents: ctx annex, no nodes follow from it); blank; article start (6.5); paragraph number
line; bullet; table row; standalone footnote call `[n]` (belongs to the current node); standalone amendment marker `*****`
(ignored); heading; other text (own text of the current node). Footnote calls `[n]` (only when `n` is defined; else anomaly
`undefined_footnote_call` and kept as text) and amendment markers `*****` are never text; the footnote texts called from a node
(its article header and title, its own lines) are its `fn`. Typographic differences of the rendering handled: an article header
split over two lines (`**Art. 74` / `*******`), the marker inside the bold (`**Art. 93 *******` = `Art. 93` + `*****`),
`Art. T1-1` / `Art. A1-1` / `Art. 3–5 *****` as plain (unbolded) lines, and the plain article forms of 6.12 (`Art. 10c bis`, `Art. 63a bis *****`, `Art. 97a'`, `Art. Art. 56b *****`, `Art. 107.`, `Art. 6 à 77`).

**6.5 Nodes and keys.**
* *Article*: bold line `**Art. <d>**` or plain `Art. <d>` (full line, optionally `*****` or `(nouveau)`; plain lines with a suffix word, an apostrophe, a doubled prefix, a trailing dot or a `6 à 77` range only under the lookahead of 6.12). Key `art_<n>` (flat), `n` =
  `norm_designation`: lower case, spaces removed, no dots (`.` -> `_`, `'` -> `prime`, as `tools/parse_md_canton.py`, so that `Art. 1.1` -> `1_1` cannot
  collide with `Art. 11`: BE 24 and VS 32 article headings have a dot), `1er`/`Article premier` -> `1`, `3 a` -> `3a`, `63a bis` -> `63abis`, `§ 3` -> `3`,
  prefixed `T1-1` -> `t1-1`, `A1-1` -> `a1-1`, `A1-1.1` -> `a1-1_1`, `T1 - 1` -> `t1-1`. Ranges `3–5`, `33-37`
  (digits both sides), `30 - 35`, `6 à 77`, `1 – Art. 10`, `A1-1–A1-4` -> `art_3-5` etc., `id_kind` range (BE 407 nodes per
  language incl. paragraph and list ranges, FR 12, GR 6, VS 0). The article title is the line directly under the header (not blank,
  not a stub): `heading`.
* *Paragraph*: a line `^\d{1,3}[a-z]*$`, `1 bis`, `2–3` (en dash), optionally followed by `*****` or `[n]` (`1 *****`: the number of a
  repealed paragraph whose text is gone; then no text follows) -> `<article>/para_<n>`; `3 …` is the paragraph with text `…`. A
  number before the first article gives a top-level `para_<n>` (parent `""`).
* *List item*: `  * a) text` (labels `a)`, `1)`, `aa)`, `a1)`, `3bis)`; a bullet without label is text, not a node) and table rows:
  `a ***** |  text`, `b)  |  text`, `|  1\.  |  text` (+ `---|---|---` after each row, the nested list of the source) are items when the first
  cell is a label; rows of data tables (a header row whose `---|---` follows it directly) are items only for `a)`/`1.`-style labels outside
  annexes, else text (inside annexes only `a)` + text rows without a data cell are items, 6.12). Label: `a)`, `a.`, `(a)`, `1\.` -> `a`, `1`; `b–d` -> `b-d` (range). Key `<parent>/let_<label>`; nesting by label kind
  (alpha < num): a different kind is a child of the previous item, a kind already on the stack is a sibling at that level.
* *Heading*: a single-line block (not directly after a paragraph number) that begins with a designation (`3.1 Text`, `2.4a`, `II. Text`,
  `A. Text`, `T1 Text`, `A1.1 Text`, `5a Text`) **and** is followed (next non-blank line) by an article start, another such heading or a ctx marker, and
  does not end in `;`/`,`/`:`, is not a sentence (ends `.` and longer than 110 chars or with an inner `. `), is at most 600 characters, does not
  start with `=`, a digit group (`1 10 Allgemeine Verwaltung`) or `-`: key `hd_<number>` (lower case, trailing dot dropped, inner dots
  kept: `hd_3.2`, `hd_t1`, `hd_a1`, `hd_2.4a`), kind `heading`, flat, `heading` = the text. A bare dotted number (`2.4a`, `A1`, text lost in this
  rendering) is a heading too. Unnumbered headings are not nodes.
* Duplicates: first kept, the others `duplicate_eid` with `agrees=true|false; differs=<kind,des,live,ctx>`.

**6.6 live = false (repeal rules).** `text` = own text without children and footnote texts. A leaf (paragraph/item without children) is
repealed iff its text `is_stub_text`; a node with children is live iff some child is live or its own text is not a stub (containers,
literal rule); a heading is live iff some article in its span (up to the next heading of the same or smaller depth) is live or its own text is not a stub.
`is_stub_text(t)`: (1) only whitespace, `.`, `…`, `·`, `\-`, `*`, zero-width characters (`ellipsis`: `…`, `...`, `… -`; includes text-less nodes,
below); (2) an ellipsis followed by a bracket remark about obsolete law: `… (gegenstandslos gewordenes Übergangsrecht)`, `... (droit
transitoire devenu sans objet)`, `(diritto transitorio divenuto privo di oggetto)` (`ellipsis+obsolete_remark`); (3) one repeal word at the start,
`aufgehoben(e|er|en|es|em)`, `abrogé(e)(s)`, `abrogato|a|i|e`, optionally in `()`/`[]` and with a `durch|par|dal|am ...` tail, whole text at most 100
characters and not ending in `:` (`repeal_word`; `Aufgehoben werden:`, `Sont abrogés:`, `Abrogation`, `und 3 …` are not stubs). Node with no text, no children and
a marker `*****` or a footnote call on its lines (`1 *****`, `**Art. 5 *****` + nothing, `[3]` alone) is an explicit stub; with none of them it is
`live=false` as well (literal rule) and reported as anomaly `empty_not_stub`. Counts of repealed nodes (all parsed files; in brackets
the part of `html` acts by stub form `ellipsis / obsolete_remark / repeal_word / no text / headings without live article`):
BE de 1,762 (1,636 / 0 / 0 / 33 / 93), BE fr 1,762 (same); FR de 1,544 (html 1,532: 1,425 / 35 / 0 / 14 / 58), FR fr 1,549 (1,532: 1,432 /
35 / 0 / 7 / 58); VS de 1,792 (1,736 / 0 / 0 / 19 / 37), VS fr 1,792 (1,737 / 0 / 1 / 17 / 37); GR de 1,158 (1,074 / 0 / 0 / 57 / 22; + 5 `… \-` and `\-` items), GR it
1,158 (1,072 / 0 / 0 / 59 / 22). In `html` acts the only repeal word is VS fr `Abrogé *****` (vs/172.230 art. 32 para. 1; German `1 *****`): the repeal is
expressed by `…` (BE, FR, GR, VS) or by the marker alone. Repeal words occur in `pdf` acts (`aufgehoben.`, `Abrogé.`, `Abrogata`).

**6.7 ctx.** `preamble` = lines before the first heading or article (no nodes there, except numbered paragraphs before the first article: BE 5,
FR 1 nodes), `body`, `transitional_final`, `amending`, `annex`; anchored at the start; the heading text without its enumeration (`3.1`, `II.`,
`T1`, `A1`) decides. A stack `(depth, ctx)` over the numbered and marker headings (depth = number of dotted parts): a heading removes entries of
depth >= its own, takes its own marker ctx, else the one below, else `body`; `annex`/`preamble` are sticky; an unnumbered heading line that carries
a marker (and is followed by an article or heading) sets the ctx without being a node; the article title sets the ctx of that article and its
paragraphs/items (not of the following ones; `annex` only from headings). Prefix rules: heading or article designation `T<n>` -> transitional_final,
`A<n>` -> annex (when no text rule applies). Markers: transitional_final = `Übergangs…`, `Schluss-`, `Schlussbestimmung…`, `Schlussvorschrift…`, `Schlusstitel`,
`Abschliessende Bestimmung…`, `Dispositions transitoires|finales`, `Droit|Régime|Règle(s)|Mesure(s) transitoire(s)|finale(s)`, `Disposizione|i
transitoria|e|i|o|finale|i`, `Diritto|Regime|Norma|Misure transitori…|finali`; amending = `Aufhebung|Änderung [und ...] [des|von] bisherigen|geltenden|bestehenden Rechts`,
`... [von|eines] [anderen|gesetzlichen] Erlass(es|en)`, `Abrogation|Modification [et ...] du droit en vigueur|actuel|existant|antérieur`, `... d'(un) acte(s)|texte(s) [législatif(s)]`,
`Abrogazione|Modifica [e ...] del diritto vigente|previgente|in vigore|finora vigente`, `... di altri atti|atti normativi`, and the bare words `Aufhebung`,
`Änderung`, `Abänderung`, `Abrogation`, `Modification`, `Abrogazione`, `Modifica` (optionally ` – ...`; the French titles say `Abrogation` where the German says
`Aufhebung bisherigen Rechts`); annex = `Anhang|Anhänge|Annexe(s)|Allegato|i|Anlage|Beilage`. `Inkrafttreten`/`Entrée en vigueur` stay `body`. Counts of nodes per ctx (body /
transitional_final / amending / annex / preamble): BE de 82,983 / 4,935 / 1,989 / 1,629 / 5, fr 82,971 / 4,931 / 2,011 / 1,616 / 5; FR de 75,674 / 2,774 / 1,903 / 1,327 / 1, fr 75,994 /
2,772 / 1,886 / 1,281 / 1; GR de 39,779 / 1,545 / 364 / 325 / 0, it 39,777 / 1,544 / 377 / 301 / 0; VS de 77,773 / 3,564 / 556 / 1,321 / 0, fr 77,762 / 3,518 / 594 / 1,340 / 0. In `html`
acts the languages still disagree on ctx for a common key in BE 102 of 91,530, FR 119 of 77,626, VS 193 of 83,214, GR 22 of 41,249 (heading wording: `Aufhebung
bisherigen Rechtes`/`Abrogation d'un texte législatif` in different places of a hierarchy); ctx != body is kept apart anyway.

**6.8 Class `pdf` (plain text of LexFind).** `parse_plain`: only articles (`Art. <d>` alone or followed by 2+ spaces and the title) and numbered paragraphs written
`<n> text` at the start of a line, accepted only in sequence (1, 2, 3, ...); no items, no numbered headings; the ctx from title lines; form feeds removed. Not
reliable for layouts with margin columns (GR: 20 of 44 acts give no node; FR 23/19 of 87). Counts: FR de 4,053 / fr 4,308 nodes, GR de 764 / it 750. Never headline.

**6.9 Anomalies** (`{type, eid, detail}`): `duplicate_eid` (all parsed files, de/fr; GR de/it): BE 70/77, FR 265/279, GR 15/14, VS 12/12 (html acts: BE 20 acts, of which 14 with `agrees=false`;
FR 6 / 2; GR 3 / 2; VS 6 / 4; before the fixes of 6.12: BE 122/129 (23 / 14), FR 269/283 (8 / 2), GR 21/20 (5 / 3), VS 13/13 (7 / 4): quoted articles inside transitional provisions (be/661.11 T4: `Art. 16` inside `Art. T4-1`), repeated `a)` in separate data tables, `Art. 1.1`
vs `Art. 11`, numbered headings `1`, `2` in classification tables; acts with `agrees=false` must be kept apart, section 4); `empty_not_stub` (BE 12/11, FR 209/211 incl.
pdf 200/210, VS 2/2: a number or title with no text and no marker: be/945.1-1 art. 12 para. 3 de, 7 BE acts, 6 FR acts, 2 VS acts in html); `no_nodes` (BE 9 acts per language,
FR 23/19 pdf, GR 20/20 pdf: acts without articles, e.g. be/153.411.101, be/430.261.11); `undefined_footnote_call` (0); `parent_missing` (0); `unparseable_designation` (0).

**6.10 Result for the compared acts.** Key sets of the language versions for the 2,370 `html` acts (BE 638, FR 707, VS 664, GR 361): FR, VS, GR 0 differences in both directions;
BE 15 `missing` (de->fr 11, fr->de 4) and 3 `repealed_live` (de->fr 2, fr->de 1) in 3 acts. Every difference was checked in the source: be/661.11 (`Art. T4-1`/`T4-2` and the
quoted `Art. 16` appear in a different order in the two renderings: art_t4-1 stub in de, text in fr; 13 missing keys, 2 `repealed_live`), be/661.521.1 (`5a Veranlagungsverfahren ... *****` is a
heading `hd_5a` in de, but `5a *****` (text lost) reads as paragraph `art_7/para_5a` in fr: the rule cannot tell them apart), be/945.1-1 (`art_12/para_3`: number without text in the
German file, text in the French file). Patterns (BE; ordered pair; count; example act): de->fr missing `art_tN-N/para_N/let_L` 6 (be/661.11), `art_tN-N/para_N` 4 (be/661.11), `hd_Nx` 1
(be/661.521.1); fr->de missing `art_N/para_N/let_L` 2 (be/661.11), `art_tN-N/para_N` 1 (be/661.11), `art_N/para_Nx` 1 (be/661.521.1); `repealed_live`
de->fr `art_tN-N` 1 (be/661.11), `art_N/para_N` 1 (be/945.1-1), fr->de `art_tN-N` 1 (be/661.11). Agreement with `tools/parse_md_canton.py` (`.cache/cantons/parsed`, acts and
languages present in both with equal version and swisslaw-git `text: html`; share of the primary keys that the second reader also has / of the second reader's keys the primary has /
files with identical key sets): BE 99.63% / 99.02% / 78.5% (1,256 files), FR 99.76% / 99.50% / 91.8% (1,398), GR 99.87% / 98.52% / 84.4% (540), VS 99.79% / 99.51% / 79.2% (702).
Residual differences are the second reader's nested numeric items (`let_a/let_1_2`, `let_N_N`) and numbered headings its rendering has and the primary lacks (BE `hd_N` 162), and
the primary's `art_a1-1/para_n/let_n` annex rows (BE 146) and `Art. 33-37`-style tables.

**6.12 Rung-2 fixes (2026-12-11).** Three gaps found by comparing 60 `html` acts per canton with the second reader and the portal pilot; each
changes only the shapes below (checked by diffing the parsed JSON of all 5,002 files before and after: nothing else moves; tests
`Rung2Fixes` and `test_rung2_*`). (1) *Non-bold article lines.* A line that is only an article designation, not bold and not taken by the
plain rule of 6.4, starts an article when it follows a blank line, has at most 59 characters and matches `Art.|Artikel|Article|Articolo|§`
+ optional second prefix + a designation (`10c`, `63a`, `A1-1`) with an optional apostrophe and suffix word (`bis`, `ter`, `quater`, ...), optionally a
range (`–`, `-`, `à`, `au`), an optional `.` and an optional `*****`, **and** the next non-blank line is a short title (at most 150 characters, not a
paragraph number, bullet, table row, marker, footnote call or article start) followed, after optional blank lines, by a paragraph-number line (`1`, `2 …`);
or the next non-blank line is a lone repeal stub (`… [4]`). The title becomes the `heading` of the article (as under a bold article) and sets its ctx
by the title rule. `Art. 10c bis` gives `art_10cbis`. Quotations in amending text do not qualify: `Art. 862:` (colon), `Artikel 66 gilt sinngemäss.` (sentence),
a designation glued to the line above, a designation followed by text without paragraph structure; the bold `**Art. 16**` quoted in be/661.11 `Art. T4-1`
is read as before (the de/fr key differences of that act are unchanged: 13 missing, 2 `repealed_live`). The corpus has the shape in 6 acts: fr/431.0.1
(`Art. 10c bis`), fr/214.5.1 (`Art. 107.`), fr/122.0.4 (`Art. 6 à 77`), gr/210.100 (`Art. 63a bis *****`, `Art. 63a ter *****`), gr/720.000 (`Art. 97a' *****`),
vs/170.2 (`Art. Art. 56b *****`); the paragraphs of these articles were attached to the previous article (duplicates, first kept), they now sit under their own article.
(2) *Item rows with an amendment marker and nested rows.* A table block counts as a data table (header row + one `---|---`) only if its first row
does not start with `|` **and** the separator is the block's second line. The lists `a ***** |  text`, `b ***** |  text`, `c ***** |  text`, `|  1\. ***** |  text`
+ `---|---|---`, `d ***** |  text` (be/661.11 art. 229; the same layout in 21 more BE acts and in vs/822.201) were read as a data table whose bare labels `a`, `b`
were text and whose nested `1\.` rows became `let_1`, `let_2` directly under the paragraph; they are now `let_a` .. `let_d` with `let_c/let_1`, `let_c/let_2`.
(3) *Annexes.* GR annex articles (gr/430.300 `art_a1-1` .. `art_a1-4`: 21 official keys per language) are **not in the file**: the Markdown holds only the link line of the list
`##  Anhänge` / `Allegati` (`* [Anhang 1 *****: Höchstanrechenbare Gehaltsansätze (Art. 9 Abs. 1)](https://www.gr-lex.gr.ch/api/annex_document_dictionaries/7945)`),
the annex itself is a separate annex document of the portal (no `Art. A1-n` line in the file; of the GR files only 2 have such lines, and they are read). They cannot be parsed
and stay a coverage limit (GR pilot: 90.1% of the official keys). The shape that is in the file and was lost: in annexes the rows of a table were all text; a row `a)  |  text  |`
(label with `)` and text only, no data cell) is now an item (vs/540.101 annex 1 `art_a1-1/para_3/let_a`, `let_b`, as on the portal; fr/121.1, fr/770.32), while tariff rows
with a data cell (`|  a)  |  Motorfahrrad  |  Fr. 21`) and numbered rows (`1\.`, `1.1.`) stay text.
Effect (nodes per canton and language, before -> after): BE de 91,541 -> 91,710 and fr 91,534 -> 91,703 (+169 each: fix 2), FR 81,679 -> 81,695 and 81,934 -> 81,950 (+16: fix 1 +7, fix 3 +9),
GR 42,013 -> 42,022 and 41,999 -> 42,008 (+9: fix 1), VS 83,214 -> 83,233 (+19: fix 1 +2, fix 2 +15, fix 3 +12, the last two overlap in vs/822.201). Key differences between the languages
in `html` acts (ordered pairs): unchanged, BE 15 `missing` and 3 `repealed_live` in 3 acts, FR/GR/VS 0. Rung 2 (60 acts per canton, `tools/rung2_cantons.py`): BE keys in common
99.18% -> 99.20% of the primary's / 99.47% -> 99.58% of the second reader's, identical key sets 98 -> 100 of 116 files; FR 99.91% -> 99.94% / 99.86% -> 99.95%, 108 -> 110 of 118; VS and GR unchanged.
Portal pilot (12 acts, `tools/pilot_cantons.py`, cached portal records only): official keys found BE 99.51% -> 99.72% (only_official 19 -> 11, the rest is the T4 artefact of be/661.11),
VS 99.69% -> 100%, FR 100%, GR 90.14% (unchanged: the annex documents). gr/210.100 had conflicting duplicate eids (`Art. 63a bis` paragraphs under `Art. 63a`); it has none now and enters the compared corpus
(GR compared provisions 37,543 -> 38,298).

**6.11 Known limits.** (a) Unnumbered paragraphs/headings and plain bullets are not nodes. (b) `5a *****` is a paragraph or a heading (6.10). (c) `empty_not_stub` nodes are
`live=false` by the literal rule but have no marker: weak evidence (the rendering may have lost the text); keep apart like the federal `lbl_tab` limit. (d) Heading detection
is heuristic (lookahead to an article start): a numbered classification line can become `hd_1`; ctx differs between languages in about 0.1-0.2% of common keys. (e) Items in data
tables of annexes are text (except `a)` + text rows, 6.12). (f) `Art. 97a'` -> `97aprime` and `Art. 1.1` -> `1_1` follow the second reader (the frozen spec only says: no dots). (g) The amendment tables, annex documents and PDF-embedded annexes are never read. (h) The in-force
determination rests on the LexFind catalog flag (6.3): 42 acts flagged `false` are in force in swisslaw-git. (i) The plain parser (6.8) is best effort. (j) A trailer after the last
article (`Bern, 12. September 1984 ...`) is appended to the text of the last node, so a repealed last article followed by a signature block reads live. (k) GR annex documents (and those of the other cantons that are only a link line under `##  Anhänge`) are not in the primary Markdown (6.12); the portal's `art_a1-n` keys of such acts have no counterpart. (l) Tariff and data rows of annex tables stay text.

## Text checks (dates, references, official status)

Added 11 Dec 2026 (owner's brief: both checks, plus the official status of citing acts and cantonal-to-cantonal references; no repeated-word check).

1. **Act set and text.** The act versions of the numbering check (`results/cantons/consistency/acts.csv`), read from the same source and cache (`tools/cantonal_text.py`). Each act becomes segments `(where, kind, text)`: `where` = provision as printed, `kind` = `body` (title, preamble, articles, annexes) or `note` (footnotes, change tables, modification histories, "Entrée en vigueur" lines).
2. **Official status** (`tools/cantonal_status.py`). LexWork cantons: portal index with repealed acts (`lightweight_index?show_abrogated=true`) and, per repealed act, its record (`abrogated_dates_str`; the effective date after "per"/"au"/"con effetto"). GE/VD/TI: page status line / repeal class / official index of acts in force (no dates). NE, ZH, JU, SZ: not read. A finding in a citing act that is not officially in force is its own class.
3. **Dates** (`tools/cantonal_dates.py`). Day (1–2 digits, "1er", "1°"), month name or usual abbreviation of the text's language, optional 4-digit year (0 = none), on one line. Classes: 0 body, 1 note, 2 cited title (after "vom/du/del", with a year, a law noun earlier in the same sentence). Kernel: `ChLaw/Dates/Basic.lean`. Every finding is checked on the official portal.
4. **References to federal acts** (`tools/cantonal_fedrefs.py`). Article chains of the federal Tier B grammar attached to a federal act (abbreviation, name, SR number, dated title, or a preceding title with a colon), SR numbers anywhere, dated federal titles in the body. Name index over every Fedlex act (in force or not; `tools/fedlex_meta.py`). Shared names/abbreviations/SR numbers: a written date decides, else the single act in force (`shared = 1`), else unresolved. Unresolved (never guessed): abbreviation, short title or collection number of an act of the citing canton; a cantonal adjective after the name; a generic name; an article number past the federal act's last article; a provision level not modelled in the federal tree. Kernel: `ChLaw/Refs/Basic.lean` `refStatus` (federal index + federal tree in the citing language).
5. **References to cantonal acts** (`tools/cantonal_canrefs.py`). Systematic-collection prefix + number (per canton, `PREFIX`), dated titles (enactment date + a shared title word), abbreviations after "§ n"/"Art. n" that are not federal short titles. Kernel: the federal `linkStatus`/`linkReport` over a per-canton index (`ChLaw/Refs/Cantons/IX_<CT>.lean`, `indexOk` proved).
6. **Classes, never merged.** Check 2: act_repealed, act_no_longer_in_sr, act_status_unknown, article_repealed, article_absent, act_outside_corpus, recent_lt_1y (repealed < 365 days before the snapshot). Check 3: target_repealed, target_not_found, recent_lt_1y. Kept apart in both: in_repeal_amend_or_transition_clause, note_*, citing_not_in_force / citing_status_unknown. Unresolved is reported, not judged.
7. **Precision.** Fixed seed 20261211, 30 per check × language × publishable class (all when ≤ 30), three blind AI seats (`council/textrefs/`), majority vote; published as findings only at ≥ 90 %, otherwise unverified candidates with the Wilson interval.
