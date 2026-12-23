#!/usr/bin/env bash
# Builds the Synology package:
#   python/dist/supren-synology/          folder to copy with File Station
#   python/dist/supren-synology.tar.gz    the same, as one archive for scp
#
# Run from anywhere:  bash python/synology/build.sh

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYDIR="$(cd "$HERE/.." && pwd)"
DIST="$PYDIR/dist"
OUT="$DIST/supren-synology"

rm -rf "$OUT" "$DIST/supren-synology.tar.gz"
mkdir -p "$OUT/supren" "$OUT/logs"

cp "$PYDIR"/supren/*.py "$OUT/supren/"
cp "$PYDIR/supren.json" "$OUT/"
cp "$HERE"/rename.sh "$HERE"/extensions.sh "$HERE"/bestof.sh "$HERE"/cleanup.sh "$HERE"/remove_duplicates.sh \
   "$HERE"/collect_bestof.sh "$HERE"/count_extensions.sh "$HERE"/install_exiftool.sh "$HERE"/supren.sh "$HERE"/INSTALL.md "$OUT/"

# Synology's bash chokes on CRLF: make sure every text file is LF only.
for f in "$OUT"/*.sh "$OUT"/*.md "$OUT"/supren.json "$OUT"/supren/*.py; do
    sed -i 's/\r$//' "$f"
done
chmod +x "$OUT"/*.sh

# Stamp the build so you can tell on the NAS which version is installed.
{
    echo "built: $(date '+%Y-%m-%d %H:%M:%S')"
    git -C "$PYDIR" log -1 --format='commit: %h %s' 2>/dev/null || true
    if [ -n "$(git -C "$PYDIR" status --porcelain -- supren supren.json 2>/dev/null)" ]; then
        echo "note: built with uncommitted changes in supren/ or supren.json"
    fi
} > "$OUT/VERSION.txt"

tar -czf "$DIST/supren-synology.tar.gz" -C "$OUT" .

echo "Package: $OUT"
echo "Archive: $DIST/supren-synology.tar.gz"
cat "$OUT/VERSION.txt"
