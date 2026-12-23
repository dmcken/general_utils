'''Utility functions'''

from __future__ import annotations

import os
from collections.abc import Callable


def get_immediate_subdirectories(dir: str) -> list[str]:
    """Get list of directories that are the direct children of the folder specified.

    Args:
        dir (str): _description_

    Returns:
        list[str]: _description_
    """
    return sorted([
        name for name in os.listdir(dir)
            if os.path.isdir(os.path.join(dir, name))
    ])


def list_files(directory: str, recursive: bool = False,
               on_error: Callable[[OSError], None] | None = None) -> list[str]:
    """List the files in a directory.

    Symlinked directories are not followed.

    Args:
        directory (str): Directory to list.
        recursive (bool, optional): Include subdirectories. Defaults to False.
        on_error (Callable, optional): Called for directories that can't be read.

    Returns:
        list[str]: Sorted file paths.
    """
    found = []
    for root, dirs, files in os.walk(directory, onerror=on_error):
        found.extend(os.path.join(root, name) for name in files)
        if not recursive:
            dirs.clear()

    return sorted(found)

def safe_text(text: str) -> str:
    """Escape unprintable characters, so that text can't forge or corrupt output.

    Filenames may hold newlines, terminal control codes or bytes which are not
    valid UTF-8.
    """
    return ''.join(
        c if c.isprintable() else c.encode('unicode_escape').decode('ascii')
        for c in str(text)
    )
