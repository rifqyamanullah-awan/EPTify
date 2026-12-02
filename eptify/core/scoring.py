"""Logika penilaian percobaan soal EPTify (tanpa persen maupun skala TOEFL)."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from eptify.core.schemas.question_set import (
    Listening,
    QuestionSet,
    Reading,
    StructureWrittenExpression,
)

SECTION_ORDER = ("listening", "structure_written_expression", "reading")


@dataclass(frozen=True)
class ScoredItem:
    """Representasi ringkas satu butir soal yang siap dinilai."""

    id: str
    section: str
    number: int
    answer: str | None


def flatten_items(document: QuestionSet) -> list[dict[str, Any]]:
    """Menguraikan seluruh butir soal dari QuestionSet menjadi daftar dict terurut."""
    sections_by_type = {section.type: section for section in document.sections}
    ordered_types = [t for t in SECTION_ORDER if t in sections_by_type] + [
        s.type for s in document.sections if s.type not in SECTION_ORDER
    ]

    flattened: list[dict[str, Any]] = []
    for section_type in ordered_types:
        section = sections_by_type[section_type]
        if isinstance(section, (StructureWrittenExpression, Reading)):
            for item in section.items:
                flattened.append(
                    {
                        "id": item.id,
                        "section": section_type,
                        "number": len(flattened) + 1,
                        "answer": item.answer,
                    }
                )
        elif isinstance(section, Listening):
            for part in section.parts:
                for item in part.items:
                    flattened.append(
                        {
                            "id": item.id,
                            "section": section_type,
                            "number": len(flattened) + 1,
                            "answer": item.answer,
                        }
                    )
    return flattened


def is_correct(key: str | None, chosen: str | None) -> bool:
    """Memeriksa apakah jawaban peserta cocok dengan kunci jawaban."""
    if not key or not chosen:
        return False
    return key.strip().upper() == chosen.strip().upper()


def score_attempt(
    questions: QuestionSet | list[dict[str, Any]],
    answers: Mapping[str, str | None],
) -> dict[str, Any]:
    """Menghitung jumlah jawaban benar dan salah per bagian maupun total.

    Soal yang tidak dijawab dihitung salah. ID di `answers` yang tidak
    ditemukan pada daftar soal akan diabaikan.
    """
    items = (
        flatten_items(questions)
        if isinstance(questions, QuestionSet)
        else list(questions)
    )

    by_section: dict[str, dict[str, int]] = {}
    total_correct = 0
    total_incorrect = 0

    for item in items:
        section_name = str(item.get("section", "umum"))
        stats = by_section.setdefault(
            section_name, {"correct": 0, "incorrect": 0, "total": 0}
        )
        stats["total"] += 1

        item_id = str(item.get("id", ""))
        key = item.get("answer")
        chosen = answers.get(item_id)

        if is_correct(key, chosen):
            stats["correct"] += 1
            total_correct += 1
        else:
            stats["incorrect"] += 1
            total_incorrect += 1

    return {
        "total_correct": total_correct,
        "total_incorrect": total_incorrect,
        "total_questions": len(items),
        "by_section": by_section,
    }
