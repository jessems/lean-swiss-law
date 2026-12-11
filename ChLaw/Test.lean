import ChLaw.Basic
/-!
# ChLaw.Test: hand-written fixtures for the kernel

Small trees with known differences. The build proves the expected results and refutes wrong
claims; it also ties Lean's `enc` to the generator's Python `enc` on sample strings.
-/

namespace ChLaw.Test
open ChLaw

/-- de: art_1, art_2, art_1/para_1, art_1/para_2 (key order: shorter eIds first).
    Heap codes: art_1/para_1 = 1 (root), art_2 = 2, art_1/para_2 = 3, art_1 = 4.
    art_2 is in the transitional provisions (ctx 2). -/
def de : Act := ⟨"X", "de",
  .node (.node (.node .leaf ⟨enc "art_1", "art_1", "article", "Art. 1", 0, true, 0⟩ .leaf)
               ⟨enc "art_2", "art_2", "article", "Art. 2", 0, true, 2⟩ .leaf)
        ⟨enc "art_1/para_1", "art_1/para_1", "paragraph", "1", 4, true, 0⟩
        (.node .leaf ⟨enc "art_1/para_2", "art_1/para_2", "paragraph", "2", 4, true, 0⟩ .leaf)⟩

/-- fr: no art_2; art_1/para_2 is a repealed stub. Heap codes: art_1/para_1 = 1, art_1 = 2,
    art_1/para_2 = 3. -/
def fr : Act := ⟨"X", "fr",
  .node (.node .leaf ⟨enc "art_1", "art_1", "article", "Art. 1", 0, true, 0⟩ .leaf)
        ⟨enc "art_1/para_1", "art_1/para_1", "paragraph", "1", 2, true, 0⟩
        (.node .leaf ⟨enc "art_1/para_2", "art_1/para_2", "paragraph", "2", 2, false, 0⟩ .leaf)⟩

def it : Act := { de with lang := "it" }

/-- Not a search tree: art_2 and art_1 swapped. -/
def unsorted : Act := ⟨"X", "fr",
  .node (.node .leaf ⟨enc "art_2", "art_2", "article", "Art. 2", 0, true, 0⟩ .leaf)
        ⟨enc "art_1", "art_1", "article", "Art. 1", 0, true, 0⟩ .leaf⟩

/-- A parent code that names no node. -/
def dangling : Act := ⟨"X", "fr",
  .node .leaf ⟨enc "art_1", "art_1", "article", "Art. 1", 7, true, 0⟩ .leaf⟩

def empty : Act := ⟨"X", "fr", .leaf⟩

theorem keys_de : keysOk de.nodes.toList = true := by decide +kernel
theorem wf_de : wellFormed de = true := by decide +kernel
theorem wf_fr : wellFormed fr = true := by decide +kernel
theorem not_wf_unsorted : wellFormed unsorted = false := by decide +kernel
theorem parents_de : parentsOk de.nodes de.nodes.toList = true := by decide +kernel
theorem parents_fr : parentsOk fr.nodes fr.nodes.toList = true := by decide +kernel
theorem not_parents_dangling : parentsOk dangling.nodes dangling.nodes.toList = false := by decide +kernel
theorem not_wf_empty : wellFormed empty = false := by decide +kernel

theorem cross_fixture : cross de fr it = some
  [⟨"de", "fr", [(2, "art_2")], []⟩, ⟨"fr", "de", [], [(0, "art_1/para_2")]⟩,
   ⟨"de", "it", [], []⟩, ⟨"it", "de", [], []⟩,
   ⟨"fr", "it", [], [(0, "art_1/para_2")]⟩, ⟨"it", "fr", [(2, "art_2")], []⟩] := by decide +kernel

/-- Wrong claims are refuted: a missing eId cannot be left out, none can be added, and the
    context label is part of the claim. -/
theorem cross_refutes_empty : cross de fr it ≠ some
  [⟨"de", "fr", [], []⟩, ⟨"fr", "de", [], [(0, "art_1/para_2")]⟩,
   ⟨"de", "it", [], []⟩, ⟨"it", "de", [], []⟩,
   ⟨"fr", "it", [], [(0, "art_1/para_2")]⟩, ⟨"it", "fr", [(2, "art_2")], []⟩] := by decide +kernel
