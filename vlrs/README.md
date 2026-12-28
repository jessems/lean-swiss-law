# The German reference faults as VLRS rows

`results/faults.jsonl` gives the 496 German plain-text references of `results/tierb_refs_de.csv.gz` in class `target_repealed` (321) or `target_missing` (175) one row each, with the columns of [VLRS 0.1.0-beta.1](https://github.com/checkablelaw/vlrs), core section 10.2. Where Fedlex decides, a row's kind follows Fedlex: `refToInactive` when the target ended, `danglingRef` when no version prints it. That differs from your class in 41 rows: 29 `target_missing` references name a provision that Fedlex shows ended, and 12 `target_repealed` ones name a provision that no version Fedlex holds prints. Where Fedlex doesn't decide, a `target_repealed` reference is a `refToInactive` row and a `target_missing` one a `danglingRef` row. Each row adds what the CSV doesn't state: the day the citing provision took the words it has now (S, `source_in_force_from`) and the day the cited provision ended (`target_ended_on`). The 433 rows whose citing act the run read also name the German XML of that act on D, with the sha256 of its bytes (`source_rendition`, `source_fingerprint`). The other 63 stop before that read: 61 targets the run can't parse and 2 acts not in your list.

| Result | `target_repealed` | `target_missing` | All |
|---|---:|---:|---:|
| Ended after S: it worked when written and broke later | 146 | 24 | 170 |
| Ended before S | 30 | 2 | 32 |
| Ended on S | 17 | 3 | 20 |
| Dangling: no version Fedlex holds prints it | 12 | 31 | 43 |
| Printed on D: Fedlex prints the target today | 32 | 0 | 32 |
| Undetermined | 84 | 115 | 199 |
| All | 321 | 175 | 496 |

## Where the rows come from

They come from a recheck of `results/tierb_refs_de.csv.gz` at `4a90f95`, run with the Fedlex reader of [checkablelaw/vlrs, `runs/ch`](https://github.com/checkablelaw/vlrs/tree/main/runs/ch), unchanged, with two parsers for your eIds. The CSV and `results/acts.csv` are byte for byte the same at `396d780`. Each row names its line in the CSV (`their_line`), your class, reason and context, so every row leads back to your finding.

## What the rows rest on

- D is 2026-12-10, your `SNAPSHOT`. Fedlex was read in German only, on 2026-12-11, and one file behind jsl-286 on 2026-12-13, as that row's `as_known_on` says.
- Every result is mechanical: a program computed it from Fedlex's versions and notes. Your README marks these references as unverified candidates, and nobody has reviewed the rows either, so they make no precision claim.
- Fedlex's versions often start after the citing text took its words. Where they do, S comes from elsewhere, and the explanation says where: from an amendment note on the citing unit in 110 rows, from one on the heading above it in 38, and in 128, where no note dates a change to the unit, from the act's own entry into force.
- The 32 'printed on D' rows have no `resolution`. For 31 of them the target is a range of articles, and a range counts as printed when any article in it is printed, so these rows don't show that your finding is wrong.
- The 199 undetermined rows have no `resolution` either, and `run_case` says why. For 73, Fedlex's first version of the cited act comes after S, and none of the versions read prints the target (`undetermined_because` `source_before_coverage`). For 16, Fedlex holds no German XML version of the act in force under the SR number cited on S (`target_regulation_unread`). For 2, no act Fedlex files under the SR number cited was in force on S (`target_not_in_register`). For 61, the run can't parse the target: 52 are ranges, such as `art_3/para_4..art_3/para_6`, and 9 are joint paragraph eIds, such as `art_24/para_4_5`. For 38, the citing text sits outside any article, such as an annex (`source_outside_units`). For 5, the run can't find the citing unit, `disp_u13/art_6` of SR 220, in the version on D. For 2, the cited act isn't in your list. For 2, the notes give no date for S.
- Every row carries `not_authentic`: only the AS is binding, by Art. 15 PublG. Fedlex states no hash, so the sha256 names the bytes read.
- The rows carry no statute text, only Fedlex's dates and addresses, unchanged, in columns of their own. As Art. 49 para. 1 let. c PublV asks: Dies ist keine amtliche Veröffentlichung. Massgebend ist allein die Veröffentlichung durch die Bundeskanzlei.
- `controls/seeded.jsonl` and `results/references.jsonl` are empty: `check law` reads both and fails when one is missing, and this run has no seeded controls.
- `formalisation.json` claims no conformance level: VLRS has no annex for Fedlex yet. The rows are under CC0 1.0, except `their_class`, `their_ctx` and `their_reason`, which copy your CSV and stay under this repository's MIT licence.

## Check it

Nothing here runs in CI. To check the rows by hand, download the binary for your platform from the [Checkable CLI 0.1.0 release](https://github.com/checkablelaw/checkable-cli/releases/tag/v0.1.0), compare its sha256 with the release's `SHA256SUMS`, and run it from the repository root:

```
check law vlrs
```

[Checkable CLI](https://github.com/checkablelaw/checkable-cli) 0.1.0 checks every row against the standard's schemas and exits 0 when all pass. The standard's own checker, `checker/run vlrs` in the VLRS repository, prints the same lines.
