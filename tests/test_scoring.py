"""Tes logika penilaian percobaan soal (core/scoring.py)."""

import json
from pathlib import Path

import pytest

from eptify.core.schemas.question_set import QuestionSet
from eptify.core.scoring import flatten_items, is_correct, score_attempt

FIXTURE = Path(__file__).parent / "fixtures" / "set_valid.json"


@pytest.fixture
def sample_document() -> QuestionSet:
    raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return QuestionSet.model_validate(raw)


def test_is_correct():
    assert is_correct("A", "A") is True
    assert is_correct("b", "B") is True
    assert is_correct("A", "C") is False
    assert is_correct("A", None) is False
    assert is_correct("A", "") is False
    assert is_correct(None, "A") is False


def test_flatten_items_mengikuti_urutan_tes(sample_document):
    items = flatten_items(sample_document)
    # Urutan resmi: listening (6 soal), structure_written_expression (2 soal), reading (2 soal)
    assert len(items) == 10
    assert [i["section"] for i in items[:6]] == ["listening"] * 6
    assert [i["section"] for i in items[6:8]] == ["structure_written_expression"] * 2
    assert [i["section"] for i in items[8:]] == ["reading"] * 2
    assert [i["number"] for i in items] == list(range(1, 11))


def test_score_attempt_dengan_list_dict_dan_soal_kosong():
    questions = [
        {"id": "s1", "section": "structure_written_expression", "answer": "D"},
        {"id": "w1", "section": "structure_written_expression", "answer": "C"},
        {"id": "r1", "section": "reading", "answer": "A"},
    ]
    # s1 benar, w1 tidak dijawab (masuk salah), r1 salah, "unknown" diabaikan
    answers = {"s1": "D", "r1": "B", "unknown_id": "A"}

    hasil = score_attempt(questions, answers)

    assert hasil["total_correct"] == 1
    assert hasil["total_incorrect"] == 2
    assert hasil["total_questions"] == 3
    assert "percent" not in hasil
    assert hasil["by_section"]["structure_written_expression"] == {
        "correct": 1,
        "incorrect": 1,
        "total": 2,
    }
    assert hasil["by_section"]["reading"] == {
        "correct": 0,
        "incorrect": 1,
        "total": 1,
    }


def test_score_attempt_dengan_question_set(sample_document):
    # Jawab benar semua soal dari fixture
    items = flatten_items(sample_document)
    answers = {item["id"]: item["answer"] for item in items if item["answer"]}

    hasil = score_attempt(sample_document, answers)
    assert hasil["total_correct"] == 10
    assert hasil["total_incorrect"] == 0
    assert hasil["total_questions"] == 10
