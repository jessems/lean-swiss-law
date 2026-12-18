#!/bin/sh
# Run one council seat on the named batches (blind; each seat writes only its own vote files).
#   sh council/items/run_seat.sh sonnet b01 b02 ...
# Models: sonnet = claude-sonnet-5-5 (Claude Code CLI). The carbon seat (gemini-4-carbon) and, from round 2, the
# astra seat (gpt-6.3-astra; round 1 used grok-4.7-build-fast) run through the orchestrator with the same message.
# Logs in council/items/logs/.
cd "$(dirname "$0")/../.." || exit 1
seat=$1; shift
list=""
for b in "$@"; do list="$list council/items/batches/$b.json"; done
msg="You are council seat '$seat'. Read council/items/prompt.md and follow it exactly. Your seat name is '$seat'. The batch files are:$list. For each batch <name>, write council/items/votes/<name>__$seat.json as the prompt says. Do not read any other file."
log="council/items/logs/$seat-$1-$(date +%H%M%S).log"
case "$seat" in
  sonnet) claude -p "$msg" --model claude-sonnet-5-5 --allowedTools "Read,Write" --permission-mode acceptEdits > "$log" 2>&1 ;;
esac
echo "$seat $*: exit $?"
