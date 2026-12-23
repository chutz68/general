#!/usr/bin/env bash
# supren cleanup - Synology wrapper. Cleans up Synology <-> pCloud sync duplicates
# (replaces scripts/cleanup_conflicts.sh):
#   pass 1: "*_conflict.jpg" -> deleted if the original exists, else renamed to it
#   pass 2: "YYYYMMDD_XXXX_nnnn<suffix>.ext" -> deleted if identical to the
#           original, renamed to it if the original is missing
#
# Usage:
#   ./cleanup.sh                      # asks for folder and apply flag
#   ./cleanup.sh /volume1/photo       # asks only for the apply flag
#   ./cleanup.sh /volume1/photo 1     # 1 = really delete/rename
#   ./cleanup.sh /volume1/photo 0     # 0 or empty = dry-run (demo only)
#   ./cleanup.sh /volume1/photo 1 -s  # -s: compare by size only (faster, less safe)
#
# Deletes cannot be undone - always look at the dry-run first.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

path="${1:-}"
apply="${2-__ask__}"
extra=()
[ "${3:-}" = "-s" ] && extra+=(--size-only)

if [ -z "$path" ]; then
    read -r -p "Folder to clean up: " path
fi
if [ ! -d "$path" ]; then
    echo "Error: folder not found: $path" >&2
    exit 1
fi
if [ "$apply" = "__ask__" ]; then
    read -r -p "Apply? 1 = delete/rename, 0 or Enter = demo only: " apply
fi
case "$apply" in
    1)    extra+=(--apply) ;;
    0|"") ;;
    *)    echo "Error: apply must be 1, 0 or empty, got '$apply'" >&2; exit 1 ;;
esac

export SUPREN_LOG_NAME="$(basename "$0" .sh)"  # log file: supren-cleanup.log
exec "$HERE/supren.sh" cleanup "$path" ${extra[@]+"${extra[@]}"}
