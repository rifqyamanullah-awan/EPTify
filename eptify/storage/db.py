"""Pengelola koneksi dan inisialisasi skema basis data SQLite EPTify."""

import sqlite3
from pathlib import Path

from eptify.config import APP_DIR

DEFAULT_DB_PATH = APP_DIR / "eptify.db"

SCHEMA_STATEMENTS = (
    """
CREATE TABLE IF NOT EXISTS sets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    origin TEXT NOT NULL,
    question_count INTEGER NOT NULL CHECK (question_count >= 0),
    document_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);""",
    """
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    set_id INTEGER NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('practice', 'simulation')),
    started_at TEXT NOT NULL,
    finished_at TEXT,
    FOREIGN KEY (set_id) REFERENCES sets(id) ON DELETE CASCADE
);""",
    """
CREATE TABLE IF NOT EXISTS answers (
    attempt_id INTEGER NOT NULL,
    item_id TEXT NOT NULL,
    choice TEXT NOT NULL CHECK (choice IN ('A', 'B', 'C', 'D')),
    answered_at TEXT NOT NULL,
    PRIMARY KEY (attempt_id, item_id),
    FOREIGN KEY (attempt_id) REFERENCES attempts(id) ON DELETE CASCADE
);""",
    """
CREATE TABLE IF NOT EXISTS flags (
    attempt_id INTEGER NOT NULL,
    item_id TEXT NOT NULL,
    PRIMARY KEY (attempt_id, item_id),
    FOREIGN KEY (attempt_id) REFERENCES attempts(id) ON DELETE CASCADE
);""",
    """
CREATE TABLE IF NOT EXISTS highlights (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id INTEGER NOT NULL,
    passage_id TEXT NOT NULL,
    line INTEGER NOT NULL CHECK (line >= 1),
    start_char INTEGER NOT NULL CHECK (start_char >= 0),
    end_char INTEGER NOT NULL CHECK (start_char < end_char),
    FOREIGN KEY (attempt_id) REFERENCES attempts(id) ON DELETE CASCADE
);""",
    "PRAGMA user_version = 1;",
)


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    """Membuka koneksi SQLite dengan Row factory dan foreign keys aktif."""
    target = DEFAULT_DB_PATH if path is None else Path(path)
    if str(target) != ":memory:":
        target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Membuat tabel inti jika belum ada dan mencatat versi skema."""
    with conn:
        if not conn.in_transaction:
            conn.execute("BEGIN")
        for statement in SCHEMA_STATEMENTS:
            conn.execute(statement)
