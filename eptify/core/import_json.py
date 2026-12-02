"""Membaca berkas JSON dari disk dengan aman, lalu menyerahkannya ke validasi.

Perlindungan di sini: batas ukuran berkas, penolakan key ganda dalam satu
objek (json.loads biasa diam-diam memakai nilai terakhir), dan pesan galat
berbahasa Indonesia untuk JSON yang rusak.
"""

import json
import re
from pathlib import Path
from typing import Any

from eptify.core.validation import ValidationResult, validate_document

MAX_FILE_BYTES = 5 * 1024 * 1024  # tolak berkas > 5 MB sebelum dibaca


class LoadError(Exception):
    """Berkas tidak dapat dibaca sebagai JSON (pesan sudah berbahasa Indonesia)."""


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict:
    # json.loads biasa diam-diam memakai nilai terakhir bila key kembar.
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(
                f'key "{key}" muncul lebih dari satu kali dalam satu objek'
            )
        result[key] = value
    return result


def parse_json_text(text: str) -> Any:
    try:
        return json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    except json.JSONDecodeError as error:
        raise LoadError(
            f"JSON tidak valid (baris {error.lineno}, kolom {error.colno}): {error.msg}"
        ) from error
    except ValueError as error:  # key ganda
        raise LoadError(str(error)) from error
    except RecursionError as error:
        raise LoadError("JSON terlalu dalam bersarang") from error


def load_documents(path: Path) -> list[Any]:
    """Baca satu berkas JSON, atau semua blok ```json dalam berkas Markdown.
    menolak jika ukuran berkas > MAX_FILE_BYTES, atau jika JSON rusak, atau jika ada key ganda dalam satu objek."""
    if path.stat().st_size > MAX_FILE_BYTES:
        raise LoadError(f"berkas lebih besar dari {MAX_FILE_BYTES // (1024 * 1024)} MB")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise LoadError("berkas bukan teks UTF-8") from error
    try:
        return [parse_json_text(text)]
    except LoadError:
        blocks = re.findall(r"```json\s*\n(.*?)\n```", text, flags=re.DOTALL)
        if not blocks:
            raise
        return [parse_json_text(block) for block in blocks]


def validate_json_text(
    raw_text: str,
) -> tuple[dict[str, Any] | None, list[str], list[str]]:
    """Urai teks JSON dan validasi sebagai set soal. Mengembalikan (doc_dict, errors, warnings)."""
    try:
        raw = parse_json_text(raw_text)
    except LoadError as error:
        return None, [str(error)], []

    result = validate_document(raw)
    if not result.ok or result.document is None:
        return None, result.errors, result.warnings

    return result.document.model_dump(), [], result.warnings


def import_json_file(path: Path) -> list[ValidationResult]:
    """Baca berkas lalu validasi tiap dokumen di dalamnya."""
    return [validate_document(raw) for raw in load_documents(path)]
