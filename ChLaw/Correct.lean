import ChLaw.Basic

/-!
# ChLaw.Correct: the cross-language comparison computes exactly what it claims

`ChLaw.Basic` compares the same act in two languages with `merge`, a single pass over two
key-sorted node lists, and reads the result off with `sel`. This file proves, once and for
all and with no assumption beyond sortedness, that the one-pass algorithm is correct: its output
is the plain set difference by key, and nothing else.

## What is proved

For all node lists `xs` and `ys` that are strictly increasing in `key` (`sortedAbove xs lo`
and `sortedAbove ys lo'` for some lower bounds, which every well-formed tree satisfies):

* `sel0_merge`: the entries tagged 0 are the `(ctx, eid)` of the nodes of `xs` whose key occurs
  nowhere in `ys`.
* `sel1_merge`: the entries tagged 1 are the `(ctx, eid)` of the nodes of `ys` whose key occurs
  nowhere in `xs`.
* `sel2_merge`: the entries tagged 2 are the `(ctx, eid)` of the repealed stubs of `xs` whose
  key occurs in `ys` as a live node.
* `sel3_merge`: the entries tagged 3 are the `(ctx, eid)` of the repealed stubs of `ys` whose
  key occurs in `xs` as a live node.

The right-hand sides (`missingSpec`, `repealedSpec`) are one-line `filter`/`map`/`any`
expressions that do not mention `merge`; each theorem is also stated with the expression
written out.

`cross_spec` lifts this to `cross`: whenever `cross de fr it = some ds`, the languages and act
ids are the expected ones, and `ds` is exactly the six `Diff`s (de,fr), (fr,de), (de,it),
(it,de), (fr,it), (it,fr) built from `missingSpec` and `repealedSpec` of the in-order node lists.
So a generated theorem `cross D.de D.fr D.it = some L` pins `L` down completely: `L` is the
set difference by key of the three published language versions, computed by the definitions
above rather than by the optimised algorithm.

## Index lookups

`T.findE` is a binary search. For an index with `indexOk ix = true`, `findE_eq_find` shows it
agrees with a plain linear search of the in-order list, `findE_isSome_iff` that it finds a key
exactly when some entry has it, and `linkStatus_eq_spec`/`linkReport_eq_spec` that the link
report is the plain list computation.

Everything is core Lean: no Mathlib, no `sorry`, no extra axioms.
-/

namespace ChLaw.Correct
open ChLaw

theorem sel_nil (t : Nat) : sel t [] = [] := rfl
theorem sel_cons (t : Nat) (e : Nat × Nat × String) (m : List (Nat × Nat × String)) :
    sel t (e :: m) = if e.1 == t then (e.2.1, e.2.2) :: sel t m else sel t m := rfl

theorem sortedAbove_cons (x : Node) (xs : List Node) (lo : Nat) :
    sortedAbove (x :: xs) lo = (Nat.blt lo x.key && sortedAbove xs x.key) := rfl

theorem merge_nil_cons (y : Node) (ys : List Node) :
    merge [] (y :: ys) = (1, y.ctx, y.eid) :: merge [] ys := rfl
theorem merge_cons_nil (x : Node) (xs : List Node) :
    merge (x :: xs) [] = (0, x.ctx, x.eid) :: merge xs [] := rfl
theorem merge_cons_cons (x : Node) (xs : List Node) (y : Node) (ys : List Node) :
    merge (x :: xs) (y :: ys) =
      if Nat.blt y.key x.key then (1, y.ctx, y.eid) :: merge (x :: xs) ys
      else if y.key == x.key then
        (if !x.live && y.live then [(2, x.ctx, x.eid)]
         else if x.live && !y.live then [(3, y.ctx, y.eid)] else []) ++ merge xs ys
      else (0, x.ctx, x.eid) :: merge xs (y :: ys) := rfl

