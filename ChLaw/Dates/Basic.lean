/-!
# ChLaw.Dates.Basic: impossible calendar dates in the text of an act

Hand-written, core only. The generator (`tools/cantonal_dates.py`) reads each act version in one
language and lists every day–month(–year) date written with a month name ("31. Juni 2004",
"31 juin", "1er mars 1990", "29 febbraio 1900"), as `(where, cls, day, month, year)`:
`where` is the provision as printed, `cls` the class (0 = the act's own text, 1 = footnote or
editorial note, 2 = date inside the cited title of another act), `month` is 1–12, `year` is
`0` when the text gives none. Which strings are dates is decided by the generator, not by the
kernel; whether a date exists in the Gregorian calendar is decided here, and each generated
theorem states the exact list of dates that do not.

`validDate_iff` proves, for all inputs, what `validDate` computes (Gregorian leap years:
divisible by 4 and not by 100, or by 400; a 29 February without a year is accepted, since the
year is unknown). `invalid_spec` proves that `invalid` is exactly the filter by `validDate`.
-/

namespace ChLaw.Dates

/-- Gregorian leap year. -/
def leap (y : Nat) : Bool := (y % 4 == 0 && y % 100 != 0) || y % 400 == 0

/-- Days in month `m` of year `y` (`y = 0`: year unknown, February has 29); `0` for no month. -/
def daysIn (m y : Nat) : Nat :=
  if m == 2 then (if y == 0 || leap y then 29 else 28)
  else if m == 4 || m == 6 || m == 9 || m == 11 then 30
  else if 1 ≤ m && m ≤ 12 then 31
  else 0

def validDate (d m y : Nat) : Bool := 1 ≤ d && d ≤ daysIn m y

/-- One date found in the text: `(where, cls, day, month, year)`. -/
abbrev DateRef := String × Nat × Nat × Nat × Nat

def DateRef.ok (r : DateRef) : Bool := validDate r.2.2.1 r.2.2.2.1 r.2.2.2.2

/-- The dates of the list that do not exist, in order. -/
def invalid : List DateRef → List DateRef
  | [] => []
  | r :: rest => if r.ok then invalid rest else r :: invalid rest

/-! ## Specification -/

theorem leap_iff (y : Nat) : leap y = true ↔ (y % 4 = 0 ∧ y % 100 ≠ 0) ∨ y % 400 = 0 := by
  unfold leap
  simp [bne_iff_ne]

theorem daysIn_spec (m y : Nat) :
    daysIn m y =
      if m = 2 then (if y = 0 ∨ ((y % 4 = 0 ∧ y % 100 ≠ 0) ∨ y % 400 = 0) then 29 else 28)
      else if m = 4 ∨ m = 6 ∨ m = 9 ∨ m = 11 then 30
      else if 1 ≤ m ∧ m ≤ 12 then 31 else 0 := by
  unfold daysIn
  have hl := leap_iff y
  by_cases h2 : m = 2
  · subst h2
    by_cases hy : y = 0
    · simp [hy]
    · by_cases hL : leap y = true
      · simp [hy, hL, hl.1 hL]
      · have : ¬((y % 4 = 0 ∧ y % 100 ≠ 0) ∨ y % 400 = 0) := fun h => hL (hl.2 h)
        simp [hy, hL, this]
  · by_cases h30 : m = 4 ∨ m = 6 ∨ m = 9 ∨ m = 11
    · rcases h30 with h | h | h | h <;> subst h <;> simp
    · have h4 : m ≠ 4 := fun h => h30 (Or.inl h)
      have h6 : m ≠ 6 := fun h => h30 (Or.inr (Or.inl h))
      have h9 : m ≠ 9 := fun h => h30 (Or.inr (Or.inr (Or.inl h)))
      have h11 : m ≠ 11 := fun h => h30 (Or.inr (Or.inr (Or.inr h)))
      simp [h2, h4, h6, h9, h11]

/-- A date is valid exactly when the month is 1–12 and the day is between 1 and the number of
    days of that month (February: 29 in a leap year or when the year is not given, else 28). -/
theorem validDate_iff (d m y : Nat) :
    validDate d m y = true ↔
      1 ≤ m ∧ m ≤ 12 ∧ 1 ≤ d ∧
      d ≤ (if m = 2 then (if y = 0 ∨ ((y % 4 = 0 ∧ y % 100 ≠ 0) ∨ y % 400 = 0) then 29 else 28)
           else if m = 4 ∨ m = 6 ∨ m = 9 ∨ m = 11 then 30 else 31) := by
  unfold validDate
  rw [daysIn_spec]
  by_cases h2 : m = 2
  · subst h2; simp
  · by_cases h30 : m = 4 ∨ m = 6 ∨ m = 9 ∨ m = 11
    · rcases h30 with h | h | h | h <;> subst h <;> simp
    · by_cases hr : 1 ≤ m ∧ m ≤ 12
      · simp [h2, h30, hr]
      · simp only [h2, h30, hr, ite_false, Bool.and_eq_true, decide_eq_true_eq]
        constructor
        · intro h; omega
        · intro h; exact absurd ⟨h.1, h.2.1⟩ hr

theorem invalid_spec : ∀ l : List DateRef, invalid l = l.filter (fun r => !r.ok)
  | [] => rfl
  | r :: rest => by
    by_cases h : r.ok = true
    · simp [invalid, h, invalid_spec rest]
    · simp [invalid, h, invalid_spec rest]

/-- A date is listed exactly when it occurs in the text's list and does not exist. -/
theorem mem_invalid (l : List DateRef) (r : DateRef) :
    r ∈ invalid l ↔ r ∈ l ∧ validDate r.2.2.1 r.2.2.2.1 r.2.2.2.2 = false := by
  rw [invalid_spec, List.mem_filter]
  simp [DateRef.ok]

/-! Fixtures: proved and refuted. -/
example : validDate 31 6 2004 = false := by decide
example : validDate 30 6 2004 = true := by decide
example : validDate 31 9 0 = false := by decide
example : validDate 30 2 0 = false := by decide
example : validDate 29 2 0 = true := by decide
example : validDate 29 2 1900 = false := by decide
example : validDate 29 2 2000 = true := by decide
example : validDate 29 2 2004 = true := by decide
example : validDate 29 2 2023 = false := by decide
example : validDate 31 12 1999 = true := by decide
example : validDate 0 5 2000 = false := by decide
example : validDate 1 13 2000 = false := by decide
example : invalid [("§ 10", 0, 31, 6, 0), ("§ 11", 0, 30, 6, 0), ("Art. 9", 1, 31, 9, 0)] =
    [("§ 10", 0, 31, 6, 0), ("Art. 9", 1, 31, 9, 0)] := by decide
example : invalid [("Art. 1", 0, 29, 2, 2000)] ≠ [("Art. 1", 0, 29, 2, 2000)] := by decide

end ChLaw.Dates
