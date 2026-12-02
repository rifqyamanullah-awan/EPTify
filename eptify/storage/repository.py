"""Operasi akses data SQLite untuk set soal, percobaan, jawaban, tanda, dan sorotan."""

from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from eptify.core.schemas.question_set import (
    Listening,
    QuestionSet,
    Reading,
    StructureWrittenExpression,
)
from eptify.storage.db import connect, init_db


def _now_iso() -> str:
    """Menghasilkan waktu UTC saat ini dalam format ISO 8601."""
    return datetime.now(UTC).isoformat()


def _count_questions(document: QuestionSet) -> int:
    """Menghitung total butir soal di seluruh bagian dokumen."""
    total = 0
    for section in document.sections:
        if isinstance(section, (StructureWrittenExpression, Reading)):
            total += len(section.items)
        elif isinstance(section, Listening):
            for part in section.parts:
                total += len(part.items)
    return total


@contextmanager
def _session(db_path: Path | str | None = None):
    """Membuka koneksi terinisialisasi dan menutupnya otomatis setelah transaksi selesai."""
    conn = connect(db_path)
    try:
        init_db(conn)
        yield conn
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Manajemen Set Soal (dipakai layar Impor & Perpustakaan)
# ---------------------------------------------------------------------------


def save_question_set(
    title: str,
    origin: str,
    document_json: str,
    *,
    created_at: str | None = None,
    db_path: Path | str | None = None,
) -> int:
    """Memvalidasi JSON set soal lalu menyimpannya ke tabel sets. Mengembalikan set_id."""
    parsed = QuestionSet.model_validate_json(document_json)
    canonical_json = parsed.model_dump_json()
    question_count = _count_questions(parsed)
    timestamp = created_at or _now_iso()

    with _session(db_path) as conn, conn:
        cursor = conn.execute(
            """
            INSERT INTO sets (title, origin, question_count, document_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (title, origin, question_count, canonical_json, timestamp),
        )
        assert cursor.lastrowid is not None
        return int(cursor.lastrowid)


def list_question_sets(db_path: Path | str | None = None) -> list[dict[str, Any]]:
    """Mengambil ringkasan seluruh set soal yang tersimpan, diurutkan dari terbaru."""
    with _session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, title, origin, question_count, created_at
            FROM sets
            ORDER BY id DESC
            """
        ).fetchall()
        return [
            {
                "id": int(row["id"]),
                "title": str(row["title"]),
                "origin": str(row["origin"]),
                "question_count": int(row["question_count"]),
                "created_at": str(row["created_at"]),
            }
            for row in rows
        ]


