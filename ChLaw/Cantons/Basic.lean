import ChLaw.Basic

/-!
# ChLaw.Cantons.Basic: the cross-language comparison for any list of language versions

Hand-written. The federal comparison `ChLaw.cross` is fixed to three trees in the order
de, fr, it. Cantonal law comes in two languages (Bern, Fribourg, Valais: de, fr) or three
(Graubünden: de, rm, it). `crossL` takes the expected languages as a list and the act's trees
in the same order, and returns the differences of every pair `(i, j)` with `i < j`, both
directions, in list order: for `[a, b, c]` the pairs (a,b), (b,a), (a,c), (c,a), (b,c), (c,b).

It reuses the federal building blocks unchanged (`Node`, `Act`, `Diff`, `wfList`, `merge`,
`pairDiffs`), so every guarantee proved for them in `ChLaw.Correct` carries over;
`ChLaw.Cantons.Correct` proves the specification of `crossL` and that on `["de","fr","it"]`
it coincides with the federal `cross`. The federal definitions are not changed.
-/

namespace ChLaw.Cantons
open ChLaw

/-- The diffs of `x` against each act of `ys`, in order (both directions per pair). -/
noncomputable def pairsWith (x : Act) (ys : List Act) : List Diff :=
  List.rec (motive := fun _ => List Diff) []
    (fun y _ ih => pairDiffs x.lang y.lang (merge x.nodes.toList y.nodes.toList) ++ ih) ys

/-- The diffs of every pair `(i, j)` with `i < j`, in list order. -/
noncomputable def allPairs (as : List Act) : List Diff :=
  List.rec (motive := fun _ => List Diff) [] (fun a rest ih => pairsWith a rest ++ ih) as

/-- The languages of `as`, in order. -/
def langsOf (as : List Act) : List String := as.map Act.lang

/-- Every act carries the act id `s`. -/
def allSr (s : String) (as : List Act) : Bool := as.all (fun a => a.sr == s)

/-- All acts carry the act id of the first one. -/
def sameSr (as : List Act) : Bool :=
  match as with
  | [] => true
  | a :: rest => allSr a.sr rest

/-- Every tree is well formed (non-empty, strictly increasing keys). -/
noncomputable def allWf (as : List Act) : Bool :=
  List.rec (motive := fun _ => Bool) true
    (fun a _ ih => wfList a.nodes a.nodes.toList && ih) as

/-- Cross-language structural differences of one act in the languages `ls`. `none` unless
    there are at least two acts, their languages are exactly `ls` in that order, they carry
    the same act id, and every tree is well formed. -/
noncomputable def crossL (ls : List String) (as : List Act) : Option (List Diff) :=
  if Nat.blt 1 as.length && langsOf as == ls && sameSr as && allWf as
  then some (allPairs as) else none

end ChLaw.Cantons
