#!/bin/sh
# Mutation test: the proofs must notice one wrong fact in the data (docs/SPEC.md section 6, item 2).
#
#   sh tools/mutation_test.sh
#
# 1. Copies ChLaw/, ChLaw.lean and the Lake files to .cache/mutation/ (the repository's own files
#    are never changed).
# 2. Picks one generated act whose check module can be broken by one flip (tools/mutate_live.py).
# 3. Builds that check module in the copy. It must pass; otherwise the test means nothing.
# 4. Flips one `live` from true to false in the fr tree of that act's data module.
# 5. Builds the same check module again. The build must fail.
# Prints PASS or FAIL. Exit 0 on PASS, 1 otherwise. Logs are in .cache/mutation/.
cd "$(dirname "$0")/.." || exit 1
export PATH="$HOME/.elan/bin:$PATH"
M=.cache/mutation
fail() { echo "FAIL: $*"; exit 1; }

rm -rf "$M" && mkdir -p "$M" || fail "cannot create $M"
cp -R ChLaw "$M/" || fail "cannot copy ChLaw/"
cp ChLaw.lean lakefile.toml lean-toolchain "$M/" || fail "cannot copy the Lake files"
[ -f lake-manifest.json ] && cp lake-manifest.json "$M/"

MOD=$(python3 -I tools/mutate_live.py select "$M") || fail "no generated act can be mutated (see the message above)"
echo "act: $MOD"

if ! (cd "$M" && lake build "ChLaw.C.$MOD") > "$M/baseline.log" 2>&1; then
  fail "the unmutated check module ChLaw.C.$MOD does not build (see $M/baseline.log)"
fi
echo "baseline: ChLaw.C.$MOD builds"

python3 -I tools/mutate_live.py apply "$M" "$MOD" || fail "could not apply the mutation"

if (cd "$M" && lake build "ChLaw.C.$MOD") > "$M/mutated.log" 2>&1; then
  fail "the build passed with a wrong fact in ChLaw/D/$MOD.lean (see $M/mutated.log)"
fi
echo "PASS: the mutated build fails as required ($(grep -c '^error' "$M/mutated.log") error line(s); see $M/mutated.log)"
exit 0
