'''CLI functions'''

# System imports
from __future__ import annotations

import argparse
import glob
import logging
import os
import sys
import zipfile

# Local imports
import general_utils
import general_utils.archive
import general_utils.compression
import general_utils.dupfind
import general_utils.hashes
import general_utils.utils
from general_utils.utils import safe_text

# CLI Functions
logger = logging.getLogger(__name__)

DEFAULT_HASHES = ['md5','sha1','sha256','sha512']
CHECKSUM_SUFFIX = 'sum'
CBZ_EXTENSIONS = ['bmp','gif','jpg','jpeg','pdf','png','txt','webp']

def new_parser(prog: str, description: str) -> argparse.ArgumentParser:
    """Create an argument parser with the options common to all commands.
    """
    parser = argparse.ArgumentParser(prog=prog, description=description)
    parser.add_argument(
        '--version', action='version',
        version=f"%(prog)s {general_utils.__version__}",
    )
    return parser

class SafeFormatter(logging.Formatter):
    """Log formatter which escapes unprintable characters.
    """

    def formatMessage(self, record: logging.LogRecord) -> str:
        record.message = safe_text(record.message)
        return super().formatMessage(record)

    def formatException(self, exc_info) -> str:
        lines = super().formatException(exc_info).split('\n')
        return '\n'.join(safe_text(line) for line in lines)

def setup_cli_logging() -> None:
    """Common logging setup function.
    """
    handler = logging.StreamHandler()
    handler.setFormatter(
        SafeFormatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    )
    logging.basicConfig(level=logging.INFO, handlers=[handler])

def expand_filenames(filenames: list[str]) -> list[str]:
    """Expand any glob patterns in a list of filenames.

    A name of an existing file is used as is, even if it has glob characters.
    A pattern that matches nothing is kept, so that it gets reported.
    """
    matched_files = []
    for file in filenames:
        if not os.path.exists(file) and glob.escape(file) != file:
            # There are glob pattern chars in the string
            matched_files.extend(sorted(glob.glob(file)) or [file])
        else:
            matched_files.append(file)

    return matched_files

# Hashing - Start

def hash_algorithm(name: str) -> str:
    """Validate a hash algorithm name supplied on the command line.
    """
    name = name.lower()
    if name not in general_utils.hashes.available_algorithms():
        raise argparse.ArgumentTypeError(
            f"'{name}' is not one of: "
            f"{', '.join(sorted(general_utils.hashes.available_algorithms()))}"
        )
    return name

def parse_arguments_create_hashes() -> argparse.Namespace:
    '''Parse arguments for creating hashes.
    '''
    parser = new_parser('hash_create', 'Generate checksum files.')
    parser.add_argument('filename', nargs='+', help="Files or directories")
    parser.add_argument(
        '-a', '--algorithm', action='append', type=hash_algorithm,
        help=f"Hash to calculate, may be repeated. Default: {', '.join(DEFAULT_HASHES)}",
    )
    parser.add_argument(
        '-f', '--force', action='store_true',
        help="Replace existing checksum files",
    )
    parser.add_argument(
        '-r', '--recursive', action='store_true',
        help="Include the subdirectories of any directory given",
    )
    return parser.parse_args()

def create_one(filename: str, algorithms: list[str], force: bool) -> None:
    """Create the checksum file for a single file.
    """
    logger.info(f"Processing: {filename}")
    # Reading a named pipe or device could block forever.
    if not os.path.isfile(filename):
        raise RuntimeError(safe_text(f"'{filename}' is not a regular file"))

    checksum_filename = f"{filename}.{CHECKSUM_SUFFIX}"
    if not force:
        general_utils.hashes.check_checksum_file(filename, CHECKSUM_SUFFIX)

    hashes = general_utils.hashes.calculate_hashes(filename, algorithms)
    general_utils.hashes.create_sum_file(
        checksum_filename, hashes, os.path.getsize(filename)
    )

def hash_create() -> None:
    """Create hashes public CLI interface.

    Exits with status 1 if any file could not be processed.
    """
    setup_cli_logging()

    args = parse_arguments_create_hashes()
    algorithms = list(dict.fromkeys(args.algorithm or DEFAULT_HASHES))
    counts = {'created': 0, 'skipped': 0, 'failed': 0}

    def walk_error(exc: OSError) -> None:
        logger.error(f"Unable to read directory - {exc}")
        counts['failed'] += 1

    for name in expand_filenames(args.filename):
        in_directory = os.path.isdir(name)
        if in_directory:
            files = [
                f for f in general_utils.utils.list_files(name, args.recursive, walk_error)
                if not f.endswith(f".{CHECKSUM_SUFFIX}")
            ]
        else:
            files = [name]

        for curr_file in files:
            if in_directory:
                # A link found while scanning may lead outside the directory.
                if os.path.islink(curr_file):
                    logger.warning(f"Skipping symlink: {curr_file}")
                    counts['skipped'] += 1
                    continue

                if not os.path.isfile(curr_file):
                    logger.warning(f"Skipping, not a regular file: {curr_file}")
                    counts['skipped'] += 1
                    continue

                # Files already done are skipped so it can be re-run.
                sum_file = f"{curr_file}.{CHECKSUM_SUFFIX}"
                if not args.force and os.path.isfile(sum_file) \
                        and not os.path.islink(sum_file):
                    counts['skipped'] += 1
                    continue

            try:
                create_one(curr_file, algorithms, args.force)
                counts['created'] += 1
            # This is a last resort catcher, I want to catch and at least provide
            # some useful information before moving onto the next file.
            # pylint: disable=W0718
            except Exception:
                logger.exception(f"Error checksuming file '{curr_file}'")
                counts['failed'] += 1

    logger.info("Summary: " + ", ".join(f"{v} {k}" for k,v in counts.items()))
    if counts['failed']:
        sys.exit(1)

