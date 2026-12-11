import ChLaw.Cantons.Basic
import ChLaw.Test

/-!
# ChLaw.Cantons.Test: hand-written fixtures for `crossL`

Proves the expected results on small trees, for two languages (de, fr) and three (de, rm, it),
and refutes wrong claims: a left-out difference, an extra one, a wrong context label, swapped
languages, a single language, another act id, an unsorted tree, an empty tree. Also checks that
`crossL` on de, fr, it gives the same answer as the federal `cross` on the federal fixture.
-/

namespace ChLaw.Cantons.Test
open ChLaw ChLaw.Cantons

/-- de: art_1, art_1/para_1, art_1/para_2, art_2 (art_2 in transitional provisions). -/
def de : Act := { ChLaw.Test.de with sr := "be/1.1" }
/-- fr: no art_2; art_1/para_2 is a repealed stub. -/
def fr : Act := { ChLaw.Test.fr with sr := "be/1.1" }
/-- rm, it: like de. -/
def rm : Act := { de with lang := "rm" }
def it : Act := { de with lang := "it" }

theorem two_ok : crossL ["de", "fr"] [de, fr] = some
  [⟨"de", "fr", [(2, "art_2")], []⟩, ⟨"fr", "de", [], [(0, "art_1/para_2")]⟩] := by decide +kernel
theorem two_refutes_left_out : crossL ["de", "fr"] [de, fr] ≠ some
  [⟨"de", "fr", [], []⟩, ⟨"fr", "de", [], [(0, "art_1/para_2")]⟩] := by decide +kernel
theorem two_refutes_extra : crossL ["de", "fr"] [de, fr] ≠ some
  [⟨"de", "fr", [(2, "art_2"), (0, "art_1")], []⟩, ⟨"fr", "de", [], [(0, "art_1/para_2")]⟩] := by decide +kernel
theorem two_refutes_ctx : crossL ["de", "fr"] [de, fr] ≠ some
  [⟨"de", "fr", [(0, "art_2")], []⟩, ⟨"fr", "de", [], [(0, "art_1/para_2")]⟩] := by decide +kernel
theorem two_swapped : crossL ["de", "fr"] [fr, de] = none := by decide +kernel
theorem two_wrong_langs : crossL ["fr", "de"] [de, fr] = none := by decide +kernel
theorem one_lang : crossL ["de"] [de] = none := by decide +kernel
theorem two_other_act : crossL ["de", "fr"] [de, { fr with sr := "fr/1.1" }] = none := by decide +kernel
theorem two_unsorted : crossL ["de", "fr"] [de, { ChLaw.Test.unsorted with sr := "be/1.1" }] = none := by decide +kernel
theorem two_empty : crossL ["de", "fr"] [de, { ChLaw.Test.empty with sr := "be/1.1" }] = none := by decide +kernel

theorem three_ok : crossL ["de", "rm", "it"] [de, rm, { fr with lang := "it" }] = some
  [⟨"de", "rm", [], []⟩, ⟨"rm", "de", [], []⟩,
   ⟨"de", "it", [(2, "art_2")], []⟩, ⟨"it", "de", [], [(0, "art_1/para_2")]⟩,
   ⟨"rm", "it", [(2, "art_2")], []⟩, ⟨"it", "rm", [], [(0, "art_1/para_2")]⟩] := by decide +kernel
theorem three_refutes_order : crossL ["de", "rm", "it"] [de, rm, { fr with lang := "it" }] ≠ some
  [⟨"de", "it", [(2, "art_2")], []⟩, ⟨"it", "de", [], [(0, "art_1/para_2")]⟩,
   ⟨"de", "rm", [], []⟩, ⟨"rm", "de", [], []⟩,
   ⟨"rm", "it", [(2, "art_2")], []⟩, ⟨"it", "rm", [], [(0, "art_1/para_2")]⟩] := by decide +kernel

/-- Same answer as the federal `cross` on the federal fixture. -/
theorem agrees_with_federal :
    crossL ["de", "fr", "it"] [ChLaw.Test.de, ChLaw.Test.fr, ChLaw.Test.it] =
    cross ChLaw.Test.de ChLaw.Test.fr ChLaw.Test.it := by decide +kernel

end ChLaw.Cantons.Test
