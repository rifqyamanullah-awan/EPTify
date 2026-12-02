"""Mesin keadaan murni untuk mode simulasi tes EPTify."""

from dataclasses import dataclass

from eptify.core.schemas.question_set import (
    Listening,
    QuestionSet,
    Reading,
    StructureWrittenExpression,
)

SIMULATION_ORDER = ("listening", "structure_written_expression", "reading")

SIMULATION_QUESTION_COUNTS: dict[str, int] = {
    "structure_written_expression": 40,
    "reading": 50,
    "listening": 50,
}

SIMULATION_MINUTES: dict[str, int] = {
    "structure_written_expression": 25,
    "reading": 55,
    "listening": 35,
}

SECTION_LABELS: dict[str, str] = {
    "listening": "Listening",
    "structure_written_expression": "Structure dan Written Expression",
    "reading": "Reading",
}


@dataclass(frozen=True)
class SectionPlan:
    """Rencana satu bagian dalam mode simulasi."""

    section_type: str
    question_count: int
    time_limit_seconds: int


@dataclass(frozen=True)
class SimulationState:
    """Keadaan tak berubah (immutable) dari sesi simulasi yang sedang berjalan."""

    plan: tuple[SectionPlan, ...]
    index: int
    section_started_at: float
    finished: bool


def time_limit_seconds(section_type: str) -> int:
    """Mengembalikan batas waktu dalam detik untuk satu jenis bagian simulasi."""
    if section_type not in SIMULATION_MINUTES:
        raise ValueError(f"Jenis bagian simulasi tidak dikenal: {section_type!r}")
    return SIMULATION_MINUTES[section_type] * 60


def _count_section_questions(document: QuestionSet) -> dict[str, int]:
    """Menghitung jumlah soal aktual pada setiap bagian dokumen."""
    counts: dict[str, int] = {}
    for section in document.sections:
        if isinstance(section, (StructureWrittenExpression, Reading)):
            counts[section.type] = len(section.items)
        elif isinstance(section, Listening):
            counts[section.type] = sum(len(part.items) for part in section.parts)
    return counts


def simulation_problems(document: QuestionSet) -> list[str]:
    """Memeriksa apakah set soal memenuhi syarat jumlah soal untuk mode simulasi.

    Mengembalikan daftar pesan galat berbahasa Indonesia; daftar kosong berarti
    set soal sah dijalankan dalam mode simulasi.
    """
    actual_counts = _count_section_questions(document)
    problems: list[str] = []

    for section_type in SIMULATION_ORDER:
        required = SIMULATION_QUESTION_COUNTS[section_type]
        label = SECTION_LABELS[section_type]
        if section_type not in actual_counts:
            problems.append(
                f"Set tanpa bagian {label} tidak bisa dikerjakan dalam mode simulasi "
                f"(harus {required} soal)."
            )
            continue

        actual = actual_counts[section_type]
        if actual != required:
            problems.append(
                f"Set dengan jumlah soal {actual} pada bagian {label} tidak bisa "
                f"dikerjakan dalam mode simulasi (harus {required} soal)."
            )

    return problems


def can_simulate(document: QuestionSet) -> bool:
    """Mengembalikan True hanya jika seluruh syarat simulasi terpenuhi."""
    return len(simulation_problems(document)) == 0


def plan_simulation(document: QuestionSet) -> tuple[SectionPlan, ...]:
    """Menyusun rencana bagian simulasi berurutan; melempar ValueError jika tidak sah."""
    problems = simulation_problems(document)
    if problems:
        raise ValueError("\n".join(problems))

    return tuple(
        SectionPlan(
            section_type=section_type,
            question_count=SIMULATION_QUESTION_COUNTS[section_type],
            time_limit_seconds=time_limit_seconds(section_type),
        )
        for section_type in SIMULATION_ORDER
    )


def start_simulation(plan: tuple[SectionPlan, ...], now: float) -> SimulationState:
    """Memulai simulasi dari bagian pertama pada waktu `now`."""
    if not plan:
        raise ValueError("Rencana simulasi tidak boleh kosong")
    return SimulationState(
        plan=plan,
        index=0,
        section_started_at=now,
        finished=False,
    )


def remaining_seconds(state: SimulationState, now: float) -> float:
    """Menghitung sisa waktu bagian aktif dalam detik (tidak pernah negatif)."""
    if state.finished:
        return 0.0
    current_plan = state.plan[state.index]
    elapsed = max(0.0, now - state.section_started_at)
    return max(0.0, float(current_plan.time_limit_seconds) - elapsed)


def is_expired(state: SimulationState, now: float) -> bool:
    """Memeriksa apakah waktu untuk bagian aktif saat ini telah habis."""
    if state.finished:
        return True
    return remaining_seconds(state, now) <= 0.0


def advance(state: SimulationState, now: float) -> SimulationState:
    """Berpindah maju ke bagian berikutnya, atau menyelesaikan simulasi di bagian akhir."""
    if state.finished:
        return state

    next_index = state.index + 1
    if next_index >= len(state.plan):
        return SimulationState(
            plan=state.plan,
            index=state.index,
            section_started_at=state.section_started_at,
            finished=True,
        )

    return SimulationState(
        plan=state.plan,
        index=next_index,
        section_started_at=now,
        finished=False,
    )


def can_show_feedback(state: SimulationState) -> bool:
    """Umpan balik dan pembahasan hanya boleh tampil setelah simulasi selesai."""
    return state.finished
