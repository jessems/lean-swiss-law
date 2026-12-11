#!/bin/sh
# Mutation test for the cantonal layer: the proofs must notice one wrong fact in the data.
#
#   sh tools/mutation_test_cantons.sh
#
# 1. Picks one generated cantonal act (tools/mutate_cantons.py select; read-only).
# 2. Copies ChLaw/Basic.lean, ChLaw/Cantons/Basic.lean, that act's data and check module and the Lake files to
#    .cache/mutation_cantons/ (the repository's own files are never changed).
# 3. Builds the check module in the copy. It must pass; otherwise the test means nothing.
# 4. Mutation 1: flips one `live` from true to false in the last language's tree; the build must fail. Restores the
#    data module from the repository.
# 5. Mutation 2: drops one node from the same tree; the build must fail. Restores the data module.
# 6. Rebuilds the restored copy; it must pass again.
# Prints PASS or FAIL. Exit 0 on PASS, 1 otherwise. Logs are in .cache/mutation_cantons/.
cd "$(dirname "$0")/.." || exit 1
export PATH="$HOME/.elan/bin:$PATH"
export LEAN_NUM_THREADS="${LEAN_NUM_THREADS:-3}"
M=.cache/mutation_cantons
fail() { echo "FAIL: $*"; exit 1; }

MOD=$(python3 -I tools/mutate_cantons.py select .) || fail "no generated cantonal act can be mutated (see the message above)"
echo "act: $MOD"
D=ChLaw/Cantons/D/$MOD.lean
before=$(shasum -a 256 "$D" | cut -d' ' -f1)

rm -rf "$M" && mkdir -p "$M/ChLaw/Cantons/D" "$M/ChLaw/Cantons/C" || fail "cannot create $M"
cp ChLaw/Basic.lean "$M/ChLaw/" && cp ChLaw/Cantons/Basic.lean "$M/ChLaw/Cantons/" \
  && cp "$D" "$M/ChLaw/Cantons/D/" && cp "ChLaw/Cantons/C/$MOD.lean" "$M/ChLaw/Cantons/C/" \
  && cp lakefile.toml lean-toolchain "$M/" || fail "cannot copy the sources"
[ -f lake-manifest.json ] && cp lake-manifest.json "$M/"
# the copy only holds this act: its own library root is the check module
sed -i.bak "s|roots = \[\"ChLaw.Cantons.All\"\]|roots = [\"ChLaw.Cantons.C.$MOD\"]|" "$M/lakefile.toml" && rm -f "$M/lakefile.toml.bak"

build() { (cd "$M" && lake build "ChLaw.Cantons.C.$MOD") > "$M/$1.log" 2>&1; }

build baseline || fail "the unmutated check module ChLaw.Cantons.C.$MOD does not build (see $M/baseline.log)"
echo "baseline: ChLaw.Cantons.C.$MOD builds"

for kind in live drop; do
  python3 -I tools/mutate_cantons.py apply "$M" "$MOD" "$kind" || fail "could not apply the $kind mutation"
  if build "mutated_$kind"; then
    fail "the build passed with a wrong fact (mutation $kind) in ChLaw/Cantons/D/$MOD.lean (see $M/mutated_$kind.log)"
  fi
  echo "mutation $kind: the build fails as required ($(grep -c 'error' "$M/mutated_$kind.log") error line(s); see $M/mutated_$kind.log)"
  cp "$D" "$M/ChLaw/Cantons/D/$MOD.lean" || fail "cannot restore the data module"
done

build restored || fail "the restored copy does not build (see $M/restored.log)"
after=$(shasum -a 256 "$D" | cut -d' ' -f1)
[ "$before" = "$after" ] || fail "the repository's own $D changed"
echo "PASS: both mutated builds fail, the restored copy builds, the repository's data module is untouched"
exit 0