/-- `(ctx, eid)` of the nodes of `xs` whose key occurs nowhere in `ys`, in order. -/
def missingSpec (xs ys : List Node) : List (Nat × String) :=
  (xs.filter (fun x => !(ys.any (fun y => y.key == x.key)))).map (fun x => (x.ctx, x.eid))

/-- `(ctx, eid)` of the repealed stubs of `xs` whose key occurs in `ys` as a live node,
    in order. -/
def repealedSpec (xs ys : List Node) : List (Nat × String) :=
  (xs.filter (fun x => !x.live && ys.any (fun y => y.key == x.key && y.live))).map
    (fun x => (x.ctx, x.eid))

theorem missingSpec_nil (ys : List Node) : missingSpec [] ys = [] := rfl
theorem missingSpec_cons (x : Node) (xs ys : List Node) :
    missingSpec (x :: xs) ys =
      if ys.any (fun y => y.key == x.key) = true then missingSpec xs ys
      else (x.ctx, x.eid) :: missingSpec xs ys := by
  simp only [missingSpec, List.filter_cons]
  by_cases h : ys.any (fun y => y.key == x.key) = true <;> simp [h]

theorem repealedSpec_nil (ys : List Node) : repealedSpec [] ys = [] := rfl
theorem repealedSpec_cons (x : Node) (xs ys : List Node) :
    repealedSpec (x :: xs) ys =
      if (!x.live && ys.any (fun y => y.key == x.key && y.live)) = true
      then (x.ctx, x.eid) :: repealedSpec xs ys else repealedSpec xs ys := by
  simp only [repealedSpec, List.filter_cons]
  by_cases h : (!x.live && ys.any (fun y => y.key == x.key && y.live)) = true <;> simp [h]

theorem missingSpec_nil_right (xs : List Node) :
    missingSpec xs [] = xs.map (fun x => (x.ctx, x.eid)) := by
  simp only [missingSpec, List.any_nil, Bool.not_false]
  rw [List.filter_eq_self.2 (fun _ _ => rfl)]

theorem repealedSpec_nil_right (xs : List Node) : repealedSpec xs [] = [] := by
  simp [repealedSpec]

theorem sortedAbove_gt : ∀ (zs : List Node) (lo : Nat), sortedAbove zs lo = true →
    ∀ a ∈ zs, lo < a.key := by
  intro zs
  induction zs with
  | nil => intro lo _ a ha; cases ha
  | cons z zs ih =>
    intro lo h a ha
    rw [sortedAbove_cons, Bool.and_eq_true, Nat.blt_eq] at h
    rcases List.mem_cons.1 ha with rfl | ha
    · exact h.1
    · exact Nat.lt_trans h.1 (ih _ h.2 a ha)

theorem any_key_false {zs : List Node} {lo n : Nat} (h : sortedAbove zs lo = true)
    (hn : n ≤ lo) : zs.any (fun a => a.key == n) = false := by
  rw [List.any_eq_false]
  intro a ha
  have := sortedAbove_gt zs lo h a ha
  simp; omega

theorem any_key_live_false {zs : List Node} {lo n : Nat} (h : sortedAbove zs lo = true)
    (hn : n ≤ lo) : zs.any (fun a => a.key == n && a.live) = false := by
  rw [List.any_eq_false]
  intro a ha
  have := sortedAbove_gt zs lo h a ha
  simp; omega


theorem missingSpec_cons_right_ne (y : Node) (ys : List Node) : ∀ (xs : List Node),
    (∀ a ∈ xs, a.key ≠ y.key) → missingSpec xs (y :: ys) = missingSpec xs ys := by
  intro xs
  induction xs with
  | nil => intro _; rfl
  | cons a xs ih =>
    intro h
    have ha : a.key ≠ y.key := h a (List.mem_cons_self ..)
    have := ih (fun b hb => h b (List.mem_cons_of_mem _ hb))
    rw [missingSpec_cons, missingSpec_cons, this]
    simp [List.any_cons, Ne.symm ha]

