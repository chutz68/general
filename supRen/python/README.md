# supren (Python)

Modern replacement for the Java `supRen` tool and the bash scripts in
`scripts/`, with the same rules. Every command that changes files is a
dry-run unless you pass `--apply`.

| Command | Function | Options |
|---------|----------|---------|
| `rename` | Renames photos/videos to `YYYYMMDD_CCCC_nnnn.ext` from the EXIF date and camera (4-char code from `supren.json`). Files without a date are reported, not renamed. Files from unknown cameras or whose name matches no source pattern are skipped silently. Writes an undo journal. | `<directory>`<br>`--apply`<br>`--days-back N`: only files modified in the last N days<br>`--force-unknown-cameras`: rename those too, with code `XXXX`<br>`--debug`: also list the silently skipped files (unknown pattern / unknown camera)<br>`--journal FILE`<br>`--config FILE` |
| `extensions` | Fixes extensions only, the rest of the name stays: 1. lowercase (`.JPG` -> `.jpg`), 2. `.jpeg` -> `.jpg`. If the `.jpg` already exists, an identical `.jpeg` is deleted, a different one is skipped. Writes an undo journal. | `<directory>`<br>`--apply`<br>`--size-only`: compare duplicates by size only<br>`--journal FILE`<br>`--config FILE` |
| `cleanup` | Removes Synology <-> pCloud sync duplicates. Pass 1: `*_conflict.jpg` is deleted if the original exists, otherwise renamed to it. Pass 2: `YYYYMMDD_CCCC_nnnn<suffix>.ext` is deleted if identical to the original, renamed to it if the original is missing. Names with HDR/Pano/Bearbeitet are never touched. | `<directory>`<br>`--apply`<br>`--size-only`: compare by size only (faster, less safe)<br>`--config FILE` |
| `remove-duplicates` | Deletes old-named photos that were already renamed: `IMG_1234.JPG` / `DSC_0042.jpeg` is deleted if the same folder has the renamed `.jpg` with the same image number (`20200102_E-6D_1234.jpg`) and exactly the same size. The renamed file is always kept; old names without an image number are never touched. No exiftool needed. | `<directory>`<br>`--apply`<br>`--content`: also compare the bytes (slower, safer)<br>`--config FILE` |
| `count-extensions` | Counts all file extensions, split into lowercase, UPPERCASE and Mixed. Read-only. | `<directory>` |
| `collect-bestof` | Copies the JPGs of every `<source>/<year>/*BestOf*` folder into `<target>/<year>/` (by folder name). Never overwrites existing files. | `<source>`<br>`[target]`: default `<parent of source>/photosBestOf/bestof`<br>`--apply` |
| `bestof` | Copies photos/videos with XMP rating >= `min_rating` (default 2) into `<dest>/<first subfolder>/`. Copies only if missing or newer. | `<source> <dest>`<br>`--apply`<br>`--filter TEXT`: only paths containing TEXT (e.g. a year)<br>`--config FILE` |
| `unrated` | Lists files inside `*BestOf*` folders that have no rating. Read-only. | `<directory>`<br>`--filter NAME`: folder name to look for (default `BestOf`)<br>`--config FILE` |
| `undo` | Reverses the renames of a `rename --apply` or `extensions --apply` run. Deleted files can't be restored. | `<journal>`: the `supren_undo_*.json` file |

Which old tool each command replaces is listed under "What changed vs. the
Java tool" below.

For the Synology NAS there is a ready-made package with wrapper scripts:
`bash synology/build.sh`, then see `synology/INSTALL.md`.

Runs unmodified on Windows, macOS, Linux and Synology DSM: it's stdlib-only
Python 3.10+ plus `exiftool`, no `pip install` needed anywhere. Only `rename`,
`bestof` and `unrated` need exiftool (to read date, camera and star rating);
the other commands work without it.

## Setup

