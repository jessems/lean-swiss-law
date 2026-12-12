import ChLaw.Correct

/-!
# ChLaw.Refs.Basic: plain-text references from cantonal acts to federal and cantonal acts

Hand-written, core only. The generators (`tools/cantonal_fedrefs.py`, `tools/cantonal_canrefs.py`)
read each cantonal act version and resolve plain-text references such as "Art. 682 Abs. 3 ZGB",
"Bundesgesetz vom 20. Dezember 1946 über die AHV (SR 831.10)" or "BSG 661.11". Which strings are
references and which act and provision they name is decided by the generators, not by the kernel.
The kernel decides the status of every resolved reference, and each generated theorem states the
exact list of references that do not reach a provision in force.

## Federal targets (`FRef`, `refStatus`)

The act is looked up in the federal index (`ChLaw.Index.ix`, the same index and the same
`linkStatus` as the federal footnote links); the provision, when the reference names one, is
looked up in the cited act's tree in the language of the citing text (the trees of `ChLaw/D`).
Status codes:
  0 act not in the federal index      1 act not in force
  2 act in force, outside the corpus (treaty, act without SR number or without XML)
  4 provision absent from the act     5 provision present but a repealed stub (no text)
  6 provision present with text (or the act in force, when no provision is named)
  7 the tree passed is not the act's tree in the citing language (never expected)
`refStatus_eq_spec` proves, for every reference and every well-formed tree, that `refStatus` is
the plain specification on the in-order lists of the index and of the tree.

## Cantonal targets

