"""Logika status pengerjaan dan penandaan soal untuk panel status."""

from collections.abc import Collection
from dataclasses import dataclass


@dataclass(frozen=True)
class ItemStatus:
    """Status satu butir soal pada panel navigasi."""

    number: int
    item_id: str
    answered: bool
    flagged: bool


def build_status(
    item_ids: list[str],
    answered: Collection[str],
    flagged: Collection[str],
) -> list[ItemStatus]:
    """Membangun daftar ItemStatus berurutan mulai dari nomor 1."""
    answered_set = set(answered)
    flagged_set = set(flagged)
    return [
        ItemStatus(
            number=index,
            item_id=item_id,
            answered=item_id in answered_set,
            flagged=item_id in flagged_set,
        )
        for index, item_id in enumerate(item_ids, start=1)
    ]


def summarize(statuses: list[ItemStatus]) -> dict[str, int]:
    """Menghitung ringkasan jumlah soal total, terjawab, belum, dan bertanda."""
    total = len(statuses)
    answered_count = sum(1 for item in statuses if item.answered)
    flagged_count = sum(1 for item in statuses if item.flagged)
    return {
        "total": total,
        "answered": answered_count,
        "unanswered": total - answered_count,
        "flagged": flagged_count,
    }


def first_unanswered(statuses: list[ItemStatus]) -> ItemStatus | None:
    """Mengembalikan soal pertama yang belum dijawab, atau None jika semua terjawab."""
    for item in statuses:
        if not item.answered:
            return item
    return None
