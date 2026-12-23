'''General archive file functions'''

# System imports
from __future__ import annotations

import os
import zipfile


# Functions
def zipdir(dir_path: str, output_zip_file: str | None = None,
           file_ext: str = 'zip', include_dir_in_zip: bool = True,
           include_pattern: str | None = None,
           exclude_pattern: str | None = None) -> None:
    """Archive a directory to a zip file.

    Args:
        dir_path (str, optional): Directory to archive.
        output_zip_file (str, optional): Output zip filename (overrides the automatically generated one). Defaults to None.
        file_ext (str, optional): File extension when automatically generating zip filename. Defaults to 'zip'.
        include_dir_in_zip (bool, optional): Whether to include the directory in the zip file paths. Defaults to True.
        include_pattern (str, optional): _description_. Defaults to None.
        exclude_pattern (str, optional): _description_. Defaults to None.

    Raises:
        OSError: dir_path is not a directory.
        FileExistsError: The output file already exists.

    Examples:
        # Archive the foo directory to foo.zip "<directory>.<file_ext>"
        zipdir("foo")
        # Foo can be somewhere else
        zipdir("../test1/foo", "foo4nopardirs.zip")
        # Archive the foo to bar.zip
        zipdir("foo", "bar.zip")
        # Assuming there is a bar.txt in the foo directory
        # True (default) - The zip file places the file at foo/bar.txt within the zip file
        # False - The zip file has the file as bar.txt
        zipdir("foo", include_dir_in_zip=False)

    """
    if not os.path.isdir(dir_path):
        raise OSError(f"'{dir_path}' must be a directory")

    if not output_zip_file:
        output_zip_file = dir_path + "." + file_ext

    parentDir, dirToZip = os.path.split(dir_path)

    #Little nested function to prepare the proper archive path
    def trim_path(path):
        archivePath = path.replace(parentDir, "", 1)
        if parentDir:
            archivePath = archivePath.replace(os.path.sep, "", 1)
        if not include_dir_in_zip:
            archivePath = archivePath.replace(dirToZip + os.path.sep, "", 1)
        return os.path.normcase(archivePath)


    # Mode 'x' refuses to overwrite an existing file.
    outFile = zipfile.ZipFile(
        output_zip_file,
        "x",
        compression=zipfile.ZIP_DEFLATED
    )

    try:
        with outFile:
            # Add contents of dir_path
            for (archiveDirPath, dir_names, fileNames) in os.walk(dir_path):
                for fileName in fileNames:
                    if fileName in ['Thumbs.db']: # Replace with exclude_pattern
                        continue
                    filePath = os.path.join(archiveDirPath, fileName)
                    outFile.write(filePath, trim_path(filePath))
                #Make sure we get empty directories as well
                if not fileNames and not dir_names:
                    zipInfo = zipfile.ZipInfo(trim_path(archiveDirPath) + "/")
                    #some web sites suggest doing
                    #zipInfo.external_attr = 16
                    #or
                    #zipInfo.external_attr = 48
                    #Here to allow for inserting an empty directory.  Still TBD/TODO.
                    outFile.writestr(zipInfo, "")
    except BaseException:
        # Don't leave a partial archive behind.
        os.remove(output_zip_file)
        raise

def verify_zip(zip_file: str, dir_path: str) -> None:
    """Check that an archive holds every file of a flat directory.

    The archive is removed if it does not, so that it can't be mistaken for a
    good one.

    Args:
        zip_file (str): Archive to check.
        dir_path (str): Directory it was made from.

    Raises:
        zipfile.BadZipFile: The archive is corrupt or incomplete.
    """
    try:
        with zipfile.ZipFile(zip_file) as archive:
            bad_file = archive.testzip()
            if bad_file:
                raise zipfile.BadZipFile(f"Corrupt entry in archive: {bad_file}")

            archived = {
                os.path.basename(info.filename): info.file_size
                for info in archive.infolist() if not info.is_dir()
            }

        expected = {
            entry.name: entry.stat().st_size for entry in os.scandir(dir_path)
        }
        if archived != expected:
            raise zipfile.BadZipFile(f"Archive does not match directory: {dir_path}")
    except BaseException:
        os.remove(zip_file)
        raise

def snapshot(dir_path: str) -> dict[str, tuple[int, int]]:
    """Record the size and modification time of the files in a flat directory.
    """
    result = {}
    for entry in os.scandir(dir_path):
        stat = entry.stat(follow_symlinks=False)
        result[entry.name] = (stat.st_size, stat.st_mtime_ns)

    return result

def remove_archived(dir_path: str, archived: dict[str, tuple[int, int]]) -> None:
    """Remove a flat directory, but only if nothing changed since the snapshot.

    Only the files listed are deleted, anything else makes the removal of the
    directory fail.

    Args:
        dir_path (str): Directory to remove.
        archived (dict): snapshot() taken before the directory was archived.

    Raises:
        OSError: A file was added or changed.
    """
    if snapshot(dir_path) != archived:
        raise OSError("files changed while archiving, directory kept")

    for name in archived:
        os.remove(os.path.join(dir_path, name))

    # Fails if a file appeared after the check above.
    os.rmdir(dir_path)
