#!/bin/sh
# Mutation test for the federal numbering layer: the proofs must notice one wrong fact in the data.
#
#   sh tools/mutation_test_fedcons.sh
#
# 1. Picks the smallest data module of ChLaw/FedConsistency/D (tools/mutate_fedcons.py select).
# 2. Copies the kernel files, that data module, its check module and the Lake files to
#    .cache/mutation_fedcons/ (the repository's own files are never changed).
# 3. Builds the check module in the copy. It must pass; otherwise the test means nothing.
# 4. Mutation 1 (seq): one step of one numbering sequence becomes a jump; the build must fail.
# 5. Mutation 2 (eid): one eId code is repeated; the build must fail.
# 6. Rebuilds the restored copy; it must pass again.
# Prints PASS or FAIL. Exit 0 on PASS, 1 otherwise. Logs are in .cache/mutation_fedcons/.
cd "$(dirname "$0")/.." || exit 1
export PATH="$HOME/.elan/bin:$PATH"
M=.cache/mutation_fedcons
fail() { echo "FAIL: $*"; exit 1; }

MOD=$(python3 -I tools/mutate_fedcons.py select .) || fail "no data module to mutate"
echo "module: $MOD"
D=ChLaw/FedConsistency/D/$MOD.lean
before=$(shasum -a 256 "$D" | cut -d' ' -f1)
rm -rf "$M" && mkdir -p "$M/ChLaw/FedConsistency/D" "$M/ChLaw/FedConsistency/C" "$M/ChLaw/Consistency" || fail "cannot create $M"
cp ChLaw/Consistency/Basic.lean "$M/ChLaw/Consistency/" && cp ChLaw/FedConsistency/Basic.lean "$M/ChLaw/FedConsistency/" \
  && cp "$D" "$M/ChLaw/FedConsistency/D/" && cp "ChLaw/FedConsistency/C/$MOD.lean" "$M/ChLaw/FedConsistency/C/" \
  && cp lakefile.toml lean-toolchain "$M/" || fail "cannot copy the sources"
[ -f lake-manifest.json ] && cp lake-manifest.json "$M/"
sed -i.bak "s|roots = \[\"ChLaw.FedConsistency.All\"\]|roots = [\"ChLaw.FedConsistency.C.$MOD\"]|" "$M/lakefile.toml" && rm -f "$M/lakefile.toml.bak"

build() { (cd "$M" && lake build "ChLaw.FedConsistency.C.$MOD") > "$M/$1.log" 2>&1; }

build baseline || fail "the unmutated check module does not build (see $M/baseline.log)"
echo "baseline: ChLaw.FedConsistency.C.$MOD builds"
for kind in seq eid; do
  python3 -I tools/mutate_fedcons.py apply "$M" "$MOD" "$kind" || fail "could not apply the $kind mutation"
  if build "mutated_$kind"; then
    fail "the build passed with a wrong fact (mutation $kind) (see $M/mutated_$kind.log)"
  fi
  echo "mutation $kind: the build fails as required ($(grep -c 'error' "$M/mutated_$kind.log") error line(s))"
  grep -m1 -A2 "error" "$M/mutated_$kind.log" | cut -c1-200
  cp "$D" "$M/ChLaw/FedConsistency/D/$MOD.lean" || fail "cannot restore the data module"
done
build restored || fail "the restored copy does not build (see $M/restored.log)"
after=$(shasum -a 256 "$D" | cut -d' ' -f1)
[ "$before" = "$after" ] || fail "the repository's own $D changed"
echo "PASS: both mutated builds fail, the restored copy builds, the repository's data module is untouched"
exit 0
