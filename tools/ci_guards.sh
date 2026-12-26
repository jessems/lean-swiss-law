#!/bin/sh
# Run the guards that need no network and no source cache (continuous verification, verify.yml).
#
#   sh tools/ci_guards.sh OUTDIR [guard ...]
#
# Without arguments runs every guard below. Runs all of them even after a failure, writes
# OUTDIR/guards.json ({guard: "passed" | "failed (exit N)"}) and exits 1 if any failed.
# Not run here because they need the caches that are not in git: tests/test_parse.py (Fedlex XML),
# tests/test_parse_md_canton.py and tests/test_parse_md_arfa.py (cantonal Markdown snapshots).
set -uf
OUT=$1; shift
mkdir -p "$OUT"
cd "$(dirname "$0")/.." || exit 1
ALL="check_lean_source check_keys check_counts check_keys_cantons check_counts_cantons check_consistency
check_federal_unchanged check_fedcons check_textchecks check_corpus unit_tests"
[ $# -gt 0 ] && ALL="$*"
fail=0
json="{"
sep=""
for g in $ALL; do
  case $g in
    unit_tests) cmd="python3 -I -m unittest discover -s tests -p test_*_cantons.py" ;;
    *) cmd="python3 -I tools/$g.py" ;;
  esac
  echo "::group::$g"
  start=$(date +%s)
  $cmd
  rc=$?
  echo "::endgroup::"
  if [ $rc -eq 0 ]; then res="passed"; else res="failed (exit $rc)"; fail=1; echo "::error::$g failed (exit $rc)"; fi
  echo "$g: $res in $(( $(date +%s) - start )) s"
  json="$json$sep\"$g\": \"$res\""
  sep=", "
done
echo "$json}" > "$OUT/guards.json"
exit $fail
