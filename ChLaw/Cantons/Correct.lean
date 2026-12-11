import ChLaw.Correct
import ChLaw.Cantons.Basic

/-!
# ChLaw.Cantons.Correct: `crossL` computes exactly the plain specification

Hand-written. `ChLaw.Correct.merge_spec` proves, for all sorted inputs, that the one-pass
`merge` returns the plain set difference by key and the stub/text mismatches. This file lifts
that to `crossL`, the comparison of any list of language versions used for cantonal law:

* `crossL_spec`: whenever `crossL ls as = some ds`, the languages of `as` are exactly `ls`, there
  are at least two of them, all acts carry the same act id, all trees are search trees, and `ds`
  is `allPairsSpec`: for every pair `(i, j)` with `i < j`, in list order, the two `Diff`s built
  from `missingSpec` and `repealedSpec` (plain `filter`/`map`/`any` expressions, see
  `ChLaw.Correct`).
* `crossL_eq_some`: conversely, on such inputs `crossL` does return the specification.
* `crossL_two`, `crossL_three`: the specification written out for two and three languages.
* `cross_eq_crossL`: on `["de", "fr", "it"]` the general comparison coincides with the federal
  `cross`, so the generalisation is the federal comparison, not a different one.

Everything is core Lean: no Mathlib, no `sorry`, no extra axioms.
-/

namespace ChLaw.Cantons.Correct
open ChLaw ChLaw.Correct ChLaw.Cantons

/-- The diffs of `(a, xs)` against each `(b, ys)` of a list, from the specification. -/
def pairsWithSpec (a : String) (xs : List Node) : List (String × List Node) → List Diff
  | [] => []
  | (b, ys) :: rest => pairSpec a b xs ys ++ pairsWithSpec a xs rest

/-- The diffs of every pair `(i, j)` with `i < j`, in list order, from the specification. -/
def allPairsSpec : List (String × List Node) → List Diff
  | [] => []
  | (a, xs) :: rest => pairsWithSpec a xs rest ++ allPairsSpec rest

/-- Each act as its language and its in-order node list. -/
noncomputable def view (as : List Act) : List (String × List Node) := as.map (fun a => (a.lang, a.nodes.toList))

theorem pairsWith_nil (x : Act) : pairsWith x [] = [] := rfl
theorem pairsWith_cons (x y : Act) (ys : List Act) :
    pairsWith x (y :: ys) =
      pairDiffs x.lang y.lang (merge x.nodes.toList y.nodes.toList) ++ pairsWith x ys := rfl
theorem allPairs_nil : allPairs [] = [] := rfl
theorem allPairs_cons (a : Act) (as : List Act) : allPairs (a :: as) = pairsWith a as ++ allPairs as := rfl
theorem allWf_nil : allWf [] = true := rfl
theorem allWf_cons (a : Act) (as : List Act) :
    allWf (a :: as) = (wfList a.nodes a.nodes.toList && allWf as) := rfl

theorem allWf_iff : ∀ (as : List Act),
    allWf as = true ↔ ∀ a ∈ as, wfList a.nodes a.nodes.toList = true := by
  intro as
  induction as with
  | nil => simp [allWf_nil]
  | cons a as ih => simp [allWf_cons, ih]

theorem pairsWith_eq (x : Act) (hx : sortedAbove x.nodes.toList 0 = true) : ∀ (ys : List Act),
    (∀ y ∈ ys, sortedAbove y.nodes.toList 0 = true) →
    pairsWith x ys = pairsWithSpec x.lang x.nodes.toList (view ys) := by
  intro ys
  induction ys with
  | nil => intro _; rfl
  | cons y ys ih =>
    intro h
    rw [pairsWith_cons, pairDiffs_merge _ _ hx (h y (List.mem_cons_self ..)),
      ih (fun z hz => h z (List.mem_cons_of_mem _ hz))]
    rfl

theorem allPairs_eq : ∀ (as : List Act), (∀ a ∈ as, sortedAbove a.nodes.toList 0 = true) →
    allPairs as = allPairsSpec (view as) := by
  intro as
  induction as with
  | nil => intro _; rfl
  | cons a as ih =>
    intro h
    rw [allPairs_cons, pairsWith_eq a (h a (List.mem_cons_self ..)) as
      (fun z hz => h z (List.mem_cons_of_mem _ hz)), ih (fun z hz => h z (List.mem_cons_of_mem _ hz))]
    rfl

