"""Tes mesin keadaan mode simulasi (core/simulation.py)."""

import json
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from eptify.core.schemas.question_set import QuestionSet
from eptify.core.simulation import (
    SIMULATION_ORDER,
    advance,
    can_show_feedback,
    can_simulate,
    is_expired,
    plan_simulation,
    remaining_seconds,
    simulation_problems,
    start_simulation,
    time_limit_seconds,
)

FIXTURE = Path(__file__).parent / "fixtures" / "set_valid.json"


def _make_full_simulation_dict() -> dict:
    """Membangun dokumen JSON valid dengan jumlah soal simulasi pas (40, 50, 50)."""
    base = json.loads(FIXTURE.read_text(encoding="utf-8"))

    # 1. Structure & Written Expression: 40 soal
    swe_items = []
    for idx in range(1, 41):
        swe_items.append(
            {
                "id": f"s{idx}",
                "format": "structure",
                "stem": f"Question {idx} ____ in the sentence.",
                "choices": {"A": "is", "B": "are", "C": "was", "D": "were"},
                "answer": "A",
            }
        )

    # 2. Reading: 50 soal pada 1 teks
    reading_items = [
        {
            "id": f"r{idx}",
            "passage_id": "p1",
            "question": f"Reading question {idx}?",
            "choices": {"A": "One", "B": "Two", "C": "Three", "D": "Four"},
            "answer": "B",
        }
        for idx in range(1, 51)
    ]

    # 3. Listening: 50 soal short conversation
    scripts = []
    listening_items = []
    for idx in range(1, 51):
        sid = f"ls{idx}"
        scripts.append(
            {
                "id": sid,
                "audio": f"{sid}_script.mp3",
                "turns": [
                    {"speaker": "woman", "text": "Hello."},
                    {"speaker": "man", "text": "Hi there."},
                ],
            }
        )
        listening_items.append(
            {
                "id": f"l{idx}",
                "script_id": sid,
                "question_audio": f"l{idx}_question.mp3",
                "question": "What did they say?",
                "choices": {
                    "A": "Greeting",
                    "B": "Farewell",
                    "C": "Thanks",
                    "D": "Sorry",
                },
                "answer": "A",
            }
        )

    return {
        "schema_version": "1.0",
        "kind": "question_set",
        "title": "Simulasi Penuh",
        "source": {"origin": "own"},
        "sections": [
            {"type": "structure_written_expression", "items": swe_items},
            {
                "type": "reading",
                "passages": [base["sections"][1]["passages"][0]],
                "items": reading_items,
            },
            {
                "type": "listening",
                "parts": [
                    {
                        "format": "short_conversation",
                        "scripts": scripts,
                        "items": listening_items,
                    }
                ],
            },
        ],
    }


def test_time_limit_seconds():
    assert time_limit_seconds("structure_written_expression") == 1500
    assert time_limit_seconds("reading") == 3300
    assert time_limit_seconds("listening") == 2100
    with pytest.raises(ValueError):
        time_limit_seconds("unknown")


def test_set_kecil_ditolak_untuk_simulasi():
    small_doc = QuestionSet.model_validate(
        json.loads(FIXTURE.read_text(encoding="utf-8"))
    )
    assert can_simulate(small_doc) is False
    problems = simulation_problems(small_doc)
    assert len(problems) == 3
    assert any("Listening" in p and "50 soal" in p for p in problems)
    assert any(
        "Structure dan Written Expression" in p and "40 soal" in p for p in problems
    )
    assert any("Reading" in p and "50 soal" in p for p in problems)

    with pytest.raises(ValueError):
        plan_simulation(small_doc)


def test_alur_simulasi_penuh_dengan_waktu_palsu():
    full_doc = QuestionSet.model_validate(_make_full_simulation_dict())
    assert can_simulate(full_doc) is True
    assert simulation_problems(full_doc) == []

    plan = plan_simulation(full_doc)
    assert tuple(p.section_type for p in plan) == SIMULATION_ORDER

    # Mulai pada t = 100.0 (Bagian 0: Listening, batas 2100 detik)
    state = start_simulation(plan, now=100.0)
    assert state.index == 0
    assert state.finished is False
    assert can_show_feedback(state) is False
    assert remaining_seconds(state, now=100.0) == 2100.0
    assert remaining_seconds(state, now=600.0) == 1600.0
    assert is_expired(state, now=2199.0) is False
    assert is_expired(state, now=2200.0) is True
    assert remaining_seconds(state, now=2500.0) == 0.0  # tidak pernah negatif

    # Pindah ke bagian 1: Structure & WE (batas 1500 detik) pada t = 2200.0
    state = advance(state, now=2200.0)
    assert state.index == 1
    assert state.finished is False
    assert can_show_feedback(state) is False
    assert remaining_seconds(state, now=2200.0) == 1500.0

    # Pindah ke bagian 2: Reading (batas 3300 detik) pada t = 3000.0
    state = advance(state, now=3000.0)
    assert state.index == 2
    assert state.finished is False
    assert can_show_feedback(state) is False
    assert remaining_seconds(state, now=3000.0) == 3300.0

    # Selesai simulasi pada t = 5000.0
    state = advance(state, now=5000.0)
    assert state.finished is True
    assert can_show_feedback(state) is True
    assert remaining_seconds(state, now=5000.0) == 0.0
    assert is_expired(state, now=5000.0) is True

    # Memanggil advance lagi saat sudah selesai tidak mengubah keadaan
    assert advance(state, now=6000.0) == state

    # Pastikan objek SimulationState bersifat immutable
    with pytest.raises(FrozenInstanceError):
        state.finished = False  # type: ignore[misc]
