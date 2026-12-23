#!/usr/bin/env bash
# rename_extensions.sh
# Renames file extensions (jpg, jpeg, mp4, mov, avi, png, gif, tif, tiff,
# dng, cr2, cr3) to lowercase, recursively.
# Example: IMG_0001.JPG -> IMG_0001.jpg
#
# DEMO MODE by default (nothing is changed, only shows what would be done).
# With --apply the files are really renamed.
#
# Usage:
#   ./rename_extensions.sh <directory>             (demo)
#   ./rename_extensions.sh <directory> --apply     (really rename)

set -u

EXTENSIONS="jpg jpeg mp4 mov avi png gif tif tiff dng cr2 cr3"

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

banner
echo "Directory: $DIR"
echo

# Build the find expression for all extensions (case-insensitive)
FIND_ARGS=()
for e in $EXTENSIONS; do
    [ ${#FIND_ARGS[@]} -gt 0 ] && FIND_ARGS+=(-o)
    FIND_ARGS+=(-iname "*.$e")
done

COUNT_RENAMED=0
COUNT_SKIPPED=0
COUNT_ALREADY=0

while IFS= read -r -d '' f; do
    dir=$(dirname "$f")
    name=$(basename "$f")
    base="${name%.*}"
    ext="${name##*.}"
    new_ext=$(echo "$ext" | tr '[:upper:]' '[:lower:]')

    if [ "$ext" = "$new_ext" ]; then
        COUNT_ALREADY=$((COUNT_ALREADY + 1))
        continue
    fi

    target="$dir/$base.$new_ext"

    # Check for a real collision: an entry with exactly the target name must
    # exist in the directory (find -name compares stored names
    # case-sensitively). A plain "[ -e ]" is always true on case-insensitive
    # file systems (SMB share, Btrfs with casefold, NTFS, macOS) because
    # photo.jpg resolves to photo.JPG there.
    if [ -n "$(find "$dir" -maxdepth 1 -name "$base.$new_ext" -print | head -n 1)" ]; then
        echo "Skipped (target really exists): $f -> $target"
        COUNT_SKIPPED=$((COUNT_SKIPPED + 1))
        continue
    fi

    if [ $APPLY -eq 0 ]; then
        echo "[DEMO] Would rename: $f -> $target"
        COUNT_RENAMED=$((COUNT_RENAMED + 1))
        continue
    fi

    # Rename in two steps so it also works on case-insensitive file
    # systems (a direct mv reports "same file" there).
    tmp="$dir/.rename_tmp_$$_$RANDOM"
    if mv -- "$f" "$tmp" && mv -- "$tmp" "$target"; then
        echo "Renamed: $f -> $target"
        COUNT_RENAMED=$((COUNT_RENAMED + 1))
    else
        [ -e "$tmp" ] && mv -- "$tmp" "$f"
        echo "ERROR: $f" >&2
        COUNT_SKIPPED=$((COUNT_SKIPPED + 1))
    fi
done < <(find "$DIR" -type f \( "${FIND_ARGS[@]}" \) -print0)

echo
echo "--------------------------------------------------------------"
if [ $APPLY -eq 1 ]; then
    echo "Renamed:                  $COUNT_RENAMED"
else
    echo "Would rename:             $COUNT_RENAMED"
fi
echo "Already correct (lower):  $COUNT_ALREADY"
echo "Skipped:                  $COUNT_SKIPPED"
echo
banner
[ $APPLY -eq 0 ] && echo " (Run with --apply to execute)"
exit 0
