"""Tes aturan validasi set soal (core/validation.py).

Pola setiap tes:
  1. Ambil set yang valid (fixture `data`).
  2. Rusak SATU hal saja.
  3. Pastikan validasi menolaknya dan pesan galatnya menyebut lokasi yang benar.

Jalankan dari folder akar proyek:  python -m pytest
"""

import json
from pathlib import Path

import pytest

from eptify.core.validation import validate_document

FIXTURE = Path(__file__).parent / "fixtures" / "set_valid.json"


@pytest.fixture
def data():
    """Set valid yang baru dibaca; tiap tes mendapat salinan sendiri."""
    with open(FIXTURE, encoding="utf-8") as f:
        return json.load(f)


def bagian(data, tipe):
    """Ambil satu bagian (section) menurut type-nya."""
    return next(s for s in data["sections"] if s["type"] == tipe)


def semua_galat(hasil):
    return "\n".join(hasil.errors)


# --- Kasus yang harus lolos ---------------------------------------------------


def test_set_valid_lolos(data):
    hasil = validate_document(data)
    assert hasil.ok
    assert hasil.errors == []
    assert hasil.document is not None


def test_draf_tanpa_kunci_jawaban_lolos_jika_tidak_final(data):
    del bagian(data, "structure_written_expression")["items"][0]["answer"]
    assert validate_document(data, final=False).ok


# --- Bentuk dokumen -----------------------------------------------------------


def test_dokumen_bukan_objek_ditolak():
    hasil = validate_document([1, 2])
    assert not hasil.ok
    assert "objek JSON" in hasil.errors[0]


def test_key_tidak_dikenal_ditolak(data):
    data["sections"][0]["items"][0]["foo"] = 1
    hasil = validate_document(data)
    assert not hasil.ok
    assert 'key "foo" tidak dikenal' in semua_galat(hasil)


def test_versi_skema_salah_ditolak(data):
    data["schema_version"] = "2.0"
    assert "schema_version" in semua_galat(validate_document(data))


def test_format_soal_tidak_ada_ditolak(data):
    del data["sections"][0]["items"][0]["format"]
    assert 'key "format" wajib diisi' in semua_galat(validate_document(data))


def test_jawaban_di_luar_a_sampai_d_ditolak(data):
    data["sections"][0]["items"][0]["answer"] = "E"
    hasil = validate_document(data)
    assert "sections[0].items[0].answer" in semua_galat(hasil)


def test_url_sumber_harus_http(data):
    data["source"]["url"] = "javascript:alert(1)"
    assert "http" in semua_galat(validate_document(data))


# --- Written Expression -------------------------------------------------------


def test_segmen_berkunci_tidak_boleh_berspasi_di_tepi(data):
    we = bagian(data, "structure_written_expression")["items"][1]
    we["segments"][1] = {"text": " sound ", "key": "A"}
    assert "tidak boleh diawali atau diakhiri spasi" in semua_galat(
        validate_document(data)
    )


# --- Keamanan nama berkas audio -----------------------------------------------


@pytest.mark.parametrize(
    "nama",
    ["../../etc/passwd", "sub/ls1.mp3", "LS1.mp3", "ls1.wav", "ls 1.mp3", ""],
)
def test_nama_audio_berbahaya_ditolak(data, nama):
    bagian(data, "listening")["parts"][0]["scripts"][0]["audio"] = nama
    assert not validate_document(data).ok


# --- Aturan Listening ---------------------------------------------------------


def test_percakapan_pendek_harus_dua_giliran(data):
    script = bagian(data, "listening")["parts"][0]["scripts"][0]
    script["turns"] = [{"speaker": "man", "text": "a"}] * 5
    assert "percakapan pendek" in semua_galat(validate_document(data))


def test_talk_harus_satu_pembicara(data):
    script = bagian(data, "listening")["parts"][2]["scripts"][0]
    script["turns"].append({"speaker": "woman", "text": "hi"})
    assert "satu pembicara" in semua_galat(validate_document(data))


def test_naskah_tanpa_soal_ditolak(data):
    bagian(data, "listening")["parts"][0]["scripts"].append(
        {"id": "zz", "audio": "zz.mp3"}
    )
    assert "tidak dipakai soal mana pun" in semua_galat(validate_document(data))


def test_audio_wajib_pada_set_final(data):
    for part in bagian(data, "listening")["parts"]:
        for script in part["scripts"]:
            del script["audio"]
    assert "wajib diisi pada set final" in semua_galat(validate_document(data))


# --- ID ----------------------------------------------------------------------


def test_id_kembar_antar_bagian_ditolak(data):
    # ID naskah dipakai ulang sebagai ID soal Structure
    data["sections"][0]["items"][0]["id"] = "ls1"
    assert "sudah dipakai" in semua_galat(validate_document(data))


def test_soal_merujuk_naskah_yang_tidak_ada(data):
    bagian(data, "listening")["parts"][0]["items"][0]["script_id"] = "tidak_ada"
    assert "tidak ditemukan" in semua_galat(validate_document(data))


# --- Peringatan (berkas tetap lolos) ------------------------------------------


def test_pilihan_kembar_hanya_peringatan(data):
    pilihan = data["sections"][0]["items"][0]["choices"]
    pilihan["B"] = pilihan["A"]
    hasil = validate_document(data)
    assert hasil.ok
    assert any("pilihan jawaban yang isinya sama" in w for w in hasil.warnings)


# --- question_audio: boleh kosong hanya pada percakapan pendek -----------------


def test_percakapan_pendek_boleh_tanpa_question_audio(data):
    # Audio naskah sudah memuat pertanyaan, jadi question_audio tidak perlu.
    for item in bagian(data, "listening")["parts"][0]["items"]:
        del item["question_audio"]
    assert validate_document(data).ok


@pytest.mark.parametrize("indeks_part", [1, 2], ids=["long", "talk"])
def test_long_dan_talk_wajib_question_audio_pada_set_final(data, indeks_part):
    item = bagian(data, "listening")["parts"][indeks_part]["items"][0]
    del item["question_audio"]
    hasil = validate_document(data)
    assert not hasil.ok
    assert "question_audio" in semua_galat(hasil)
