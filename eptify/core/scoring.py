from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from eptify.core.schemas.question_set import QuestionSetDocument


SECTION_LABELS: dict[str, str] = {
    "structure_written_expression": "Structure & Written Expression",
    "reading": "Reading Comprehension",
    "listening": "Listening Comprehension",
}


@dataclass
class SectionScore:
    section_type: str
    label: str
    correct: int
    total: int

    @property
    def percentage(self) -> float:
        return (self.correct / self.total * 100.0) if self.total > 0 else 0.0


@dataclass
class AttemptScore:
    by_section: list[SectionScore] = field(default_factory=list)
    total_correct: int = 0
    total_questions: int = 0
    item_results: dict[str, bool] = field(default_factory=dict)

    @property
    def percentage(self) -> float:
        return (self.total_correct / self.total_questions * 100.0) if self.total_questions > 0 else 0.0


def extract_all_items(doc: QuestionSetDocument) -> list[dict[str, Any]]:
    order = {"structure_written_expression": 0, "reading": 1, "listening": 2}
    sorted_sections = sorted(doc.sections, key=lambda s: order.get(s.type, 99))

    flat: list[dict[str, Any]] = []
    for sec in sorted_sections:
        if sec.type == "structure_written_expression":
            for it in sec.items:
                flat.append(
                    {
                        "id": it.id,
                        "section_type": sec.type,
                        "format": it.format,
                        "item": it,
                        "group_key": f"swe:{it.id}",
                    }
                )
        elif sec.type == "reading":
            passage_map = {p.id: p for p in sec.passages}
            for it in sec.items:
                flat.append(
                    {
                        "id": it.id,
                        "section_type": sec.type,
                        "format": "reading",
                        "item": it,
                        "passage": passage_map[it.passage_id],
                        "group_key": f"reading:{it.id}",
                    }
                )
        elif sec.type == "listening":
            for part in sec.parts:
                script_map = {sc.id: sc for sc in part.scripts}
                seen_scripts: set[str] = set()
                for it in part.items:
                    is_first_for_script = it.script_id not in seen_scripts
                    seen_scripts.add(it.script_id)
                    if part.format in ("long_conversation", "talk"):
                        gkey = f"listening:{part.format}:{it.script_id}"
                    else:
                        gkey = f"listening:short:{it.id}"
                    flat.append(
                        {
                            "id": it.id,
                            "section_type": sec.type,
                            "format": part.format,
                            "item": it,
                            "script": script_map[it.script_id],
                            "play_script_first": is_first_for_script,
                            "group_key": gkey,
                        }
                    )
    return flat


def score_attempt(doc: QuestionSetDocument, answers: dict[str, str | None]) -> AttemptScore:
    flat_items = extract_all_items(doc)
    section_counts: dict[str, list[int]] = {}
    section_order: list[str] = []
    item_results: dict[str, bool] = {}

    total_correct = 0
    total_questions = 0

    for entry in flat_items:
        sec_type = entry["section_type"]
        if sec_type not in section_counts:
            section_counts[sec_type] = [0, 0]
            section_order.append(sec_type)

        item = entry["item"]
        qid = item.id
        user_ans = answers.get(qid)
        is_correct = bool(user_ans is not None and item.answer is not None and user_ans == item.answer)

        item_results[qid] = is_correct
        section_counts[sec_type][1] += 1
        total_questions += 1
        if is_correct:
            section_counts[sec_type][0] += 1
            total_correct += 1

    by_section = [
        SectionScore(
            section_type=st,
            label=SECTION_LABELS.get(st, st),
            correct=section_counts[st][0],
            total=section_counts[st][1],
        )
        for st in section_order
    ]

    return AttemptScore(
        by_section=by_section,
        total_correct=total_correct,
        total_questions=total_questions,
        item_results=item_results,
    )
