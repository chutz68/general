"""Port of scripts/rename_extensions.sh + scripts/cleanup_jpegs.sh: normalize
file extensions without touching the rest of the filename.

Two steps, applied in this order, recursively:

1. lowercase the extension (rename_extensions.sh):
       IMG_1234.JPG -> IMG_1234.jpg,  a.MOV -> a.mov
   For files whose extension is in supren.json's "lowercase_extensions"
   (falls back to "extensions" if that key is missing).
   If the lowercase name really exists already (possible on a case-sensitive
   filesystem like Synology's), the file is skipped.

2. .jpeg becomes .jpg (cleanup_jpegs.sh):
       IMG_1234.jpeg -> IMG_1234.jpg
   If IMG_1234.jpg already exists:
       identical (size + content) -> IMG_1234.jpeg is DELETED
       different                  -> skipped (nothing is lost)

A file that needs both (IMG_1234.JPEG) is handled in one go, with the rules of
step 2. Renames go into the same undo journal as `rename`, so
`supren undo <journal>` reverses them; deletes of identical duplicates cannot
be undone (the content still exists in the .jpg).
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path

from .config import Config
from .fsutil import identical, is_free, safe_rename, walk_files

logger = logging.getLogger("supren.extensions")


def lowercase_extension(name: str) -> str:
    """Step 1: "IMG_1234.JPG" -> "IMG_1234.jpg". The stem is left as it is."""
    stem, dot, ext = name.rpartition(".")
    if not dot or not stem:
        return name
    return f"{stem}.{ext.lower()}"


def jpeg_to_jpg(name: str) -> str:
    """Step 2: "IMG_1234.jpeg" -> "IMG_1234.jpg". Runs after step 1, so it
    only has to look for the lowercase spelling."""
    if name.endswith(".jpeg") and len(name) > len(".jpeg"):
        return name[: -len(".jpeg")] + ".jpg"
    return name


@dataclass
class ExtensionAction:
    path: Path
    status: str  # "rename" | "delete" | "skip"
    new_path: Path
    detail: str = ""


def _really_exists(path: Path) -> bool:
    """True only if an entry with exactly this name (case-sensitive) is in
    the folder. path.exists() is also True for "a.jpg" when only "a.JPG"
    exists on a case-insensitive filesystem."""
    try:
        return path.name in {e.name for e in path.parent.iterdir()}
    except FileNotFoundError:
        return False


def plan_extensions(root: Path, config: Config, size_only: bool = False) -> list[ExtensionAction]:
    exts = "|".join(re.escape(e) for e in config.lowercase_extensions)
    ext_re = re.compile(rf"\.(?:{exts})$", re.IGNORECASE)
    actions: list[ExtensionAction] = []
    planned: dict[str, Path] = {}  # target (lowercased) -> the file that gets renamed there

    for path in walk_files(root):
        if not ext_re.search(path.name):
            continue
        new_name = jpeg_to_jpg(lowercase_extension(path.name))
        if new_name == path.name:
            continue
        target = path.with_name(new_name)
        was_jpeg = path.suffix.lower() == ".jpeg"
        key = str(target).lower()

        # What already holds the target name: an existing file or an earlier planned rename.
        existing = target if (_really_exists(target) or not is_free(path, target)) else planned.get(key)
        if existing is None:
            planned[key] = path
            actions.append(ExtensionAction(path, "rename", target))
            continue

        if not was_jpeg:
            actions.append(ExtensionAction(path, "skip", target, f"{new_name} already exists"))
            continue
        same, reason = identical(path, existing, size_only)
        if same:
            actions.append(ExtensionAction(path, "delete", target, f"identical to {new_name}"))
        else:
            actions.append(ExtensionAction(path, "skip", target, f"{new_name} exists, {reason}"))
    return actions


def apply_extensions(actions: list[ExtensionAction], journal_path: Path) -> tuple[int, int, list[ExtensionAction]]:
    """Runs the actions and writes an undo journal for the renames.
    Returns (renamed, deleted, failed); failed lists actions skipped because
    the situation changed since planning (never overwrites anything)."""
    entries = []
    deleted = 0
    failed: list[ExtensionAction] = []
    for a in actions:
        if a.status == "rename":
            if _really_exists(a.new_path) or not safe_rename(a.path, a.new_path):
                failed.append(a)
                continue
            entries.append({"from": str(a.new_path), "to": str(a.path)})
        elif a.status == "delete":
            if not a.new_path.exists():  # the .jpg it duplicates must still be there
                failed.append(a)
                continue
            a.path.unlink()
            deleted += 1

    journal_path.write_text(
        json.dumps({"created": dt.datetime.now().isoformat(), "renames": entries}, indent=2),
        encoding="utf-8",
    )
    return len(entries), deleted, failed
