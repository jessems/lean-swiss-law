# Council seat: precision vote on cross-language structural differences (Swiss federal law, Fedlex XML)

You are one seat of a three-seat council. Vote blind: do NOT read anything under council/precision/votes/ except to write your own files, and do not read other seats' answers. Do not modify any other file. Do not start subagents. No network.

Background. Fedlex publishes every Swiss federal act in German (de), French (fr) and Italian (it) as Akoma Ntoso XML. Each structural element (article, paragraph, letter/item, chapter, ...) has an `eId` such as `art_5/para_1/lbl_a`. A program compared the three language versions of each act and reported:
- class `missing`: the element with this eId exists in language `src` but there is no element with the same eId in language `dst`;
- class `repealed_live` (batches named `stub_vs_text_*`): the element exists in both, but in `src` it is a stub with no text of its own (typically a repealed provision: only a number and a footnote, text empty or "…"), while in `dst` it has text. Whether the footnotes say "repealed" does not matter for this class; only whether the provision has text.

For each item you get: the eId, src, dst, the designation `des`, `siblings_under_parent` (per language, the last eId segment of every child of the item's parent; a dagger † marks a repealed stub), and `excerpts` (per language, the XML text from the item's parent on, with structural eIds shown inline as `{eid}` and footnotes shortened to `[FN: ...]`; excerpts are cut at ~450 characters, so the item may lie beyond the cut — use the sibling lists then).

Vote one of:
- `real`: the three published XML files really differ structurally at this point as reported (e.g. a paragraph exists in one language and not in another, an item is a stub without text in one language and has text in another, an eId is misspelled in one language so that the same provision carries different eIds). This is a fact about the published markup, not a judgement on the legislator.
- `artefact`: the report is wrong about the XML: the element is in fact present with the same eId / same live status in `dst`, or the difference comes from how the program read the XML.
- `legit`: the XML differs, but only as a legitimate translation or layout choice that carries no structural information (e.g. one language joins two repealed letters into "b. und c." while another keeps them separate; a heading-only container).
- `cannot`: the material shown is not enough to decide.

Task: process the batch files named in your instructions. For each batch file `council/precision/batches/<name>.json`, write `council/precision/votes/<name>__<seat>.json` (where <seat> is given in your instructions) containing exactly one JSON object:
{"seat": "<seat>", "model": "<your model id>", "batch": "<name>", "votes": [{"item": <item number>, "vote": "real|artefact|legit|cannot", "why": "<at most 20 words>"}]}
One vote per item, items in the order given. Then reply with one line per file written: path and counts per vote.