A cantonal reference is a `Link` into a per-canton index of `Entry`s (key = `enc number`,
`inForce` from the canton's official status, `inCorpus = true`), checked with the federal
`linkStatus` / `linkReport` unchanged: status 0 = not in the canton's index, 1 = repealed,
3 = in force. Their specification is `ChLaw.linkStatus_eq_spec` and the `linkStatus_*_iff`
lemmas of `ChLaw/Correct.lean`.
-/

namespace ChLaw.Refs
open ChLaw ChLaw.Correct

/-- Binary search in a node tree by key (as `T.findE` for index entries). -/
noncomputable def findN (t : T Node) : Nat → Option Node :=
  T.rec (motive := fun _ => Nat → Option Node) (fun _ => none)
    (fun _ x _ il ir k =>
      if k == x.key then some x else if Nat.blt k x.key then il k else ir k) t

/-- The act id of an ELI path: `/` replaced by `_` (`eli/cc/24/233_245_233` ↦ `eli_cc_24_233_245_233`),
    compared character by character with the `sr` field of an `Act`. -/
def idMatches (id actId : String) : Bool :=
  id.toList.map (fun c => if c == '/' then '_' else c) == actId.toList

/-- A resolved reference to a federal act: the citing provision `site`, the language `lang` of the
    citing text, the target's ELI path `id` (`key = enc id`), the target provision's eId `eid`
    (`""` = the act as a whole; `ekey = enc eid`) and the target act's tree in that language
    (`noAct` when the act is outside the corpus). -/
structure FRef where
  site : String
  lang : String
  id : String
  key : Nat
  eid : String
  ekey : Nat
  act : Act

noncomputable def noAct : Act := ⟨"", "", .leaf⟩

def fkeysOk : List FRef → Bool
  | [] => true
  | r :: rs => r.key == enc r.id && r.ekey == enc r.eid && fkeysOk rs

noncomputable def refStatus (ix : T Entry) (r : FRef) : Nat :=
  let s := linkStatus ix ⟨r.site, r.id, r.key⟩
  if s != 3 then s
  else if r.eid == "" then 6
  else if !(idMatches r.id r.act.sr && r.act.lang == r.lang) then 7
  else match findN r.act.nodes r.ekey with
    | none => 4
    | some n => if n.live then 6 else 5

/-- One pass: `(status, site, id, eid)` of every reference whose status is not 6, in order, and the
    number of references with status 6. -/
noncomputable def refReport (ix : Index) (rs : List FRef) : List (Nat × String × String × String) × Nat :=
  List.rec (motive := fun _ => List (Nat × String × String × String) × Nat) ([], 0)
    (fun r _ ih =>
      let s := refStatus ix.1 r
      if s == 6 then (ih.1, ih.2 + 1) else ((s, r.site, r.id, r.eid) :: ih.1, ih.2)) rs

/-! ## Specification -/

theorem findN_node (l : T Node) (x : Node) (r : T Node) (k : Nat) :
    findN (T.node l x r) k = if k == x.key then some x else if Nat.blt k x.key then findN l k else findN r k := rfl

theorem sortedAbove_pairwise : ∀ (xs : List Node) (lo : Nat),
    sortedAbove xs lo = true → (∀ e ∈ xs, lo < e.key) ∧ xs.Pairwise (fun a b => a.key < b.key) := by
  intro xs
  induction xs with
  | nil => intro lo _; exact ⟨fun e he => (nomatch he), List.Pairwise.nil⟩
  | cons x xs ih =>
    intro lo h
    rw [sortedAbove_cons, Bool.and_eq_true, Nat.blt_eq] at h
    obtain ⟨hlo, hrest⟩ := h
    obtain ⟨hgt, hpw⟩ := ih x.key hrest
    refine ⟨?_, List.Pairwise.cons hgt hpw⟩
    intro e he
    rcases List.mem_cons.1 he with rfl | he
    · exact hlo
    · exact Nat.lt_trans hlo (hgt e he)

theorem findN_eq_find : ∀ (t : T Node),
    t.toList.Pairwise (fun a b => a.key < b.key) → ∀ k : Nat,
    findN t k = t.toList.find? (fun e => e.key == k) := by
  intro t
  induction t with
  | leaf => intro _ k; rfl
  | node l x r ihl ihr =>
    intro hpw k
    rw [toList_node, List.pairwise_append, List.pairwise_cons] at hpw
    obtain ⟨hl, ⟨hxr, hr⟩, hlx⟩ := hpw
    have hlx' : ∀ a ∈ l.toList, a.key < x.key := fun a ha => hlx a ha x (List.mem_cons_self ..)
    rw [findN_node, toList_node, List.find?_append]
    by_cases hk : k = x.key
    · subst hk
      have : l.toList.find? (fun e => e.key == x.key) = none := by
        rw [List.find?_eq_none]
        intro a ha
        have := hlx' a ha
        simp; omega
      simp [this]
    · by_cases hlt : k < x.key
      · have hb : Nat.blt k x.key = true := by simpa using hlt
        have hr' : (x :: r.toList).find? (fun e => e.key == k) = none := by
          rw [List.find?_eq_none]
          intro a ha
          rcases List.mem_cons.1 ha with rfl | ha
          · simp; omega
          · have := hxr a ha
            simp; omega
        have hkx : (k == x.key) = false := by simpa using hk
        rw [hkx, hb, hr', ihl hl k]
        simp
      · have hb : Nat.blt k x.key = false := Bool.eq_false_iff.2 (fun h => hlt (by simpa using h))
        have hkx : (k == x.key) = false := by simpa using hk
        have hl' : l.toList.find? (fun e => e.key == k) = none := by
          rw [List.find?_eq_none]
          intro a ha
          have := hlx' a ha
          simp; omega
        rw [hkx, hb, hl', ihr hr k]
        simp [Ne.symm hk]

/-- The status of a reference, read off the in-order lists of the index and of the tree. -/
def refStatusSpec (es : List Entry) (ns : List Node) (r : FRef) : Nat :=
  let s := linkStatusSpec es ⟨r.site, r.id, r.key⟩
  if s != 3 then s
  else if r.eid == "" then 6
  else if !(idMatches r.id r.act.sr && r.act.lang == r.lang) then 7
  else match ns.find? (fun e => e.key == r.ekey) with
    | none => 4
    | some n => if n.live then 6 else 5

/-- On a checked index and a well-formed tree (`wfList`, which every federal check module
    establishes through `cross`), `refStatus` is the specification. -/
theorem refStatus_eq_spec {ix : T Entry} (h : indexOk ix = true) (r : FRef)
    (hw : sortedAbove r.act.nodes.toList 0 = true) :
    refStatus ix r = refStatusSpec ix.toList r.act.nodes.toList r := by
  unfold refStatus refStatusSpec
  rw [linkStatus_eq_spec h, findN_eq_find _ (sortedAbove_pairwise _ 0 hw).2]

theorem linkStatus_le (ix : T Entry) (q : Link) : linkStatus ix q ≤ 3 := by
  unfold linkStatus
  split
  · omega
  · split
    · omega
    · split <;> omega

/-- Status 4: the act is in the corpus and no node of its (well-formed) tree has the provision's key. -/
theorem refStatus_four_iff (ix : T Entry) (r : FRef) (hw : sortedAbove r.act.nodes.toList 0 = true) :
    refStatus ix r = 4 ↔
      linkStatus ix ⟨r.site, r.id, r.key⟩ = 3 ∧ r.eid ≠ "" ∧ idMatches r.id r.act.sr = true ∧
      r.act.lang = r.lang ∧ ∀ n ∈ r.act.nodes.toList, n.key ≠ r.ekey := by
  have hle := linkStatus_le ix ⟨r.site, r.id, r.key⟩
  unfold refStatus
  rw [findN_eq_find _ (sortedAbove_pairwise _ 0 hw).2]
  cases hf : r.act.nodes.toList.find? (fun e => e.key == r.ekey) with
  | none =>
    rw [List.find?_eq_none] at hf
    have hall : ∀ n ∈ r.act.nodes.toList, n.key ≠ r.ekey := fun n hn => by simpa using hf n hn
    by_cases hs : linkStatus ix ⟨r.site, r.id, r.key⟩ = 3
    · by_cases he : r.eid = ""
      · simp [hs, he]
      · by_cases h1 : idMatches r.id r.act.sr = true
        · by_cases h2 : r.act.lang = r.lang
          · have he' : (r.eid == "") = false := by simpa using he
            simp [hs, he', h1, h2]
            exact ⟨he, fun n hn => hall n hn⟩
          · simp [hs, he, h1, h2]
        · simp [hs, he, h1]
    · have : (linkStatus ix ⟨r.site, r.id, r.key⟩ != 3) = true := by simpa using hs
      simp only [this, ite_true]
      constructor
      · intro h4; omega
      · intro hc; exact absurd hc.1 hs
  | some n =>
    have hn := List.mem_of_find?_eq_some hf
    have hk : n.key = r.ekey := by simpa using List.find?_some hf
    have hnot : ¬ ∀ m ∈ r.act.nodes.toList, m.key ≠ r.ekey := fun hall => hall n hn hk
    by_cases hs : linkStatus ix ⟨r.site, r.id, r.key⟩ = 3
    · by_cases he : r.eid = ""
      · simp [hs, he]
      · by_cases h1 : idMatches r.id r.act.sr = true
        · by_cases h2 : r.act.lang = r.lang
          · have he' : (r.eid == "") = false := by simpa using he
            constructor
            · intro h; by_cases hl : n.live = true <;> simp [hs, he', h1, h2, hl] at h
            · intro hc; exact absurd hc.2.2.2.2 hnot
          · simp [hs, he, h1, h2]
        · simp [hs, he, h1]
    · have : (linkStatus ix ⟨r.site, r.id, r.key⟩ != 3) = true := by simpa using hs
      simp only [this, ite_true]
      constructor
      · intro h4; omega
      · intro hc; exact absurd hc.1 hs

/-! Fixtures: proved and refuted (a two-node tree, a two-entry index). -/
private def nA : Node := ⟨enc "art_1", "art_1", "article", "Art. 1", 0, true, 0⟩
private def nB : Node := ⟨enc "art_2", "art_2", "article", "Art. 2", 0, false, 0⟩
private def tAB : T Node := if nA.key < nB.key then .node (.node .leaf nA .leaf) nB .leaf else .node .leaf nA (.node .leaf nB .leaf)
private def actX : Act := ⟨"eli_cc_x", "de", tAB⟩
private def eX : Entry := ⟨enc "eli/cc/x", "eli/cc/x", "1", true, true⟩
private def eY : Entry := ⟨enc "eli/cc/y", "eli/cc/y", "2", false, false⟩
private def ixXY : T Entry := if eX.key < eY.key then .node (.node .leaf eX .leaf) eY .leaf else .node .leaf eX (.node .leaf eY .leaf)
private def r (eid : String) (id : String := "eli/cc/x") (lang : String := "de") : FRef :=
  ⟨"§ 1", lang, id, enc id, eid, enc eid, actX⟩
example : refStatus ixXY (r "art_1") = 6 := by decide
example : refStatus ixXY (r "art_2") = 5 := by decide
example : refStatus ixXY (r "art_3") = 4 := by decide
example : refStatus ixXY (r "") = 6 := by decide
example : refStatus ixXY (r "art_1" "eli/cc/y") = 1 := by decide
example : refStatus ixXY (r "art_1" "eli/cc/z") = 0 := by decide
example : refStatus ixXY (r "art_1" (lang := "fr")) = 7 := by decide
example : refStatus ixXY (r "art_3") ≠ 6 := by decide
example : idMatches "eli/cc/24/233_245_233" "eli_cc_24_233_245_233" = true := by decide

end ChLaw.Refs
