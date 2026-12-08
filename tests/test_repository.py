"""Tes lapisan penyimpanan SQLite (storage/db.py dan storage/repository.py)."""

from pathlib import Path

import pytest

from eptify.storage.repository import (
    create_attempt,
    delete_question_set,
    finish_attempt,
    get_question_set,
    list_highlights,
    list_question_sets,
    load_answers,
    load_flags,
    replace_highlights,
    save_answer,
    save_question_set,
    set_flag,
)

FIXTURE = Path(__file__).parent / "fixtures" / "set_valid.json"


@pytest.fixture
def db_file(tmp_path):
    return tmp_path / "test_eptify.db"


@pytest.fixture
def sample_json():
    return FIXTURE.read_text(encoding="utf-8")


def test_simpan_daftar_dan_ambil_set(db_file, sample_json):
    set_id = save_question_set(
        title="Mock data",
        origin="open_license",
        document_json=sample_json,
        db_path=db_file,
    )
    daftar = list_question_sets(db_path=db_file)
    assert len(daftar) == 1
    assert daftar[0]["id"] == set_id
    assert daftar[0]["title"] == "Mock data"
    assert daftar[0]["question_count"] == 10

    detail = get_question_set(set_id, db_path=db_file)
    assert detail["id"] == set_id
    assert detail["document"]["title"] == "Mock data"


def test_jawaban_tanda_dan_sorotan(db_file, sample_json):
    set_id = save_question_set("Mock", "own", sample_json, db_path=db_file)
    attempt_id = create_attempt(set_id, "practice", db_path=db_file)

    # Simpan dan timpa jawaban
    save_answer(attempt_id, "s1", "A", db_path=db_file)
    save_answer(attempt_id, "s1", "D", db_path=db_file)
    assert load_answers(attempt_id, db_path=db_file) == {"s1": "D"}

    # Tambah dan hapus tanda soal
    set_flag(attempt_id, "s1", True, db_path=db_file)
    set_flag(attempt_id, "w1", True, db_path=db_file)
    set_flag(attempt_id, "s1", False, db_path=db_file)
    assert load_flags(attempt_id, db_path=db_file) == {"w1"}

    # Simpan dan ganti sorotan Reading
    replace_highlights(attempt_id, "p1", [(1, 0, 10), (3, 5, 15)], db_path=db_file)
    replace_highlights(attempt_id, "p1", [(2, 4, 12)], db_path=db_file)
    assert list_highlights(attempt_id, "p1", db_path=db_file) == [(2, 4, 12)]

    finish_attempt(attempt_id, db_path=db_file)


def test_hapus_set_menghapus_percobaan_cascade(db_file, sample_json):
    set_id = save_question_set("Mock", "own", sample_json, db_path=db_file)
    attempt_id = create_attempt(set_id, "practice", db_path=db_file)
    save_answer(attempt_id, "s1", "D", db_path=db_file)

    delete_question_set(set_id, db_path=db_file)

    assert list_question_sets(db_path=db_file) == []
    assert load_answers(attempt_id, db_path=db_file) == {}
    with pytest.raises(KeyError):
        get_question_set(set_id, db_path=db_file)
