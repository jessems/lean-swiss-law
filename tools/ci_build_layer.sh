#!/bin/sh
# Build one Lake target for continuous verification (.github/workflows/verify.yml) and measure it.
#
#   sh tools/ci_build_layer.sh LAYER TARGET OUTDIR
#
# Runs `lake build TARGET` under GNU time (Linux) or BSD time (macOS) and samples the memory used by
# the whole machine every 2 s. Writes OUTDIR/LAYER.json (status, seconds, peak RSS of the largest
# single process, peak memory used on the machine) and OUTDIR/LAYER.log. Exit status = lake's.
set -u
LAYER=$1; TARGET=$2; OUT=$3
mkdir -p "$OUT"
LOG="$OUT/$LAYER.log"
MEM="$OUT/$LAYER.mem"
: > "$MEM"

used_kb() {
  if [ -r /proc/meminfo ]; then
    awk '/^MemTotal:/ { t = $2 } /^MemAvailable:/ { a = $2 } END { print t - a }' /proc/meminfo
  else
    echo 0
  fi
}
( while :; do used_kb >> "$MEM"; sleep 2; done ) &
SAMPLER=$!

start=$(date +%s)
if [ -x /usr/bin/time ] && /usr/bin/time -v true > /dev/null 2>&1; then
  /usr/bin/time -v lake build "$TARGET" > "$LOG" 2>&1
else
  /usr/bin/time -l lake build "$TARGET" > "$LOG" 2>&1
fi
rc=$?
end=$(date +%s)
kill "$SAMPLER" 2> /dev/null

rss_gb=$(awk '/Maximum resident set size \(kbytes\)/ { printf "%.3f", $NF / 1048576; exit }
              /maximum resident set size/ { printf "%.3f", $1 / 1073741824; exit }' "$LOG")
used_gb=$(sort -n "$MEM" | tail -1 | awk '{ printf "%.3f", $1 / 1048576 }')
jobs=$(grep -oE 'Build completed successfully \([0-9]+ jobs\)' "$LOG" | grep -oE '[0-9]+' | tail -1)
status=passed
[ "$rc" -eq 0 ] || status=failed
cat > "$OUT/$LAYER.json" <<EOF
{"layer": "$LAYER", "target": "$TARGET", "status": "$status", "exit": $rc, "seconds": $((end - start)),
 "peak_rss_gb": ${rss_gb:-null}, "peak_used_gb": ${used_gb:-null}, "lake_jobs": ${jobs:-null}}
EOF
echo "$LAYER ($TARGET): $status in $((end - start)) s, peak RSS ${rss_gb:-?} GB (largest process), peak used ${used_gb:-?} GB (machine), ${jobs:-?} jobs"
grep -E "^error|error:" "$LOG" | head -20
tail -3 "$LOG"
exit "$rc"
