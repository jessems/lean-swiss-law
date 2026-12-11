#!/bin/sh
# The whole pipeline, in order, from an empty .cache/ to README.md. Stops at the first failing step.
# Each step logs to logs/<step>.log. Needs network for the two fetch steps only.
# Stops before the build if less than 20 GB is free (the same limit as tools/fetch.py).
# Not included: tools/mutation_test.sh (run it separately; it builds in .cache/mutation/).
cd "$(dirname "$0")/.." || exit 1
export PATH="$HOME/.elan/bin:$PATH"
mkdir -p logs

log() { echo "[$(date +%T)] $*"; }
free_gb() { df -Pk . | awk 'NR == 2 { print int($4 / 1048576) }'; }
step() {
  name=$1; shift
  log "$name"
  "$@" > "logs/$name.log" 2>&1
  rc=$?
  if [ $rc -ne 0 ]; then
    log "FAILED: $name (exit $rc); see logs/$name.log"
    tail -5 "logs/$name.log"
    exit $rc
  fi
  tail -1 "logs/$name.log"
}

step fetch-index python3 -I tools/fetch.py index
step fetch-files python3 -I tools/fetch.py files
step parse      python3 -I tools/parse_akn.py --all
step figures    python3 -I tools/tierb_figures.py --all
step refs_de    python3 -I tools/tierb_refs.py --all --lang de
step refs_fr    python3 -I tools/tierb_refs.py --all --lang fr
step refs_it    python3 -I tools/tierb_refs.py --all --lang it
step generate   python3 -I tools/generate.py --all

if [ "$(free_gb)" -lt 20 ]; then
  log "STOP: only $(free_gb) GB free; the build needs more"
  exit 3
fi
log "build (free disk $(free_gb) GB)"
sh tools/build.sh > logs/build.log 2>&1
rc=$?
if [ $rc -ne 0 ]; then
  log "FAILED: build (exit $rc); see logs/build.log"
  tail -5 logs/build.log
  exit $rc
fi
tail -1 logs/build.log

step check_lean_source python3 -I tools/check_lean_source.py
step check_keys        python3 -I tools/check_keys.py
step check_counts      python3 -I tools/check_counts.py
step render_readme     python3 -I tools/render_readme.py
log "done: README.md rendered from results/counts.json"
