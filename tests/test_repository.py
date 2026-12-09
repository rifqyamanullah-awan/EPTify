"""Tes lapisan penyimpanan SQLite (storage/db.py dan storage/repository.py)."""

from pathlib import Path

import pytest

from eptify.core.schemas.question_set import QuestionSetDocument
from eptify.storage.db import connect_db
from eptify.storage.repository import Repository

FIXTURE = Path(__file__).parent / "fixtures" / "set_valid.json"


@pytest.fixture
def db_file(tmp_path):
    return tmp_path / "test_eptify.db"


@pytest.fixture
def sample_json():
    return FIXTURE.read_text(encoding="utf-8")


def test_simpan_daftar_dan_ambil_set(db_file, sample_json):
    repository = Repository(db_path=db_file)
    document = QuestionSetDocument.model_validate_json(sample_json)
    set_id = repository.save_question_set(document, set_id="set-1")

    daftar = repository.list_question_sets()
    assert len(daftar) == 1
    assert daftar[0]["id"] == set_id
    assert daftar[0]["title"] == document.title
    assert daftar[0]["total_questions"] == 10
    assert daftar[0]["counts"] == {
        "structure_written_expression": 2,
        "reading": 2,
        "listening": 6,
    }

    detail = repository.get_question_set(set_id)
    assert detail is not None
    metadata, saved_document = detail
    assert metadata["id"] == set_id
    assert saved_document.title == document.title


def test_jawaban_penanda_dan_penyelesaian_percobaan(db_file, sample_json):
    repository = Repository(db_path=db_file)
    document = QuestionSetDocument.model_validate_json(sample_json)
    set_id = repository.save_question_set(document)
    attempt_id = repository.create_attempt(set_id, "practice")

    repository.save_answer(attempt_id, "s1", "A")
    repository.save_answer(attempt_id, "s1", "D", is_correct=True)
    repository.set_flag(attempt_id, "s1", True)
    repository.set_flag(attempt_id, "w1", True)
    repository.set_flag(attempt_id, "s1", False)
    assert repository.list_flags(attempt_id) == {"w1"}

    repository.complete_attempt(attempt_id, score_correct=1, score_total=10)

    connection = connect_db(db_file)
    try:
        answer = connection.execute(
            "SELECT answer, is_correct FROM attempt_answers WHERE attempt_id = ? AND question_id = ?",
            (attempt_id, "s1"),
        ).fetchone()
        attempt = connection.execute(
            "SELECT score_correct, score_total, status, finished_at FROM attempts WHERE id = ?",
            (attempt_id,),
        ).fetchone()
    finally:
        connection.close()
    assert tuple(answer) == ("D", 1)
    assert tuple(attempt[:3]) == (1, 10, "completed")
    assert attempt["finished_at"] is not None


def test_hapus_set_menghapus_percobaan_dan_audio(tmp_path, sample_json):
    db_file = tmp_path / "test_eptify.db"
    audio_root = tmp_path / "audio"
    repository = Repository(db_path=db_file, audio_root=audio_root)
    document = QuestionSetDocument.model_validate_json(sample_json)
    set_id = repository.save_question_set(document, set_id="set-1")
    attempt_id = repository.create_attempt(set_id, "practice")
    repository.save_answer(attempt_id, "s1", "D")
    audio_dir = audio_root / set_id
    audio_dir.mkdir(parents=True)

    repository.delete_question_set(set_id)

    assert repository.list_question_sets() == []
    assert repository.get_question_set(set_id) is None
    assert not audio_dir.exists()

    connection = connect_db(db_file)
    try:
        remaining_attempts = connection.execute(
            "SELECT COUNT(*) FROM attempts WHERE id = ?", (attempt_id,)
        ).fetchone()[0]
        remaining_answers = connection.execute(
            "SELECT COUNT(*) FROM attempt_answers WHERE attempt_id = ?",
            (attempt_id,),
        ).fetchone()[0]
    finally:
        connection.close()
    assert remaining_attempts == 0
    assert remaining_answers == 0