def parse_arguments_check_hashes() -> argparse.Namespace:
    '''Parse arguments for checking hashes.
    '''
    parser = new_parser('hash_check', 'Check files against their checksum files.')
    parser.add_argument('filename', nargs='+', help="Files or directories")
    parser.add_argument(
        '-r', '--recursive', action='store_true',
        help="Include the subdirectories of any directory given",
    )
    return parser.parse_args()

def files_to_check(directory: str, recursive: bool, walk_error) -> list[str]:
    """List the data files to check in a directory.

    Includes files which only have a checksum file left, so that they are
    reported as missing.
    """
    suffix = f".{CHECKSUM_SUFFIX}"
    files = general_utils.utils.list_files(directory, recursive, walk_error)
    return sorted({f.removesuffix(suffix) for f in files})

def check_one(filename: str) -> str:
    """Check a single file.

    Returns:
        str: 'passed', 'failed' or 'missing'
    """
    sum_filename = f"{filename}.{CHECKSUM_SUFFIX}"
    missing = [f for f in [filename, sum_filename] if not os.path.isfile(f)]
    if missing:
        logger.error(f"File not found: {', '.join(missing)}")
        return 'missing'

    try:
        if general_utils.hashes.check_hash_single(filename, CHECKSUM_SUFFIX):
            return 'passed'
    except (OSError, UnicodeError) as exc:
        logger.error(f"Unable to read '{filename}' - {exc}")

    return 'failed'

def hash_check() -> None:
    """Check hashes public CLI interface.

    Exits with status 1 unless every file passes.
    """
    setup_cli_logging()

    args = parse_arguments_check_hashes()
    counts = {'passed': 0, 'failed': 0, 'missing': 0, 'skipped': 0}
    labels = {'passed': 'True', 'failed': 'False', 'missing': 'Missing'}

    def walk_error(exc: OSError) -> None:
        logger.error(f"Unable to read directory - {exc}")
        counts['failed'] += 1

    for name in expand_filenames(args.filename):
        in_directory = os.path.isdir(name)
        if in_directory:
            files = files_to_check(name, args.recursive, walk_error)
        else:
            files = [name]

        for curr_file in files:
            # Links found while scanning may lead outside the directory.
            if in_directory and os.path.islink(curr_file):
                logger.warning(f"Skipping symlink: {curr_file}")
                counts['skipped'] += 1
                continue

            sum_file = f"{curr_file}.{CHECKSUM_SUFFIX}"
            if in_directory and os.path.islink(sum_file):
                # Not read, as errors quote lines from the file.
                logger.error(f"Checksum file is a symlink: {sum_file}")
                result = 'failed'
            else:
                result = check_one(curr_file)
            counts[result] += 1
            logger.info(f"{curr_file:<45} => {labels[result]}")

    logger.info("Summary: " + ", ".join(f"{v} {k}" for k,v in counts.items()))
    if counts['failed'] or counts['missing'] or not counts['passed']:
        sys.exit(1)

# Duplicate finder - Start

def dupfind() -> None:
    """Report files with identical content. Nothing is changed or deleted.

    Exits with status 1 if anything could not be read.
    """
    parser = new_parser('dupfind', 'Report files with identical content.')
    parser.add_argument('path', nargs='*', default=['.'], help="Files or directories")
    parser.add_argument(
        '-r', '--recursive', action='store_true',
        help="Include subdirectories",
    )
    args = parser.parse_args()
    setup_cli_logging()

    errors = []

    def on_error(exc: OSError) -> None:
        logger.error(f"Unable to read - {exc}")
        errors.append(exc)

    groups = general_utils.dupfind.find_duplicates(
        expand_filenames(args.path), args.recursive, on_error
    )
    for digest, files in groups.items():
        print(f"Duplicate hash: {digest}")
        for curr_file in files:
            print(f"  {safe_text(curr_file)}")
        print()
    print(f"{len(groups)} set(s) of duplicates found")

    if errors:
        sys.exit(1)

# Compress compare - Start

