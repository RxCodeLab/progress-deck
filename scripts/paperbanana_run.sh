#!/usr/bin/env bash
# paperbanana_run.sh <brief.md> <caption> <output-parent> [aspect-ratio]
# Make one PaperBanana candidate from a concept brief through a host-delegated PaperBanana install.
#   PAPERBANANA_DIR  root of the install (with .mcp.json and the paperbanana skill); required
#   PB_BACKEND       image backend, default codex
#   PB_ITERATIONS    critic iterations, default 3
# The aspect ratio is the supported ratio nearest the slide's image slot (deck.sh concept ratio --slot WxH);
# default 16:9. Each run gets a new folder under <output-parent> holding the iterations and host.log.
set -euo pipefail
[ "$#" -ge 3 ] || { sed -n '2,8p' "$0"; exit 2; }
brief=$(cd "$(dirname "$1")" && pwd)/$(basename "$1"); caption=$2; parent=$3; ratio=${4:-16:9}
case "$ratio" in 1:1|2:3|3:2|3:4|4:3|9:16|16:9|21:9) ;; *) echo "unsupported aspect ratio: $ratio" >&2; exit 2 ;; esac
: "${PAPERBANANA_DIR:?set PAPERBANANA_DIR to the PaperBanana install, or use the R route}"
[ -f "$brief" ] || { echo "brief not found: $brief" >&2; exit 2; }
mkdir -p "$parent"
out=$(mktemp -d "$(cd "$parent" && pwd)/run.XXXXXX")
cd "$PAPERBANANA_DIR"
status=0
env -u CLAUDECODE -u CLAUDE_CODE_SESSION_ID claude -p "Use the paperbanana skill to make a methodology diagram from $brief with the caption \"$caption\". Options: image_backend ${PB_BACKEND:-codex}, aspect_ratio $ratio, iterations ${PB_ITERATIONS:-3}, output_dir $out. Follow the style section of the source exactly. When done, reply with the final image path and the last critic verdict." \
  --mcp-config .mcp.json --strict-mcp-config \
  --allowedTools mcp__paperbanana-host__pb_start mcp__paperbanana-host__pb_submit \
                 mcp__paperbanana-host__pb_render mcp__paperbanana-host__pb_status Read Agent Skill \
  > "$out/host.log" 2>&1 || status=$?
echo "$(basename "$brief"): exit $status -> $out"
echo "Next: deck.sh concept ratio --slot WxH --image <final image> --requested $ratio, then the word-and-arrow check."
exit "$status"
