#!/usr/bin/env bash
#
# cleanup_conflicts.sh
#
# Cleans up duplicates created by a sync tool (Synology -> pCloud).
# Works with GNU find and BusyBox find (Synology DSM): only portable find
# options are used (-name, -iname, -type, -print0).
#
# PASS 1: "_Conflict" files
#   Recursively searches for files ending in "_Conflict.jpg"
#   (case-insensitive).
#   - Original (same name without "_Conflict") exists -> conflict file is DELETED.
#   - No original exists -> conflict file is RENAMED (nothing is lost).
#
# PASS 2: name-pattern duplicates
#   Naming convention of the originals:  YYYYMMDD_XXXX_nnnn.<ext>
#       YYYYMMDD = 8 digits (date)
#       XXXX     = 4 arbitrary characters (no "_"), e.g. "IP-X"
#       nnnn     = 4 digits
#   Variants are files in the SAME directory whose name starts with
#   "YYYYMMDD_XXXX_nnnn", is NOT followed by another digit, carries a suffix
#   (e.g. "_ADMIN_Aug-31-021426-2026") and has the same extension
#   (case-insensitive, .jpg == .JPG).
#
#   - Original "YYYYMMDD_XXXX_nnnn.<ext>" exists:
#       The variant is DELETED if file size AND content (cmp) are identical.
#       The original is ALWAYS kept.
#       Differing variants are not touched ("Skipped").
#   - Original is MISSING:
#       The variant is RENAMED to the original (suffix removed).
#       If there are several variants, one is renamed; the others are compared
#       with it using the rules above (identical -> deleted,
#       differing -> skipped).
#
#   EXCEPTION: files whose name contains HDR, Pano or Bearbeitet
#   (case-insensitive) are never deleted or renamed in this pass
#   (see PROTECT_REGEX).
#
#   Example:
#     20181101_IP-X_1669.jpg                          <- original, kept
#     20181101_IP-X_1669_ADMIN_Aug-31-021426-2026.JPG <- duplicate, deleted
#
#     (no 20181101_IP-X_1670.jpg present)
#     20181101_IP-X_1670_ADMIN_Aug-31-021426-2026.JPG <- renamed to 20181101_IP-X_1670.JPG
#
# DEMO MODE by default (nothing is changed, only shows what would be done).
# With --apply the changes are really executed.
#
# Usage:
#   bash cleanup_conflicts.sh <directory>               (demo)
#   bash cleanup_conflicts.sh <directory> --apply       (really execute)
#
# Options (after the directory):
#   --apply  really delete/rename
#   -s       Pass 2 checks the file size ONLY (no content comparison).
#            Faster, but less safe.

set -u
shopt -s nocasematch

usage() { echo "Usage: $0 <directory> [--apply] [-s]"; }

if [ $# -lt 1 ]; then usage >&2; exit 1; fi
case "$1" in -h|--help) usage; exit 0 ;; esac

DIR_ARG="$1"; shift
APPLY=0
SIZE_ONLY=0
for arg in "$@"; do
    case "$arg" in
        --apply) APPLY=1 ;;
        -s)      SIZE_ONLY=1 ;;
        *) echo "Unknown option: $arg" >&2; usage >&2; exit 1 ;;
    esac
done

# Resolve to an absolute path (symlinks resolved)
if ! ROOT_DIR=$(cd -- "$DIR_ARG" 2>/dev/null && pwd -P); then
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

# Escape glob special characters for find -iname
glob_escape() {
    local s="$1"
    s="${s//\\/\\\\}"
    s="${s//\*/\\*}"
    s="${s//\?/\\?}"
    s="${s//\[/\\[}"
    echo "$s"
}

COUNT_DELETED=0
COUNT_RENAMED=0
COUNT_DUP_DELETED=0
COUNT_DUP_RENAMED=0
COUNT_DUP_SKIPPED=0
COUNT_PROTECTED=0

# Protected name parts (case-insensitive, substring of the file name).
# Files whose name contains one of these words are neither deleted nor
# renamed in pass 2, because the name was chosen deliberately.
# Extend this list, separated by "|".
PROTECT_REGEX='HDR|Pano|Bearbeitet'

banner
echo "Directory: $ROOT_DIR"
[ $SIZE_ONLY -eq 1 ] && echo "Pass 2: size comparison only (-s)"
echo

############################################################
# PASS 1: _Conflict files
############################################################
while IFS= read -r -d '' conflict_file; do
    dir=$(dirname -- "$conflict_file")
    base=$(basename -- "$conflict_file")

    if [[ ! "$base" =~ ^(.*)_conflict\.(jpg)$ ]]; then
        continue
    fi
    name_part="${BASH_REMATCH[1]}"
    ext_part="${BASH_REMATCH[2]}"
    original_base="${name_part}.${ext_part}"

    existing_original=""
    while IFS= read -r -d '' f; do
        existing_original="$f"
        break
    done < <(find "$dir" -maxdepth 1 -type f -iname "$(glob_escape "$original_base")" -print0 2>/dev/null)

    if [ -n "$existing_original" ]; then
        if [ $APPLY -eq 1 ]; then
            echo "Deleted: $conflict_file   (original exists: $existing_original)"
            rm -- "$conflict_file"
        else
            echo "[DEMO] Would delete: $conflict_file   (original exists: $existing_original)"
        fi
        COUNT_DELETED=$((COUNT_DELETED+1))
    else
        target="$dir/$original_base"
        if [ $APPLY -eq 1 ]; then
            echo "Renamed: $conflict_file -> $target"
            mv -- "$conflict_file" "$target"
        else
            echo "[DEMO] Would rename: $conflict_file -> $target"
        fi
        COUNT_RENAMED=$((COUNT_RENAMED+1))
    fi