theorem allSr_iff (s : String) (as : List Act) : allSr s as = true ↔ ∀ a ∈ as, a.sr = s := by
  simp [allSr]

theorem sameSr_iff : ∀ (as : List Act), sameSr as = true ↔ ∀ a ∈ as, ∀ b ∈ as, a.sr = b.sr := by
  intro as
  cases as with
  | nil => simp [sameSr]
  | cons a0 rest =>
    simp only [sameSr, allSr_iff]
    constructor
    · intro h a ha b hb
      have e : ∀ c ∈ a0 :: rest, c.sr = a0.sr := by
        intro c hc; rcases List.mem_cons.1 hc with rfl | hc
        · rfl
        · exact h c hc
      rw [e a ha, e b hb]
    · intro h c hc; exact h c (List.mem_cons_of_mem _ hc) a0 (List.mem_cons_self ..)

/-- If `crossL` returns a list, the acts carry exactly the languages `ls`, there are at least
    two, they carry the same act id, every tree is a search tree, and the list is exactly the
    specification applied to the in-order node lists. -/
theorem crossL_spec {ls : List String} {as : List Act} {ds : List Diff}
    (h : crossL ls as = some ds) :
    langsOf as = ls ∧ 2 ≤ as.length ∧ (∀ a ∈ as, ∀ b ∈ as, a.sr = b.sr) ∧
    (∀ a ∈ as, sortedAbove a.nodes.toList 0 = true) ∧ ds = allPairsSpec (view as) := by
  by_cases hc : (Nat.blt 1 as.length && langsOf as == ls && sameSr as && allWf as) = true
  · rw [crossL, ite_eq_left hc] at h
    simp only [Bool.and_eq_true, beq_iff_eq, Nat.blt_eq] at hc
    obtain ⟨⟨⟨hlen, hl⟩, hsr⟩, hwf⟩ := hc
    have hs : ∀ a ∈ as, sortedAbove a.nodes.toList 0 = true := fun a ha =>
      sortedAbove_of_wfList ((allWf_iff _).1 hwf a ha)
    refine ⟨hl, hlen, (sameSr_iff _).1 hsr, hs, ?_⟩
    rw [← Option.some.inj h, allPairs_eq _ hs]
  · rw [crossL, ite_eq_right hc] at h
    cases h

/-- Completeness: on acts with the languages `ls` (at least two), one act id and well-formed
    trees, `crossL` returns the specification. -/
theorem crossL_eq_some {ls : List String} {as : List Act}
    (hlen : 2 ≤ as.length) (hl : langsOf as = ls)
    (hsr : ∀ a ∈ as, ∀ b ∈ as, a.sr = b.sr)
    (hwf : ∀ a ∈ as, wfList a.nodes a.nodes.toList = true) :
    crossL ls as = some (allPairsSpec (view as)) := by
  have hs : ∀ a ∈ as, sortedAbove a.nodes.toList 0 = true := fun a ha =>
    sortedAbove_of_wfList (hwf a ha)
  have c1 : Nat.blt 1 as.length = true := by rw [Nat.blt_eq]; exact hlen
  have c2 : (langsOf as == ls) = true := by simp [hl]
  have c3 : sameSr as = true := (sameSr_iff _).2 hsr
  have c4 : allWf as = true := (allWf_iff _).2 hwf
  rw [crossL, ite_eq_left (by simp only [c1, c2, c3, c4, Bool.and_self]), allPairs_eq _ hs]

/-- Two languages (Bern, Fribourg, Valais: de, fr): the result is the two ordered diffs. -/
theorem crossL_two {l1 l2 : String} {a b : Act} {ds : List Diff}
    (h : crossL [l1, l2] [a, b] = some ds) :
    a.lang = l1 ∧ b.lang = l2 ∧ a.sr = b.sr ∧
    ds = [⟨l1, l2, missingSpec a.nodes.toList b.nodes.toList, repealedSpec a.nodes.toList b.nodes.toList⟩,
          ⟨l2, l1, missingSpec b.nodes.toList a.nodes.toList, repealedSpec b.nodes.toList a.nodes.toList⟩] := by
  obtain ⟨hl, -, hsr, -, hds⟩ := crossL_spec h
  simp only [langsOf, List.map_cons, List.map_nil, List.cons.injEq, and_true] at hl
  obtain ⟨h1, h2⟩ := hl
  refine ⟨h1, h2, hsr a (by simp) b (by simp), ?_⟩
  rw [hds]
  simp [view, allPairsSpec, pairsWithSpec, pairSpec, h1, h2]

