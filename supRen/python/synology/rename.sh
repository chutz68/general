#!/usr/bin/env bash
# supren rename - Synology wrapper.
#
# Usage:
#   ./rename.sh                          # asks for folder and apply flag
#   ./rename.sh /volume1/photosimport    # asks only for the apply flag
#   ./rename.sh /volume1/photosimport 1  # 1 = really rename
#   ./rename.sh /volume1/photosimport 0  # 0 or empty = dry-run (demo only)
#   ./rename.sh /volume1/photosimport 0 debug   # also list the silently skipped files:
#                                               # unknown_pattern and unknown_camera
#
# The undo journal of an applied rename goes to logs/ next to this script:
#   ./supren.sh undo logs/supren_undo_<timestamp>.json

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

path="${1:-}"
apply="${2-__ask__}"
debug=""
case "${3:-}" in
    "")                   ;;
    debug|-debug|--debug) debug="--debug" ;;
    *) echo "Error: 3rd argument must be 'debug' or empty, got '$3'" >&2; exit 1 ;;
esac

if [ -z "$path" ]; then
    read -r -p "Folder to rename: " path
fi
if [ ! -d "$path" ]; then
    echo "Error: folder not found: $path" >&2
    exit 1
fi

if [ "$apply" = "__ask__" ]; then
    read -r -p "Apply? 1 = rename, 0 or Enter = demo only: " apply
fi
case "$apply" in
    1)    option="--apply" ;;
    0|"") option="" ;;
    *)    echo "Error: apply must be 1, 0 or empty, got '$apply'" >&2; exit 1 ;;
esac

mkdir -p "$HERE/logs"
journal="$HERE/logs/supren_undo_$(date +%Y%m%d_%H%M%S).json"

export SUPREN_LOG_NAME="$(basename "$0" .sh)"  # log file: supren-rename.log
# shellcheck disable=SC2086  # $option/$debug are intentionally unquoted (empty = no arg)
exec "$HERE/supren.sh" rename "$path" --journal "$journal" $option $debug
