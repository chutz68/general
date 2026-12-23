"""Remove photos that were renamed but whose old name came back.

Typical case: rename turned "IMG_1234.JPG" into "20200102_E-6D_1234.jpg", then a
sync (pCloud, phone backup, ...) copied "IMG_1234.JPG" into the folder again.
The old-named file is a duplicate and can go.

A file is deleted only if, in the SAME folder:
  - it has an old (camera) name with an image number, e.g. IMG_1234, DSC_1234,
    and a .jpg or .jpeg extension (any case),
  - there is a renamed file (output pattern from supren.json, e.g.
    YYYYMMDD_CCCC_1234.jpg) with a .jpg extension and the SAME image number,
  - both files have exactly the same size (and, with content=True, the same bytes).

The renamed file is always kept. Old names without an image number (e.g.
"20200102_153000.jpg") can't be paired by name and are never touched. No
exiftool needed.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from .config import Config
from .fsutil import identical, walk_files
from .naming import match_filename

_OLD_EXTENSIONS = {".jpg", ".jpeg"}


@dataclass
class DuplicateAction:
    path: Path                # the old-named file
    status: str               # "delete" | "skip" | "protected"
    keep: Path | None = None  # the renamed file it duplicates
    detail: str = ""


def _renamed_number(name: str, config: Config) -> int | None:
    """Image number of an already renamed .jpg (last group of the output
    pattern), or None if name is not a renamed .jpg."""
    if not name.lower().endswith(".jpg"):
        return None
    m = config.output_regex.match(name)
    if not m or not m.groups() or not (m.groups()[-1] or "").isdigit():
        return None
    return int(m.groups()[-1])


def plan_duplicates(root: Path, config: Config, content: bool = False) -> list[DuplicateAction]:
    renamed: dict[tuple[Path, int], list[Path]] = defaultdict(list)
    old: list[tuple[Path, int]] = []
    for path in walk_files(root):
        number = _renamed_number(path.name, config)
        if number is not None:
            renamed[(path.parent, number)].append(path)
            continue
        if path.suffix.lower() not in _OLD_EXTENSIONS:
            continue
        m = match_filename(path.name, config)
        if m and not m.already_renamed and m.number_from_filename:
            old.append((path, int(m.number_from_filename)))

    actions: list[DuplicateAction] = []
    for path, number in old:
        keeps = renamed.get((path.parent, number))
        if not keeps:
            continue  # nothing renamed with this number here: not a duplicate
        if config.protect_regex.search(path.name):
            actions.append(DuplicateAction(path, "protected", keeps[0]))
            continue
        reasons = []
        for keep in keeps:
            same, reason = identical(path, keep, size_only=not content)
            if same:
                actions.append(DuplicateAction(path, "delete", keep, f"same as {keep.name}"))
                break
            reasons.append(f"{keep.name}: {reason}")
        else:
            actions.append(DuplicateAction(path, "skip", keeps[0], "; ".join(reasons)))
    return actions


def apply_duplicates(actions: list[DuplicateAction], content: bool = False) -> tuple[int, list[DuplicateAction]]:
    """Delete the planned duplicates. Each one is checked again right before
    deleting: the renamed file must still exist and still match."""
    deleted = 0
    failed: list[DuplicateAction] = []
    for a in actions:
        if a.status != "delete":
            continue
        try:
            same, _ = identical(a.path, a.keep, size_only=not content)
            if not same:
                a.detail = "changed since planning"
                failed.append(a)
                continue
            a.path.unlink()
            deleted += 1
        except OSError as e:
            a.detail = str(e)
            failed.append(a)
    return deleted, failed
