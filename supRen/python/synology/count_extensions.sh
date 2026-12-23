#!/usr/bin/env bash
# supren count-extensions - Synology wrapper (replaces scripts/count_extensions.sh).
# Read-only: counts file extensions per lower/UPPER/Mixed case.
#
# Usage:  ./count_extensions.sh /volume1/photo

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

path="${1:-}"
if [ -z "$path" ]; then
    read -r -p "Folder to count: " path
fi
export SUPREN_LOG_NAME="$(basename "$0" .sh)"  # log file: supren-count_extensions.log
exec "$HERE/supren.sh" count-extensions "$path"
