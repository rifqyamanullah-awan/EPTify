"""Tes mesin keadaan mode simulasi (core/simulation.py)."""

import json
from pathlib import Path

import pytest

from eptify.core.schemas.question_set import QuestionSetDocument
from eptify.core.simulation import (
    SimulationEngine,
    check_simulation_eligibility,
)

FIXTURE = Path(__file__).parent / "fixtures" / "set_valid.json"


def test_set_kecil_mendapat_peringatan_simulasi():
    small_doc = QuestionSetDocument.model_validate(
        json.loads(FIXTURE.read_text(encoding="utf-8"))
    )
    eligibility = check_simulation_eligibility(small_doc)

    assert eligibility.eligible is False
    assert len(eligibility.warnings) == 1
    assert "Structure & Written Expression harus 40 soal" in eligibility.warnings[0]
    assert "Reading Comprehension harus 50 soal" in eligibility.warnings[0]
    assert "Listening Comprehension harus 50 soal" in eligibility.warnings[0]


def test_mesin_simulasi_mengurutkan_bagian_dan_mengatur_waktu():
    engine = SimulationEngine(
        ["listening", "reading", "structure_written_expression"],
        start_time=100,
    )

    assert engine.sections == [
        "structure_written_expression",
        "reading",
        "listening",
    ]
    assert engine.current_duration == 1500
    assert engine.remaining_seconds(now=100) == 1500

    assert engine.tick(now=1600) is True
    assert engine.current_section == "reading"
    assert engine.current_duration == 3300
    assert engine.remaining_seconds(now=1600) == 3300

    assert engine.tick(now=4900) is True
    assert engine.current_section == "listening"
    assert engine.current_duration == 2100

    assert engine.tick(now=7000) is True
    assert engine.finished is True
    assert engine.remaining_seconds(now=7000) == 0
    assert engine.tick(now=8000) is False


def test_mesin_simulasi_menolak_bagian_kosong():
    with pytest.raises(ValueError, match="minimal satu bagian"):
        SimulationEngine([], start_time=0)
