#!/bin/sh
# Keeps STATE.md's heartbeat fresh while the orchestrator session that started it is alive.
# Stops when that session exits (parent process gone) or MORNING.md exists.
cd "$(dirname "$0")/.." || exit 1
OWNER=${1:-$PPID}
while kill -0 "$OWNER" 2>/dev/null && [ ! -f MORNING.md ]; do
  ts=$(date +%Y-%m-%dT%H:%M:%S%z)
  sed -i '' "1s/.*/heartbeat: $ts/" STATE.md
  sleep 540
done
