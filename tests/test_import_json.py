"""Tes pembaca berkas (core/import_json.py)."""

from pathlib import Path

from eptify.core import import_json
from eptify.core.import_json import import_json_file, parse_json_text


def test_berkas_valid_dapat_diimpor():
    path = Path(__file__).parent / "fixtures" / "set_valid.json"
    result = import_json_file(path)
    assert result.is_valid
    assert result.document is not None
    assert result.errors == []


def test_key_ganda_dilaporkan():
    result = parse_json_text('{"a": "A", "a": "B"}')
    assert not result.is_valid
    assert any("Key ganda 'a'" in error for error in result.errors)


def test_json_rusak_menyebut_lokasi():
    result = parse_json_text('{"x":')
    assert not result.is_valid
    assert "line 1" in result.errors[0]


def test_berkas_terlalu_besar_ditolak(tmp_path, monkeypatch):
    monkeypatch.setattr(import_json, "MAX_JSON_BYTES", 10)
    path = tmp_path / "besar.json"
    path.write_text('{"title": "terlalu besar"}', encoding="utf-8")

    result = import_json_file(path)

    assert not result.is_valid
    assert "melebihi batas maksimal" in result.errors[0]
