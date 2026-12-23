#!/usr/bin/env bash
# supren extensions - Synology wrapper (replaces scripts/rename_extensions.sh + cleanup_jpegs.sh):
# lowercase extensions (.JPG -> .jpg), then .jpeg -> .jpg; a .jpeg identical to an
# existing .jpg is deleted, a different one is skipped.
#
# Usage:
#   ./extensions.sh                          # asks for folder and apply flag
#   ./extensions.sh /volume1/photosimport    # asks only for the apply flag
#   ./extensions.sh /volume1/photosimport 1  # 1 = really rename
#   ./extensions.sh /volume1/photosimport 0  # 0 or empty = dry-run (demo only)
#
# The undo journal of an applied run goes to logs/ next to this script:
#   ./supren.sh undo logs/supren_undo_<timestamp>.json

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

path="${1:-}"
apply="${2-__ask__}"

if [ -z "$path" ]; then
    read -r -p "Folder to fix extensions in: " path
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

export SUPREN_LOG_NAME="$(basename "$0" .sh)"  # log file: supren-extensions.log
# shellcheck disable=SC2086  # $option is intentionally unquoted (empty = no arg)
exec "$HERE/supren.sh" extensions "$path" --journal "$journal" $option
