from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Literal

QuestionState = Literal["correct", "incorrect", "answered", "unanswered", "flagged"]


@dataclass
class StatusSummary:
    states: dict[str, QuestionState]
    answered_count: int
    unanswered_count: int
    flagged_count: int
    total_count: int


def build_status(
    question_ids: Iterable[str],
    answered: dict[str, str | None],
    flagged: set[str] | Iterable[str],
    correct_answers: dict[str, str | None] | None = None,
    practice_mode: bool = False,
) -> StatusSummary:
    flag_set = set(flagged)
    corr_map = correct_answers or {}
    states: dict[str, QuestionState] = {}
    answered_count = 0
    unanswered_count = 0
    flagged_count = 0

    for qid in question_ids:
        user_ans = answered.get(qid)
        is_ans = bool(user_ans)
        is_flag = qid in flag_set

        if is_ans:
            answered_count += 1
        else:
            unanswered_count += 1

        if is_flag:
            flagged_count += 1
            states[qid] = "flagged"
        elif is_ans:
            if practice_mode and qid in corr_map and corr_map[qid] is not None:
                states[qid] = "correct" if user_ans == corr_map[qid] else "incorrect"
            else:
                states[qid] = "answered"
        else:
            states[qid] = "unanswered"

    total_count = answered_count + unanswered_count
    return StatusSummary(
        states=states,
        answered_count=answered_count,
        unanswered_count=unanswered_count,
        flagged_count=flagged_count,
        total_count=total_count,
    )
