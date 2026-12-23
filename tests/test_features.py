'''Tests for command options, exit codes and dupfind'''

import os
import sys
import zipfile

import pytest

from general_utils import __version__, cli


def run(monkeypatch, command, *args):
    monkeypatch.setattr(sys, 'argv', [command, *map(str, args)])
    try:
        getattr(cli, command)()
    except SystemExit as exc:
        return exc.code
    return 0


@pytest.fixture
def tree(tmp_path):
    (tmp_path / 'sub').mkdir()
    (tmp_path / 'a').write_text('same')
    (tmp_path / 'sub' / 'b').write_text('same')
    (tmp_path / 'c').write_text('diff')
    return tmp_path


@pytest.mark.parametrize(
    'command', ['bulk_cbz', 'compress_compare', 'dupfind', 'hash_check', 'hash_create'],
)
def test_version(monkeypatch, capsys, command):
    assert run(monkeypatch, command, '--version') == 0
    assert capsys.readouterr().out == f'{command} {__version__}\n'


def test_check_exit_codes(monkeypatch, tree):
    assert run(monkeypatch, 'hash_create', tree / 'a') == 0
    assert run(monkeypatch, 'hash_check', tree / 'a') == 0

    (tree / 'a').write_text('SAME')
    assert run(monkeypatch, 'hash_check', tree / 'a') == 1
    assert run(monkeypatch, 'hash_check', tree / 'c') == 1
    assert run(monkeypatch, 'hash_check', tree / '*.nothing') == 1


def test_algorithm_and_force(monkeypatch, tree):
    sum_file = tree / 'a.sum'

    assert run(monkeypatch, 'hash_create', '-a', 'SHA256', tree / 'a') == 0
    assert [line.split()[0] for line in sum_file.read_text().splitlines()] == ['SIZE', 'SHA256']
    assert run(monkeypatch, 'hash_create', tree / 'a') == 1
    assert run(monkeypatch, 'hash_create', '--force', '-a', 'md5', tree / 'a') == 0
    assert 'MD5' in sum_file.read_text()


@pytest.mark.parametrize('name', ['nope', 'shake_128'])
def test_bad_algorithm(monkeypatch, tree, name):
    assert run(monkeypatch, 'hash_create', '-a', name, tree / 'a') == 2


def test_directory_mode(monkeypatch, tree):
    assert run(monkeypatch, 'hash_create', tree) == 0
    assert not (tree / 'sub' / 'b.sum').exists()

    assert run(monkeypatch, 'hash_create', '-r', tree) == 0
    assert (tree / 'sub' / 'b.sum').exists()
    assert not list(tree.rglob('*.sum.sum'))
    assert run(monkeypatch, 'hash_check', '-r', tree) == 0

    (tree / 'sub' / 'b').unlink()
    assert run(monkeypatch, 'hash_check', tree) == 0
    assert run(monkeypatch, 'hash_check', '-r', tree) == 1


def test_dupfind(monkeypatch, capsys, tree):
    os.link(tree / 'c', tree / 'c-hardlink')
    (tree / 'a-symlink').symlink_to(tree / 'a')

    assert run(monkeypatch, 'dupfind', tree) == 0
    assert '0 set(s)' in capsys.readouterr().out

    assert run(monkeypatch, 'dupfind', '-r', tree, tree) == 0
    out = capsys.readouterr().out
    assert f"  {tree / 'a'}\n  {tree / 'sub' / 'b'}\n\n1 set(s)" in out


@pytest.fixture
def library(tmp_path):
    (tmp_path / 'issue').mkdir()
    (tmp_path / 'issue' / '001.jpg').write_text('page')
    return tmp_path


def test_dry_run(monkeypatch, library):
    assert run(monkeypatch, 'bulk_cbz', '--dry-run', library) == 0
    assert (library / 'issue').exists()
    assert not (library / 'issue.cbz').exists()


def test_keep(monkeypatch, library):
    assert run(monkeypatch, 'bulk_cbz', '--keep', library) == 0
    assert (library / 'issue').exists()
    assert (library / 'issue.cbz').exists()


def test_bad_archive_keeps_directory(monkeypatch, library):
    def write_nothing(*_args, **_kwargs):
        pass

    monkeypatch.setattr(zipfile.ZipFile, 'write', write_nothing)

    assert run(monkeypatch, 'bulk_cbz', '--yes', library) == 1
    assert (library / 'issue' / '001.jpg').exists()
    assert not (library / 'issue.cbz').exists()