1. Install `exiftool`:
   - **Windows**: download from https://exiftool.org, rename the `.exe` to
     `exiftool.exe`, put it on `PATH`.
   - **Synology**: install *Perl* from the Package Center, then run
     `./install_exiftool.sh` from the Synology package (see
     `synology/INSTALL.md`). It puts exiftool into `exiftool/` next to the
     package, where supren finds it without any PATH setup.
   - **macOS**: `brew install exiftool`.
2. Copy `supren.json` next to where you run the tool, or pass `--config
   /path/to/supren.json`. Edit it to add a camera, add a source filename
   pattern, or change the output naming convention - see "Editing the
   config" below.

## Usage

Every command defaults to a **dry-run**: it prints what it would do and
changes nothing. Pass `--apply` to actually do it.

```bash
# Rename new photos under D:\photosimport by camera + EXIF date
python -m supren rename "D:\photosimport"
python -m supren rename "D:\photosimport" --apply
python -m supren rename "D:\photosimport" --days-back 7     # only recent files
python -m supren rename "D:\photosimport" --force-unknown-cameras
python -m supren rename "D:\photosimport" --debug          # also list unknown_pattern / unknown_camera files

# Fix extensions only (rest of the name unchanged), in this order:
#   1. lowercase:   IMG_1.JPG -> IMG_1.jpg, clip.MOV -> clip.mov
#   2. .jpeg -> .jpg; if IMG_1.jpg already exists, an identical IMG_1.jpeg is
#      deleted and a different one is skipped
# Renames go into an undo journal like rename's
python -m supren extensions "D:\photosimport" --apply

# Undo the most recent rename/extensions --apply (renames only, not deletes)
python -m supren undo supren_undo_20261018_154200.json

# Copy rated (XMP Rating >= 2) photos into a BestOf tree, optionally
# filtered to subfolders whose path contains a given substring (e.g. a year)
python -m supren bestof "D:\photos" "D:\photo" --filter 2026 --apply

# Copy the JPGs of every <source>/<year>/*BestOf* folder into <target>/<year>/
# (by folder name, not rating). Default target: <parent of source>/photosBestOf/bestof
python -m supren collect-bestof /volume1/photo --apply
python -m supren collect-bestof /volume1/photo /volume1/other/target --apply

# List files inside *BestOf* subfolders that have no rating at all
python -m supren unrated "D:\photos"

# Clean up Synology<->pCloud sync duplicates:
#   pass 1: *_conflict.jpg -> deleted if the original exists, else renamed to it
#   pass 2: YYYYMMDD_XXXX_nnnn<suffix>.ext -> deleted if identical to the
#           original, renamed to it if the original is missing
#   names containing HDR/Pano/Bearbeitet are never touched
python -m supren cleanup /volume1/photo --apply
python -m supren cleanup /volume1/photo --size-only --apply   # faster, less safe

# Delete old-named photos whose renamed copy is already there (same folder,
# same image number, same size): IMG_1234.JPG next to 20200102_E-6D_1234.jpg
python -m supren remove-duplicates /volume1/photos               # dry-run
python -m supren remove-duplicates /volume1/photos --apply
python -m supren remove-duplicates /volume1/photos --content --apply   # also compare bytes

# Count extensions per lower/UPPER/Mixed case (read-only)
python -m supren count-extensions /volume1/photo
```

All commands skip Synology's system folders (`#recycle`, `@eaDir`,
`#snapshot`, `@tmp`, `@sharebin`) at any depth, and commands that change files
never overwrite an existing file: if the target
name is taken when the change is actually made, that file is skipped and
reported.

Run any command with `-h` for its full option list.

## What changed vs. the Java tool

- **One config format.** `ruro.properties` numbered every pattern/camera
  (`infilePattern001`, `infilePatternImgNumGroup001`, `cameraModel001`,
  `cameraModel4ch001`, ...) purely because `java.util.Properties` is flat.
  `supren.json` expresses the same information directly - an ordered list of
  regexes (the image-number group is named `(?P<number>...)` inline instead
  of looked up by index) and one `{camera model: 4-char code}` map - so
  nothing needs numbering. See `tools/convert_config.py` for how the existing
  `ruro.properties` was converted; `outfileCase` was dropped (it was read but
  never actually used by the Java code).
