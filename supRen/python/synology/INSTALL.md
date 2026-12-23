# supren on Synology - installation and usage

Contents of this package:

| File                  | Purpose | Replaces |
|-----------------------|---------|----------|
| `supren/`             | the Python tool (stdlib only, no pip install) | |
| `supren.json`         | config: cameras, filename patterns, extensions, min BestOf rating | |
| `rename.sh`           | rename new photos by camera + EXIF date | |
| `extensions.sh`       | lowercase extensions (.JPG -> .jpg), then .jpeg -> .jpg (identical .jpeg duplicates are deleted) | `rename_extensions.sh`, `cleanup_jpegs.sh` |
| `cleanup.sh`          | delete/rename Synology <-> pCloud sync duplicates | `cleanup_conflicts.sh` |
| `remove_duplicates.sh` | delete old-named photos that were already renamed (`IMG_1234.JPG` next to `20200102_E-6D_1234.jpg`, same size) | |
| `count_extensions.sh` | count extensions per lower/UPPER/Mixed case (read-only) | `count_extensions.sh` |
| `collect_bestof.sh`   | copy JPGs of all `<year>/*BestOf*` folders into one tree | `create_bestof.sh` |
| `bestof.sh`           | copy rated photos (XMP rating) into the BestOf tree | `synology/bestof_copy.sh` |
| `supren.sh`           | any command directly: `unrated`, `undo`, ... | |
| `install_exiftool.sh` | downloads exiftool into `exiftool/` (once, and to update it) | |
| `VERSION.txt`         | when and from which commit the package was built | |

Every command is a **dry-run** unless you pass apply = `1` (or `--apply` to `supren.sh`).

## 1. Prerequisites (once)

1. **SSH** enabled: Control Panel -> Terminal & SNMP -> Enable SSH.
2. **Python 3**: Package Center -> install *Python 3* (or Python 3.x). Check over SSH:
   `python3 --version`
3. **Perl**: Package Center -> install *Perl*. Check: `perl -v`
   (Perl is needed for exiftool, see step 3 of section 2.)

## 2. Install the package

**Step 1 - copy it to the NAS.** From Windows (Git Bash), e.g. into `/volume1/scripts/supren`:

```bash
scp -O supren-synology.tar.gz admin@<nas>:/volume1/scripts/
ssh admin@<nas>
cd /volume1/scripts && mkdir -p supren && tar -xzf supren-synology.tar.gz -C supren
```

(Or copy the unpacked `supren-synology/` folder with File Station.)

**Step 2 - make the scripts executable:**

```bash
chmod +x /volume1/scripts/supren/*.sh
```

