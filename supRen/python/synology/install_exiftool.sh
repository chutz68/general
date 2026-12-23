#!/usr/bin/env bash
# Downloads the current exiftool (Perl version) from exiftool.org into
# exiftool/ next to this script, where supren finds it on its own.
# No Entware needed - only Perl from the Package Center.
#
# Usage:
#   ./install_exiftool.sh          # install, or update to the newest version
#
# Run it again any time to update exiftool. Updating the supren package
# (unpacking a new archive) does not touch exiftool/.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="$HERE/exiftool"
export PATH="/usr/local/bin:/opt/bin:$PATH"

if ! command -v perl >/dev/null 2>&1; then
    echo "Error: perl not found. Install 'Perl' from the Package Center first." >&2
    exit 1
fi

if command -v curl >/dev/null 2>&1; then
    fetch() { curl -fsSL -o "$2" "$1"; }
    fetch_text() { curl -fsSL "$1"; }
elif command -v wget >/dev/null 2>&1; then
    fetch() { wget -q -O "$2" "$1"; }
    fetch_text() { wget -q -O - "$1"; }
else
    echo "Error: neither curl nor wget found." >&2
    exit 1
fi

version="$(fetch_text https://exiftool.org/ver.txt | tr -d '[:space:]')"
if ! [[ "$version" =~ ^[0-9]+\.[0-9]+$ ]]; then
    echo "Error: could not read the current version from https://exiftool.org/ver.txt (got '$version')." >&2
    exit 1
fi

if [ -f "$TARGET/exiftool" ]; then
    installed="$(perl "$TARGET/exiftool" -ver 2>/dev/null || echo none)"
    if [ "$installed" = "$version" ]; then
        echo "exiftool $version is already installed in $TARGET"
        exit 0
    fi
    echo "Updating exiftool $installed -> $version"
else
    echo "Installing exiftool $version"
fi

# exiftool.org links its downloads to SourceForge.
url="https://sourceforge.net/projects/exiftool/files/Image-ExifTool-${version}.tar.gz/download"
tmp="$(mktemp -d "$HERE/.exiftool-download.XXXXXX")"
trap 'rm -rf "$tmp"' EXIT

echo "Downloading $url"
fetch "$url" "$tmp/exiftool.tar.gz"
tar -xzf "$tmp/exiftool.tar.gz" -C "$tmp"
src="$tmp/Image-ExifTool-$version"
if [ ! -f "$src/exiftool" ] || [ ! -d "$src/lib" ]; then
    echo "Error: the download does not look like an exiftool archive." >&2
    exit 1
fi

# Keep only what exiftool needs to run: the script and its lib/ folder.
rm -rf "$TARGET.new"
mkdir -p "$TARGET.new"
cp -R "$src/exiftool" "$src/lib" "$TARGET.new/"
chmod +x "$TARGET.new/exiftool"

check="$(perl "$TARGET.new/exiftool" -ver)"
if [ "$check" != "$version" ]; then
    echo "Error: the new exiftool does not run (got '$check'). Nothing was changed." >&2
    rm -rf "$TARGET.new"
    exit 1
fi

rm -rf "$TARGET"
mv "$TARGET.new" "$TARGET"
echo "OK: exiftool $check installed in $TARGET"
