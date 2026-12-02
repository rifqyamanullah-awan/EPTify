"""Tes pemeriksaan dan penyalinan berkas audio (core/import_audio.py)."""

import json
from pathlib import Path

import pytest

from eptify.core.import_audio import (
    collect_audio_names,
    copy_audio,
    find_missing_audio,
)
from eptify.core.schemas.question_set import QuestionSet

FIXTURE = Path(__file__).parent / "fixtures" / "set_valid.json"


@pytest.fixture
def sample_document() -> QuestionSet:
    raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return QuestionSet.model_validate(raw)


def test_collect_audio_names_menghindari_duplikat(sample_document):
    names = collect_audio_names(sample_document)
    assert names == [
        "ls1_script.mp3",
        "ls2_script.mp3",
        "l1_question.mp3",
        "l2_question.mp3",
        "ls3_script.mp3",
        "ls4_script.mp3",
        "l3_question.mp3",
        "l4_question.mp3",
        "ls5_script.mp3",
        "ls6_script.mp3",
        "l5_question.mp3",
        "l6_question.mp3",
    ]
    assert len(names) == len(set(names))


def test_find_missing_audio_dan_copy_audio_sukses(tmp_path, sample_document):
    source_dir = tmp_path / "sumber"
    source_dir.mkdir()
    target_dir = tmp_path / "audio" / "1"

    expected = collect_audio_names(sample_document)
    for name in expected:
        (source_dir / name).write_bytes(b"ID3-dummy-mp3")

    assert find_missing_audio(sample_document, source_dir) == []

    copied = copy_audio(sample_document, source_dir, target_dir)
    assert copied == expected
    for name in expected:
        assert (target_dir / name).is_file()
        assert (target_dir / name).read_bytes() == b"ID3-dummy-mp3"


def test_copy_audio_menolak_jika_ada_yang_hilang(tmp_path, sample_document):
    source_dir = tmp_path / "sumber"
    source_dir.mkdir()
    target_dir = tmp_path / "audio" / "99"

    # Buat semua kecuali satu berkas terakhir
    expected = collect_audio_names(sample_document)
    for name in expected[:-1]:
        (source_dir / name).write_bytes(b"ID3-dummy-mp3")

    missing = find_missing_audio(sample_document, source_dir)
    assert missing == [expected[-1]]

    with pytest.raises(FileNotFoundError, match=expected[-1]):
        copy_audio(sample_document, source_dir, target_dir)

    # Folder tujuan tidak boleh dibuat apabila penyalinan ditolak
    assert not target_dir.exists()


def test_dokumen_tanpa_listening_mengembalikan_kosong(tmp_path, sample_document):
    # Ambil bagian Structure & Written Expression saja
    doc_swe = sample_document.model_copy(
        update={"sections": [sample_document.sections[0]]}
    )
    assert collect_audio_names(doc_swe) == []
    assert find_missing_audio(doc_swe, tmp_path) == []
    assert copy_audio(doc_swe, tmp_path, tmp_path / "out") == []
