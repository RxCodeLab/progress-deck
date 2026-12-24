#!/usr/bin/env bash
# Run the configured paperbanana_sub CLI with its own generation settings.
# paperbanana_run.sh BRIEF CAPTION OUTPUT_PARENT [REFERENCE.png]   (the deck's first accepted picture, as a style reference)
set -euo pipefail
if [ "$#" -lt 3 ] || [ "$#" -gt 4 ]; then
  sed -n '2,3p' "$0" >&2
  exit 2
fi
: "${PAPERBANANA_BIN:?Set PAPERBANANA_BIN to the paperbanana_sub CLI or its launcher}"
launcher=$(command -v "$PAPERBANANA_BIN") || { echo "paperbanana_sub launcher not found" >&2; exit 2; }
if [[ "$launcher" = */* ]]; then launcher=$(realpath "$launcher"); fi
brief=$(realpath "$1")
[ -s "$brief" ] || { echo "A study process brief is required" >&2; exit 2; }
reference=()
if [ "$#" -eq 4 ]; then
  [ -s "$4" ] || { echo "The reference picture is missing or empty" >&2; exit 2; }
  reference=(--image "$(realpath "$4")")
fi
mkdir -p "$3"
out=$(mktemp -d "$(cd "$3" && pwd)/run.XXXXXXXX")
"$launcher" generate --input "$brief" --caption "$2" --output "$out/overview.png" ${reference[@]+"${reference[@]}"} >"$out/generation.log" 2>&1 || {
  printf 'paperbanana_sub failed. See %s\n' "$out/generation.log" >&2
  exit 1
}
[ -s "$out/overview.png" ] || { echo "paperbanana_sub did not save $out/overview.png" >&2; exit 1; }
printf 'Overview: %s\nGeneration log: %s\n' "$out/overview.png" "$out/generation.log"
