"""File helpers shared by the commands that rename, delete or copy files."""
from __future__ import annotations

import filecmp
import os
from pathlib import Path

# Synology system folders: thumbnails (@eaDir), recycle bin, snapshots.
# Renaming or deleting in there would only confuse DSM.
SKIP_DIRS = {"@eadir", "#recycle", "#snapshot", "@tmp", "@sharebin"}


def walk_files(root: Path):
    """All regular files below root, sorted (same order on every run), without
    Synology's system folders and without following symlinks."""
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d.lower() not in SKIP_DIRS)
        for name in sorted(filenames):
            path = Path(dirpath) / name
            if path.is_file() and not path.is_symlink():
                yield path


def find_case_insensitive(directory: Path, name: str, exclude: Path | None = None) -> Path | None:
    """The file in directory whose name equals name ignoring case, if any."""
    target = name.lower()
    try:
        for entry in sorted(directory.iterdir()):
            if entry == exclude:
                continue
            if entry.name.lower() == target and entry.is_file() and not entry.is_symlink():
                return entry
    except FileNotFoundError:
        return None
    return None


def same_file(a: Path, b: Path) -> bool:
    """True if b exists only because it IS a, e.g. "x.JPG" vs "x.jpg" on a
    case-insensitive filesystem (Windows, macOS, an SMB share)."""
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def is_free(src: Path, dst: Path) -> bool:
    """dst can be used as the new name for src without overwriting anything."""
    return not (dst.exists() or dst.is_symlink()) or same_file(src, dst)


def identical(a: Path, b: Path, size_only: bool = False) -> tuple[bool, str]:
    """(True, "") if a and b have the same size and (unless size_only) the
    same bytes; otherwise (False, reason)."""
    size_a, size_b = a.stat().st_size, b.stat().st_size
    if size_a != size_b:
        return False, f"size differs: {size_a} vs. {size_b}"
    if not size_only and not filecmp.cmp(a, b, shallow=False):
        return False, "same size, content differs"
    return True, ""


def safe_rename(src: Path, dst: Path) -> bool:
    """Rename src to dst unless that would overwrite another file. Returns
    False (and changes nothing) if dst is taken. os.rename silently replaces
    an existing dst on Linux/Synology, so this check matters."""
    if not is_free(src, dst):
        return False
    src.rename(dst)
    return True
