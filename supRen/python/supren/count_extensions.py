"""Port of scripts/count_extensions.sh (read-only): counts all file extensions
below a folder and shows, per extension, how many files spell it lowercase
(jpg), UPPERCASE (JPG) or Mixed (Jpg). Counts every file, not just the ones
listed in supren.json - it's meant to show what's actually there."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .fsutil import walk_files


@dataclass
class ExtensionCounts:
    total: Counter = field(default_factory=Counter)
    lower: Counter = field(default_factory=Counter)
    upper: Counter = field(default_factory=Counter)
    mixed: Counter = field(default_factory=Counter)
    no_extension: int = 0


def count_extensions(root: Path) -> ExtensionCounts:
    counts = ExtensionCounts()
    for path in walk_files(root):
        stem, dot, ext = path.name.rpartition(".")
        if not dot or not stem or not ext:  # "README", ".bashrc", "name."
            counts.no_extension += 1
            continue
        key = ext.lower()
        counts.total[key] += 1
        if ext == key:
            counts.lower[key] += 1
        elif ext == ext.upper():
            counts.upper[key] += 1
        else:
            counts.mixed[key] += 1
    return counts


def format_table(counts: ExtensionCounts) -> str:
    row = "{:<12} {:>8} {:>8} {:>8} {:>8}"
    sep = row.format("---------", "-----", "-----", "-----", "-----")
    lines = [row.format("Extension", "Total", "lower", "UPPER", "Mixed"), sep]
    for key, total in sorted(counts.total.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(row.format(key, total, counts.lower[key], counts.upper[key], counts.mixed[key]))
    lines.append(sep)
    lines.append(row.format(
        "TOTAL", sum(counts.total.values()), sum(counts.lower.values()),
        sum(counts.upper.values()), sum(counts.mixed.values()),
    ))
    if counts.no_extension:
        lines.append(f"\nFiles without extension: {counts.no_extension}")
    return "\n".join(lines)