theorem repealedSpec_cons_right_ne (y : Node) (ys : List Node) : ∀ (xs : List Node),
    (∀ a ∈ xs, a.key ≠ y.key) → repealedSpec xs (y :: ys) = repealedSpec xs ys := by
  intro xs
  induction xs with
  | nil => intro _; rfl
  | cons a xs ih =>
    intro h
    have ha : a.key ≠ y.key := h a (List.mem_cons_self ..)
    have := ih (fun b hb => h b (List.mem_cons_of_mem _ hb))
    rw [repealedSpec_cons, repealedSpec_cons, this]
    simp [List.any_cons, Ne.symm ha]

theorem merge_nil_spec (ys : List Node) :
    sel 0 (merge [] ys) = [] ∧ sel 1 (merge [] ys) = ys.map (fun y => (y.ctx, y.eid)) ∧
    sel 2 (merge [] ys) = [] ∧ sel 3 (merge [] ys) = [] := by
  induction ys with
  | nil => exact ⟨rfl, rfl, rfl, rfl⟩
  | cons y ys ih =>
    obtain ⟨h0, h1, h2, h3⟩ := ih
    rw [merge_nil_cons]
    simp [sel_cons, h0, h1, h2, h3]

/-- All four tags at once, for arbitrary lower bounds. Strict sortedness is what lets the
    one-pass merge forget the head of one list: a key below the head of the other list cannot
    occur later in it. -/
