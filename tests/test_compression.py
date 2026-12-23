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
