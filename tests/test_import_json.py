"""Tes pembaca berkas (core/import_json.py)."""

from pathlib import Path

import pytest

from eptify.core.import_json import LoadError, import_json_file, load_documents


def test_berkas_valid_terbaca():
    path = Path(__file__).parent / "fixtures" / "set_valid.json"
    hasil = import_json_file(path)
    assert len(hasil) == 1 and hasil[0].ok


def test_key_ganda_ditolak(tmp_path):
    berkas = tmp_path / "x.json"
    berkas.write_text('{"a": "A", "a": "B"}', encoding="utf-8")
    with pytest.raises(LoadError, match="lebih dari satu kali"):
        load_documents(berkas)


def test_json_rusak_menyebut_lokasi(tmp_path):
    berkas = tmp_path / "x.json"
    berkas.write_text('{"x":', encoding="utf-8")
    with pytest.raises(LoadError, match="baris 1"):
        load_documents(berkas)


def test_berkas_terlalu_besar_ditolak(tmp_path, monkeypatch):
    monkeypatch.setattr("eptify.core.import_json.MAX_FILE_BYTES", 10)
    berkas = tmp_path / "x.json"
    berkas.write_text("{" + " " * 50 + "}", encoding="utf-8")
    with pytest.raises(LoadError, match="lebih besar"):
        load_documents(berkas)
