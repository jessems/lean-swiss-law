#!/bin/sh
# Run one council seat on the named batches (blind; each seat writes only its own vote files).
#   sh council/textrefs/run_seat.sh <seat> b01 b02 ...      seat: sonnet | carbon | grok
# Models: sonnet = claude-sonnet-5-5 (Claude Code CLI), carbon = gemini-4-carbon (Gemini CLI),
#         grok = grok-4.7-build-fast (Grok CLI). Logs in council/textrefs/logs/.
cd "$(dirname "$0")/../.." || exit 1
seat=$1; shift
list=""
for b in "$@"; do list="$list council/textrefs/batches/$b.json"; done
msg="You are council seat '$seat'. Read council/textrefs/prompt.md and follow it exactly. Your seat name is '$seat'. The batch files are:$list. For each batch <name>, write council/textrefs/votes/<name>__$seat.json as the prompt says. Do not read any other file."
log="council/textrefs/logs/$seat-$1-$(date +%H%M%S).log"
case "$seat" in
  sonnet) claude -p "$msg" --model claude-sonnet-5-5 --allowedTools "Read,Write" --permission-mode acceptEdits > "$log" 2>&1 ;;
  carbon) gemini -m gemini-4-carbon -y "$msg" > "$log" 2>&1 ;;
  grok)   "$HOME/.grok/bin/grok" -p "$msg" -m grok-4.7-build-fast --always-approve > "$log" 2>&1 ;;
esac
echo "$seat $*: exit $?"
