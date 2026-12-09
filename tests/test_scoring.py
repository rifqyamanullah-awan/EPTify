"""Tes logika penilaian percobaan soal (core/scoring.py)."""

import json
from pathlib import Path

import pytest

from eptify.core.schemas.question_set import QuestionSetDocument
from eptify.core.scoring import extract_all_items, score_attempt

FIXTURE = Path(__file__).parent / "fixtures" / "set_valid.json"


@pytest.fixture
def sample_document() -> QuestionSetDocument:
    raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return QuestionSetDocument.model_validate(raw)


def test_extract_all_items_mengurutkan_bagian_tes(sample_document):
    items = extract_all_items(sample_document)
    assert len(items) == 10
    assert [item["section_type"] for item in items] == [
        "structure_written_expression",
        "structure_written_expression",
        "reading",
        "reading",
        "listening",
        "listening",
        "listening",
        "listening",
        "listening",
        "listening",
    ]


def test_score_attempt_menghitung_benar_salah_dan_tidak_dijawab(sample_document):
    items = extract_all_items(sample_document)
    answers = {entry["id"]: entry["item"].answer for entry in items}
    answers["s1"] = "A"
    answers["w1"] = None

    result = score_attempt(sample_document, answers)

    assert result.total_correct == 8
    assert result.total_questions == 10
    assert result.item_results["s1"] is False
    assert result.item_results["w1"] is False
    assert [
        (section.section_type, section.correct, section.total)
        for section in result.by_section
    ] == [
        ("structure_written_expression", 0, 2),
        ("reading", 2, 2),
        ("listening", 6, 6),
    ]
