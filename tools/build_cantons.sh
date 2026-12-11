#!/bin/sh
# Build the cantonal Lean library with a quarantine loop (docs/CANTONS_SPEC.md section 0).
#
#   sh tools/build_cantons.sh     LEAN_NUM_THREADS (default 3) bounds Lake's job pool; MAX_ROUNDS (default 5)
#
# Like tools/build.sh, for the library `ChLawCantons` (root ChLaw.Cantons.All). Each round runs
# `lake build ChLawCantons` under /usr/bin/time -l and logs to logs/build-cantons-<timestamp>-r<round>.log, then
# prints elapsed time and peak RSS. If the build fails, the generated acts whose D or C module failed are added
# to results/cantons/quarantine.json (with their first error line) by `tools/generate_cantons.py --scan-build-log`,
# the generator is rerun without them (`--regenerate --quarantine results/cantons/quarantine.json`: same selection as
# the last run) and the build is repeated, at most MAX_ROUNDS rounds. A single bad module never aborts the run; an
# error in ChLaw.Cantons.Basic/Correct/Test or a module that is no act's (nothing to quarantine) does.
# Exit status: 0 = green build (possibly with quarantined acts), 1 = still failing, 3 = not enough disk (< 20 GB).
cd "$(dirname "$0")/.." || exit 1
export PATH="$HOME/.elan/bin:$PATH"
export LEAN_NUM_THREADS="${LEAN_NUM_THREADS:-3}"
MAX_ROUNDS="${MAX_ROUNDS:-5}"
Q=results/cantons/quarantine.json
mkdir -p logs results/cantons

free_gb() { df -Pk . | awk 'NR == 2 { print int($4 / 1048576) }'; }

round=1
rc=1
while [ "$round" -le "$MAX_ROUNDS" ]; do
  if [ "$(free_gb)" -lt 20 ]; then
    echo "STOP: only $(free_gb) GB free (< 20 GB)"
    exit 3
  fi
  log="logs/build-cantons-$(date +%Y%m%d-%H%M%S)-r$round.log"
  echo "build round $round: LEAN_NUM_THREADS=$LEAN_NUM_THREADS, log $log"
  /usr/bin/time -l lake build ChLawCantons > "$log" 2>&1
  rc=$?
  elapsed=$(awk '/ real .* user .* sys/ { print $1; exit }' "$log")
  rss=$(awk '/maximum resident set size/ { printf "%.2f", $1 / 1073741824; exit }' "$log")
  echo "  exit $rc, elapsed ${elapsed:-?} s, peak RSS ${rss:-?} GB (largest single process)"
  if [ "$rc" -eq 0 ]; then
    [ -f "$Q" ] || echo '{}' > "$Q"
    echo "build green after round $round; quarantined: $(python3 -I -c "import json;print(len(json.load(open('$Q'))))")"
    grep -m1 "Build completed" "$log"
    exit 0
  fi
  grep -m3 -E "^error|error:" "$log" | cut -c1-240
  python3 -I tools/generate_cantons.py --scan-build-log "$log" --quarantine "$Q"
  scan=$?
  if [ "$scan" -ne 0 ]; then
    echo "no generated act to quarantine in this failure; stopping (see $log)"
    exit 1
  fi
  python3 -I tools/generate_cantons.py --regenerate --quarantine "$Q" || exit 1
  round=$((round + 1))
done
echo "still failing after $MAX_ROUNDS rounds"
exit 1