def parse_arguments_compress_compare() -> dict:
    """Parse arguments for compression checks.

    Returns:
        dict: configuration parameters.
    """

    available_algos = general_utils.compression.compression_algos.keys()

    parser = new_parser(
        'compress_compare',
        'Calculate compression values for various algorithms for the specified file.',
    )
    parser.add_argument('filename')
    parser.add_argument(
        '-c','--compression',
        choices=list(available_algos),
        default=None,
        help=f"Compression options: {', '.join(available_algos)}. Default: all"
    )
    args = parser.parse_args()

    return {
        'compression': args.compression,
        'filename': args.filename,
    }

def compress_compare() -> None:
    """Check compression algorithms.
    """
    config = parse_arguments_compress_compare()
    setup_cli_logging()

    print(f"Params: {config}")

    if not general_utils.compression.compare_compression(
        config['filename'],
        config['compression'],
    ):
        sys.exit(1)

# Bulk CBZ - Start

def parse_arguments_bulk_cbz() -> argparse.Namespace:
    """Parse arguments for bulk cbz.
    """
    parser = new_parser('bulk_cbz', 'Turn each subdirectory into a CBZ archive.')
    parser.add_argument('path', help="Path to folders to cbz")
    parser.add_argument(
        '-n', '--dry-run', action='store_true',
        help="Show what would be done without changing anything",
    )
    parser.add_argument(
        '-k', '--keep', action='store_true',
        help="Keep the directories after archiving them",
    )
    parser.add_argument(
        '-y', '--yes', action='store_true',
        help="Don't ask before deleting directories",
    )
    return parser.parse_args()

def cbz_skip_reason(directory: str) -> str | None:
    """Why a directory should not be archived, None if it can be.
    """
    # A link to a directory can't be removed with rmtree, leave it alone.
    if os.path.islink(directory):
        return "symlink"

    for entry in sorted(os.listdir(directory)):
        path = os.path.join(directory, entry)
        if os.path.isdir(path):
            return f"contains a sub directory: {entry}"

        # Following a link would archive a file from elsewhere, reading a named
        # pipe would block forever.
        if os.path.islink(path) or not os.path.isfile(path):
            return f"not a regular file: {entry}"

        extension = os.path.splitext(entry)[1].lstrip('.').lower()
        if extension not in CBZ_EXTENSIONS:
            return f"unwanted file type: {entry}"

    if os.path.lexists(f"{directory}.cbz"):
        return f"'{os.path.basename(directory)}.cbz' already exists"

    return None

def confirm(question: str) -> bool:
    """Ask a yes / no question, anything but yes is a no.
    """
    try:
        answer = input(f"{question} [y/N] ")
    except EOFError:
        print("\nNo answer, use --yes to run without asking")
        return False

    return answer.strip().lower() in ['y', 'yes']

def archive_directory(full_path: str, keep: bool) -> None:
    """Archive a single directory to <directory>.cbz and remove it.
    """
    before = general_utils.archive.snapshot(full_path)
    general_utils.archive.zipdir(full_path, file_ext='cbz')
    general_utils.archive.verify_zip(f"{full_path}.cbz", full_path)
    if not keep:
        general_utils.archive.remove_archived(full_path, before)

def bulk_cbz() -> None:
    '''Bulk CBZ directories.

    Exits with status 1 if any directory could not be archived, or the deletion
    was not confirmed.
    '''
    args = parse_arguments_bulk_cbz()
    failed = False
    base_path = os.path.abspath(args.path)

    def report_error(sub_dir: str, exc: Exception) -> None:
        nonlocal failed
        print(safe_text(f"Error with dir '{sub_dir}': {exc}"))
        failed = True

    def skip_reason(sub_dir: str) -> str | None:
        reason = cbz_skip_reason(os.path.join(base_path, sub_dir))
        if reason:
            print(safe_text(f"Skipping dir: '{sub_dir}' ({reason})"))
        return reason

    # Find everything to be done first, so that it can be confirmed.
    to_archive = []
    for sub_dir in general_utils.utils.get_immediate_subdirectories(args.path):
        try:
            if not skip_reason(sub_dir):
                to_archive.append(sub_dir)
        except OSError as exc:
            report_error(sub_dir, exc)

    if args.dry_run:
        action = "keep" if args.keep else "delete"
        for sub_dir in to_archive:
            print(safe_text(
                f"Would create '{sub_dir}.cbz' and {action} '{sub_dir}'"
            ))
        to_archive = []
    elif to_archive and not args.keep and not args.yes:
        print(safe_text(f"Will archive and then DELETE, under '{base_path}':"))
        for sub_dir in to_archive:
            print(safe_text(f"  {sub_dir}"))
        if not confirm(f"Continue with {len(to_archive)} directories?"):
            print("Nothing changed")
            sys.exit(1)

    for sub_dir in to_archive:
        try:
            # Checked again as things may have changed while waiting.
            if skip_reason(sub_dir):
                continue
            archive_directory(os.path.join(base_path, sub_dir), args.keep)
            print(safe_text(f"Dir: '{sub_dir}' Done"))
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            report_error(sub_dir, exc)

    if failed:
        sys.exit(1)
