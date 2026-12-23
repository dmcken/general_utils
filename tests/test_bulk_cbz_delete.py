'''Tests for confirming and carrying out directory removal'''

import io
import sys
import zipfile

import pytest

from general_utils import archive, cli


def run(monkeypatch, *args, answer=''):
    monkeypatch.setattr(sys, 'argv', ['bulk_cbz', *map(str, args)])
    monkeypatch.setattr(sys, 'stdin', io.StringIO(answer))
    try:
        cli.bulk_cbz()
    except SystemExit as exc:
        return exc.code
    return 0


@pytest.fixture
def library(tmp_path):
    (tmp_path / 'issue').mkdir()
    (tmp_path / 'issue' / '001.jpg').write_text('page')
    return tmp_path


@pytest.mark.parametrize('answer', ['', '\n', 'n\n', 'maybe\n'])
def test_not_confirmed(monkeypatch, library, answer):
    assert run(monkeypatch, library, answer=answer) == 1
    assert (library / 'issue').exists()
    assert not (library / 'issue.cbz').exists()


def test_confirmed(monkeypatch, capsys, library):
    assert run(monkeypatch, library, answer='y\n') == 0
    assert not (library / 'issue').exists()
    assert (library / 'issue.cbz').exists()
    assert 'DELETE' in capsys.readouterr().out


@pytest.mark.parametrize('option', ['--keep', '--dry-run'])
def test_no_question_when_nothing_deleted(monkeypatch, capsys, library, option):
    assert run(monkeypatch, option, library) == 0
    assert 'Continue' not in capsys.readouterr().out


@pytest.mark.parametrize('change', ['add', 'modify'])
def test_change_while_archiving_keeps_directory(monkeypatch, library, change):
    real_verify = archive.verify_zip

    def verify_then_change(*args):
        real_verify(*args)
        name = 'late.jpg' if change == 'add' else '001.jpg'
        (library / 'issue' / name).write_text('new content')

    monkeypatch.setattr(archive, 'verify_zip', verify_then_change)

    assert run(monkeypatch, '--yes', library) == 1
    assert (library / 'issue' / '001.jpg').exists()
    with zipfile.ZipFile(library / 'issue.cbz') as cbz:
        assert cbz.namelist() == ['issue/001.jpg']


def test_unlisted_file_is_never_deleted(monkeypatch, library):
    '''A file appearing after the last check stops the directory removal.'''
    issue = library / 'issue'
    archived = archive.snapshot(str(issue))
    (issue / 'late.jpg').write_text('late')
    monkeypatch.setattr(archive, 'snapshot', lambda _path: archived)

    with pytest.raises(OSError, match='not empty'):
        archive.remove_archived(str(issue), archived)

    assert (issue / 'late.jpg').exists()
