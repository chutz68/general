"""Port of scripts/cleanup_conflicts.sh: cleans up duplicates left behind by a
Synology <-> pCloud sync tool.

Pass 1 ("_conflict" files, .jpg only, case-insensitive): a sync-conflict copy
like "20181101_IP-X_1669_conflict.jpg" is
  - deleted if the original "20181101_IP-X_1669.jpg" exists next to it
    (like the bash script, without comparing content),
  - renamed to the original name if it doesn't (nothing is ever lost).

Pass 2 (name-pattern duplicates): a file that sits next to an original named
"<canonical>.ext" (the rename convention from config.output_matches_raw,
e.g. "20181101_IP-X_1669.jpg") but carries extra text before the extension,
e.g. "20181101_IP-X_1669_ADMIN_Aug-31-021426-2026.JPG":
  - original present, variant identical (size + content) -> variant deleted
  - original present, variant differs                    -> left alone
  - original missing -> the first variant is renamed to the canonical name,
    further variants are compared with it (same two rules as above)
The original is never modified or deleted. Filenames containing
HDR/Pano/Bearbeitet (config's cleanup_conflicts.protect_regex) are never
touched - they were named that way on purpose.

Fixes compared with the first Python port:
  - a dry run no longer crashes when two variants share a missing original
  - pass 1 and pass 2 never plan two renames onto the same name, and a
    rename never overwrites an existing file (os.rename would on Synology)
  - a delete only happens if the file it duplicates still exists
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .config import Config
from .fsutil import find_case_insensitive, identical, safe_rename, walk_files


@dataclass
class CleanupAction:
    path: Path
    status: str  # "delete" | "rename" | "skip_size" | "skip_content" | "protected"
    new_path: Path | None = None
    detail: str = ""
    keep: Path | None = None  # delete only: the file this one duplicates (must still exist)


class _Claims:
    """Target names already taken by a planned rename, so a second file
    wanting the same name is compared instead of renamed on top of it."""

    def __init__(self) -> None:
        self._by_key: dict[str, tuple[Path, Path]] = {}  # key -> (planned target, file now holding the content)

    @staticmethod
    def _key(target: Path) -> str:
        return str(target).lower()

    def get(self, target: Path) -> tuple[Path, Path] | None:
        return self._by_key.get(self._key(target))

    def add(self, target: Path, source: Path) -> None:
        self._by_key[self._key(target)] = (target, source)


def _compare(path: Path, keep: Path, compare_with: Path, size_only: bool) -> CleanupAction:
    same, reason = identical(path, compare_with, size_only)
    if same:
        return CleanupAction(path, "delete", detail=f"identical to {keep.name}", keep=keep)
    status = "skip_size" if reason.startswith("size") else "skip_content"
    return CleanupAction(path, status, detail=f"{reason} ({keep.name})")


def _conflict_actions(files: list[Path], config: Config, claims: _Claims, size_only: bool) -> list[CleanupAction]:
    suffix = config.conflict_suffix.lower()
    actions: list[CleanupAction] = []
    for path in files:
        if path.suffix.lower() != ".jpg" or not path.stem.lower().endswith(suffix):
            continue
        original_name = path.stem[: -len(suffix)] + path.suffix
        if not path.stem[: -len(suffix)]:
            continue
        original = find_case_insensitive(path.parent, original_name, exclude=path)
        if original is not None:
            actions.append(CleanupAction(path, "delete", detail=f"original present: {original.name}", keep=original))
            continue
        target = path.with_name(original_name)
        claimed = claims.get(target)
        if claimed is not None:
            actions.append(_compare(path, claimed[0], claimed[1], size_only))
            continue
        claims.add(target, path)
        actions.append(CleanupAction(path, "rename", new_path=target))
    return actions


def _pattern_duplicate_actions(files: list[Path], config: Config, claims: _Claims, size_only: bool) -> list[CleanupAction]:
    # Built from config.output_matches_raw so it tracks the configured naming
    # convention instead of hardcoding "8 digits, 4 chars, 4 digits".
    variant_re = re.compile(config.output_matches_raw + r"(?P<extra>[^0-9].*)\.(?P<ext>[A-Za-z0-9]+)$", re.IGNORECASE)
    conflict_suffix = config.conflict_suffix.lower()

    actions: list[CleanupAction] = []
    for path in files:
        m = variant_re.match(path.name)
        if not m:
            continue
        if path.stem.lower().endswith(conflict_suffix):
            continue  # handled by pass 1
        if config.protect_regex.search(path.name):
            actions.append(CleanupAction(path, "protected"))
            continue

        original_name = path.name[: m.start("extra")] + "." + m.group("ext")
        target = path.with_name(original_name)

        original = find_case_insensitive(path.parent, original_name, exclude=path)
        if original is not None:
            actions.append(_compare(path, original, original, size_only))
            continue
        claimed = claims.get(target)
        if claimed is not None:
            actions.append(_compare(path, claimed[0], claimed[1], size_only))
            continue
        claims.add(target, path)
        actions.append(CleanupAction(path, "rename", new_path=target))
    return actions


def plan_cleanup(root: Path, config: Config, size_only: bool = False) -> list[CleanupAction]:
    files = list(walk_files(root))
    claims = _Claims()
    return _conflict_actions(files, config, claims, size_only) + _pattern_duplicate_actions(files, config, claims, size_only)


def apply_cleanup(actions: list[CleanupAction]) -> tuple[int, int, list[CleanupAction]]:
    """Runs the actions in plan order (renames of pass 1 before pass 2).
    Returns (deleted, renamed, failed): failed lists actions skipped because
    the situation changed since planning."""
    deleted = renamed = 0
    failed: list[CleanupAction] = []
    for action in actions:
        if action.status == "delete":
            if action.keep is None or not action.keep.exists():
                failed.append(action)
                continue
            action.path.unlink()
            deleted += 1
        elif action.status == "rename":
            if safe_rename(action.path, action.new_path):
                renamed += 1
            else:
                failed.append(action)
    return deleted, renamed, failed
