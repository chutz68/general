#!/usr/bin/env bash
# create_bestof.sh   (formerly: creaBestOf.sh)
# Collects the JPGs from all "BestOf" folders (level: <source>/<year>/<folder>,
# folder name contains "bestof", case-insensitive) into a target directory,
# grouped by year:
#
#   <source>/2018/Holiday_BestOf/*.jpg  ->  <target>/2018/*.jpg
#
# Existing target files are NOT overwritten (skipped).
# Default target: <parent of source>/photosBestOf/bestof
#
# DEMO MODE by default (nothing is changed, only shows what would be done).
# With --apply the files are really copied.
#
# Usage:
#   ./create_bestof.sh <source> [--apply] [target]
#   ./create_bestof.sh /volume1/photo                      (demo)
#   ./create_bestof.sh /volume1/photo --apply              (really copy)
#   ./create_bestof.sh /volume1/photo --apply /volume1/x   (custom target)

set -u

usage() { echo "Usage: $0 <source-directory> [--apply] [target-directory]"; }

if [ $# -lt 1 ]; then usage >&2; exit 1; fi
case "$1" in -h|--help) usage; exit 0 ;; esac

DIR_ARG="$1"; shift
APPLY=0
DEST_ARG=""
for arg in "$@"; do
    case "$arg" in
        --apply) APPLY=1 ;;
        -*)      echo "Unknown option: $arg" >&2; usage >&2; exit 1 ;;
        *)       if [ -z "$DEST_ARG" ]; then DEST_ARG="$arg"
                 else echo "Too many arguments: $arg" >&2; usage >&2; exit 1; fi ;;
    esac
done

# Resolve source to an absolute path (symlinks resolved)
if ! SRC=$(cd -- "$DIR_ARG" 2>/dev/null && pwd -P); then
    echo "Error: directory '$DIR_ARG' does not exist." >&2
    usage >&2
    exit 1
fi

# Target as absolute path (it may not exist yet)
if [ -z "$DEST_ARG" ]; then
    DEST="$(dirname "$SRC")/photosBestOf/bestof"
else
    case "$DEST_ARG" in
        /*) DEST="$DEST_ARG" ;;
        *)  DEST="$PWD/$DEST_ARG" ;;
    esac
    DEST="${DEST%/}"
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
echo "Source directory: $SRC"
echo "Target directory: $DEST"
echo

COUNT_FOLDERS=0
COUNT_COPIED=0
COUNT_SKIPPED=0

while IFS= read -r -d '' d; do
    folder=$(basename "$d")
    case "$(echo "$folder" | tr '[:upper:]' '[:lower:]')" in
        *bestof*) ;;
        *) continue ;;
    esac

    year=$(basename "$(dirname "$d")")
    target_dir="$DEST/$year"
    COUNT_FOLDERS=$((COUNT_FOLDERS + 1))

    if [ ! -d "$target_dir" ]; then
        if [ $APPLY -eq 1 ]; then
            echo "Creating directory: $target_dir"
            mkdir -p -- "$target_dir"
        else
            echo "[DEMO] Would create directory: $target_dir"
        fi
    fi

    while IFS= read -r -d '' f; do
        target="$target_dir/$(basename "$f")"
        if [ -e "$target" ]; then
            echo "Skipped (target exists): $target"
            COUNT_SKIPPED=$((COUNT_SKIPPED + 1))
            continue
        fi
        if [ $APPLY -eq 1 ]; then
            if cp -p -- "$f" "$target"; then
                echo "Copied: $f -> $target"
                COUNT_COPIED=$((COUNT_COPIED + 1))
            else
                echo "ERROR: $f" >&2
                COUNT_SKIPPED=$((COUNT_SKIPPED + 1))
            fi
        else
            echo "[DEMO] Would copy: $f -> $target"
            COUNT_COPIED=$((COUNT_COPIED + 1))
        fi
    done < <(find "$d" -maxdepth 1 -type f -iname '*.jpg' -print0)
done < <(find "$SRC" -mindepth 2 -maxdepth 2 -type d -print0)

echo
echo "--------------------------------------------------------------"
echo "BestOf folders found:     $COUNT_FOLDERS"
if [ $APPLY -eq 1 ]; then
    echo "Copied:                   $COUNT_COPIED"
else
    echo "Would copy:               $COUNT_COPIED"
fi
echo "Skipped:                  $COUNT_SKIPPED"
echo
banner
[ $APPLY -eq 0 ] && echo " (Run with --apply to execute)"
exit 0
