'''Find files with identical content'''

# System imports
from __future__ import annotations

import collections
import os
from collections.abc import Callable

# Local imports
from general_utils import hashes, utils


def find_duplicates(paths: list[str], recursive: bool,
                    on_error: Callable[[OSError], None]) -> dict[str, list[str]]:
    """Find sets of files with identical content.

    Files are grouped by size first, so that only files which could match are
    hashed.

    Args:
        paths (list[str]): Files or directories to search.
        recursive (bool): Include subdirectories.
        on_error (Callable): Called for anything that can't be read.

    Returns:
        dict[str, list[str]]: SHA256 to the files (two or more) with that hash.
    """
    by_size = collections.defaultdict(list)
    seen = set()

    for path in paths:
        if os.path.isdir(path):
            files = utils.list_files(path, recursive, on_error)
        else:
            files = [path]

        for curr_file in files:
            if os.path.islink(curr_file):
                continue
            try:
                stat = os.stat(curr_file)
            except OSError as exc:
                on_error(exc)
                continue

            # Counts hard links and overlapping paths only once.
            identity = (stat.st_dev, stat.st_ino)
            if identity in seen or not os.path.isfile(curr_file):
                continue
            seen.add(identity)
            by_size[stat.st_size].append(curr_file)

    by_hash = collections.defaultdict(list)
    for files in by_size.values():
        if len(files) < 2:
            continue
        for curr_file in files:
            try:
                result = hashes.calculate_hashes(curr_file, ['sha256'])
            except OSError as exc:
                on_error(exc)
                continue
            by_hash[result['sha256']['hash_calculated']].append(curr_file)

    return {k: sorted(v) for k, v in by_hash.items() if len(v) > 1}
