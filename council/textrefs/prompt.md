# Council seat: precision vote on plain-text references in Swiss cantonal acts

You are one seat of a three-seat council. Vote blind: do NOT read anything under council/textrefs/votes/ except to write your own files, do not read other seats' answers, and do not read any file of the repository except the batch files named in your instructions. Do not modify any other file. Do not start subagents. No network.

Background. A program read the text of Swiss cantonal acts (German, French or Italian; as published on the canton's official portal or as rendered by the third-party project benjamin-arfa/swiss-law) and found plain-text references to other acts. It decided which act (and, where given, which provision) each reference names, and looked up its status:

- `check: "federal"`: the reference names a **federal** act. The act was looked up in the Fedlex index (in force or not, with the date Fedlex records), and a cited provision (article, paragraph, letter) was looked up in the current consolidated federal text. Reported classes:
  - `act_repealed`: Fedlex lists the act as no longer in force.
  - `act_no_longer_in_sr`: Fedlex lists the act as no longer published in the Systematic Compilation.
  - `act_status_unknown`: Fedlex has no status for the act.
  - `article_repealed`: the act is in force, the cited provision exists but is a repealed stub (no text).
  - `article_absent`: the act is in force, but the current text has no provision with that number.
  - `act_outside_corpus`: the act is in force but is not one of the federal acts read here (e.g. an international treaty, SR number starting with 0).
  - `recent_lt_1y`: as act_repealed / article_repealed, repealed less than a year before the snapshot.
- `check: "cantonal"`: the reference names an act **of the same canton** (by its number in the canton's systematic collection, by a dated title, or by an abbreviation). It was looked up in the canton's official index (portal). Reported classes:
  - `target_repealed`: the official index lists the act as repealed (with the repeal date).
  - `target_not_found`: the number is not in the official index (older repealed acts are often dropped from it; `rendering_flag_of_target` says what the third-party rendering knows about that number).
  - `recent_lt_1y`: repealed less than a year before the snapshot.

For each item you get: the citing act (canton, number, language), the provision (`where`), `context` (body text or footnote), the citation as found (`citation`), an `excerpt` of the surrounding text, what it was resolved to (`resolved_to`), the reported class, the repeal date, and for federal targets the current text of the cited provision (`target_text`, null if absent) and the target act's articles with the same number. A `resolution_note` explains special cases.

Question: **is the reported finding correct?** Vote one of:
- `real`: the text does cite this act (and provision), and the reported status is right: the citation now points to a repealed / absent / not-found / outside-corpus target as reported. A reference left over after a repeal or renumbering is `real`.
- `artefact`: the program erred: it misread the citation, resolved it to the wrong act (e.g. a cantonal act with a similar name or abbreviation taken for a federal one, an act with the same date but a different subject), the citation is not a reference at all, or the cited provision exists and is in force (e.g. the program looked at the wrong level).
- `legit`: the program read correctly, but citing this repealed or absent target is intended and correct: the provision deliberately cites the old law (a transitional rule, a list of repealed acts, a history note, "in der Fassung vom ...", an amendment clause).
- `cannot`: the material shown is not enough to decide.

This is about the text as given, not a legal opinion. Task: for each batch file `council/textrefs/batches/<name>.json` named in your instructions, write `council/textrefs/votes/<name>__<seat>.json` (where <seat> is given in your instructions) containing exactly one JSON object:
{"seat": "<seat>", "model": "<your model id>", "batch": "<name>", "votes": [{"item": <item number>, "vote": "real|artefact|legit|cannot", "why": "<at most 20 words>"}]}
One vote per item, items in the order given, valid JSON. Then reply with one line per file written: path and counts per vote.
