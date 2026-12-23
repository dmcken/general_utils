'''Tests for the hash_check command'''

import logging
import sys

import pytest

from general_utils import cli, hashes


def make(path):
    path.write_bytes(b'hello')
    result = hashes.calculate_hashes(str(path), ['sha256'])
    hashes.create_sum_file(f'{path}.sum', result, 5)


def run(monkeypatch, caplog, *args):
    monkeypatch.setattr(sys, 'argv', ['hash_check', *args])
    caplog.set_level(logging.INFO)
    try:
        cli.hash_check()
    except SystemExit as exc:
        if exc.code == 2:
            raise
    return [
        tuple(part.strip() for part in r.getMessage().split('=>'))
        for r in caplog.records if '=>' in r.getMessage()
    ]


@pytest.fixture(autouse=True)
def files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in ['a.iso', 'b.iso', 'c.qcow2', 'd [1].iso']:
        make(tmp_path / name)


@pytest.mark.parametrize(('args', 'expected'), [
    (['a.iso', 'c.qcow2'], ['a.iso', 'c.qcow2']),
    (['[ab].iso'], ['a.iso', 'b.iso']),
    (['d [1].iso'], ['d [1].iso']),
])
def test_selects_files(monkeypatch, caplog, args, expected):
    results = run(monkeypatch, caplog, *args)

    assert sorted(results) == [(name, 'True') for name in expected]


def test_filename_is_required(monkeypatch, caplog):
    with pytest.raises(SystemExit) as exc:
        run(monkeypatch, caplog)

    assert exc.value.code == 2


def test_missing_file_does_not_stop_the_rest(tmp_path, monkeypatch, caplog):
    (tmp_path / 'a.iso').unlink()

    results = run(monkeypatch, caplog, 'a.iso', 'b.iso')

    assert results == [('a.iso', 'Missing'), ('b.iso', 'True')]
