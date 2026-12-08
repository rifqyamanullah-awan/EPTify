"""Memeriksa semua set contoh di data/samples/ secara otomatis.

Setiap berkas .json di sana harus lolos validasi. Jika ada anggota tim yang
menambah set contoh dengan kesalahan, tes ini gagal dan menunjukkan galatnya.
"""

from pathlib import Path

import pytest

from eptify.core.import_json import import_json_file

SAMPLES = sorted((Path(__file__).parent.parent / "data" / "samples").glob("*.json"))


@pytest.mark.skipif(not SAMPLES, reason="belum ada set contoh di data/samples/")
@pytest.mark.parametrize("path", SAMPLES, ids=lambda p: p.name)
def test_set_contoh_valid(path):
    for hasil in import_json_file(path):
        assert hasil.ok, "\n".join(hasil.errors)