def get_question_set(
    set_id: int | str, db_path: Path | str | None = None
) -> dict[str, Any]:
    """Mengambil detail lengkap satu set soal beserta dokumen tervalidasi."""
    numeric_id = int(set_id)
    with _session(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, title, origin, question_count, document_json, created_at
            FROM sets
            WHERE id = ?
            """,
            (numeric_id,),
        ).fetchone()
        if row is None:
            raise KeyError(f"Set soal dengan id {numeric_id} tidak ditemukan")

        parsed = QuestionSet.model_validate_json(row["document_json"])
        return {
            "id": int(row["id"]),
            "title": str(row["title"]),
            "origin": str(row["origin"]),
            "question_count": int(row["question_count"]),
            "created_at": str(row["created_at"]),
            "document": parsed.model_dump(),
            "document_json": str(row["document_json"]),
        }


def delete_question_set(set_id: int | str, db_path: Path | str | None = None) -> None:
    """Menghapus set soal beserta seluruh percobaan terkait (ON DELETE CASCADE)."""
    numeric_id = int(set_id)
    with _session(db_path) as conn, conn:
        conn.execute("DELETE FROM sets WHERE id = ?", (numeric_id,))


# ---------------------------------------------------------------------------
# Manajemen Percobaan, Jawaban, Penanda Soal, dan Sorotan Reading
# ---------------------------------------------------------------------------


def create_attempt(
    set_id: int | str,
    mode: str,
    now: str | None = None,
    *,
    db_path: Path | str | None = None,
) -> int:
    """Membuat sesi percobaan baru (practice atau simulation). Mengembalikan attempt_id."""
    if mode not in ("practice", "simulation"):
        raise ValueError("mode harus 'practice' atau 'simulation'")
    timestamp = now or _now_iso()
    with _session(db_path) as conn, conn:
        cursor = conn.execute(
            """
            INSERT INTO attempts (set_id, mode, started_at, finished_at)
            VALUES (?, ?, ?, NULL)
            """,
            (int(set_id), mode, timestamp),
        )
        assert cursor.lastrowid is not None
        return int(cursor.lastrowid)


def finish_attempt(
    attempt_id: int,
    now: str | None = None,
    *,
    db_path: Path | str | None = None,
) -> None:
    """Menandai sesi percobaan telah selesai dengan mencatat waktu selesai."""
    timestamp = now or _now_iso()
    with _session(db_path) as conn, conn:
        conn.execute(
            "UPDATE attempts SET finished_at = ? WHERE id = ?",
            (timestamp, attempt_id),
        )


def save_answer(
    attempt_id: int,
    item_id: str,
    choice: str,
    now: str | None = None,
    *,
    db_path: Path | str | None = None,
) -> None:
    """Menyimpan atau menimpa jawaban peserta pada satu butir soal."""
    if choice not in ("A", "B", "C", "D"):
        raise ValueError("pilihan jawaban harus A, B, C, atau D")
    timestamp = now or _now_iso()
    with _session(db_path) as conn, conn:
        conn.execute(
            """
            INSERT INTO answers (attempt_id, item_id, choice, answered_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(attempt_id, item_id) DO UPDATE SET
                choice = excluded.choice,
                answered_at = excluded.answered_at
            """,
            (attempt_id, item_id, choice, timestamp),
        )


def load_answers(
    attempt_id: int, *, db_path: Path | str | None = None
) -> dict[str, str]:
    """Memuat seluruh pasangan item_id -> pilihan jawaban pada suatu percobaan."""
    with _session(db_path) as conn:
        rows = conn.execute(
            "SELECT item_id, choice FROM answers WHERE attempt_id = ?",
            (attempt_id,),
        ).fetchall()
        return {str(row["item_id"]): str(row["choice"]) for row in rows}


def set_flag(
    attempt_id: int,
    item_id: str,
    flagged: bool,
    *,
    db_path: Path | str | None = None,
) -> None:
    """Menambah atau menghapus tanda ragu-ragu pada satu butir soal."""
    with _session(db_path) as conn, conn:
        if flagged:
            conn.execute(
                """
                INSERT OR IGNORE INTO flags (attempt_id, item_id)
                VALUES (?, ?)
                """,
                (attempt_id, item_id),
            )
        else:
            conn.execute(
                "DELETE FROM flags WHERE attempt_id = ? AND item_id = ?",
                (attempt_id, item_id),
            )


def load_flags(attempt_id: int, *, db_path: Path | str | None = None) -> set[str]:
    """Mengambil himpunan item_id yang ditandai pada suatu percobaan."""
    with _session(db_path) as conn:
        rows = conn.execute(
            "SELECT item_id FROM flags WHERE attempt_id = ?",
            (attempt_id,),
        ).fetchall()
        return {str(row["item_id"]) for row in rows}


def replace_highlights(
    attempt_id: int,
    passage_id: str,
    ranges: list[tuple[int, int, int]],
    *,
    db_path: Path | str | None = None,
) -> None:
    """Mengganti seluruh sorotan (line, start_char, end_char) pada satu teks bacaan."""
    with _session(db_path) as conn, conn:
        conn.execute(
            "DELETE FROM highlights WHERE attempt_id = ? AND passage_id = ?",
            (attempt_id, passage_id),
        )
        conn.executemany(
            """
            INSERT INTO highlights (attempt_id, passage_id, line, start_char, end_char)
            VALUES (?, ?, ?, ?, ?)
            """,
            [(attempt_id, passage_id, line, start, end) for line, start, end in ranges],
        )


def list_highlights(
    attempt_id: int,
    passage_id: str,
    *,
    db_path: Path | str | None = None,
) -> list[tuple[int, int, int]]:
    """Mengambil daftar sorotan (line, start_char, end_char) terurut pada satu teks."""
    with _session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT line, start_char, end_char
            FROM highlights
            WHERE attempt_id = ? AND passage_id = ?
            ORDER BY line ASC, start_char ASC
            """,
            (attempt_id, passage_id),
        ).fetchall()
        return [
            (int(row["line"]), int(row["start_char"]), int(row["end_char"]))
            for row in rows
        ]
