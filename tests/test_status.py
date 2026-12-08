"""Tes logika status soal dan panel navigasi (core/status.py)."""

from dataclasses import FrozenInstanceError

import pytest

from eptify.core.status import (
    ItemStatus,
    build_status,
    first_unanswered,
    summarize,
)


def test_build_status_dan_immutability():
    item_ids = ["s1", "s2", "s3"]
    answered = {"s1"}
    flagged = {"s2", "s3"}

    statuses = build_status(item_ids, answered, flagged)

    assert statuses == [
        ItemStatus(number=1, item_id="s1", answered=True, flagged=False),
        ItemStatus(number=2, item_id="s2", answered=False, flagged=True),
        ItemStatus(number=3, item_id="s3", answered=False, flagged=True),
    ]

    with pytest.raises(FrozenInstanceError):
        statuses[0].answered = False  # type: ignore[misc]


def test_summarize():
    statuses = build_status(
        ["q1", "q2", "q3", "q4"],
        answered={"q1", "q3"},
        flagged={"q2", "q3"},
    )
    assert summarize(statuses) == {
        "total": 4,
        "answered": 2,
        "unanswered": 2,
        "flagged": 2,
    }


def test_summarize_daftar_kosong():
    assert summarize([]) == {
        "total": 0,
        "answered": 0,
        "unanswered": 0,
        "flagged": 0,
    }


def test_first_unanswered():
    statuses = build_status(
        ["q1", "q2", "q3"],
        answered={"q1"},
        flagged=set(),
    )
    hasil = first_unanswered(statuses)
    assert hasil == ItemStatus(number=2, item_id="q2", answered=False, flagged=False)


def test_first_unanswered_semua_terjawab():
    statuses = build_status(
        ["q1", "q2"],
        answered={"q1", "q2"},
        flagged={"q1"},
    )
    assert first_unanswered(statuses) is None
