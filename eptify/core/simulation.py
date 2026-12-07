from __future__ import annotations

from dataclasses import dataclass, field
from eptify.core.schemas.question_set import QuestionSetDocument

SIMULATION_REQUIREMENTS: dict[str, dict[str, int | str]] = {
    "structure_written_expression": {
        "label": "Structure & Written Expression",
        "required_questions": 40,
        "duration_seconds": 25 * 60,
    },
    "reading": {
        "label": "Reading Comprehension",
        "required_questions": 50,
        "duration_seconds": 55 * 60,
    },
    "listening": {
        "label": "Listening Comprehension",
        "required_questions": 50,
        "duration_seconds": 35 * 60,
    },
}

SIMULATION_SECTION_ORDER: list[str] = [
    "structure_written_expression",
    "reading",
    "listening",
]


@dataclass
class SimulationEligibility:
    eligible: bool
    warnings: list[str] = field(default_factory=list)


def check_simulation_eligibility(doc: QuestionSetDocument) -> SimulationEligibility:
    counts: dict[str, int] = {
        "structure_written_expression": 0,
        "reading": 0,
        "listening": 0,
    }
    for sec in doc.sections:
        if sec.type == "structure_written_expression":
            counts["structure_written_expression"] += len(sec.items)
        elif sec.type == "reading":
            counts["reading"] += len(sec.items)
        elif sec.type == "listening":
            for part in sec.parts:
                counts["listening"] += len(part.items)

    mismatches: list[str] = []
    for sec_type in SIMULATION_SECTION_ORDER:
        req = int(SIMULATION_REQUIREMENTS[sec_type]["required_questions"])
        lbl = str(SIMULATION_REQUIREMENTS[sec_type]["label"])
        actual = counts[sec_type]
        if actual != req:
            mismatches.append(f"{lbl} harus {req} soal (saat ini {actual} soal)")

    if mismatches:
        msg = (
            "Jumlah soal Structure & Written Expression harus 40 soal, "
            "Reading Comprehension harus 50 soal, dan Listening Comprehension harus 50 soal. "
            f"Detail saat ini: {'; '.join(mismatches)}. "
            "Jika tidak sesuai, set ini tidak akan bisa dikerjakan dalam mode simulasi (hanya mode latihan)."
        )
        return SimulationEligibility(eligible=False, warnings=[msg])

    return SimulationEligibility(eligible=True, warnings=[])


class SimulationEngine:
    def __init__(self, section_types: list[str], start_time: float) -> None:
        ordered = [s for s in SIMULATION_SECTION_ORDER if s in section_types]
        if not ordered:
            raise ValueError("Simulasi membutuhkan minimal satu bagian soal yang valid")
        self.sections: list[str] = ordered
        self.current_index: int = 0
        self.section_start_time: float = float(start_time)
        self.finished: bool = False
        self.aborted: bool = False

    @property
    def current_section(self) -> str:
        return self.sections[self.current_index]

    @property
    def current_duration(self) -> int:
        return int(SIMULATION_REQUIREMENTS[self.current_section]["duration_seconds"])

    def remaining_seconds(self, now: float) -> int:
        if self.finished or self.aborted:
            return 0
        elapsed = max(0.0, float(now) - self.section_start_time)
        rem = int(round(self.current_duration - elapsed))
        return max(0, rem)

    def tick(self, now: float) -> bool:
        if self.finished or self.aborted:
            return False
        if self.remaining_seconds(now) <= 0:
            return self.advance_section(now)
        return False

    def advance_section(self, now: float) -> bool:
        if self.finished or self.aborted:
            return False
        if self.current_index + 1 < len(self.sections):
            self.current_index += 1
            self.section_start_time = float(now)
            return True
        self.finished = True
        return True

    def abort(self) -> None:
        self.aborted = True
        self.finished = True
