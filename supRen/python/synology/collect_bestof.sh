#!/usr/bin/env bash
# supren collect-bestof - Synology wrapper (replaces scripts/create_bestof.sh).
# Copies the JPGs of every <source>/<year>/*BestOf* folder into <target>/<year>/.
# Existing target files are never overwritten.
#
# Usage:
#   ./collect_bestof.sh                                  # asks for source and apply flag
#   ./collect_bestof.sh /volume1/photo 0                 # dry-run, default target:
#                                                        #   /volume1/photosBestOf/bestof
#   ./collect_bestof.sh /volume1/photo 1                 # really copy
#   ./collect_bestof.sh /volume1/photo 1 /volume1/x      # custom target

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

src="${1:-}"
apply="${2-__ask__}"
target="${3:-}"

if [ -z "$src" ]; then
    read -r -p "Source folder (contains the year folders): " src
fi
if [ ! -d "$src" ]; then
    echo "Error: folder not found: $src" >&2
    exit 1
fi
if [ "$apply" = "__ask__" ]; then
    read -r -p "Apply? 1 = copy, 0 or Enter = demo only: " apply
fi
args=(collect-bestof "$src")
[ -n "$target" ] && args+=("$target")
case "$apply" in
    1)    args+=(--apply) ;;
    0|"") ;;
    *)    echo "Error: apply must be 1, 0 or empty, got '$apply'" >&2; exit 1 ;;
esac

export SUPREN_LOG_NAME="$(basename "$0" .sh)"  # log file: supren-collect_bestof.log
exec "$HERE/supren.sh" "${args[@]}"
