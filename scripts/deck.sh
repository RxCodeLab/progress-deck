#!/usr/bin/env bash
# deck.sh build [--force] <build_script.js> [args]             run a build with lib/ on NODE_PATH; --force overwrites
# deck.sh check [--require-render|--inspection-only] [--config-dir DIR] [--slide-plan storyline.md] <deck.pptx> [output-parent]
# deck.sh titles [--font F --size PT --width IN --lang L] <storyline.md>  measure Slide plan titles before review
# deck.sh verify <check-run> [empty-image-packet]              verify the retained files and optionally stage slide images
# deck.sh diff [--text] [--fix-log F] <previous> <new>         changed text per slide; with --fix-log, the stalled-slide rules
# deck.sh lock <delivered-folder> --check-run <check-run> [--replace]  at handover: hash each slide's sources and slide
# deck.sh update-start <delivered-folder> <new-folder>        copy the delivered folder (no deck, lock or checks), then plan
# deck.sh update-plan <delivered-folder> --new <new-folder>   per slide key: carried, check, missing, refreshed or new
# deck.sh update-check <delivered-folder> <new-folder> <check-run>  plan current, carried slides identical by key
# deck.sh concept <ratio|textsize|whiten|ab-packet|ab-decide> ... concept-figure tools for the PaperBanana A/B
# deck.sh review <lens> <packet> <record.json> [options]       stage a review packet and prompt for any reviewer
# deck.sh review check-packet <record.json>                    confirm a reader changed no staged file
# Setup first: bash scripts/setup.sh
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
DECK_HOME=${PROGRESS_DECK_HOME:-$HOME/.local/share/progress-deck}
case "$DECK_HOME" in /*) ;; *) DECK_HOME="$PWD/$DECK_HOME" ;; esac
PY=(uv run -q --no-project --python 3.12 --with python-pptx --with pypdfium2 python -B)
VPY=(uv run -q --no-project --python 3.12 --with lxml --with defusedxml python)
auto_offline=
# Use the warm uv cache without contacting the package index when the cache already has the packages.
# Agent sandboxes usually block the index, and an online lookup there fails before LibreOffice starts.
# An explicit UV_OFFLINE (0 or 1) is respected.
prefer_offline() {
  if [ -z "${UV_OFFLINE+x}" ] && UV_OFFLINE=1 "${PY[@]}" -c 'import pptx, pypdfium2' >/dev/null 2>&1; then
    export UV_OFFLINE=1; auto_offline=1
  fi
}

cmd=${1:-}; shift || true
case "$cmd" in
  build)
    [ -d "$DECK_HOME/node/node_modules" ] || { echo "run scripts/setup.sh first"; exit 1; }
    if [ "${1:-}" = --force ]; then export DECK_OVERWRITE=1; shift; fi
    NODE_PATH="$DECK_HOME/node/node_modules:$HERE/lib${NODE_PATH:+:$NODE_PATH}" node "$@"
    ;;
  check)
    prefer_offline
    mode=--require-render
    config=${DECK_CONFIG_DIR:-}
    plan=
    while [ "$#" -gt 0 ]; do
      case "$1" in
        --require-render|--inspection-only) mode=$1; shift ;;
        --config-dir) config=${2:?provide the policy directory}; shift 2 ;;
        --slide-plan) plan=$(realpath "${2:?provide the storyline with its Slide plan}"); shift 2 ;;
        --) shift; break ;;
        -*) echo "unknown check option: $1" >&2; exit 2 ;;
        *) break ;;
      esac
    done
    deck=$(realpath "${1:?provide a deck.pptx}"); name=$(basename "$deck" .pptx)
    config=${config:-$(dirname "$deck")}
    parent=${2:-$(dirname "$deck")/render}
    mkdir -p -- "$parent"
    parent=$(cd -- "$parent" && pwd -P)
    out=$(mktemp -d "$parent/check.XXXXXXXX")
    echo "check output: $out"
    snapshot="$out/$name.pptx"
    # check.json is written only when every check passes; reviews stage from check.json alone.
    renderer_failed=
    trap 'if [ ! -f "$out/check.json" ]; then rm -f -- "$snapshot"
      echo "no check.json in $out: this check did not pass, so no review can be staged from it." >&2
      if [ -n "$renderer_failed" ]; then echo "The renderer could not run; the deck may be fine. Rerun the check where LibreOffice can start." >&2
      else echo "Fix the failures above (an overflow or wording hit is enough) and rerun the check." >&2; fi; fi' EXIT
    cp -p -- "$deck" "$snapshot"
    # The slide plan defaults to storyline.md in the policy directory; the check fails without one.
    # Drawn text: the build's record beside the deck, and R sidecars under the deck and policy folders.
    drawn=(--drawn-text "$(dirname "$deck")")
    [ "$(cd -- "$config" && pwd -P)" = "$(dirname "$deck")" ] || drawn+=(--drawn-text "$config")
    "${PY[@]}" "$HERE/scripts/inspect_deck.py" check "$snapshot" "$out/$name.md" "$config" ${plan:+--slide-plan "$plan"} \
      "${drawn[@]}"
    # Optional Office package validator from the pptx skill.
    v=${PPTX_VALIDATOR:-$(ls "$HOME"/.claude/skills/synced/*/pptx/scripts/office/validate.py "$HOME"/.claude/skills/pptx/scripts/office/validate.py 2>/dev/null | head -1 || true)}
    if [ -n "$auto_offline" ] && ! "${VPY[@]}" -c 'import lxml, defusedxml' >/dev/null 2>&1; then
      VPY=(env -u UV_OFFLINE "${VPY[@]}")   # validator packages are not cached yet: let uv fetch them
    fi
    if [ -n "$v" ]; then "${VPY[@]}" "$v" "$snapshot" | tail -n 1
    else echo "pptx validator not found: not run (set PPTX_VALIDATOR to its validate.py)"; fi
    if [ "$mode" = --inspection-only ]; then
      "${PY[@]}" "$HERE/scripts/inspect_deck.py" finish "$snapshot" "$out"
      echo "inspection only: render and visual review pending"
    else
      soffice=${DECK_SOFFICE:-$(ls "$DECK_HOME"/libreoffice/opt/libreoffice*/program/soffice 2>/dev/null | head -1 || true)}
      mac_app=/Applications/LibreOffice.app/Contents/MacOS/soffice
      if [ -z "$soffice" ] && [ -x "$mac_app" ]; then soffice=$mac_app; fi
      if [ -z "$soffice" ]; then soffice=$(command -v soffice || true); fi
      if [ -z "$soffice" ]; then
        echo "renderer required: install LibreOffice, set DECK_SOFFICE or run --inspection-only" >&2
        exit 1
      fi
      "${PY[@]}" "$HERE/scripts/inspect_deck.py" finish "$snapshot" "$out" --renderer "$soffice" || {
        rc=$?; if [ "$rc" -eq 3 ]; then renderer_failed=1; fi; exit "$rc"; }
    fi
    ;;
  titles) prefer_offline; "${PY[@]}" "$HERE/scripts/inspect_deck.py" titles "$@" ;;
  verify) prefer_offline; "${PY[@]}" "$HERE/scripts/inspect_deck.py" verify "$@" ;;
  diff) prefer_offline; "${PY[@]}" "$HERE/scripts/inspect_deck.py" diff "$@" ;;
  lock|update-start|update-plan|update-check) prefer_offline; "${PY[@]}" "$HERE/scripts/update_deck.py" "$cmd" "$@" ;;
  review) prefer_offline; "${PY[@]}" "$HERE/scripts/review_packet.py" "$@" ;;
  concept)
    prefer_offline
    CPY=(uv run -q --no-project --python 3.12 --with python-pptx --with numpy --with scipy python -B)
    if [ -n "$auto_offline" ] && ! "${CPY[@]}" -c 'import numpy, scipy' >/dev/null 2>&1; then
      CPY=(env -u UV_OFFLINE "${CPY[@]}")   # image packages are not cached yet: let uv fetch them
    fi
    "${CPY[@]}" "$HERE/scripts/concept_ab.py" "$@" ;;
  *) sed -n '2,14p' "$0"; exit 1 ;;
esac
