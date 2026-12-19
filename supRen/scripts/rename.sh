#!/usr/bin/env bash
# Wrapper for: python -m supren rename <path> [--apply]
#
# Usage:
#   ./rename.sh                     # asks for path and apply flag
#   ./rename.sh D:/photosimport     # asks only for the apply flag
#   ./rename.sh D:/photosimport 1   # apply = 1 -> really rename
#   ./rename.sh D:/photosimport 0   # apply = 0 (or empty) -> demo only
#
# Runs from the python/ folder, because supren only loads from there and
# looks for supren.json in the current directory (REVIEW.md, B2).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_DIR="$SCRIPT_DIR/../python"

path="${1:-}"
apply="${2-__ask__}"

if [ -z "$path" ]; then
    read -r -p "Folder to rename: " path
fi
if [ ! -d "$path" ]; then
    echo "Error: folder not found: $path" >&2
    exit 1
fi
# Make the path absolute before changing into python/.
# pwd -W gives a Windows path in Git Bash; on Linux/Synology it fails, so use pwd.
path="$(cd "$path" && (pwd -W 2>/dev/null || pwd))"

if [ "$apply" = "__ask__" ]; then
    read -r -p "Apply? 1 = rename, 0 or Enter = demo only: " apply
fi

case "$apply" in
    1)    option="--apply" ;;
    0|"") option="" ;;
    *)    echo "Error: apply must be 1, 0 or empty, got '$apply'" >&2; exit 1 ;;
esac

if command -v python >/dev/null 2>&1; then PY=python; else PY=python3; fi

cd "$PYTHON_DIR"
echo ">> $PY -m supren rename $path $option"
# shellcheck disable=SC2086  # $option is intentionally unquoted (empty = no arg)
$PY -m supren rename "$path" $option
