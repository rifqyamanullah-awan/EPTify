"""Memeriksa set contoh di data/samples/ terhadap skema aplikasi terkini.

Contoh yang masih memakai kolom lama diuji agar penolakannya tetap jelas.
"""

from pathlib import Path

import pytest

from eptify.core.import_json import import_json_file

SAMPLES = sorted((Path(__file__).parent.parent / "data" / "samples").glob("*.json"))
INVALID_SAMPLE_ERRORS = {
    "structure_written_expression_sample.json": (
        "source.notes: key tidak dikenal tidak diizinkan"
    )
}


@pytest.mark.skipif(not SAMPLES, reason="belum ada set contoh di data/samples/")
@pytest.mark.parametrize("path", SAMPLES, ids=lambda p: p.name)
def test_set_contoh_sesuai_skema_terkini(path):
    result = import_json_file(path)
    expected_error = INVALID_SAMPLE_ERRORS.get(path.name)

    if expected_error is None:
        assert result.is_valid, "\n".join(result.errors)
    else:
        assert result.errors == [expected_error]
