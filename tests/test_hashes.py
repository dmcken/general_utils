'''Tests for checksum creation and checking'''

import logging

from general_utils import hashes


def make(tmp_path):
    source = tmp_path / 'disk.qcow2'
    source.write_bytes(b'hello')
    result = hashes.calculate_hashes(str(source), ['md5', 'sha256'])
    hashes.create_sum_file(f'{source}.sum', result, 5)
    return source


def test_round_trip_logs_no_errors(tmp_path, caplog):
    source = make(tmp_path)

    assert hashes.check_hash_single(str(source))
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_changed_content_fails(tmp_path):
    source = make(tmp_path)
    source.write_bytes(b'jello')

    assert not hashes.check_hash_single(str(source))


def test_size_mismatch_fails(tmp_path):
    source = make(tmp_path)
    sum_file = tmp_path / 'disk.qcow2.sum'
    sum_file.write_text(sum_file.read_text().replace('SIZE : 5', 'SIZE : 6'))

    assert not hashes.check_hash_single(str(source))


def test_no_hashes_fails(tmp_path):
    source = make(tmp_path)
    (tmp_path / 'disk.qcow2.sum').write_text('SIZE : 5\n')

    assert not hashes.check_hash_single(str(source))
