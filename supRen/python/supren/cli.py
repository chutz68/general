"""Command-line entry point: `python -m supren <command> ...` (run from the
python/ directory, or point --config at supren.json's actual location)."""
from __future__ import annotations

import argparse
import datetime as dt
import logging
import sys
from pathlib import Path

from . import bestof, cleanup, collect_bestof, config as config_mod, count_extensions, duplicates, extensions, rename, unrated
from .config import ConfigError
from .exif import ExiftoolNotFound, check_available as check_exiftool


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--config", default="supren.json", help="Path to supren.json (default: %(default)s)")
    parser.add_argument("--apply", action="store_true", help="Actually perform the changes (default is dry-run)")


# rename problems that are only listed with --debug
_DEBUG_ONLY = ("unknown_pattern", "unknown_camera")


def cmd_rename(args: argparse.Namespace) -> int:
    cfg = config_mod.load(args.config)
    check_exiftool()
    plan = rename.plan_renames(
        Path(args.directory), cfg, days_back=args.days_back, force_unknown_camera=args.force_unknown_cameras
    )

    for action in plan.to_rename():
        print(f"RENAME  {action.path.name}  ->  {action.new_path.name}")

    # Files whose name matches no source pattern (e.g. already sorted photos
    # with free-text names) or that come from a camera not in supren.json are
    # normal and only listed with --debug.
    problems = [a for a in plan.problems() if args.debug or a.status not in _DEBUG_ONLY]
    if problems:
        print(f"\n# {len(problems)} file(s) could not be planned:", file=sys.stderr)
        for action in problems:
            print(f"#  {action.status:16s} {action.path}  {action.detail}", file=sys.stderr)

    print(f"\n{len(plan.to_rename())} to rename, {len(problems)} skipped, {plan.total_scanned} scanned.")

    if not args.apply:
        print("(dry-run - pass --apply to actually rename. Nothing was changed.)")
        return 0

    journal_path = _journal_path(args)
    done = rename.apply_plan(plan, journal_path)
    print(f"Renamed {len(done)} file(s). Undo journal: {journal_path}")
    return 0


def cmd_undo(args: argparse.Namespace) -> int:
    count = rename.undo(Path(args.journal))
    print(f"Reversed {count} rename(s) from {args.journal}.")
    return 0


def _journal_path(args: argparse.Namespace) -> Path:
    return Path(args.journal) if args.journal else Path(f"supren_undo_{dt.datetime.now():%Y%m%d_%H%M%S}.json")


def _report_failed(failed: list, what: str) -> None:
    if failed:
        print(f"# {len(failed)} {what} skipped: the files changed since planning:", file=sys.stderr)
        for a in failed:
            print(f"#  {getattr(a, 'path', getattr(a, 'src', a))}", file=sys.stderr)


def cmd_extensions(args: argparse.Namespace) -> int:
    cfg = config_mod.load(args.config)
    actions = extensions.plan_extensions(Path(args.directory), cfg, size_only=args.size_only)
    to_rename = [a for a in actions if a.status == "rename"]
    to_delete = [a for a in actions if a.status == "delete"]
    skipped = [a for a in actions if a.status == "skip"]

    for a in to_rename:
        print(f"RENAME  {a.path}  ->  {a.new_path.name}")
    for a in to_delete:
        print(f"DELETE  {a.path}  ({a.detail})")
    if skipped:
        print(f"\n# {len(skipped)} file(s) skipped:", file=sys.stderr)
        for a in skipped:
            print(f"#  {a.path}  ({a.detail})", file=sys.stderr)

    print(f"\n{len(to_rename)} to rename, {len(to_delete)} identical .jpeg to delete, {len(skipped)} skipped.")
    if not args.apply:
        print("(dry-run - pass --apply to actually rename/delete. Nothing was changed.)")
        return 0
    if not to_rename and not to_delete:
        return 0
    journal_path = _journal_path(args)
    renamed, deleted, failed = extensions.apply_extensions(actions, journal_path)
    _report_failed(failed, "action(s)")
    print(f"Renamed {renamed}, deleted {deleted}. Undo journal (renames only): {journal_path}")
    return 0

def cmd_bestof(args: argparse.Namespace) -> int:
    cfg = config_mod.load(args.config)
    check_exiftool()
    actions = bestof.plan_bestof_copy(Path(args.source), Path(args.dest), cfg, subfolder_filter=args.filter)
    to_copy = [a for a in actions if a.status == "copy"]
    up_to_date = [a for a in actions if a.status == "up_to_date"]

    for a in to_copy:
        print(f"COPY  {a.src}  ->  {a.dest}")

    print(f"\n{len(to_copy)} to copy, {len(up_to_date)} already up to date.")
    if not args.apply:
        print("(dry-run - pass --apply to actually copy. Nothing was changed.)")
        return 0
    copied = bestof.apply_bestof_copy(actions)
    print(f"Copied {copied} file(s).")
    return 0


