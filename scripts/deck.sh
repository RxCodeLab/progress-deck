#!/usr/bin/env bash
# deck.sh build [--run-parent DIR] BUILDER.js [args]
# deck.sh crop SOURCE.pdf PAGE [X Y W H OUT.png]
# deck.sh forms OUTPUT_PARENT MODULE.js
# deck.sh revise LATEST.pptx DELIVERED.pptx RUN_PARENT
# deck.sh check DECK.pptx [OUTDIR] [--outline FILE] [--evidence FILE] [--codes FILE] [--roles FILE] [--sources DIR] [--look auto|block|report] [--inspection-only]
# deck.sh validate outline|forms FILE [--outline FILE]
# deck.sh test-check
# deck.sh test-templates
# deck.sh lint [identifier-list]
# Setup first: bash scripts/setup.sh
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
DECK_HOME=${PROGRESS_DECK_HOME:-$HOME/.local/share/progress-deck}
case "$DECK_HOME" in /*) ;; *) DECK_HOME="$PWD/$DECK_HOME" ;; esac
PY=(uv run -q --no-project --python 3.12 --with python-pptx --with pymupdf --with pillow --with jsonschema python -B)

new_run() {
  mkdir -p "$1"
  mktemp -d "$(cd "$1" && pwd)/run.XXXXXXXX"
}

renderer() {
  if [ -n "${DECK_SOFFICE:-}" ]; then printf '%s\n' "$DECK_SOFFICE"; return; fi
  local bundled mac_app
  bundled=$(ls "$DECK_HOME"/libreoffice/opt/libreoffice*/program/soffice 2>/dev/null | head -1 || true)
  mac_app=/Applications/LibreOffice.app/Contents/MacOS/soffice
  if [ -n "$bundled" ]; then printf '%s\n' "$bundled"
  elif [ -x "$mac_app" ]; then printf '%s\n' "$mac_app"
  else command -v soffice || true; fi
}

warm_uv() {
  if [ -z "${UV_OFFLINE+x}" ] && UV_OFFLINE=1 "${PY[@]}" -c 'import pptx, pymupdf, PIL, jsonschema' >/dev/null 2>&1; then
    export UV_OFFLINE=1
  fi
}

run_node() {
  [ -d "$DECK_HOME/node/node_modules" ] || { echo "run scripts/setup.sh first" >&2; exit 1; }
  NODE_PATH="$DECK_HOME/node/node_modules:$HERE/lib${NODE_PATH:+:$NODE_PATH}" node "$@"
}

cmd=${1:-}; shift || true
case "$cmd" in
  build)
    if [ "${1:-}" = --run-parent ]; then
      parent=${2:?provide a run parent}; builder=${3:?provide a builder}; shift 3
      DECK_RUN_DIR=$(new_run "$parent")
      export DECK_RUN_DIR
      set -- "$builder" "$DECK_RUN_DIR" "$@"
    fi
    run_node "$@"
    ;;
  crop)
    warm_uv
    "${PY[@]}" "$HERE/scripts/crop_exhibit.py" "$@"
    ;;
  forms)
    [ "$#" -eq 2 ] || { echo "Usage: deck.sh forms OUTPUT_PARENT MODULE.js" >&2; exit 2; }
    DECK_SOFFICE=$(renderer)
    [ -n "$DECK_SOFFICE" ] || { echo "renderer required: install LibreOffice or set DECK_SOFFICE" >&2; exit 1; }
    DECK_RUN_DIR=$(new_run "$1")
    export DECK_RUN_DIR DECK_SOFFICE
    warm_uv
    run_node "$HERE/scripts/render_forms.js" "$DECK_RUN_DIR" "$2"
    "${PY[@]}" "$HERE/scripts/render_forms.py" "$DECK_RUN_DIR"
    ;;
  revise)
    python3 -B "$HERE/scripts/revise_deck.py" "$@"
    ;;
  check)
    warm_uv
    deck=$(realpath "${1:?provide a deck.pptx}"); shift
    soffice=$(renderer)
    case " $* " in
      *" --inspection-only "*) ;;
      *) [ -n "$soffice" ] || { echo "renderer required: install LibreOffice or set DECK_SOFFICE" >&2; exit 1; } ;;
    esac
    DECK_SOFFICE=$soffice "${PY[@]}" "$HERE/scripts/check_deck.py" "$deck" "$@" < /dev/null
    ;;
  plan)
    node "$HERE/lib/deck_plan.js" "$@"
    ;;
  image-hash)
    warm_uv
    "${PY[@]}" "$HERE/scripts/source_fidelity.py"
    ;;
  validate)
    warm_uv
    "${PY[@]}" "$HERE/scripts/stage_records.py" "$@"
    ;;
  test-check)
    warm_uv
    DECK_SOFFICE=$(renderer)
    export DECK_SOFFICE
    "${PY[@]}" "$HERE/scripts/test_check.py" "$@"
    ;;
  test-templates)
    Rscript "$HERE/scripts/test_templates.R" "$@"
    ;;
  lint)
    python3 -B "$HERE/scripts/lint_identifiers.py" "$@"
    ;;
  *) sed -n '2,11p' "$0"; exit 1 ;;
esac