done < <(find "$ROOT_DIR" -type f -iname "*_Conflict.jpg" -print0)

############################################################
# PASS 2: duplicates by name pattern YYYYMMDD_XXXX_nnnn
############################################################
# Variant = stem + (non-digit + arbitrary suffix) + .extension
DUP_REGEX='^([0-9]{8}_[^_]{4}_[0-9]{4})([^0-9].*)\.([A-Za-z0-9]+)$'

# Demo mode only: planned renames, so that further variants of the same
# file are treated as if the original were already there.
# Format per line: target path<TAB>source file
PLANNED=""

while IFS= read -r -d '' cand; do
    dir=$(dirname -- "$cand")
    base=$(basename -- "$cand")

    [[ "$base" =~ $DUP_REGEX ]] || continue
    stem="${BASH_REMATCH[1]}"
    ext="${BASH_REMATCH[3]}"
    original_base="${stem}.${ext}"

    # _Conflict files belong to pass 1 (still present in demo mode)
    if [[ "$base" =~ _conflict\.[A-Za-z0-9]+$ ]]; then
        continue
    fi

    # Never touch deliberately named files (HDR, Pano, Bearbeitet, ...)
    if [[ "$base" =~ $PROTECT_REGEX ]]; then
        COUNT_PROTECTED=$((COUNT_PROTECTED+1))
        continue
    fi

    # Look for the original in the same directory (extension case-insensitive)
    original=""
    while IFS= read -r -d '' f; do
        [[ "$f" == "$cand" ]] && continue
        original="$f"
        break
    done < <(find "$dir" -maxdepth 1 -type f -iname "$(glob_escape "$original_base")" -print0 2>/dev/null)

    # Demo mode: original already planned?
    if [[ -z "$original" && -n "$PLANNED" ]]; then
        while IFS=$'\t' read -r planned_target planned_src; do
            [[ -z "$planned_target" ]] && continue
            if [[ "${planned_target,,}" == "${dir,,}/${original_base,,}" ]]; then
                original="$planned_src"
                break
            fi
        done <<< "$PLANNED"
    fi

    # Original missing -> this variant becomes the original
    if [[ -z "$original" ]]; then
        target="$dir/$original_base"
        if [ $APPLY -eq 1 ]; then
            echo "Renamed (original missing): $cand -> $target"
            mv -- "$cand" "$target"
        else
            echo "[DEMO] Would rename (original missing): $cand -> $target"
            PLANNED+="${target}"$'\t'"${cand}"$'\n'
        fi
        COUNT_DUP_RENAMED=$((COUNT_DUP_RENAMED+1))
        continue
    fi

    size_c=$(file_size "$cand")
    size_o=$(file_size "$original")
    if [[ "$size_c" != "$size_o" ]]; then
        echo "Skipped (size differs: $size_c vs. $size_o): $cand"
        COUNT_DUP_SKIPPED=$((COUNT_DUP_SKIPPED+1))
        continue
    fi

    if [ $SIZE_ONLY -eq 0 ] && ! cmp -s -- "$cand" "$original"; then
        echo "Skipped (same size, content differs): $cand"
        COUNT_DUP_SKIPPED=$((COUNT_DUP_SKIPPED+1))
        continue
    fi

    if [ $APPLY -eq 1 ]; then
        echo "Deleted (duplicate): $cand   (original: $original)"
        rm -- "$cand"
    else
        echo "[DEMO] Would delete duplicate: $cand   (original: $original)"
    fi
    COUNT_DUP_DELETED=$((COUNT_DUP_DELETED+1))
done < <(find "$ROOT_DIR" -type f \
            -name '[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]_????_[0-9][0-9][0-9][0-9]?*.*' -print0)

echo
echo "--------------------------------------------------------------"
if [ $APPLY -eq 1 ]; then
    echo "Conflict files: $COUNT_DELETED deleted, $COUNT_RENAMED renamed."
    echo "Name pattern: $COUNT_DUP_DELETED duplicates deleted, $COUNT_DUP_RENAMED renamed to original, $COUNT_DUP_SKIPPED skipped, $COUNT_PROTECTED protected (HDR/Pano/Bearbeitet)."
else
    echo "Conflict files: $COUNT_DELETED would be deleted, $COUNT_RENAMED would be renamed."
    echo "Name pattern: $COUNT_DUP_DELETED duplicates would be deleted, $COUNT_DUP_RENAMED would be renamed to original, $COUNT_DUP_SKIPPED skipped, $COUNT_PROTECTED protected (HDR/Pano/Bearbeitet)."
fi
echo
banner
[ $APPLY -eq 0 ] && echo " (Run with --apply to execute)"
exit 0