/-- Three languages (Graubünden would be de, rm, it; the primary source has de, it only). -/
theorem crossL_three {l1 l2 l3 : String} {a b c : Act} {ds : List Diff}
    (h : crossL [l1, l2, l3] [a, b, c] = some ds) :
    a.lang = l1 ∧ b.lang = l2 ∧ c.lang = l3 ∧ a.sr = b.sr ∧ b.sr = c.sr ∧
    ds = pairSpec l1 l2 a.nodes.toList b.nodes.toList ++ pairSpec l1 l3 a.nodes.toList c.nodes.toList ++
         pairSpec l2 l3 b.nodes.toList c.nodes.toList := by
  obtain ⟨hl, -, hsr, -, hds⟩ := crossL_spec h
  simp only [langsOf, List.map_cons, List.map_nil, List.cons.injEq, and_true] at hl
  obtain ⟨h1, h2, h3⟩ := hl
  refine ⟨h1, h2, h3, hsr a (by simp) b (by simp), hsr b (by simp) c (by simp), ?_⟩
  rw [hds]
  simp [view, allPairsSpec, pairsWithSpec, h1, h2, h3]

/-- On de, fr, it the general comparison is the federal one. -/
theorem cross_eq_crossL (de fr it : Act) : cross de fr it = crossL ["de", "fr", "it"] [de, fr, it] := by
  by_cases hc : (de.lang = "de" ∧ fr.lang = "fr" ∧ it.lang = "it" ∧ de.sr = fr.sr ∧ fr.sr = it.sr ∧
      wfList de.nodes de.nodes.toList = true ∧ wfList fr.nodes fr.nodes.toList = true ∧
      wfList it.nodes it.nodes.toList = true)
  · obtain ⟨h1, h2, h3, s1, s2, w1, w2, w3⟩ := hc
    rw [cross_eq_some h1 h2 h3 s1 s2 w1 w2 w3, crossL_eq_some (by simp)
      (by simp [langsOf, h1, h2, h3])
      (by intro a ha b hb; simp at ha hb
          rcases ha with rfl | rfl | rfl <;> rcases hb with rfl | rfl | rfl <;> simp [s1, s2])
      (by intro a ha; simp at ha; rcases ha with rfl | rfl | rfl <;> assumption)]
    simp [crossSpec, view, allPairsSpec, pairsWithSpec, h1, h2, h3]
  · have hn : cross de fr it = none := by
      cases hx : cross de fr it with
      | none => rfl
      | some ds =>
        obtain ⟨h1, h2, h3, s1, s2, -, -, -, -⟩ := cross_spec hx
        exfalso; apply hc
        unfold cross at hx
        simp only at hx
        split at hx
        · rename_i hh
          simp only [Bool.and_eq_true, beq_iff_eq] at hh
          obtain ⟨⟨⟨⟨⟨⟨⟨-, -⟩, -⟩, -⟩, -⟩, w1⟩, w2⟩, w3⟩ := hh
          exact ⟨h1, h2, h3, s1, s2, w1, w2, w3⟩
        · cases hx
    have hn' : crossL ["de", "fr", "it"] [de, fr, it] = none := by
      cases hx : crossL ["de", "fr", "it"] [de, fr, it] with
      | none => rfl
      | some ds =>
        obtain ⟨hl, -, hsr, -, -⟩ := crossL_spec hx
        exfalso; apply hc
        simp only [langsOf, List.map_cons, List.map_nil, List.cons.injEq, and_true] at hl
        obtain ⟨h1, h2, h3⟩ := hl
        by_cases hcc : (Nat.blt 1 [de, fr, it].length && langsOf [de, fr, it] == ["de", "fr", "it"] &&
            sameSr [de, fr, it] && allWf [de, fr, it]) = true
        · simp only [Bool.and_eq_true] at hcc
          have hw := (allWf_iff _).1 hcc.2
          exact ⟨h1, h2, h3, hsr de (by simp) fr (by simp), hsr fr (by simp) it (by simp),
            hw de (by simp), hw fr (by simp), hw it (by simp)⟩
        · rw [crossL, ite_eq_right hcc] at hx; cases hx
    rw [hn, hn']

end ChLaw.Cantons.Correct