def cmd_unrated(args: argparse.Namespace) -> int:
    cfg = config_mod.load(args.config)
    check_exiftool()
    files = unrated.find_unrated(Path(args.directory), cfg, subfolder_filter=args.filter)
    for f in files:
        print(f)
    print(f"\n{len(files)} file(s) with no rating under a '{args.filter}' folder.")
    return 0


def cmd_cleanup(args: argparse.Namespace) -> int:
    cfg = config_mod.load(args.config)
    actions = cleanup.plan_cleanup(Path(args.directory), cfg, size_only=args.size_only)

    for a in actions:
        if a.status == "delete":
            print(f"DELETE  {a.path}  ({a.detail})")
        elif a.status == "rename":
            print(f"RENAME  {a.path}  ->  {a.new_path.name}")
        elif a.status in ("skip_size", "skip_content"):
            print(f"SKIP    {a.path}  ({a.detail})")
        elif a.status == "protected":
            print(f"KEEP    {a.path}  (protected name)")

    counts: dict[str, int] = {}
    for a in actions:
        counts[a.status] = counts.get(a.status, 0) + 1
    print("\n" + (", ".join(f"{v} {k}" for k, v in counts.items()) if counts else "nothing found"))

    if not args.apply:
        print("(dry-run - pass --apply to actually delete/rename. Nothing was changed.)")
        return 0
    deleted, renamed, failed = cleanup.apply_cleanup(actions)
    _report_failed(failed, "action(s)")
    print(f"Deleted {deleted}, renamed {renamed}.")
    return 0


def cmd_remove_duplicates(args: argparse.Namespace) -> int:
    cfg = config_mod.load(args.config)
    actions = duplicates.plan_duplicates(Path(args.directory), cfg, content=args.content)
    for a in actions:
        if a.status == "delete":
            print(f"DELETE  {a.path}  (same as {a.keep.name})")
        elif a.status == "skip":
            print(f"SKIP    {a.path}  ({a.detail})")
        elif a.status == "protected":
            print(f"KEEP    {a.path}  (protected name)")

    to_delete = sum(a.status == "delete" for a in actions)
    skipped = sum(a.status != "delete" for a in actions)
    print(f"\n{to_delete} duplicate(s) to delete, {skipped} kept" if actions else "\nno duplicates found")

    if not args.apply:
        print("(dry-run - pass --apply to actually delete. Nothing was changed.)")
        return 0
    deleted, failed = duplicates.apply_duplicates(actions, content=args.content)
    _report_failed(failed, "file(s)")
    print(f"Deleted {deleted}.")
    return 0


def cmd_count_extensions(args: argparse.Namespace) -> int:
    root = Path(args.directory)
    print(count_extensions.format_table(count_extensions.count_extensions(root)))
    return 0


