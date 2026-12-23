'''Tests for compare_compression'''

import shutil

import pytest

from general_utils import compression


@pytest.mark.parametrize('algo', list(compression.compression_algos))
def test_existing_files_untouched(tmp_path, capsys, algo):
    if shutil.which(algo) is None:
        pytest.skip(f'{algo} is not installed')

    source = tmp_path / 'data'
    source.write_bytes(b'abc' * 1000)
    existing = tmp_path / f"data.{compression.compression_algos[algo]['ext']}"
    existing.write_text('keep me')

    compression.compare_compression(str(source), algo)

    assert existing.read_text() == 'keep me'
    assert source.read_bytes() == b'abc' * 1000
    assert sorted(tmp_path.iterdir()) == sorted([source, existing])
    assert f'| {algo} |' in capsys.readouterr().out


@pytest.mark.parametrize('content', [b'', None])
def test_empty_or_missing_file(tmp_path, caplog, content):
    source = tmp_path / 'data'
    if content is not None:
        source.write_bytes(content)

    assert not compression.compare_compression(str(source))
    assert caplog.records


def test_missing_tool(tmp_path, monkeypatch, caplog):
    source = tmp_path / 'data'
    source.write_bytes(b'abc')
    monkeypatch.setattr(compression.shutil, 'which', lambda _cmd: None)

    assert not compression.compare_compression(str(source))
    assert 'xz, it is not installed' in caplog.text
