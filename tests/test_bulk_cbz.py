'''Tests for bulk_cbz and zipdir'''

import sys
import zipfile

import pytest

from general_utils import archive, cli


def run(monkeypatch, path):
    monkeypatch.setattr(sys, 'argv', ['bulk_cbz', '--yes', str(path)])
    cli.bulk_cbz()


def make(root, name, *files):
    directory = root / name
    directory.mkdir(parents=True)
    for file in files:
        (directory / file).write_text(file)
    return directory


def test_archives_under_path_not_cwd(tmp_path, monkeypatch):
    library, cwd = tmp_path / 'library', tmp_path / 'cwd'
    issue = make(library, 'issue', '001.jpg')
    decoy = make(cwd, 'issue', 'other.jpg')
    monkeypatch.chdir(cwd)

    run(monkeypatch, library)

    with zipfile.ZipFile(library / 'issue.cbz') as cbz:
        assert cbz.namelist() == ['issue/001.jpg']
    assert not issue.exists()
    assert (decoy / 'other.jpg').exists()
    assert not (cwd / 'issue.cbz').exists()


@pytest.mark.parametrize('name', ['README', 'notes.doc', '.hidden'])
def test_skips_unwanted_files(tmp_path, monkeypatch, name):
    issue = make(tmp_path, 'issue', name)

    run(monkeypatch, tmp_path)

    assert issue.exists()
    assert not (tmp_path / 'issue.cbz').exists()


def test_keeps_existing_cbz(tmp_path, monkeypatch):
    issue = make(tmp_path, 'issue', '001.jpg')
    (tmp_path / 'issue.cbz').write_text('original')

    run(monkeypatch, tmp_path)

    assert (tmp_path / 'issue.cbz').read_text() == 'original'
    assert issue.exists()


def test_skips_symlinked_directory(tmp_path, monkeypatch):
    target = make(tmp_path / 'elsewhere', 'issue', '001.jpg')
    library = tmp_path / 'library'
    library.mkdir()
    (library / 'link').symlink_to(target)

    run(monkeypatch, library)

    assert (target / '001.jpg').exists()
    assert not (library / 'link.cbz').exists()


def test_failed_zip_leaves_no_partial_file(tmp_path, monkeypatch):
    issue = make(tmp_path, 'issue', '001.jpg')

    def fail(*_args, **_kwargs):
        raise OSError('disk full')

    monkeypatch.setattr(zipfile.ZipFile, 'write', fail)
    with pytest.raises(OSError, match='disk full'):
        archive.zipdir(str(issue))

    assert not (tmp_path / 'issue.zip').exists()