theorem merge_spec : ∀ (xs ys : List Node) (lo lo' : Nat),
    sortedAbove xs lo = true → sortedAbove ys lo' = true →
    sel 0 (merge xs ys) = missingSpec xs ys ∧
    sel 1 (merge xs ys) = missingSpec ys xs ∧
    sel 2 (merge xs ys) = repealedSpec xs ys ∧
    sel 3 (merge xs ys) = repealedSpec ys xs := by
  intro xs
  induction xs with
  | nil =>
    intro ys lo lo' _ _
    obtain ⟨h0, h1, h2, h3⟩ := merge_nil_spec ys
    refine ⟨?_, ?_, ?_, ?_⟩
    · rw [h0]; rfl
    · rw [h1, missingSpec_nil_right]
    · rw [h2]; rfl
    · rw [h3, repealedSpec_nil_right]
  | cons x xs ihx =>
    intro ys lo lo' hx hy
    rw [sortedAbove_cons, Bool.and_eq_true, Nat.blt_eq] at hx
    obtain ⟨hlo, hxs⟩ := hx
    induction ys generalizing lo' with
    | nil =>
      obtain ⟨h0, h1, h2, h3⟩ := ihx [] x.key 0 hxs rfl
      rw [merge_cons_nil]
      simp [sel_cons, h0, h1, h2, h3, missingSpec_nil, repealedSpec_nil, missingSpec_nil_right,
        repealedSpec_nil_right]
    | cons y ys ihy =>
      have hy0 := hy
      rw [sortedAbove_cons, Bool.and_eq_true, Nat.blt_eq] at hy
      obtain ⟨hlo', hys⟩ := hy
      rw [merge_cons_cons]
      by_cases hlt : y.key < x.key
      · have hb : Nat.blt y.key x.key = true := by simpa using hlt
        have hall : sortedAbove (x :: xs) y.key = true := by
          rw [sortedAbove_cons, Bool.and_eq_true, Nat.blt_eq]; exact ⟨hlt, hxs⟩
        have hne : ∀ a ∈ x :: xs, a.key ≠ y.key := fun a ha =>
          Nat.ne_of_gt (sortedAbove_gt _ _ hall a ha)
        have F1 := any_key_false hall (Nat.le_refl y.key)
        have F2 := any_key_live_false hall (Nat.le_refl y.key)
        obtain ⟨h0, h1, h2, h3⟩ := ihy y.key hys
        rw [hb]
        simp only [↓reduceIte]
        refine ⟨?_, ?_, ?_, ?_⟩
        · rw [sel_cons]; simp [h0, missingSpec_cons_right_ne y ys _ hne]
        · rw [sel_cons, h1, missingSpec_cons]; simp [F1]
        · rw [sel_cons]; simp [h2, repealedSpec_cons_right_ne y ys _ hne]
        · rw [sel_cons, h3, repealedSpec_cons]; simp [F2]
      · have hb : Nat.blt y.key x.key = false :=
          Bool.eq_false_iff.2 (fun h => hlt (by simpa using h))
        rw [hb]
        simp only [Bool.false_eq_true, ↓reduceIte]
        by_cases hbeq : y.key = x.key
        · have hbq : (y.key == x.key) = true := by simpa using hbeq
          rw [hbq]
          simp only [↓reduceIte]
          have hne_xs : ∀ a ∈ xs, a.key ≠ y.key := fun a ha => by
            have := sortedAbove_gt _ _ hxs a ha; omega
          have hne_ys : ∀ b ∈ ys, b.key ≠ x.key := fun b hb => by
            have := sortedAbove_gt _ _ hys b hb; omega
          have F := any_key_live_false hys (Nat.le_of_eq hbeq.symm)
          have F' := any_key_live_false hxs (Nat.le_refl x.key)
          obtain ⟨h0, h1, h2, h3⟩ := ihx ys x.key y.key hxs hys
          have M1 : missingSpec (x :: xs) (y :: ys) = missingSpec xs ys := by
            rw [missingSpec_cons]; simp [hbeq, missingSpec_cons_right_ne y ys _ hne_xs]
          have M2 : missingSpec (y :: ys) (x :: xs) = missingSpec ys xs := by
            rw [missingSpec_cons]; simp [hbeq, missingSpec_cons_right_ne x xs _ hne_ys]
          have R1 : repealedSpec (x :: xs) (y :: ys) =
              (if (!x.live && y.live) = true then [(x.ctx, x.eid)] else []) ++ repealedSpec xs ys := by
            rw [repealedSpec_cons, repealedSpec_cons_right_ne y ys _ hne_xs]
            simp [hbeq, F]
            cases x.live <;> cases y.live <;> simp
          have R2 : repealedSpec (y :: ys) (x :: xs) =
              (if (!y.live && x.live) = true then [(y.ctx, y.eid)] else []) ++ repealedSpec ys xs := by
            rw [repealedSpec_cons, repealedSpec_cons_right_ne x xs _ hne_ys]
            simp [hbeq, F']
            cases x.live <;> cases y.live <;> simp
          rw [M1, M2, R1, R2]
          cases hxl : x.live <;> cases hyl : y.live <;>
            simp [sel_cons, h0, h1, h2, h3]
        · have hbq : (y.key == x.key) = false := by simpa using hbeq
          rw [hbq]
          simp only [Bool.false_eq_true, ↓reduceIte]
          have hlt' : x.key < y.key := by omega
          have hall : sortedAbove (y :: ys) x.key = true := by
            rw [sortedAbove_cons, Bool.and_eq_true, Nat.blt_eq]; exact ⟨hlt', hys⟩
          have hne : ∀ b ∈ y :: ys, b.key ≠ x.key := fun b hb =>
            Nat.ne_of_gt (sortedAbove_gt _ _ hall b hb)
          have F1 := any_key_false hall (Nat.le_refl x.key)
          have F2 := any_key_live_false hall (Nat.le_refl x.key)
          obtain ⟨h0, h1, h2, h3⟩ := ihx (y :: ys) x.key lo' hxs hy0
          refine ⟨?_, ?_, ?_, ?_⟩
          · rw [sel_cons, h0, missingSpec_cons]; simp [F1]
          · rw [sel_cons]; simp [h1, missingSpec_cons_right_ne x xs _ hne]
          · rw [sel_cons]; simp [h2, repealedSpec_cons, F2]
          · rw [sel_cons]; simp [h3, repealedSpec_cons_right_ne x xs _ hne]


/-! ## Main theorems for `merge` -/

theorem sel0_merge {xs ys : List Node} {lo lo' : Nat}
    (hx : sortedAbove xs lo = true) (hy : sortedAbove ys lo' = true) :
    sel 0 (merge xs ys) =
      (xs.filter (fun x => !(ys.any (fun y => y.key == x.key)))).map (fun x => (x.ctx, x.eid)) :=
  (merge_spec xs ys lo lo' hx hy).1

theorem sel1_merge {xs ys : List Node} {lo lo' : Nat}
    (hx : sortedAbove xs lo = true) (hy : sortedAbove ys lo' = true) :
    sel 1 (merge xs ys) =
      (ys.filter (fun y => !(xs.any (fun x => x.key == y.key)))).map (fun y => (y.ctx, y.eid)) :=
  (merge_spec xs ys lo lo' hx hy).2.1

theorem sel2_merge {xs ys : List Node} {lo lo' : Nat}
    (hx : sortedAbove xs lo = true) (hy : sortedAbove ys lo' = true) :
    sel 2 (merge xs ys) =
      (xs.filter (fun x => !x.live && ys.any (fun y => y.key == x.key && y.live))).map
        (fun x => (x.ctx, x.eid)) :=
  (merge_spec xs ys lo lo' hx hy).2.2.1

theorem sel3_merge {xs ys : List Node} {lo lo' : Nat}
    (hx : sortedAbove xs lo = true) (hy : sortedAbove ys lo' = true) :
    sel 3 (merge xs ys) =
      (ys.filter (fun y => !y.live && xs.any (fun x => x.key == y.key && x.live))).map
        (fun y => (y.ctx, y.eid)) :=
  (merge_spec xs ys lo lo' hx hy).2.2.2

/-! ## `cross` -/

/-- Both ordered diffs of one language pair, from the specification. -/
def pairSpec (a b : String) (xs ys : List Node) : List Diff :=
  [⟨a, b, missingSpec xs ys, repealedSpec xs ys⟩, ⟨b, a, missingSpec ys xs, repealedSpec ys xs⟩]

theorem pairDiffs_merge (a b : String) {xs ys : List Node} {lo lo' : Nat}
    (hx : sortedAbove xs lo = true) (hy : sortedAbove ys lo' = true) :
    pairDiffs a b (merge xs ys) = pairSpec a b xs ys := by
  obtain ⟨h0, h1, h2, h3⟩ := merge_spec xs ys lo lo' hx hy
  simp only [pairDiffs, pairSpec, h0, h1, h2, h3]

/-- The six diffs of three node lists, in the order (de,fr), (fr,de), (de,it), (it,de),
    (fr,it), (it,fr). -/
def crossSpec (d f i : List Node) : List Diff :=
  pairSpec "de" "fr" d f ++ pairSpec "de" "it" d i ++ pairSpec "fr" "it" f i

theorem sortedAbove_of_wfList {t : T Node} {xs : List Node} (h : wfList t xs = true) :
    sortedAbove xs 0 = true := by
  unfold wfList at h
  rw [Bool.and_eq_true] at h
  exact h.2

/-- If `cross` returns a list, the three acts carry the expected languages and the same act id,
    and the list is exactly the specification applied to the three in-order node lists. -/
theorem cross_spec {de fr it : Act} {ds : List Diff} (h : cross de fr it = some ds) :
    de.lang = "de" ∧ fr.lang = "fr" ∧ it.lang = "it" ∧ de.sr = fr.sr ∧ fr.sr = it.sr ∧
    sortedAbove de.nodes.toList 0 = true ∧ sortedAbove fr.nodes.toList 0 = true ∧
    sortedAbove it.nodes.toList 0 = true ∧
    ds = crossSpec de.nodes.toList fr.nodes.toList it.nodes.toList := by
  unfold cross at h
  dsimp only at h
  split at h
  · rename_i hc
    simp only [Bool.and_eq_true, beq_iff_eq] at hc
    obtain ⟨⟨⟨⟨⟨⟨⟨hde, hfr⟩, hit⟩, hs1⟩, hs2⟩, wd⟩, wf⟩, wi⟩ := hc
    have sd := sortedAbove_of_wfList wd
    have sf := sortedAbove_of_wfList wf
    have si := sortedAbove_of_wfList wi
    refine ⟨hde, hfr, hit, hs1, hs2, sd, sf, si, ?_⟩
    have hh := Option.some.inj h
    rw [← hh, crossSpec, pairDiffs_merge _ _ sd sf, pairDiffs_merge _ _ sd si,
      pairDiffs_merge _ _ sf si]
  · cases h

/-- Completeness half: on well-formed acts with the expected languages and act id, `cross`
    does return the specification. -/
theorem cross_eq_some {de fr it : Act}
    (hde : de.lang = "de") (hfr : fr.lang = "fr") (hit : it.lang = "it")
    (hs1 : de.sr = fr.sr) (hs2 : fr.sr = it.sr)
    (wd : wfList de.nodes de.nodes.toList = true) (wf : wfList fr.nodes fr.nodes.toList = true)
    (wi : wfList it.nodes it.nodes.toList = true) :
    cross de fr it = some (crossSpec de.nodes.toList fr.nodes.toList it.nodes.toList) := by
  have sd := sortedAbove_of_wfList wd
  have sf := sortedAbove_of_wfList wf
  have si := sortedAbove_of_wfList wi
  unfold cross
  simp only [hde, hfr, hit, hs1, hs2, wd, wf, wi, beq_self_eq_true, Bool.and_self, ↓reduceIte]
  rw [crossSpec, pairDiffs_merge _ _ sd sf, pairDiffs_merge _ _ sd si, pairDiffs_merge _ _ sf si]

/-! ## Index lookups -/

theorem toListAux_eq {α : Type} (t : T α) : ∀ acc : List α, t.toListAux acc = t.toList ++ acc := by
  induction t with
  | leaf => intro acc; rfl
  | node l x r ihl ihr =>
    intro acc
    show l.toListAux (x :: r.toListAux acc) = l.toListAux (x :: r.toListAux []) ++ acc
    rw [ihl, ihl, ihr, ihr []]
    simp

theorem toList_leaf {α : Type} : (T.leaf : T α).toList = [] := rfl

theorem toList_node {α : Type} (l : T α) (x : α) (r : T α) :
    (T.node l x r).toList = l.toList ++ x :: r.toList := by
  show l.toListAux (x :: r.toListAux []) = l.toList ++ x :: r.toList
  rw [toListAux_eq]
  rfl

theorem findE_leaf (k : Nat) : (T.leaf : T Entry).findE k = none := rfl

theorem findE_node (l : T Entry) (x : Entry) (r : T Entry) (k : Nat) :
    (T.node l x r).findE k =
      if k == x.key then some x else if Nat.blt k x.key then l.findE k else r.findE k := rfl

theorem sortedEntriesAbove_cons (x : Entry) (xs : List Entry) (lo : Nat) :
    sortedEntriesAbove (x :: xs) lo = (Nat.blt lo x.key && sortedEntriesAbove xs x.key) := rfl

theorem sortedEntriesAbove_pairwise : ∀ (xs : List Entry) (lo : Nat),
    sortedEntriesAbove xs lo = true →
    (∀ e ∈ xs, lo < e.key) ∧ xs.Pairwise (fun a b => a.key < b.key) := by
  intro xs
  induction xs with
  | nil => intro lo _; exact ⟨fun e he => (nomatch he), List.Pairwise.nil⟩
  | cons x xs ih =>
    intro lo h
    rw [sortedEntriesAbove_cons, Bool.and_eq_true, Nat.blt_eq] at h
    obtain ⟨hlo, hrest⟩ := h
    obtain ⟨hgt, hpw⟩ := ih x.key hrest
    refine ⟨?_, List.Pairwise.cons hgt hpw⟩
    intro e he
    rcases List.mem_cons.1 he with rfl | he
    · exact hlo
    · exact Nat.lt_trans hlo (hgt e he)

theorem findE_eq_find : ∀ (t : T Entry),
    t.toList.Pairwise (fun a b => a.key < b.key) → ∀ k : Nat,
    t.findE k = t.toList.find? (fun e => e.key == k) := by
  intro t
  induction t with
  | leaf => intro _ k; rfl
  | node l x r ihl ihr =>
    intro hpw k
    rw [toList_node, List.pairwise_append, List.pairwise_cons] at hpw
    obtain ⟨hl, ⟨hxr, hr⟩, hlx⟩ := hpw
    have hlx' : ∀ a ∈ l.toList, a.key < x.key := fun a ha => hlx a ha x (List.mem_cons_self ..)
    rw [findE_node, toList_node, List.find?_append]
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


theorem indexOk_pairwise {ix : T Entry} (h : indexOk ix = true) :
    ix.toList.Pairwise (fun a b => a.key < b.key) :=
  (sortedEntriesAbove_pairwise _ 0 h).2

/-- On a checked index the binary search finds a key exactly when some entry has it. -/
theorem findE_isSome_iff {ix : T Entry} (h : indexOk ix = true) (k : Nat) :
    (ix.findE k).isSome = true ↔ ∃ e ∈ ix.toList, e.key = k := by
  rw [findE_eq_find _ (indexOk_pairwise h), List.find?_isSome]
  simp

/-- ... and what it finds is an entry of the index with that key. -/
theorem findE_some {ix : T Entry} (h : indexOk ix = true) {k : Nat} {e : Entry}
    (he : ix.findE k = some e) : e ∈ ix.toList ∧ e.key = k := by
  rw [findE_eq_find _ (indexOk_pairwise h)] at he
  exact ⟨List.mem_of_find?_eq_some he, by simpa using List.find?_some he⟩

theorem find_of_mem : ∀ (l : List Entry), l.Pairwise (fun a b => a.key < b.key) →
    ∀ e ∈ l, l.find? (fun a => a.key == e.key) = some e := by
  intro l
  induction l with
  | nil => intro _ e he; cases he
  | cons a l ih =>
    intro hpw e he
    rw [List.pairwise_cons] at hpw
    rcases List.mem_cons.1 he with rfl | he
    · simp
    · have := hpw.1 e he
      have hne : (a.key == e.key) = false := by simpa using Nat.ne_of_lt this
      rw [List.find?_cons, hne]
      exact ih hpw.2 e he

/-- The status of a link, read off the in-order list of the index. -/
def linkStatusSpec (es : List Entry) (q : Link) : Nat :=
  match es.find? (fun e => e.key == q.key) with
  | none => 0
  | some e => if !e.inForce then 1 else if !e.inCorpus then 2 else 3

theorem linkStatus_eq_spec {ix : T Entry} (h : indexOk ix = true) (q : Link) :
    linkStatus ix q = linkStatusSpec ix.toList q := by
  unfold linkStatus linkStatusSpec
  rw [findE_eq_find _ (indexOk_pairwise h)]
  rfl

theorem linkStatus_zero_iff {ix : T Entry} (h : indexOk ix = true) (q : Link) :
    linkStatus ix q = 0 ↔ ∀ e ∈ ix.toList, e.key ≠ q.key := by
  rw [linkStatus_eq_spec h]
  unfold linkStatusSpec
  constructor
  · intro hs e he hk
    have := find_of_mem _ (indexOk_pairwise h) e he
    rw [hk] at this
    rw [this] at hs
    simp at hs
    by_cases a : e.inForce = false <;> by_cases b : e.inCorpus = false <;> simp [a, b] at hs
  · intro hall
    have : ix.toList.find? (fun e => e.key == q.key) = none := by
      rw [List.find?_eq_none]
      intro e he
      simpa using hall e he
    rw [this]

theorem linkStatus_spec_iff {ix : T Entry} (h : indexOk ix = true) (q : Link) (n : Nat)
    (hn : n ≠ 0) (P : Entry → Bool)
    (hP : ∀ e, (if !e.inForce then 1 else if !e.inCorpus then 2 else 3) = n ↔ P e = true) :
    linkStatus ix q = n ↔ ∃ e ∈ ix.toList, e.key = q.key ∧ P e = true := by
  rw [linkStatus_eq_spec h]
  unfold linkStatusSpec
  constructor
  · intro hs
    cases hf : ix.toList.find? (fun e => e.key == q.key) with
    | none => rw [hf] at hs; exact absurd hs.symm hn
    | some e =>
      rw [hf] at hs
      exact ⟨e, List.mem_of_find?_eq_some hf, by simpa using List.find?_some hf, (hP e).1 hs⟩
  · rintro ⟨e, he, hk, hPe⟩
    have := find_of_mem _ (indexOk_pairwise h) e he
    rw [hk] at this
    rw [this]
    exact (hP e).2 hPe


/-- Status 1: the target is in the index but not in force. -/
theorem linkStatus_one_iff {ix : T Entry} (h : indexOk ix = true) (q : Link) :
    linkStatus ix q = 1 ↔ ∃ e ∈ ix.toList, e.key = q.key ∧ e.inForce = false := by
  have := linkStatus_spec_iff h q 1 (by decide) (fun e => !e.inForce) (by
    intro e; cases hf : e.inForce <;> cases hc : e.inCorpus <;> simp)
  simpa using this

/-- Status 2: in force, but outside the corpus. -/
theorem linkStatus_two_iff {ix : T Entry} (h : indexOk ix = true) (q : Link) :
    linkStatus ix q = 2 ↔
      ∃ e ∈ ix.toList, e.key = q.key ∧ e.inForce = true ∧ e.inCorpus = false := by
  have := linkStatus_spec_iff h q 2 (by decide) (fun e => e.inForce && !e.inCorpus) (by
    intro e; cases hf : e.inForce <;> cases hc : e.inCorpus <;> simp)
  simpa using this

/-- Status 3: in force and in the corpus. -/
theorem linkStatus_three_iff {ix : T Entry} (h : indexOk ix = true) (q : Link) :
    linkStatus ix q = 3 ↔
      ∃ e ∈ ix.toList, e.key = q.key ∧ e.inForce = true ∧ e.inCorpus = true := by
  have := linkStatus_spec_iff h q 3 (by decide) (fun e => e.inForce && e.inCorpus) (by
    intro e; cases hf : e.inForce <;> cases hc : e.inCorpus <;> simp)
  simpa using this

/-- The link report, specified on the in-order list of the index. -/
def linkReportSpec (es : List Entry) (qs : List Link) : List (Nat × String × String) × Nat :=
  (qs.filterMap (fun q =>
      if linkStatusSpec es q == 3 then none else some (linkStatusSpec es q, q.site, q.id)),
   (qs.filter (fun q => linkStatusSpec es q == 3)).length)

theorem linkReport_eq_spec (ix : Index) (qs : List Link) :
    linkReport ix qs = linkReportSpec ix.1.toList qs := by
  induction qs with
  | nil => rfl
  | cons q qs ih =>
    have e : linkReport ix (q :: qs) =
        (if linkStatus ix.1 q == 3 then ((linkReport ix qs).1, (linkReport ix qs).2 + 1)
         else ((linkStatus ix.1 q, q.site, q.id) :: (linkReport ix qs).1, (linkReport ix qs).2)) :=
      rfl
    rw [e, ih, linkStatus_eq_spec ix.2]
    unfold linkReportSpec
    by_cases hs : linkStatusSpec ix.1.toList q = 3 <;>
      simp [hs]


end ChLaw.Correct
