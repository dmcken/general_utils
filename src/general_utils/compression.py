'''Compression based utilities'''

# System imports
from __future__ import annotations

import datetime
import itertools
import logging
import os
import shutil
import subprocess
import tempfile

# Local imports
from general_utils.utils import safe_text

# Global definitions
logger = logging.getLogger(__name__)

compression_algos = {
    'bzip2': {
        'ext': 'bz2',
        'extra_args': ['-c'],
        'params': {
            'compression level': [
                '-1',
                '-5',
                '-9',
            ],
        },
    },
    # 'gzip': {},
    'xz': {
        'ext': 'xz',
        'extra_args': ['-c'],
        'params': {
            'compression level': [
                '-1',
                '-5',
                '-9',
            ],
            'extreme mode': [
                '',
                '-e'
            ]
        }
    },
    # https://web.mit.edu/outland/arch/i386_rhel4/build/p7zip-current/DOCS/MANUAL/switches/method.htm
    '7z': {
        'ext': '7z',
        # -spd: don't treat * and ? in the filename as wildcards.
        'extra_args': ['a','-t7z','-spd',],
        'params': {
            'compression type': [
                '-m0=lzma2',
                '-m0=lzma',
                '-m0=PPMd',
            ],
            'compression level': [
                '-mx1',
                '-mx5',
                '-mx9',
            ],
        },
        'output': True,
    },
    'zstd': {
        'ext': 'zst',
        'extra_args': ['-T0','-c'],
        'params': {
            'compression level': [
                '-1',
                '-3',
                '-5',
                '-7',
                '-9',
                '-11',
                '-13',
                '-15',
                '-17',
                '-19'
            ],
        },
    }
}


def compare_compression(filename: str, compression_algo: str | None = None) -> bool:
    """Compare compression algorithms.

    Returns:
        bool: False if anything could not be tested.
    """
    if not os.path.isfile(filename):
        logger.error(f"Not a file: {filename}")
        return False

    orig_size = os.stat(filename).st_size
    if orig_size == 0:
        logger.error(f"File is empty, nothing to compare: {filename}")
        return False

    success = True
    print(safe_text(f"Original file '{filename} => {orig_size:,}"))

    # A full path can't be mistaken for an option (-x) or a list file (@x).
    input_path = os.path.abspath(filename)

    for cmd,data in compression_algos.items():
        if compression_algo is not None and cmd != compression_algo:
            continue

        if shutil.which(cmd) is None:
            logger.error(f"Skipping {cmd}, it is not installed")
            success = False
            continue

        logger.info(f"Testing: {cmd} => {data['params']}")

        permutations = [list(x) for x in itertools.product(*data['params'].values())]
        for curr_param_v in permutations:
            # Clean the parameter list
            cleaned_curr_param_v = list(filter(lambda x: x != '', curr_param_v))

            # Work in a fresh directory (on the same filesystem as the input)
            # so that no existing file can be touched.
            with tempfile.TemporaryDirectory(
                prefix='.compress_compare-',
                dir=os.path.dirname(input_path),
            ) as tmp_dir:
                output_fname = os.path.join(tmp_dir, f"output.{data['ext']}")
                to_stdout = 'output' not in data
                cli = [cmd]
                cli.extend(data['extra_args'])
                if not to_stdout:
                    cli.append(output_fname)
                cli.extend([*cleaned_curr_param_v, input_path ])

                start = datetime.datetime.now()
                if to_stdout:
                    with open(output_fname, 'wb') as out_file:
                        result = subprocess.run(
                            cli, stdout=out_file, stderr=subprocess.PIPE,
                            check=False,
                        )
                else:
                    result = subprocess.run(cli, capture_output=True, check=False)
                end = datetime.datetime.now()

                if result.returncode != 0:
                    logger.error(f"Error encoding: {cli}")
                    logger.error(f"stdout: {result.stdout}")
                    logger.error(f"stderr: {result.stderr}")
                    success = False
                    continue

                curr_stat = os.stat(output_fname).st_size

            percentage = (float(curr_stat) / orig_size) * 100
            print(f"| {cmd} | {' , '.join(cleaned_curr_param_v)} | {curr_stat:,} | {percentage:.4f}% | {end - start} |")

    return success
