#!/usr/bin/env bash
# count_extensions.sh
# Recursively counts all file extensions in a directory and shows, per
# extension, how many files are lowercase (jpg), uppercase (JPG) or
# mixed case (Jpg).
#
# This script is read-only and never changes anything. It still follows the
# same scheme as the other scripts (demo mode by default, --apply is accepted
# but has no effect here).
#
# Usage:
#   ./count_extensions.sh <directory> [--apply]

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
        echo " APPLY MODE - this script is read-only, nothing is changed"
        echo " (--apply has no effect here)."
    else
        echo " DEMO MODE - NOTHING will be changed."
        echo " (This script is read-only anyway, --apply changes nothing.)"
    fi
    echo "=============================================================="
}

banner
echo "Directory: $DIR"
echo

find "$DIR" -type f | awk -F/ '{print $NF}' | awk '
{
    name = $0
    idx = match(name, /\.[^.]*$/)
    if (idx <= 1) {
        none++
        next
    }
    ext = substr(name, idx + 1)
    key = tolower(ext)
    seen[key] = 1
    total[key]++
    if (ext == key)                 lower[key]++
    else if (ext == toupper(ext))   upper[key]++
    else                            mixed[key]++
}
END {
    printf "%-12s %8s %8s %8s %8s\n", "Extension", "Total", "lower", "UPPER", "Mixed"
    printf "%-12s %8s %8s %8s %8s\n", "---------", "-----", "-----", "-----", "-----"
    for (k in seen) {
        printf "%-12s %8d %8d %8d %8d\n", k, total[k], lower[k]+0, upper[k]+0, mixed[k]+0 | "sort -k2 -n -r"
        t += total[k]; tl += lower[k]; tu += upper[k]; tm += mixed[k]
    }
    close("sort -k2 -n -r")
    printf "%-12s %8s %8s %8s %8s\n", "---------", "-----", "-----", "-----", "-----"
    printf "%-12s %8d %8d %8d %8d\n", "TOTAL", t, tl, tu, tm
    if (none > 0) printf "\nFiles without extension: %d\n", none
}'

echo
banner
