#!/usr/bin/env bash
# Generic entry point: runs the supren package from this folder, with
# supren.json from this folder as the config. Works from any current directory.
#
#   ./supren.sh unrated /volume1/photo
#   ./supren.sh cleanup /volume1/photo --apply
#   ./supren.sh count-extensions /volume1/photo
#   ./supren.sh undo logs/supren_undo_20261223_101500.json
#
# Every run (except -h) is also appended to a log file in LOG_DIR, the same
# folder bisync-run.sh logs to:
#   supren-<script>.log    e.g. supren-cleanup.log when called via cleanup.sh,
#                          supren-<command>.log when supren.sh is called directly

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ---------------------------------------------------------------------
# Log directory - same as bisync-run.sh. Override per call with
# SUPREN_LOG_DIR=/other/dir. If it can't be created, logs/ next to this
# script is used instead.
# ---------------------------------------------------------------------
LOG_DIR="${SUPREN_LOG_DIR:-/volume1/homes/werni/Drive/log}"

# Entware's exiftool lives in /opt/bin, which Task Scheduler's PATH lacks.
export PATH="/opt/bin:/opt/sbin:/usr/local/bin:$PATH"
export PYTHONPATH="$HERE${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONDONTWRITEBYTECODE=1

PY="${PYTHON:-}"
if [ -z "$PY" ]; then
    for c in python3.13 python3.12 python3.11 python3.10 python3 python; do
        if command -v "$c" >/dev/null 2>&1; then PY="$c"; break; fi
    done
fi
if [ -z "$PY" ]; then
    echo "Error: no python3 found. Install Python 3 from the Package Center (or set PYTHON=/path/to/python3)." >&2
    exit 1
fi

# Run the supren package next to this script, never a "supren" folder that
# happens to be in the current directory ("python -m" would prefer that one).
run_supren() {
    "$PY" -c 'import sys; sys.path.insert(0, sys.argv.pop(1)); from supren.cli import main; sys.exit(main(sys.argv[1:]))' "$HERE" "$@"
}

cmd="${1:-}"
if [ -z "$cmd" ] || [ "$cmd" = "-h" ] || [ "$cmd" = "--help" ]; then
    run_supren "$@"
    exit $?
fi
shift

# Only these commands read supren.json; give them the one from this folder.
args=("$cmd")
case "$cmd" in
    rename|extensions|bestof|unrated|cleanup|remove-duplicates) args+=(--config "$HERE/supren.json") ;;
esac
args+=("$@")

# The wrappers set SUPREN_LOG_NAME to their own name (cleanup.sh -> cleanup).
log_name="${SUPREN_LOG_NAME:-$cmd}"
if ! mkdir -p "$LOG_DIR" 2>/dev/null || [ ! -w "$LOG_DIR" ]; then
    echo "Warning: cannot write to $LOG_DIR, logging to $HERE/logs instead." >&2
    LOG_DIR="$HERE/logs"
    mkdir -p "$LOG_DIR"
fi
LOGFILE="$LOG_DIR/supren-${log_name}.log"

export PYTHONUNBUFFERED=1  # keep stdout and stderr lines in order in the log
{
    echo "=============================================================="
    echo "$(date '+%Y-%m-%d %H:%M:%S')  supren ${args[*]}"
    echo "=============================================================="
} >> "$LOGFILE"

set +e
run_supren "${args[@]}" 2>&1 | tee -a "$LOGFILE"
rc=${PIPESTATUS[0]}
set -e

echo "$(date '+%Y-%m-%d %H:%M:%S')  exit $rc" >> "$LOGFILE"
[ "$rc" -ne 0 ] && echo "[$log_name] supren failed (exit $rc). Log: $LOGFILE" >&2
exit "$rc"
