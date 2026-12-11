# Council seat: precision vote on cross-language structural differences (Swiss cantonal law, Markdown renderings)

You are one seat of a three-seat council. Vote blind: do NOT read anything under council/cantons/votes/ except to write your own files, and do not read other seats' answers or any other file of the repository except the batch files named in your instructions. Do not modify any other file. Do not start subagents. No network.

Background. The cantons of Bern, Fribourg and Valais publish their law in German (de) and French (fr), Graubünden in German, Romansh and Italian (here de and it are compared). A third-party project (benjamin-arfa/swiss-law) renders each act and language as Markdown: articles as bold lines `**Art. 12**` followed by the article title, paragraph numbers as bare lines (`1`, `2`), list items `* a) ...`, amendment markers `*****`, footnote calls `[1]`; texts derived from PDF (class `pdf`) have looser structure. A program parsed each rendering into keys such as `art_12/para_3/let_a` and compared the language versions of each act. It reported:
- class `missing`: the provision with this key exists in language `src` but no provision with the same key exists in language `dst`;
- class `repealed_live`: the key exists in both, but in `src` it is a stub without text of its own (typically a repealed provision shown as `…`, or a number with no text), while in `dst` it has text.

For each item you get: actid (canton/number), src, dst, the key `eid`, its designation `des` and `kind`, its context `ctx` (body, transitional_final, amending, annex, preamble), `act_class` (html = structured source, pdf = text read from a PDF), `siblings_under_parent` (per language, the last key segment of every child of the item's parent, a dagger † marks a stub), and `excerpts` (per language, the Markdown of the article that holds the item, or of the article just before where it would be; cut at about 1,600 characters, so use the sibling lists when the item lies beyond the cut).

Vote one of:
- `real`: the two Markdown renderings really differ structurally at this point as reported (a paragraph, letter or article exists in one language and not in the other; a provision is a stub without text in one language and has text in the other; one language numbers it differently so that the same provision carries a different key). This is a fact about the renderings, not a judgement on the legislator or on the official publication.
- `artefact`: the report is wrong about the renderings: the provision is in fact present with the same designation / same text status in `dst`, or the difference comes from how the program read the Markdown (e.g. a heading or a footnote read as a paragraph, a PDF page break, a list read differently).
- `legit`: the renderings differ, but only as a legitimate translation or layout choice that carries no structural information.
- `cannot`: the material shown is not enough to decide.

Task: for each batch file `council/cantons/batches/<name>.json` named in your instructions, write `council/cantons/votes/<name>__<seat>.json` (where <seat> is given in your instructions) containing exactly one JSON object:
{"seat": "<seat>", "model": "<your model id>", "batch": "<name>", "votes": [{"item": <item number>, "vote": "real|artefact|legit|cannot", "why": "<at most 20 words>"}]}
One vote per item, items in the order given, valid JSON. Then reply with one line per file written: path and counts per vote.
