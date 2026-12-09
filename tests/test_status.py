"""Tes logika status soal dan panel navigasi (core/status.py)."""

from eptify.core.status import build_status


def test_build_status_menghitung_jawaban_dan_penanda():
    status = build_status(
        ["q1", "q2", "q3", "q4"],
        answered={"q1": "A", "q3": "B"},
        flagged={"q2", "q3"},
    )

    assert status.states == {
        "q1": "answered",
        "q2": "flagged",
        "q3": "flagged",
        "q4": "unanswered",
    }
    assert status.answered_count == 2
    assert status.unanswered_count == 2
    assert status.flagged_count == 2
    assert status.total_count == 4


def test_build_status_menampilkan_ketepatan_dalam_mode_latihan():
    status = build_status(
        ["q1", "q2", "q3", "q4"],
        answered={"q1": "A", "q2": "C"},
        flagged={"q3"},
        correct_answers={"q1": "A", "q2": "B"},
        practice_mode=True,
    )

    assert status.states == {
        "q1": "correct",
        "q2": "incorrect",
        "q3": "flagged",
        "q4": "unanswered",
    }


def test_build_status_untuk_daftar_kosong():
    status = build_status([], answered={}, flagged=set())

    assert status.states == {}
    assert status.total_count == 0
    assert status.answered_count == 0
    assert status.unanswered_count == 0
    assert status.flagged_count == 0