**Step 3 - install exiftool.** `rename`, `bestof` and `unrated` read the date, camera
and star rating from the photos with exiftool (Python can't read that on its own).
`extensions`, `cleanup`, `remove_duplicates`, `count_extensions` and `collect_bestof` work without it.

```bash
cd /volume1/scripts/supren
./install_exiftool.sh
```
```
Installing exiftool 13.70
Downloading https://sourceforge.net/projects/exiftool/files/Image-ExifTool-13.70.tar.gz/download
OK: exiftool 13.70 installed in /volume1/scripts/supren/exiftool
```

It downloads the current version from exiftool.org into `exiftool/` next to the
scripts. supren finds it there on its own and runs it with Perl. Run
`./install_exiftool.sh` again any time to update exiftool.

<details>
<summary>Without internet access on the NAS</summary>

Download `Image-ExifTool-<version>.tar.gz` on the PC from https://exiftool.org,
unpack it, and copy the folder `Image-ExifTool-<version>` to the NAS as
`/volume1/scripts/supren/exiftool` (it must contain the file `exiftool` and the
folder `lib`).
</details>

**Step 4 - check:**

```bash
./supren.sh -h                                   # Python + package OK?
perl exiftool/exiftool -ver                      # exiftool OK? prints e.g. 13.70
```

**Updating supren later:** unpack the new archive over the old one, then run the
`chmod` again. `exiftool/` and `logs/` are kept. Keep a copy of your own
`supren.json` if you edited it on the NAS: the archive overwrites it.

**exiftool not found?** The error lists where it looked. Usually `exiftool/` is
missing or in the wrong place: it must be next to `supren.sh`, as
`/volume1/scripts/supren/exiftool/exiftool`. An exiftool from Entware in
`/opt/bin` is also found, if you already have one.

## 3. How to use

### Basics

Log in over SSH and go to the package folder. Use the same user that owns the photos:
files renamed or copied by `root` belong to `root`.

```bash
ssh admin@<nas>
cd /volume1/scripts/supren
./supren.sh -h          # first check: prints the command list if Python + package are OK
```

Every script works the same way:

```bash
./<script>.sh <folder> <apply>
```

- `<apply>` = `0` (or left empty): **dry-run**. Shows what would happen, changes nothing.
- `<apply>` = `1`: really does it.
- Leave out the arguments and the script asks for them.
- The output is shown on screen **and** written to the log file (see section 4).

**Always run with `0` first, read the list, then run the same command again with `1`.**

The paths below are examples. Use your own shares, e.g. `/volume1/Fotos`.

### Typical workflow

```bash
# 1. New photos from camera/phone copied to /volume1/photosimport
./count_extensions.sh /volume1/photosimport     # what's there?
./rename.sh           /volume1/photosimport 0   # check the planned names
./rename.sh           /volume1/photosimport 1   # rename by date + camera
./extensions.sh       /volume1/photosimport 1   # remaining .JPG/.jpeg -> .jpg

# 2. Photos moved to their year folders and rated (e.g. in Lightroom, 2+ stars)
./bestof.sh 2026 1                              # copy the rated ones of 2026

# 3. Before the pCloud sync: remove sync duplicates
./cleanup.sh /volume1/photo 0
./cleanup.sh /volume1/photo 1
```

### rename.sh: rename by EXIF date and camera

Renames photos/videos to `YYYYMMDD_CCCC_nnnn.ext`: date taken, a 4-letter camera
code from `supren.json`, and the image number from the original name.

```bash
./rename.sh /volume1/photosimport 0
```
```
RENAME  IMG_7767.jpeg  ->  20261220_IP17_7767.jpg
RENAME  134A8791.JPG  ->  20261017_EOR5_8791.jpg

# 1 file(s) could not be planned:
#  no_date          /volume1/photosimport/IMG_0042.JPG  no DateTimeOriginal/CreateDate in EXIF

2 to rename, 1 skipped, 5 scanned.
(dry-run - pass --apply to actually rename. Nothing was changed.)
```

```bash
./rename.sh /volume1/photosimport 1             # really rename
./rename.sh /volume1/photosimport               # asks: folder? apply?
./rename.sh /volume1/photosimport 0 debug       # also list unknown_pattern / unknown_camera
```

- Files that are already renamed are left alone, so running it twice is safe.
- `no_date`: the file has no date taken in its EXIF data, so it is never renamed.
- Two kinds of files are skipped **silently**, not shown and not logged:
  - `unknown_pattern`: the name matches none of the `source_patterns`
    (e.g. `Holiday beach.jpg`). If one should be renamed, add its naming scheme
    to `source_patterns` in `supren.json`.
  - `unknown_camera`: the camera is not in `cameras` in `supren.json`. To rename
    those files, add the camera (the exact model name is shown in debug mode).

  To see them, add `debug` as 3rd argument:
  ```
  ./rename.sh /volume1/photosimport 0 debug
  ```
  ```
  # 3 file(s) could not be planned:
  #  unknown_pattern  /volume1/photosimport/Holiday beach.jpg  no source pattern matches this filename
  #  unknown_camera   /volume1/photosimport/DSC_0001.JPG  NIKON Z 6
  #  no_date          /volume1/photosimport/IMG_0042.JPG  no DateTimeOriginal/CreateDate in EXIF
  ```
- Only new files: `./supren.sh rename /volume1/photosimport --days-back 7 --apply`.
  (Called directly like this, without the wrapper, no undo file goes to `logs/`:
  the undo file lands in the current folder.)

### extensions.sh: fix extensions only

Lowercases the extension and turns `.jpeg` into `.jpg`. The rest of the name stays.

```bash
./extensions.sh /volume1/photo/2018 0
```
```
RENAME  /volume1/photo/2018/IMG_0001.JPG  ->  IMG_0001.jpg
RENAME  /volume1/photo/2018/clip.MOV  ->  clip.mov
DELETE  /volume1/photo/2018/IMG_0002.jpeg  (identical to IMG_0002.jpg)

# 1 file(s) skipped:
#  /volume1/photo/2018/IMG_0003.jpeg  (IMG_0003.jpg exists, size differs: 81234 vs. 80011)

2 to rename, 1 identical .jpeg to delete, 1 skipped.
```

- `DELETE` only happens if the `.jpg` already exists **and** has exactly the same content.
- A different file with the same name is skipped. Look at both and decide yourself.

### bestof.sh: copy rated photos

Copies every photo/video with an XMP rating of at least 2 (`min_rating` in
`supren.json`) from `/volume1/photos` to `/volume1/photo`. The first subfolder is kept:

```
/volume1/photos/2026_12_20Milano/20261220_IP17_7767.jpg   (rated 3 stars)
  -> /volume1/photo/2026_12_20Milano/20261220_IP17_7767.jpg
```

```bash
./bestof.sh 2026 0                  # only paths containing "2026": dry-run
./bestof.sh 2026 1                  # really copy
./bestof.sh Milano 1                # filter can be any part of the path
./bestof.sh "" 1                    # everything (can take long: reads EXIF of every file)
SRC=/volume1/Fotos DEST=/volume1/FotosBestOf ./bestof.sh 2026 1   # other folders
```

A file is copied again only if the source is newer, so running it repeatedly is cheap.
To change the default folders for good, edit `SRC=` / `DEST=` at the top of `bestof.sh`.

### collect_bestof.sh: collect the BestOf folders

Copies the JPGs from every folder whose name contains "BestOf", two levels down
(`<source>/<year>/<folder>`), into one folder per year. This goes by folder name,
not by rating.

```
/volume1/photo/2018/Holiday_BestOf/a.jpg  ->  /volume1/photosBestOf/bestof/2018/a.jpg
```

```bash
./collect_bestof.sh /volume1/photo 0                          # target: /volume1/photosBestOf/bestof
./collect_bestof.sh /volume1/photo 1
./collect_bestof.sh /volume1/photo 1 /volume1/Fotos/BestOf    # other target
```

Existing files in the target are never overwritten.

### cleanup.sh: remove sync duplicates

Cleans up what the Synology <-> pCloud sync leaves behind:

| Found | Original exists | Original missing |
|-------|-----------------|------------------|
| `20181101_IP-X_1669_conflict.jpg` | deleted | renamed to `20181101_IP-X_1669.jpg` |
| `20181101_IP-X_1669_ADMIN_Aug-31-021426-2026.JPG` | deleted if identical, else skipped | renamed to `20181101_IP-X_1669.JPG` |
| `20181101_IP-X_1669_HDR.jpg` (HDR/Pano/Bearbeitet) | never touched | never touched |

```bash
./cleanup.sh /volume1/photo 0       # dry-run: read the DELETE lines carefully
./cleanup.sh /volume1/photo 1       # really delete/rename
./cleanup.sh /volume1/photo 1 -s    # compare by size only (faster on big folders, less safe)
```

**Deletes can't be undone.** Check the dry-run first.

### remove_duplicates.sh: old name came back after renaming

When a photo was already renamed but a sync copies the original back, both are in
the folder. The old-named one is deleted if **all** of this is true:

- same folder as the renamed file
- old name with an image number (`IMG_1234`, `DSC_1234`, ...) and `.jpg` or `.jpeg` (any case)
- renamed file (`YYYYMMDD_CCCC_1234.jpg`) with the **same number** and `.jpg`
- **exactly the same size** (with `-c` also the same bytes)

| Folder contains | Result |
|-----------------|--------|
| `IMG_1234.JPG` + `20200102_E-6D_1234.jpg`, same size | `IMG_1234.JPG` deleted |
| `DSC_0042.jpeg` + `20200102_S100_0042.jpg`, same size | `DSC_0042.jpeg` deleted |
| `IMG_1234.JPG` + `20200102_E-6D_1234.jpg`, different size | both kept (SKIP) |
| `IMG_1234_HDR.jpg`, `IMG_1234 (1).jpg`, `IMG_1234.CR2` | never touched |

The renamed file is always kept. Old names without an image number
(e.g. `20200102_153000.jpg`) can't be paired and are never touched.

```bash
./remove_duplicates.sh /volume1/photos 0      # dry-run: read the DELETE lines
./remove_duplicates.sh /volume1/photos 1      # really delete
./remove_duplicates.sh /volume1/photos 1 -c   # also compare the bytes (slower, safer)
```

Sample dry-run:

```
SKIP    /volume1/photos/2020/DSC_0042.jpeg  (20200102_S100_0042.jpg: size differs: 2 vs. 4)
DELETE  /volume1/photos/2020/IMG_1234.JPG  (same as 20200102_E-6D_1234.jpg)

1 duplicate(s) to delete, 1 kept
(dry-run - pass --apply to actually delete. Nothing was changed.)
```

Log: `supren-remove_duplicates.log`. **Deletes can't be undone.**

### count_extensions.sh: what's in a folder (read-only)

```bash
./count_extensions.sh /volume1/photo
```
```
Extension       Total    lower    UPPER    Mixed
---------       -----    -----    -----    -----
jpg              8211     7990      221        0
mp4               412      380       32        0
heic               95        0       95        0
---------       -----    -----    -----    -----
TOTAL            8718     8370      348        0
```

Anything in the UPPER/Mixed columns is what `extensions.sh` would fix.

### supren.sh: everything else

```bash
./supren.sh unrated /volume1/photo                    # files in *BestOf* folders without a rating
./supren.sh unrated /volume1/photo --filter 2026      # only paths containing "2026" (default: "BestOf")
./supren.sh undo logs/supren_undo_20261223_101500.json   # undo a rename.sh/extensions.sh run
./supren.sh rename -h                                 # all options of a command
```

**Undo:** every `rename.sh ... 1` and `extensions.sh ... 1` run writes an undo file to
`logs/` (the file name is printed at the end of the run). `undo` renames the files
back. Files that were deleted can't be restored.

```bash
ls -t logs/supren_undo_*.json | head -3     # the newest undo files
./supren.sh undo "$(ls -t logs/supren_undo_*.json | head -1)"   # undo the last run
```

## 4. Log files

Every run is also appended to a log file in the same folder that `bisync-run.sh`
uses, one file per script:

```
/volume1/homes/werni/Drive/log/supren-rename.log
/volume1/homes/werni/Drive/log/supren-extensions.log
/volume1/homes/werni/Drive/log/supren-cleanup.log
/volume1/homes/werni/Drive/log/supren-collect_bestof.log
/volume1/homes/werni/Drive/log/supren-count_extensions.log
/volume1/homes/werni/Drive/log/supren-bestof.log
/volume1/homes/werni/Drive/log/supren-<command>.log   (supren.sh called directly)
```

Each run starts with a header (date, full command) and ends with its exit code.
To use another folder, change `LOG_DIR=` at the top of `supren.sh`, or set it per
call: `SUPREN_LOG_DIR=/volume1/other ./cleanup.sh /volume1/photo 0`. If the folder
can't be created, the scripts warn and log to `logs/` next to themselves.

The undo journals of `rename.sh` / `extensions.sh` stay in `logs/` next to the
scripts: they are data for `supren.sh undo`, not log files.

## 5. Task Scheduler (optional)

Control Panel -> Task Scheduler -> Create -> Scheduled Task -> User-defined script,
user `root` (or a user with write access to the photo shares), run command:

```bash
bash /volume1/scripts/supren/bestof.sh 2026 1
```

No `>> ...log` needed: the output goes to `supren-bestof.log` (see above). A failed
run exits non-zero, so the Task Scheduler's "send run details by email only when the
script terminates abnormally" option works.

Always pass all arguments in a scheduled task: there is no terminal to answer prompts.

Run `cleanup.sh` **before** `bisync-run.sh` and never at the same time - otherwise
bisync sees files change mid-run. One task for both:

```bash
bash /volume1/scripts/supren/cleanup.sh /volume1/Fotos 1 && /volume1/scripts/bisync-run.sh /volume1/Fotos pcloud:Fotos Fotos
```

Replace any old job that still calls `scripts/synology/bestof_copy.sh`: that script is now a stub that only fails.
Jobs that call the old scripts (`cleanup_conflicts.sh`, `create_bestof.sh`, ...) map 1:1 to the wrappers above;
their `--apply` becomes the `1` argument.
