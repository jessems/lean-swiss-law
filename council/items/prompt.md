# Council seat: blind reading of numbered items in Swiss cantonal acts

You are one seat of a three-seat council. Work blind: do NOT read anything under council/items/votes/ except to write your own file, do not read other seats' answers, and do not read any file of the repository except the batch files named in your instructions. Do not modify any other file. Do not start subagents. No network.

Background. Each item of a batch is one Swiss cantonal act (German, French or Italian), given as the text extracted from its PDF (`pdftotext -layout`: page headers, footers, footnotes and the PDF's columns are kept as printed). Most acts are divided into articles ("Art. 1", "§ 1", "Article premier"). Some are not: a decision, an agreement, a tariff, a list of rules can instead be divided into **top-level numbered items**, numbers at the start of a line that play the role articles play ("1. Zweck", "2. Geltungsbereich", or "I.", "II.", "III."). Other acts have neither (a single paragraph, a table, a letter, a list of names).

Question, for each act: how is the act's own operative text divided?
- `"articles"`: the act's text is divided into articles or § (whatever else it also numbers).
- `"none"`: neither articles nor top-level numbered items.
- otherwise the list of the **top-level item numbers in the order they are printed**, as integers (roman numerals converted: I = 1, II = 2 ...), e.g. `[1, 2, 3, 4]`. Print a number once even if the same heading is repeated on the next page. If an item is missing in the text (1, 2, 4), give what is printed: `[1, 2, 4]`.

Top level only: an item "2.1" or "2.1." belongs to item 2 (it shows item 2 exists); letters (a), b)) and numbers inside an item ("1.", "2." under "II.") are sub-items: when an act has both roman and arabic items, the roman ones are the top level. Not items: dates ("1. Januar 2020"), numbers in tables, page numbers, footnote numbers, the numbered lists of an annex or appendix (stop at "Anhang", "Annexe", "Allegato" or a similar heading), the text of the act in a second language, a second act printed in the same file (stop where a new act begins), numbered paragraphs of the preamble ("gestützt auf ... 1. ..."), and the numbered entries of the act's own amendment table or footnotes. If `truncated` is true, the text was cut: answer for the part shown.

This is about the text as given. Task: for each batch file `council/items/batches/<name>.json` named in your instructions, write `council/items/votes/<name>__<seat>.json` (where <seat> is given in your instructions) containing exactly one JSON object:
{"seat": "<seat>", "model": "<your model id>", "batch": "<name>", "answers": [{"item": <item number>, "answer": "articles" | "none" | [1, 2, 3], "why": "<at most 20 words>"}]}
One answer per act, in the order given, valid JSON. Then reply with one line per file written: path and number of answers.
