# General utilities

[![Tests](https://github.com/dmcken/general_utils/actions/workflows/tests.yml/badge.svg)](https://github.com/dmcken/general_utils/actions/workflows/tests.yml)
[![Ruff](https://github.com/dmcken/general_utils/actions/workflows/ruff.yml/badge.svg)](https://github.com/dmcken/general_utils/actions/workflows/ruff.yml)

Just some general utility tools:

* Create and check checksums on files.
* Find duplicate files.
* Compare compression algorithms on a file.
* Bulk convert directories into CBZ archives.

## Installation

Requires Python 3.9 or later.

```bash
uv tool install git+https://github.com/dmcken/general_utils.git
```

To upgrade later:

```bash
uv tool upgrade general-utils
```

### Pinning to a release

By default you get the latest code on `main`. To stay on a known version, add the tag of a [release](https://github.com/dmcken/general_utils/releases) to the URL. The same command works for a new install and for an existing one:

```bash
uv tool install git+https://github.com/dmcken/general_utils.git@v0.1.1
```

While pinned, `uv tool upgrade general-utils` keeps you on that release.

To move to another release, run the install command again with its tag. To go back to following `main`, run it without a tag:

```bash
uv tool install git+https://github.com/dmcken/general_utils.git
```

To see which version is installed:

```bash
uv tool list
```

### Using pip instead

To install or upgrade with pip:

```bash
pip install -U git+https://github.com/dmcken/general_utils.git
```

To pin a release, add its tag:

```bash
pip install git+https://github.com/dmcken/general_utils.git@v0.1.1
```

## Commands

| Command | Purpose |
| --- | --- |
| [`hash_create`](#hash_create) | Write checksum files |
| [`hash_check`](#hash_check) | Verify files against their checksum files |
| [`dupfind`](#dupfind) | Report files with identical content |
| [`compress_compare`](#compress_compare) | Compare compression ratio and time for a file |
| [`bulk_cbz`](#bulk_cbz) | Turn each subdirectory into a CBZ archive |

Every command accepts `--help` and `--version`. Unprintable characters in filenames are shown escaped, for example `\n`.

### hash_create

```
hash_create [-a ALGORITHM] [-f] [-r] filename [filename ...]
```

Writes `<filename>.sum` containing the file size and hashes. Quoted glob patterns are expanded by the command itself.

| Option | Effect |
| --- | --- |
| `-a`, `--algorithm` | Hash to calculate, may be repeated. Default: MD5, SHA1, SHA256 and SHA512 |
| `-f`, `--force` | Replace existing `.sum` files |
| `-r`, `--recursive` | Include subdirectories of any directory given |

Only regular files are read, and a `.sum` file which is a symlink is never written to.

Symlinks found in a directory are skipped; name one directly to hash the file it points to.

For a directory, every file in it except `.sum` files is processed, and files that already have a `.sum` are skipped, so it can be re-run to pick up new files. Naming a file that already has a `.sum` is an error unless `--force` is used.

```bash
hash_create disk.qcow2
hash_create -a sha256 image1.iso image2.iso
hash_create '*.qcow2'
hash_create -r /path/to/archive
```

Example `disk.qcow2.sum` (long hashes shortened here):

```
SIZE : 1288895
MD5 : 0e10426a1d5bddffcef02f1345787128
SHA1 : 17454322f38ec2b6b6b43587dee97fcabaf998b6
SHA256 : 5af7b95208fdcff454bab3f5eddf567a...
SHA512 : b5fd978b41dd6da3ce93ced1d2805ffd...
```

The exit status is 1 if any file could not be processed.

### hash_check

```
hash_check [-r] filename [filename ...]
```

Checks each file against `<filename>.sum`. Give the data files, not the `.sum` files, or directories. Quoted glob patterns are expanded by the command itself.

For a directory, every file is checked. Files with no `.sum`, and `.sum` files whose data file is gone, are reported as missing. Use `-r` to include subdirectories.

Symlinks found in a directory are skipped with a warning, and a `.sum` file which is a symlink counts as failed. Name a file directly to follow links.

```bash
hash_check disk.qcow2
hash_check '*.iso'
hash_check -r /path/to/archive
```

```
... - INFO - disk.qcow2                                    => True
... - INFO - Summary: 1 passed, 0 failed, 0 missing
```

A file is `False` if its size or any hash differs, or its `.sum` file lists no hashes or has any line which can't be used (malformed, unknown algorithm or listed twice). A warning is logged if only MD5 or SHA1 are listed.

A `.sum` file kept next to its data detects corruption, not deliberate tampering.

| Exit status | Meaning |
| --- | --- |
| 0 | Every file passed |
| 1 | A file failed or was missing, or there was nothing to check |
| 2 | Invalid arguments |

### dupfind

```
dupfind [-r] [path ...]
```

Lists sets of files with identical content, compared by size and then SHA256. It only reports: nothing is changed or deleted. The default path is the current directory, and `-r` includes subdirectories. Symlinks are ignored, and hard links to the same file are counted once.

```bash
dupfind
dupfind -r ~/Pictures /mnt/backup
```

```
Duplicate hash: 5891b5b522d5df086d0ff0b110fbd9d21bb4fc7163af34d08286a2e846f6be03
  ./copy.txt
  ./original.txt

1 set(s) of duplicates found
```

The exit status is 1 if anything could not be read, and 0 otherwise, whether or not duplicates were found.

### compress_compare

```
compress_compare [-c {bzip2,xz,7z,zstd}] filename
```

Compresses the file at several settings and prints the resulting size, percentage of the original and time taken. Without `-c`, all algorithms are tested. The `bzip2`, `xz`, `7z` and `zstd` programs must be installed for the algorithms you test.

```bash
compress_compare disk.qcow2           # all algorithms
compress_compare -c zstd disk.qcow2   # zstd only
```

Example output (trimmed):

```
Original file 'disk.qcow2 => 1,288,895
| zstd | -1 | 535,420 | 41.5410% | 0:00:00.008706 |
| zstd | -3 | 107,311 | 8.3258% | 0:00:00.011615 |
| zstd | -19 | 55,493 | 4.3055% | 0:00:00.574962 |
```

An empty file can't be compared. Algorithms whose program isn't installed are skipped. The exit status is 1 if anything could not be tested.

Output is written to a temporary directory next to the input, which needs to be writable, and removed afterwards. Existing files are not touched.

### bulk_cbz

```
bulk_cbz [-n] [-k] [-y] path
```

For each immediate subdirectory of `path`, creates `<path>/<subdirectory>.cbz`, checks that the archive is intact and complete, and then **deletes the subdirectory**.

Before deleting anything it lists the subdirectories and asks for confirmation. A subdirectory whose files change while it is being archived is kept and reported as an error.

| Option | Effect |
| --- | --- |
| `-n`, `--dry-run` | Show what would be done without changing anything |
| `-k`, `--keep` | Keep the subdirectories |
| `-y`, `--yes` | Delete without asking, for use in scripts |

```bash
bulk_cbz --dry-run /path/to/comics
bulk_cbz /path/to/comics
```

```
Dir: 'Issue 01' Done
Skipping dir: 'Issue 02' (unwanted file type: notes.doc)
```

A subdirectory is skipped, and left in place, if:

* it is a symlink;
* it contains another directory;
* it contains a symlink, named pipe or other special file;
* it contains a file whose extension is not `bmp`, `gif`, `jpg`, `jpeg`, `pdf`, `png`, `txt` or `webp`;
* a `.cbz` of the same name already exists.

The exit status is 1 if any subdirectory could not be archived, or the deletion was not confirmed. Skipped ones don't count.

## Development

GitHub Actions runs the tests and ruff on every push and pull request. To make a release, bump `__version__` in `src/general_utils/__init__.py` and push to `main`; a `vX.Y.Z` tag and GitHub release are then created automatically.

Run the tests from the repository root:

```bash
uv run --no-project --with-editable . --with pytest pytest
```

Lint with [ruff](https://docs.astral.sh/ruff/):

```bash
uvx ruff@0.17.8 check .
```

## Notes

* [Finding duplicate files with shell tools](src/general_utils/README_DUPFIND.md)
