"""Tes pemeriksaan dan penyalinan berkas audio (core/import_audio.py)."""

import json
from pathlib import Path

import pytest

from eptify.core.import_audio import (
    copy_set_audio_files,
    get_required_audio_files,
    has_listening_section,
)
from eptify.core.schemas.question_set import QuestionSetDocument

FIXTURE = Path(__file__).parent / "fixtures" / "set_valid.json"


@pytest.fixture
def sample_document() -> QuestionSetDocument:
    raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return QuestionSetDocument.model_validate(raw)


def test_get_required_audio_files_mempertahankan_urutan_dan_menghindari_duplikat(
    sample_document,
):
    names = get_required_audio_files(sample_document)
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
    assert has_listening_section(sample_document)


def test_copy_set_audio_files_menyalin_semua_audio(tmp_path, sample_document):
    source_dir = tmp_path / "sumber"
    source_dir.mkdir()
    audio_root = tmp_path / "audio"
    target_dir = audio_root / "set-1"

    expected = get_required_audio_files(sample_document)
    for name in expected:
        (source_dir / name).write_bytes(b"ID3-dummy-mp3")

    assert (
        copy_set_audio_files(
            sample_document, source_dir, "set-1", audio_root=audio_root
        )
        == []
    )
    for name in expected:
        assert (target_dir / name).is_file()
        assert (target_dir / name).read_bytes() == b"ID3-dummy-mp3"


def test_copy_set_audio_files_melaporkan_audio_yang_hilang(tmp_path, sample_document):
    source_dir = tmp_path / "sumber"
    source_dir.mkdir()
    audio_root = tmp_path / "audio"
    target_dir = audio_root / "set-99"

    expected = get_required_audio_files(sample_document)
    for name in expected[:-1]:
        (source_dir / name).write_bytes(b"ID3-dummy-mp3")

    errors = copy_set_audio_files(
        sample_document, source_dir, "set-99", audio_root=audio_root
    )

    assert len(errors) == 1
    assert expected[-1] in errors[0]
    assert not target_dir.exists()


def test_dokumen_tanpa_listening_tidak_menyalin_audio(tmp_path, sample_document):
    doc_swe = sample_document.model_copy(
        update={"sections": [sample_document.sections[0]]}
    )
    assert get_required_audio_files(doc_swe) == []
    assert not has_listening_section(doc_swe)
    assert (
        copy_set_audio_files(
            doc_swe, tmp_path, "set-empty", audio_root=tmp_path / "audio"
        )
        == []
    )
    assert not (tmp_path / "audio" / "set-empty").exists()
