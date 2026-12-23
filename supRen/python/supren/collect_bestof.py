"""Port of scripts/create_bestof.sh (formerly creaBestOf.sh): collects the JPGs
from all "BestOf" folders into one target directory, grouped by year.

    <source>/2018/Holiday_BestOf/*.jpg  ->  <target>/2018/*.jpg

- A BestOf folder sits exactly two levels below the source
  (<source>/<year>/<folder>) and its name contains "bestof" (any case).
- Only *.jpg files (any case) directly inside that folder are copied, not
  subfolders - same as the script.
- Existing target files are never overwritten (skipped). If two BestOf
  folders of the same year hold a file with the same name, the first one wins
  and the second is reported.
- Default target: <parent of source>/photosBestOf/bestof

Unlike `bestof` this looks at folder names, not at the XMP rating.
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from .fsutil import SKIP_DIRS


@dataclass
class CollectAction:
    src: Path
    dest: Path
    status: str  # "copy" | "skip"
    detail: str = ""


def default_target(source: Path) -> Path:
    return source.resolve().parent / "photosBestOf" / "bestof"


def _subdirs(path: Path) -> list[Path]:
    return sorted(
        d for d in path.iterdir()
        if d.is_dir() and not d.is_symlink() and d.name.lower() not in SKIP_DIRS
    )


def find_bestof_folders(source: Path) -> list[Path]:
    return [
        folder
        for year_dir in _subdirs(source)
        for folder in _subdirs(year_dir)
        if "bestof" in folder.name.lower()
    ]


def plan_collect(source: Path, target: Path) -> tuple[list[Path], list[CollectAction]]:
    folders = find_bestof_folders(source)
    actions: list[CollectAction] = []
    claimed: dict[str, Path] = {}
    for folder in folders:
        year = folder.parent.name
        for f in sorted(folder.iterdir()):
            if not f.is_file() or f.suffix.lower() != ".jpg":
                continue
            dest = target / year / f.name
            key = str(dest).lower()
            if dest.exists():
                actions.append(CollectAction(f, dest, "skip", "target exists"))
            elif key in claimed:
                actions.append(CollectAction(f, dest, "skip", f"same name already copied from {claimed[key].parent.name}"))
            else:
                claimed[key] = f
                actions.append(CollectAction(f, dest, "copy"))
    return folders, actions


def apply_collect(actions: list[CollectAction]) -> tuple[int, list[CollectAction]]:
    """Copies with timestamps kept (like cp -p). Returns (copied, failed)."""
    copied = 0
    failed: list[CollectAction] = []
    for a in actions:
        if a.status != "copy":
            continue
        if a.dest.exists():
            failed.append(a)
            continue
        a.dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(a.src, a.dest)
        copied += 1
    return copied, failed
