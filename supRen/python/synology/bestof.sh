#!/usr/bin/env bash
# supren bestof - Synology wrapper. Copies rated photos (XMP Rating >= min_rating
# from supren.json) from SRC into the BestOf tree under DEST.
#
# Usage:
#   ./bestof.sh                # asks for filter and apply flag
#   ./bestof.sh 2026           # filter = 2026, asks for the apply flag
#   ./bestof.sh 2026 1         # filter = 2026, really copy (use this in Task Scheduler)
#   ./bestof.sh "" 1           # no filter (whole SRC tree), really copy
#   ./bestof.sh 2026 0         # dry-run
#
# Source and destination default to the paths below; override them per call
# with environment variables, e.g.  SRC=/volume1/other DEST=/volume1/x ./bestof.sh 2026 1

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

SRC="${SRC:-/volume1/photos}"
DEST="${DEST:-/volume1/photo}"

if [ $# -ge 1 ]; then
    filter="$1"
else
    read -r -p "Filter (substring of the source path, e.g. a year; Enter = all): " filter
fi
apply="${2-__ask__}"
if [ "$apply" = "__ask__" ]; then
    read -r -p "Apply? 1 = copy, 0 or Enter = demo only: " apply
fi
case "$apply" in
    1)    option="--apply" ;;
    0|"") option="" ;;
    *)    echo "Error: apply must be 1, 0 or empty, got '$apply'" >&2; exit 1 ;;
esac

for d in "$SRC" "$DEST"; do
    if [ ! -d "$d" ]; then
        echo "Error: folder not found: $d" >&2
        exit 1
    fi
done

args=(bestof "$SRC" "$DEST")
[ -n "$filter" ] && args+=(--filter "$filter")
export SUPREN_LOG_NAME="$(basename "$0" .sh)"  # log file: supren-bestof.log
# shellcheck disable=SC2086  # $option is intentionally unquoted (empty = no arg)
exec "$HERE/supren.sh" "${args[@]}" $option