theorem cross_refutes_extra : cross de fr it ≠ some
  [⟨"de", "fr", [(2, "art_2"), (0, "art_1")], []⟩, ⟨"fr", "de", [], [(0, "art_1/para_2")]⟩,
   ⟨"de", "it", [], []⟩, ⟨"it", "de", [], []⟩,
   ⟨"fr", "it", [], [(0, "art_1/para_2")]⟩, ⟨"it", "fr", [(2, "art_2")], []⟩] := by decide +kernel
theorem cross_refutes_ctx : cross de fr it ≠ some
  [⟨"de", "fr", [(0, "art_2")], []⟩, ⟨"fr", "de", [], [(0, "art_1/para_2")]⟩,
   ⟨"de", "it", [], []⟩, ⟨"it", "de", [], []⟩,
   ⟨"fr", "it", [], [(0, "art_1/para_2")]⟩, ⟨"it", "fr", [(0, "art_2")], []⟩] := by decide +kernel
theorem cross_unsorted : cross de unsorted it = none := by decide +kernel
theorem cross_swapped : cross fr de it = none := by decide +kernel
theorem cross_other_act : cross de { fr with sr := "Y" } it = none := by decide +kernel

/-- A wrong key (the key of another eId) is caught by `keysOk`: this is why
    `tools/check_keys.py` must pass on every generated module. -/
def frBadKey : Act := ⟨"X", "fr",
  .node .leaf ⟨enc "art_9", "art_2", "article", "Art. 2", 0, true, 0⟩ .leaf⟩
theorem bad_key_detected : keysOk frBadKey.nodes.toList = false := by decide +kernel

/-- Lean's `enc` agrees with the generator's Python `enc` (values computed in Python). -/
theorem enc_py_1 : enc "art_1/para_1" =
  318412101015016085700774789848957787213099752894187806178668970967089 := by decide +kernel
theorem enc_py_2 : enc "eli/cc/2003/510" =
  458485619668339019198787923757915727776714025596922632505039769086662101733727006687280 := by decide +kernel
theorem enc_py_3 : enc "Ä" = 196 := by decide +kernel

/-- Index fixture: one act not in force, one in force and in the corpus, one in force outside
    the corpus. -/
def ixTree : T Entry :=
  .node (.node .leaf ⟨enc "eli/cc/1/1", "eli/cc/1/1", "1", false, false⟩ .leaf)
    ⟨enc "eli/cc/1/2", "eli/cc/1/2", "2", true, false⟩
    (.node .leaf ⟨enc "eli/cc/2003/510", "eli/cc/2003/510", "171.10", true, true⟩ .leaf)

theorem ix_ok : indexOk ixTree = true := by decide +kernel
def ix : Index := ⟨ixTree, ix_ok⟩
theorem ix_keys : entryKeysOk ixTree.toList = true := by decide +kernel

def links : List Link :=
  [⟨"art_1", "eli/cc/2003/510", enc "eli/cc/2003/510"⟩, ⟨"art_2", "eli/cc/1/1", enc "eli/cc/1/1"⟩,
   ⟨"art_3", "eli/cc/9/9", enc "eli/cc/9/9"⟩, ⟨"art_4", "eli/cc/1/2", enc "eli/cc/1/2"⟩,
   ⟨"art_5", "eli/cc/2003/510", enc "eli/cc/2003/510"⟩]

theorem links_keys : linkKeysOk links = true := by decide +kernel
theorem links_report : linkReport ix links =
  ([(1, "art_2", "eli/cc/1/1"), (0, "art_3", "eli/cc/9/9"), (2, "art_4", "eli/cc/1/2")], 2) := by decide +kernel
theorem links_refutes : linkReport ix links ≠
  ([(1, "art_2", "eli/cc/1/1"), (2, "art_4", "eli/cc/1/2")], 3) := by decide +kernel

/-- An unsorted index cannot be turned into an `Index`: its check is false. -/
theorem ix_unsorted : indexOk (.node (.node .leaf ⟨enc "eli/cc/2003/510", "eli/cc/2003/510", "x", true, true⟩ .leaf)
    ⟨enc "eli/cc/1/1", "eli/cc/1/1", "1", false, false⟩ .leaf) = false := by decide +kernel

end ChLaw.Test