- **Renames happen directly**, not via a generated `mv`-script you run
  yourself. `--apply` performs them and writes a JSON undo journal
  (`supren undo <journal>`) - the legacy mv-undo-command had broken quoting
  and was never actually usable.
- **A known camera with a missing EXIF date is now a reported problem
  (`no_date`)**, never a rename. The old code could silently produce a
  destination filename of just `.JPG`, risking several files colliding into
  one.
- **Deterministic numbering.** A handful of filename patterns have no image
  number in the name at all; the Java code numbered those by
  directory-listing order, which changed between runs. Here it's sorted by
  filename, same every time.
- **`exiftool` instead of `metadata-extractor`+Adobe XMP.** Reads RAW/HEIC
  formats and - unlike the old code - video files (MP4 was hard-skipped in
  `ExifServiceMetaDataExtractor` as a workaround for a library crash).
- **The bash scripts in `scripts/` are replaced** by this tool - one
  implementation instead of a Java version plus parallel bash rewrites. Each
  command was checked against its script on the same test folder (same files
  renamed, deleted and copied). Which command replaces what:

  | Command | Replaces |
  |---------|----------|
  | `rename` | `RenameNewPhotosMetaDataExtractorTest` / `ImageService.createMvAndUndoCommands` |
  | `extensions` | `scripts/rename_extensions.sh` + `scripts/cleanup_jpegs.sh` |
  | `cleanup` | `scripts/cleanup_conflicts.sh` (and the older `scripts/synology/cleanup_conflicts.sh`) |
  | `count-extensions` | `scripts/count_extensions.sh` |
  | `collect-bestof` | `scripts/create_bestof.sh` (formerly `creaBestOf.sh`) |
  | `bestof` | `CopyBestOfMetaDataExtractorTest` / `ImageService.copyBestOfToNewFolder`, `scripts/synology/bestof_copy.sh` |
  | `unrated` | `FindBestOfWithoutRatingTest` / `ImageService.findBestOfPhotosWithoutRating` |

## Editing the config

`supren.json`:

```jsonc
{
  "extensions": ["jpg", "heic", ...],           // files rename/bestof/unrated look at
  "lowercase_extensions": ["jpg", "mov", ...],  // files `extensions` lowercases (default: "extensions")
  "output": {
    "template": "{date:%Y%m%d}_{camera}_{number:04d}",
    "matches": "(^[0-9]{8})(_)([a-zA-Z0-9\\-]{4})(_)([0-9]{4})"
  },
  "unknown_camera": "XXXX",
  "cameras": { "Canon EOS 6D": "E-6D", ... },
  "source_patterns": [
    "^IMG_(?P<number>[0-9]{4})",
    ...
  ],
  "bestof": { "min_rating": 2 },
  "cleanup_conflicts": { "conflict_suffix": "_conflict", "protect_regex": "HDR|Pano|Bearbeitet" }
}
```

- **New camera**: add one entry to `cameras`: `"iPhone 18 Pro": "IP18"`. The
  key must match the EXIF `Model` tag exactly (run `exiftool -Model yourfile.jpg`
  to check) - note that a few legacy entries differ only by a trailing space,
  which really does mean two different physical devices.
- **New source filename pattern**: append a regex to `source_patterns`. If
  the camera's own image number is embedded in the filename, capture it as
  `(?P<number>...)`; if there's no number in the filename, omit the named
  group - a number gets assigned automatically.
- **First match wins** in `source_patterns`, same rule as before but now
  controlled by list order instead of hash-bucket order. A few existing
  patterns overlap (e.g. a generic 3-letter-prefix pattern vs. GoPro's
  specific `GOPR` pattern) - reorder entries if you notice a file getting
  matched by the wrong one.

## Tests

```bash
python -m unittest discover -s tests -v
```

No `exiftool` needed for the test suite - EXIF reads are mocked out for the
logic tests (`test_rename.py`, `test_bestof.py`); only the real CLI against
real files needs the binary installed.
