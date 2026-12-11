import ChLaw.Consistency.Basic

/-!
# ChLaw.FedConsistency.Basic: numbering and duplicate designations of one federal act in one language

Hand-written, core only. Each language version of a federal act is checked against itself.

* **Numbering.** The numbering sequences (article numbers, the letter and Latin suffixes of
  inserted articles, paragraph numbers, list letters and numbers) are lists of naturals keyed by
  what they number. The findings are computed by the cantonal kernel functions, unchanged:
  `ChLaw.Consistency.checkAll` reads each sequence with a leading `0` and `ChLaw.Consistency.jumps`
  lists every consecutive pair `(x, y)` with `y ≠ x + 1`; `ChLaw.Consistency.jumps_spec` proves
  what that is for all lists. Which numbers enter the sequences (ranges such as "Art. 37–39",
  suffix alphabets, stubs) is decided by `tools/fedcons_build.py`, not by the kernel.
* **Duplicates.** A group lists, in document order, the codes of the designations (or of the eId
  segments) that occur in one context: the articles of one numbering context, the paragraphs of
  one article, the items of one list, the children of one eId prefix. `dups` lists every code
  that already occurred earlier in its group; `dups_spec` proves, for all lists, that it is the
  plain specification `dupsRef` (every element that is a member of the elements before it).
  `names` decodes the codes, so each claim names the repeated designation or eId segment.

Each generated theorem states `report` of one act and language exactly.
-/

namespace ChLaw.FedConsistency
open ChLaw.Consistency

/-- One pass. `seen` holds the elements so far, `mx` bounds them; the membership test runs only
    when `x` is not above every earlier element (sequences are mostly increasing). -/
def dupsGo : List Nat → Nat → List Nat → List Nat
  | _, _, [] => []
  | seen, mx, x :: xs =>
    if mx < x then dupsGo (x :: seen) x xs
    else if seen.contains x then x :: dupsGo (x :: seen) mx xs
    else dupsGo (x :: seen) mx xs

/-- Every element of `l` that already occurred earlier in `l`, in order (a value occurring `k`
    times is listed `k - 1` times). -/
def dups (l : List Nat) : List Nat := dupsGo [] 0 l

/-- Specification: walk the list, keep every element that is a member of the elements before it. -/
def dupsRef : List Nat → List Nat → List Nat
  | _, [] => []
  | before, x :: xs => (if x ∈ before then [x] else []) ++ dupsRef (x :: before) xs

theorem dupsGo_eq : ∀ (xs seen : List Nat) (mx : Nat), (∀ y ∈ seen, y ≤ mx) →
    dupsGo seen mx xs = dupsRef seen xs
  | [], _, _, _ => rfl
  | x :: xs, seen, mx, h => by
    by_cases hx : mx < x
    · have hn : x ∉ seen := fun hm => Nat.lt_irrefl _ (Nat.lt_of_lt_of_le hx (h x hm))
      have h' : ∀ y ∈ x :: seen, y ≤ x := by
        intro y hy
        cases hy with
        | head => exact Nat.le_refl _
        | tail _ hm => exact Nat.le_of_lt (Nat.lt_of_le_of_lt (h y hm) hx)
      simp only [dupsGo, dupsRef, hx, ite_true, hn, ite_false, List.nil_append]
      exact dupsGo_eq xs (x :: seen) x h'
    · have hle : x ≤ mx := Nat.le_of_not_lt hx
      have h' : ∀ y ∈ x :: seen, y ≤ mx := by
        intro y hy
        cases hy with
        | head => exact hle
        | tail _ hm => exact h y hm
      have ih := dupsGo_eq xs (x :: seen) mx h'
      by_cases hm : x ∈ seen
      · simp [dupsGo, dupsRef, hx, hm, ih]
      · simp [dupsGo, dupsRef, hx, hm, ih]

/-- `dups` is the specification, for every list. -/
theorem dups_spec (l : List Nat) : dups l = dupsRef [] l :=
  dupsGo_eq l [] 0 (fun _ h => nomatch h)

/-- A code is reported at most as often as it repeats: `dupsRef` only keeps elements that occur
    in the part of the list already walked. -/
theorem mem_dupsRef : ∀ (l before : List Nat) (x : Nat), x ∈ dupsRef before l → x ∈ before ∨ x ∈ l
  | [], _, _, h => nomatch h
  | y :: ys, before, x, h => by
    simp only [dupsRef, List.mem_append] at h
    rcases h with h | h
    · by_cases hy : y ∈ before
      · simp [hy] at h; subst h; exact Or.inl hy
      · simp [hy] at h
    · rcases mem_dupsRef ys (y :: before) x h with h | h
      · cases h with
        | head => exact Or.inr (List.mem_cons_self ..)
        | tail _ h => exact Or.inl h
      · exact Or.inr (List.mem_cons_of_mem _ h)

/-- The repeats of each group, with the group's key, both decoded through `names`. -/
def dupsAll (names : List String) : List (Nat × List Nat) → List (String × String)
  | [] => []
  | (k, l) :: rest => (dups l).map (fun c => (names.getD k "", names.getD c "")) ++ dupsAll names rest

/-- One federal act in one language. -/
structure Act where
  /-- numbering sequences; the key says what is numbered (see `tools/fedcons_build.py`) -/
  seqs : List (String × List Nat)
  /-- decoding table of the keys and codes in `des` and `eids` -/
  names : List String
  /-- designation groups: key = the context, codes = designations in document order -/
  des : List (Nat × List Nat)
  /-- eId groups: key = the eId prefix, codes = the last eId segment of each element under it -/
  eids : List (Nat × List Nat)

/-- Everything the theorems state: numbering jumps, repeated designations, repeated eIds. -/
def report (a : Act) : List (String × Nat × Nat) × List (String × String) × List (String × String) :=
  (checkAll a.seqs, dupsAll a.names a.des, dupsAll a.names a.eids)

/-- `checkAll` is the specification `jumpsSpec` applied to each sequence read with a leading 0. -/
theorem checkAll_spec : ∀ (gs : List (String × List Nat)),
    checkAll gs = gs.flatMap (fun g => (jumpsSpec (0 :: g.2)).map (fun p => (g.1, p.1, p.2)))
  | [] => rfl
  | (s, l) :: rest => by
    simp only [checkAll, tagged, jumps_spec, List.flatMap_cons, checkAll_spec rest]

/-! Fixtures: proved and refuted. -/
example : dups [1, 2, 3] = [] := by decide
example : dups [1, 2, 2, 3, 1] = [2, 1] := by decide
example : dups [5, 5, 5] = [5, 5] := by decide
example : dups [3, 1, 2, 1] = [1] := by decide
example : dups [1, 2, 3] ≠ [2] := by decide
example : report ⟨[("art", [1, 2, 4]), ("art_2|para", [1, 3])], ["1", "2", "para_1", "art", "art_2"],
    [(3, [0, 1, 1])], [(4, [2, 2])]⟩ =
    ([("art", 2, 4), ("art_2|para", 1, 3)], [("art", "2")], [("art_2", "para_1")]) := by decide
example : report ⟨[("art", [1, 2])], [], [], []⟩ ≠ ([("art", 1, 2)], [], []) := by decide

end ChLaw.FedConsistency
