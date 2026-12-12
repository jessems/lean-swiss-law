# The German reference faults as VLRS rows

`results/faults.jsonl` gives the 496 German plain-text references of `results/tierb_refs_de.csv.gz` in class `target_repealed` (321) or `target_missing` (175) one row each, with the columns of [VLRS 0.1.0-beta.1](https://github.com/checkablelaw/vlrs), core section 10.2. A `target_repealed` reference is a `refToInactive` row and a `target_missing` one a `danglingRef` row. Each row adds what the CSV doesn't state: the day the citing provision took the words it has now (S, `source_in_force_from`), the day the cited provision ended (`target_ended_on`), and the German XML of the citing act on D that was read, with the sha256 of its bytes (`source_rendition`, `source_fingerprint`).

| Result | `target_repealed` | `target_missing` | All |
|---|---:|---:|---:|
| Ended after S: it worked when written and broke later | 133 | 24 | 157 |
| Ended before S | 30 | 2 | 32 |
| Ended on S | 17 | 3 | 20 |
| Dangling: no version Fedlex holds prints it | 18 | 31 | 49 |
| Printed on D: Fedlex prints the target today | 32 | 0 | 32 |
| Undetermined | 91 | 115 | 206 |
| All | 321 | 175 | 496 |

## Where the rows come from

They come from a recheck of `results/tierb_refs_de.csv.gz` at `4a90f95`, run with the Fedlex reader of [checkablelaw/vlrs, `runs/ch`](https://github.com/checkablelaw/vlrs/tree/main/runs/ch), unchanged, with two parsers for your eIds. The CSV and `results/acts.csv` are byte for byte the same at `396d780`. Each row names its line in the CSV (`their_line`), your class, reason and context, so every row leads back to your finding.

## What the rows rest on

- D is 2026-12-10, your `SNAPSHOT`. Fedlex was read on 2026-12-11, in German only.
- Every result is mechanical: a program computed it from Fedlex's versions and notes. Your README marks these references as unverified candidates, and nobody has reviewed the rows either, so they make no precision claim.
- Fedlex's versions often start after the citing text took its words. For 298 rows S comes from the amendment notes instead, and the explanation says so.
- The 32 'printed on D' rows have no `resolution`. For 31 of them the target is a range of articles, and a range counts as printed when any article in it is printed, so these rows don't show that your finding is wrong.
- The 206 undetermined rows have no `resolution` either, and `run_case` says why. For 104, Fedlex's first version of the cited act comes after S (`undetermined_because` `source_before_coverage`). For 52, the run can't parse the target, mostly ranges with letter suffixes or combined eIds such as `art_75_77`. For 47, the citing text sits outside any article, such as an annex. For 2, the cited act isn't in your list. For 1, the notes give no date for S.
- Every row carries `not_authentic`: only the AS is binding, by Art. 15 PublG. Fedlex states no hash, so the sha256 names the bytes read.
- The rows carry no statute text, only Fedlex's dates and addresses, unchanged, in columns of their own. As Art. 49 para. 1 let. c PublV asks: Dies ist keine amtliche Veröffentlichung. Massgebend ist allein die Veröffentlichung durch die Bundeskanzlei.
- `controls/seeded.jsonl` and `results/references.jsonl` are empty: `check law` reads both and fails when one is missing, and this run has no seeded controls.
- `formalisation.json` claims no conformance level: VLRS has no annex for Fedlex yet. The rows are under CC0 1.0.

## Check it

```
check law vlrs
```

[Checkable CLI](https://github.com/checkablelaw/checkable-cli) 0.1.0 checks every row against the standard's schemas and exits 0 when all pass. The standard's own checker, `checker/run vlrs` in the VLRS repository, prints the same lines.
