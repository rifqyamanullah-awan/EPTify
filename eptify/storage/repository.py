from __future__ import annotations

import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from eptify.config import get_audio_root_dir
from eptify.core.schemas.question_set import QuestionSetDocument
from eptify.storage.db import connect_db, init_db


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Repository:
    def __init__(self, db_path: str | Path | None = None, audio_root: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else None
        self.audio_root = audio_root
        init_db(self.db_path)

    def _conn(self):
        return connect_db(self.db_path)

    def save_question_set(
        self,
        doc: QuestionSetDocument,
        set_id: str | None = None,
    ) -> str:
        sid = set_id or str(uuid.uuid4())
        doc_json = doc.model_dump_json()
        conn = self._conn()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO question_sets (id, title, origin, document, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (sid, doc.title, doc.source.origin, doc_json, _now_iso()),
                )
        finally:
            conn.close()
        return sid

    def list_question_sets(self) -> list[dict[str, Any]]:
        conn = self._conn()
        try:
            rows = conn.execute(
                "SELECT id, title, origin, document, created_at FROM question_sets ORDER BY created_at DESC"
            ).fetchall()
            result: list[dict[str, Any]] = []
            for r in rows:
                doc = QuestionSetDocument.model_validate_json(r["document"])
                counts = {"structure_written_expression": 0, "reading": 0, "listening": 0}
                for sec in doc.sections:
                    if sec.type == "structure_written_expression":
                        counts["structure_written_expression"] += len(sec.items)
                    elif sec.type == "reading":
                        counts["reading"] += len(sec.items)
                    elif sec.type == "listening":
                        for p in sec.parts:
                            counts["listening"] += len(p.items)
                result.append(
                    {
                        "id": r["id"],
                        "title": r["title"],
                        "origin": r["origin"],
                        "created_at": r["created_at"],
                        "counts": counts,
                        "total_questions": sum(counts.values()),
                    }
                )
            return result
        finally:
            conn.close()

    def get_question_set(self, set_id: str) -> tuple[dict[str, Any], QuestionSetDocument] | None:
        conn = self._conn()
        try:
            row = conn.execute(
                "SELECT id, title, origin, document, created_at FROM question_sets WHERE id = ?",
                (set_id,),
            ).fetchone()
            if not row:
                return None
            meta = {
                "id": row["id"],
                "title": row["title"],
                "origin": row["origin"],
                "created_at": row["created_at"],
            }
            doc = QuestionSetDocument.model_validate_json(row["document"])
            return meta, doc
        finally:
            conn.close()

    def delete_question_set(self, set_id: str) -> None:
        conn = self._conn()
        try:
            with conn:
                conn.execute("DELETE FROM question_sets WHERE id = ?", (set_id,))
        finally:
            conn.close()
        root = self.audio_root if self.audio_root is not None else get_audio_root_dir()
        audio_dir = root / set_id
        if audio_dir.exists():
            shutil.rmtree(audio_dir, ignore_errors=True)

    def create_attempt(self, set_id: str, mode: str) -> str:
        attempt_id = str(uuid.uuid4())
        conn = self._conn()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO attempts (id, set_id, mode, started_at, status)
                    VALUES (?, ?, ?, ?, 'in_progress')
                    """,
                    (attempt_id, set_id, mode, _now_iso()),
                )
        finally:
            conn.close()
        return attempt_id

    def save_answer(
        self,
        attempt_id: str,
        question_id: str,
        answer: str | None,
        is_correct: bool = False,
    ) -> None:
        conn = self._conn()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO attempt_answers (attempt_id, question_id, answer, is_correct)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(attempt_id, question_id)
                    DO UPDATE SET answer = excluded.answer, is_correct = excluded.is_correct
                    """,
                    (attempt_id, question_id, answer, 1 if is_correct else 0),
                )
        finally:
            conn.close()

    def complete_attempt(
        self,
        attempt_id: str,
        score_correct: int,
        score_total: int,
        status: str = "completed",
    ) -> None:
        conn = self._conn()
        try:
            with conn:
                conn.execute(
                    """
                    UPDATE attempts
                    SET finished_at = ?, score_correct = ?, score_total = ?, status = ?
                    WHERE id = ?
                    """,
                    (_now_iso(), score_correct, score_total, status, attempt_id),
                )
        finally:
            conn.close()

    def delete_attempt(self, attempt_id: str) -> None:
        conn = self._conn()
        try:
            with conn:
                conn.execute("DELETE FROM attempts WHERE id = ?", (attempt_id,))
        finally:
            conn.close()

    def set_flag(self, attempt_id: str, question_id: str, flagged: bool) -> None:
        conn = self._conn()
        try:
            with conn:
                if flagged:
                    conn.execute(
                        "INSERT OR IGNORE INTO flags (attempt_id, question_id) VALUES (?, ?)",
                        (attempt_id, question_id),
                    )
                else:
                    conn.execute(
                        "DELETE FROM flags WHERE attempt_id = ? AND question_id = ?",
                        (attempt_id, question_id),
                    )
        finally:
            conn.close()

    def list_flags(self, attempt_id: str) -> set[str]:
        conn = self._conn()
        try:
            rows = conn.execute(
                "SELECT question_id FROM flags WHERE attempt_id = ?",
                (attempt_id,),
            ).fetchall()
            return {r["question_id"] for r in rows}
        finally:
            conn.close()
