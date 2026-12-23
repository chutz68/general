#!/usr/bin/env bash
# supren remove-duplicates - Synology wrapper. Deletes old-named photos that
# were already renamed, e.g. IMG_1234.JPG when 20200102_E-6D_1234.jpg exists:
#   - same folder, same image number (1234)
#   - old file is .jpg or .jpeg (any case), renamed file is .jpg
#   - both have exactly the same size
# The renamed file is always kept.
#
# Usage:
#   ./remove_duplicates.sh                        # asks for folder and apply flag
#   ./remove_duplicates.sh /volume1/photos        # asks only for the apply flag
#   ./remove_duplicates.sh /volume1/photos 1      # 1 = really delete
#   ./remove_duplicates.sh /volume1/photos 0      # 0 or empty = dry-run (demo only)
#   ./remove_duplicates.sh /volume1/photos 1 -c   # -c: also compare the bytes (slower, safer)
#
# Deletes cannot be undone - always look at the dry-run first.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

path="${1:-}"
apply="${2-__ask__}"
extra=()
[ "${3:-}" = "-c" ] && extra+=(--content)

if [ -z "$path" ]; then
    read -r -p "Folder to check for duplicates: " path
fi
if [ ! -d "$path" ]; then
    echo "Error: folder not found: $path" >&2
    exit 1
fi
if [ "$apply" = "__ask__" ]; then
    read -r -p "Apply? 1 = delete, 0 or Enter = demo only: " apply
fi
case "$apply" in
    1)    extra+=(--apply) ;;
    0|"") ;;
    *)    echo "Error: apply must be 1, 0 or empty, got '$apply'" >&2; exit 1 ;;
esac

export SUPREN_LOG_NAME="$(basename "$0" .sh)"  # log file: supren-remove_duplicates.log
exec "$HERE/supren.sh" remove-duplicates "$path" ${extra[@]+"${extra[@]}"}
