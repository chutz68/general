#!/usr/bin/env bash
# cleanup_jpegs.sh
# Unifies the extension .jpeg -> .jpg, recursively.
#   - If "name.jpg" already exists:
#       identical (size AND content, cmp) -> "name.jpeg" is DELETED
#       different                         -> skipped (nothing is lost)
#   - If "name.jpg" does not exist -> "name.jpeg" is RENAMED to "name.jpg".
#
# DEMO MODE by default (nothing is changed, only shows what would be done).
# With --apply the changes are really executed.
#
# Usage:
#   ./cleanup_jpegs.sh <directory>             (demo)
#   ./cleanup_jpegs.sh <directory> --apply     (really execute)

set -u

usage() { echo "Usage: $0 <directory> [--apply]"; }

if [ $# -lt 1 ]; then usage >&2; exit 1; fi
case "$1" in -h|--help) usage; exit 0 ;; esac

DIR_ARG="$1"; shift
APPLY=0
for arg in "$@"; do
    case "$arg" in
        --apply) APPLY=1 ;;
        *) echo "Unknown option: $arg" >&2; usage >&2; exit 1 ;;
    esac
done

# Resolve to an absolute path (symlinks resolved)
if ! DIR=$(cd -- "$DIR_ARG" 2>/dev/null && pwd -P); then
    echo "Error: directory '$DIR_ARG' does not exist." >&2
    usage >&2
    exit 1
fi

banner() {
    echo "=============================================================="
    if [ $APPLY -eq 1 ]; then
        echo " APPLY MODE - changes are REALLY being made!"
    else
        echo " DEMO MODE - NOTHING will be changed."
        echo " To actually execute, pass --apply as 2nd parameter."
    fi
    echo "=============================================================="
}

# File size in bytes (GNU/BusyBox stat, fallback BSD stat)
file_size() {
    stat -c%s -- "$1" 2>/dev/null || stat -f%z -- "$1"
}

banner
echo "Directory: $DIR"
echo

COUNT_DELETED=0
COUNT_RENAMED=0
COUNT_SKIPPED=0

while IFS= read -r -d '' jpeg; do
    jpg="${jpeg%.jpeg}.jpg"

    if [ -e "$jpg" ] || [ -L "$jpg" ]; then
        if [ ! -f "$jpg" ] || [ -L "$jpg" ]; then
            echo "Skipped (target is not a regular file): $jpg"
            COUNT_SKIPPED=$((COUNT_SKIPPED + 1))
            continue
        fi

        size_a=$(file_size "$jpeg")
        size_b=$(file_size "$jpg")
        if [ "$size_a" != "$size_b" ]; then
            echo "Skipped (size differs: $size_a vs. $size_b): $jpeg"
            COUNT_SKIPPED=$((COUNT_SKIPPED + 1))
            continue
        fi
        if ! cmp -s -- "$jpeg" "$jpg"; then
            echo "Skipped (same size, content differs): $jpeg"
            COUNT_SKIPPED=$((COUNT_SKIPPED + 1))
            continue
        fi

        if [ $APPLY -eq 1 ]; then
            if rm -- "$jpeg"; then
                echo "Deleted (identical to .jpg): $jpeg"
                COUNT_DELETED=$((COUNT_DELETED + 1))
            else
                echo "ERROR deleting: $jpeg" >&2
                COUNT_SKIPPED=$((COUNT_SKIPPED + 1))
            fi
        else
            echo "[DEMO] Would delete (identical to .jpg): $jpeg"
            COUNT_DELETED=$((COUNT_DELETED + 1))
        fi
    else
        if [ $APPLY -eq 1 ]; then
            if mv -n -- "$jpeg" "$jpg" && [ ! -e "$jpeg" ]; then
                echo "Renamed: $jpeg -> $jpg"
                COUNT_RENAMED=$((COUNT_RENAMED + 1))
            else
                echo "ERROR/skipped while renaming: $jpeg" >&2
                COUNT_SKIPPED=$((COUNT_SKIPPED + 1))
            fi
        else
            echo "[DEMO] Would rename: $jpeg -> $jpg"
            COUNT_RENAMED=$((COUNT_RENAMED + 1))
        fi
    fi
done < <(find "$DIR" -type f -name '*.jpeg' -print0)

echo
echo "--------------------------------------------------------------"
if [ $APPLY -eq 1 ]; then
    echo "Deleted:                  $COUNT_DELETED"
    echo "Renamed:                  $COUNT_RENAMED"
else
    echo "Would delete:             $COUNT_DELETED"
    echo "Would rename:             $COUNT_RENAMED"
fi
echo "Skipped:                  $COUNT_SKIPPED"
echo
banner
[ $APPLY -eq 0 ] && echo " (Run with --apply to execute)"
exit 0
