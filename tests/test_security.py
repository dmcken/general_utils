'''Tests for handling hostile files and filenames'''

import hashlib
import logging
import os
import shutil
import sys

import pytest

from general_utils import cli, compression, hashes


def run(monkeypatch, command, *args):
    monkeypatch.setattr(sys, 'argv', [command, *map(str, args)])
    try:
        getattr(cli, command)()
    except SystemExit as exc:
        return exc.code
    return 0


@pytest.mark.parametrize('kind', ['symlink', 'fifo'])
def test_bulk_cbz_skips_special_files(tmp_path, monkeypatch, kind):
    (tmp_path / 'private').write_text('secret')
    issue = tmp_path / 'library' / 'issue'
    issue.mkdir(parents=True)
    if kind == 'symlink':
        (issue / '001.jpg').symlink_to(tmp_path / 'private')
    else:
        os.mkfifo(issue / '001.jpg')

    assert run(monkeypatch, 'bulk_cbz', tmp_path / 'library') == 0
    assert issue.exists()
    assert not (tmp_path / 'library' / 'issue.cbz').exists()


@pytest.mark.parametrize('force', [[], ['--force']])
@pytest.mark.parametrize('target_exists', [True, False])
@pytest.mark.parametrize('directory_mode', [True, False])
def test_sum_symlink_not_followed(tmp_path, monkeypatch, force, target_exists,
                                  directory_mode):
    target = tmp_path / 'target'
    if target_exists:
        target.write_text('precious')
    data = tmp_path / 'data'
    data.mkdir()
    (data / 'a').write_text('x')
    (data / 'a.sum').symlink_to(target)

    path = data if directory_mode else data / 'a'
    assert run(monkeypatch, 'hash_create', *force, path) == 1
    assert target.exists() == target_exists
    if target_exists:
        assert target.read_text() == 'precious'
    assert sorted(p.name for p in data.iterdir()) == ['a', 'a.sum']


@pytest.mark.parametrize('extra', [
    'SHA256X : 00',
    'SHA-512 garbage',
    'MD5 : 00000000000000000000000000000000',
])
def test_unusable_line_fails(tmp_path, extra):
    source = tmp_path / 'a'
    source.write_bytes(b'data')
    md5 = hashlib.md5(b'data').hexdigest()
    (tmp_path / 'a.sum').write_text(f'{extra}\nMD5 : {md5}\n')

    assert not hashes.check_hash_single(str(source))


def test_weak_hash_warns(tmp_path, caplog):
    source = tmp_path / 'a'
    source.write_bytes(b'data')
    (tmp_path / 'a.sum').write_text(f'MD5 : {hashlib.md5(b"data").hexdigest()}\n')

    assert hashes.check_hash_single(str(source))
    assert 'Only weak hashes' in caplog.text


def test_fifo_does_not_block_hash_create(tmp_path, monkeypatch):
    os.mkfifo(tmp_path / 'pipe')

    assert run(monkeypatch, 'hash_create', tmp_path) == 0
    assert run(monkeypatch, 'hash_create', tmp_path / 'pipe') == 1
    assert not (tmp_path / 'pipe.sum').exists()


def test_log_messages_escaped():
    record = logging.makeLogRecord({'msg': 'a\nb\x1b[31m\udcff é'})

    assert cli.SafeFormatter('%(message)s').format(record) == 'a\\nb\\x1b[31m\\udcff é'


def test_dupfind_escapes_names(tmp_path, monkeypatch, capsys):
    for name in ['a\nfake', 'b\x1b', os.fsdecode(b'c\xff')]:
        (tmp_path / name).write_text('same')

    assert run(monkeypatch, 'dupfind', tmp_path) == 0
    out = capsys.readouterr().out
    assert 'a\\nfake' in out
    assert 'b\\x1b' in out
    assert 'c\\udcff' in out


@pytest.mark.parametrize('algo', list(compression.compression_algos))
@pytest.mark.parametrize('name', ['-h', '@list', 'da?a'])
def test_compression_odd_names(tmp_path, monkeypatch, capsys, algo, name):
    if shutil.which(algo) is None:
        pytest.skip(f'{algo} is not installed')

    monkeypatch.chdir(tmp_path)
    (tmp_path / name).write_bytes(b'a' * 100_000)
    # Would be picked up if the name were read as a list file or a wildcard.
    (tmp_path / 'list').write_text('data')
    (tmp_path / 'data').write_bytes(os.urandom(100_000))

    compression.compare_compression(name, algo)

    rows = [r for r in capsys.readouterr().out.splitlines() if r.startswith('|')]
    assert rows
    # Only the highly compressible file was compressed.
    assert all(int(r.split('|')[3].replace(',', '')) < 2000 for r in rows)


@pytest.fixture
def linked(tmp_path):
    '''A directory with links to a file outside it, and a broken link.'''
    outside = tmp_path / 'outside'
    outside.write_text('secret')
    data = tmp_path / 'data'
    data.mkdir()
    (data / 'real').write_text('x')
    (data / 'link').symlink_to(outside)
    (data / 'broken').symlink_to(tmp_path / 'nowhere')
    return data


def test_directory_create_skips_symlinks(linked, monkeypatch):
    assert run(monkeypatch, 'hash_create', '-r', linked) == 0
    assert sorted(p.name for p in linked.glob('*.sum')) == ['real.sum']


def test_directory_check_skips_symlinks(linked, monkeypatch, caplog):
    assert run(monkeypatch, 'hash_create', linked) == 0

    with caplog.at_level(logging.INFO):
        assert run(monkeypatch, 'hash_check', '-r', linked) == 0
    assert '1 passed, 0 failed, 0 missing, 2 skipped' in caplog.text


def test_directory_check_does_not_read_linked_sum(linked, monkeypatch, caplog):
    (linked / 'real.sum').symlink_to(linked.parent / 'outside')

    assert run(monkeypatch, 'hash_check', linked) == 1
    assert 'secret' not in caplog.text


def test_only_symlinks_is_not_a_pass(linked, monkeypatch):
    (linked / 'real').unlink()

    assert run(monkeypatch, 'hash_check', linked) == 1


def test_named_symlink_is_followed(linked, monkeypatch):
    assert run(monkeypatch, 'hash_create', linked / 'link') == 0
    assert run(monkeypatch, 'hash_check', linked / 'link') == 0
