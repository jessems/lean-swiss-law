/-!
# ChLaw.Consistency.Basic: numbering consistency of one act in one language

Hand-written, core only. A cantonal act is checked against itself (no second language): its
article numbers in document order, the paragraph numbers of each article, and the labels of each
plain list (a=1 … i=9, k=10, …, Swiss drafting skips "j"; or 1, 2, 3). Which numbers enter these
sequences (range stubs, repealed articles printed without bold, annexes excluded, …) is decided by
`tools/consistency_build.py`, not by the kernel; the kernel computes the findings from the
sequences and each generated theorem states them exactly.

A finding is a *jump*: two consecutive numbers `(x, y)` of a sequence with `y ≠ x + 1`
(`y > x + 1`: numbers are missing; `y ≤ x`: the order breaks). Paragraph and label sequences are
read with a leading `0`, so a list that starts at 2 gives `(0, 2)`. `jumps_spec` proves, for all
lists, that `jumps` is exactly that set of consecutive pairs.
-/

namespace ChLaw.Consistency

/-- Consecutive pairs `(x, y)` of `l` with `y ≠ x + 1`, in order. -/
def jumps : List Nat → List (Nat × Nat)
  | [] => []
  | [_] => []
  | x :: y :: rest => (if y == x + 1 then [] else [(x, y)]) ++ jumps (y :: rest)

/-- The numbering sequences of one act in one language. `paras` and `lets` are keyed by the
    provision they belong to (e.g. `"art_12"`, `"art_12/para_2"`). -/
structure Nums where
  arts : List Nat
  paras : List (String × List Nat)
  lets : List (String × List Nat)

/-- Findings tagged with where they are (`""` = the act's article sequence). -/
def tagged (s : String) (l : List Nat) : List (String × Nat × Nat) :=
  (jumps l).map (fun p => (s, p.1, p.2))

def checkAll : List (String × List Nat) → List (String × Nat × Nat)
  | [] => []
  | (s, l) :: rest => tagged s (0 :: l) ++ checkAll rest

/-- All findings of an act: article sequence first, then paragraphs, then list labels. -/
def check (n : Nums) : List (String × Nat × Nat) :=
  tagged "" n.arts ++ checkAll n.paras ++ checkAll n.lets

/-- Specification: the consecutive pairs of the list, filtered. -/
def jumpsSpec (l : List Nat) : List (Nat × Nat) :=
  (l.zip l.tail).filter (fun p => !(p.2 == p.1 + 1))

theorem jumps_spec : ∀ l : List Nat, jumps l = jumpsSpec l
  | [] => rfl
  | [_] => rfl
  | x :: y :: rest => by
    have ih := jumps_spec (y :: rest)
    simp only [jumps, ih, jumpsSpec, List.tail_cons, List.zip_cons_cons, List.filter_cons]
    by_cases h : y = x + 1 <;> simp [h]

/-- A finding is in `jumps l` exactly when it is a consecutive pair of `l` that is not a step
    of one. -/
theorem mem_jumps (l : List Nat) (p : Nat × Nat) :
    p ∈ jumps l ↔ p ∈ l.zip l.tail ∧ p.2 ≠ p.1 + 1 := by
  rw [jumps_spec, jumpsSpec, List.mem_filter]
  simp

/-! Fixtures: proved and refuted. -/
example : jumps [1, 2, 4, 5] = [(2, 4)] := by decide
example : jumps [1, 2, 3] = [] := by decide
example : jumps [3, 2] = [(3, 2)] := by decide
example : check ⟨[1, 2, 5], [("art_1", [1, 3])], [("art_1/para_1", [1, 2, 4])]⟩ =
    [("", 2, 5), ("art_1", 1, 3), ("art_1/para_1", 2, 4)] := by decide
example : check ⟨[1, 2, 5], [], []⟩ ≠ [] := by decide
example : check ⟨[1, 2], [("art_2", [2, 3])], []⟩ = [("art_2", 0, 2)] := by decide

end ChLaw.Consistency
