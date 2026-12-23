# General utilities

Just some general utility tools:

* Create and check checksums on files.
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

Or with pip:

```bash
pip install -U git+https://github.com/dmcken/general_utils.git
```

## Commands

| Command | Purpose |
| --- | --- |
| [`hash_create`](#hash_create) | Write a checksum file for one or more files |
| [`hash_check`](#hash_check) | Verify files against their checksum files |
| [`compress_compare`](#compress_compare) | Compare compression ratio and time for a file |
| [`bulk_cbz`](#bulk_cbz) | Turn each subdirectory into a CBZ archive |

### hash_create

```
hash_create filename [filename ...]
```

Writes `<filename>.sum` containing the file size and its MD5, SHA1, SHA256 and SHA512 hashes. Quoted glob patterns are expanded by the command itself. An existing `.sum` file is never overwritten; that file is reported as an error and the rest are still processed.

```bash
hash_create disk.qcow2
hash_create image1.iso image2.iso
hash_create '*.qcow2'
```

Example `disk.qcow2.sum` (long hashes shortened here):

```
SIZE : 1288895
MD5 : 0e10426a1d5bddffcef02f1345787128
SHA1 : 17454322f38ec2b6b6b43587dee97fcabaf998b6
SHA256 : 5af7b95208fdcff454bab3f5eddf567a...
SHA512 : b5fd978b41dd6da3ce93ced1d2805ffd...
```

### hash_check

```
hash_check [filename ...]
```

Checks each file against `<filename>.sum` and logs `True` or `False` for it. Give the data files, not the `.sum` files. Quoted glob patterns are expanded by the command itself. With no arguments it checks every `*.qcow2` file in the current directory.

```bash
hash_check disk.qcow2
hash_check image1.iso image2.iso
hash_check '*.iso'
cd /path/to/images && hash_check    # all *.qcow2 files
```

```
... - INFO - disk.qcow2                                    => True
```

A file is reported as `False` if its size or any hash differs, or if its `.sum` file is missing or lists no usable hashes.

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

Output is written to a temporary directory next to the input, which needs to be writable, and removed afterwards. Existing files are not touched.

### bulk_cbz

```
bulk_cbz path
```

For each immediate subdirectory of `path`, creates `<path>/<subdirectory>.cbz` and then **deletes the subdirectory**.

```bash
bulk_cbz /path/to/comics
```

```
Dir: 'Issue 01' Done
Found unwanted file type: notes.doc
Skipping dir: Issue 02
```

A subdirectory is skipped, and left in place, if:

* it is a symlink;
* it contains another directory;
* it contains a file whose extension is not `bmp`, `gif`, `jpg`, `jpeg`, `pdf`, `png`, `txt` or `webp`;
* a `.cbz` of the same name already exists.

## Development

Run the tests from the repository root:

```bash
uv run --no-project --with-editable . --with pytest pytest
```

Lint with [ruff](https://docs.astral.sh/ruff/):

```bash
uvx ruff check .
```

## Notes

* [Finding duplicate files](src/general_utils/README_DUPFIND.md)