def cmd_collect_bestof(args: argparse.Namespace) -> int:
    source = Path(args.source)
    target = Path(args.target) if args.target else collect_bestof.default_target(source)
    print(f"Source: {source}\nTarget: {target}\n")
    folders, actions = collect_bestof.plan_collect(source, target)
    to_copy = [a for a in actions if a.status == "copy"]
    skipped = [a for a in actions if a.status == "skip"]
    for a in to_copy:
        print(f"COPY  {a.src}  ->  {a.dest}")
    for a in skipped:
        print(f"SKIP  {a.src}  ({a.detail})")

    print(f"\n{len(folders)} BestOf folder(s), {len(to_copy)} to copy, {len(skipped)} skipped.")
    if not args.apply:
        print("(dry-run - pass --apply to actually copy. Nothing was changed.)")
        return 0
    copied, failed = collect_bestof.apply_collect(actions)
    _report_failed(failed, "copy(ies)")
    print(f"Copied {copied} file(s).")
    return 0

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="supren", description="Modern replacement for the Java supRen tool.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_rename = sub.add_parser(
        "rename", help="Rename photos/videos by EXIF camera + date (replaces RenameNewPhotosMetaDataExtractorTest)"
    )
    p_rename.add_argument("directory")
    p_rename.add_argument("--days-back", type=int, default=0, help="Only consider files modified in the last N days (0 = all)")
    p_rename.add_argument(
        "--force-unknown-cameras", action="store_true",
        help="Also rename files from unrecognized cameras, using the unknown-camera code"
    )
    p_rename.add_argument("--journal", help="Where to write the undo journal (default: supren_undo_<timestamp>.json)")
    p_rename.add_argument(
        "--debug", action="store_true",
        help="Also list files whose name matches no source pattern (unknown_pattern) or whose camera "
             "is not in supren.json (unknown_camera); both are hidden by default"
    )
    _add_common(p_rename)
    p_rename.set_defaults(func=cmd_rename)

    p_undo = sub.add_parser("undo", help="Reverse a previous 'rename --apply' using its undo journal")
    p_undo.add_argument("journal")
    p_undo.set_defaults(func=cmd_undo)

    p_ext = sub.add_parser(
        "extensions",
        help="Lowercase extensions (.JPG -> .jpg), then .jpeg -> .jpg, deleting a .jpeg that is identical to "
             "an existing .jpg (replaces scripts/rename_extensions.sh + cleanup_jpegs.sh)",
    )
    p_ext.add_argument("directory")
    p_ext.add_argument("--journal", help="Where to write the undo journal (default: supren_undo_<timestamp>.json)")
    p_ext.add_argument("--size-only", action="store_true", help="Compare .jpeg/.jpg duplicates by size only (faster, less safe)")
    _add_common(p_ext)
    p_ext.set_defaults(func=cmd_extensions)

    p_bestof = sub.add_parser(
        "bestof",
        help="Copy rated photos/videos into a BestOf tree "
             "(replaces CopyBestOfMetaDataExtractorTest and scripts/synology/bestof_copy.sh)",
    )
    p_bestof.add_argument("source")
    p_bestof.add_argument("dest")
    p_bestof.add_argument("--filter", default=None, help="Only consider source paths containing this substring (e.g. a year)")
    _add_common(p_bestof)
    p_bestof.set_defaults(func=cmd_bestof)

    p_unrated = sub.add_parser("unrated", help="List files in a BestOf folder that have no rating (replaces FindBestOfWithoutRatingTest)")
    p_unrated.add_argument("directory")
    p_unrated.add_argument("--filter", default="BestOf", help="Subfolder name to look under (default: %(default)s)")
    p_unrated.add_argument("--config", default="supren.json")
    p_unrated.set_defaults(func=cmd_unrated)

    p_cleanup = sub.add_parser("cleanup", help="Clean up sync-conflict duplicates (replaces scripts/cleanup_conflicts.sh)")
    p_cleanup.add_argument("directory")
    p_cleanup.add_argument(
        "--size-only", action="store_true",
        help="Compare duplicates by size only, skip byte-for-byte content comparison (faster, less safe)"
    )
    _add_common(p_cleanup)
    p_cleanup.set_defaults(func=cmd_cleanup)

    p_dup = sub.add_parser(
        "remove-duplicates",
        help="Delete old-named .jpg/.jpeg files (e.g. IMG_1234.JPG) when the same folder already has the "
             "renamed .jpg with the same image number and the same size (e.g. 20200102_E-6D_1234.jpg)",
    )
    p_dup.add_argument("directory")
    p_dup.add_argument("--content", action="store_true", help="Also compare the bytes, not only the size (slower, safer)")
    _add_common(p_dup)
    p_dup.set_defaults(func=cmd_remove_duplicates)

    p_count = sub.add_parser(
        "count-extensions",
        help="Count file extensions per lower/UPPER/Mixed case, read-only (replaces scripts/count_extensions.sh)",
    )
    p_count.add_argument("directory")
    p_count.set_defaults(func=cmd_count_extensions)

    p_collect = sub.add_parser(
        "collect-bestof",
        help="Copy the JPGs of all <source>/<year>/*BestOf* folders into <target>/<year>/ (replaces scripts/create_bestof.sh)",
    )
    p_collect.add_argument("source")
    p_collect.add_argument("target", nargs="?", help="Default: <parent of source>/photosBestOf/bestof")
    p_collect.add_argument("--apply", action="store_true", help="Actually copy (default is dry-run)")
    p_collect.set_defaults(func=cmd_collect_bestof)

    return parser


# Positional arguments that must be an existing folder ("dest"/"target" may be created).
_MUST_EXIST = ("directory", "source")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    for name in _MUST_EXIST:
        value = getattr(args, name, None)
        if value is not None and not Path(value).is_dir():
            print(f"error: folder not found: {value}", file=sys.stderr)
            return 1
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        return args.func(args)
    except (ConfigError, ExiftoolNotFound) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
