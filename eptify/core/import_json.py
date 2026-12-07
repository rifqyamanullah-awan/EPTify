from __future__ import annotations

from pathlib import Path
from eptify.core.validation import ValidationResult, validate_json_text

MAX_JSON_BYTES = 5 * 1024 * 1024


def parse_json_text(text: str, require_answers: bool = True) -> ValidationResult:
    raw_bytes = text.encode("utf-8", errors="ignore")
    if len(raw_bytes) > MAX_JSON_BYTES:
        return ValidationResult(
            errors=[f"dokumen: ukuran JSON ({len(raw_bytes)} byte) melebihi batas maksimal 5 MB"]
        )
    return validate_json_text(text, require_answers=require_answers)


def import_json_file(file_path: str | Path, require_answers: bool = True) -> ValidationResult:
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        return ValidationResult(errors=[f"berkas: berkas '{path}' tidak ditemukan"])

    size = path.stat().st_size
    if size > MAX_JSON_BYTES:
        return ValidationResult(
            errors=[f"berkas: ukuran berkas ({size / (1024 * 1024):.2f} MB) melebihi batas maksimal 5 MB"]
        )

    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return ValidationResult(errors=["berkas: pengkodean karakter harus UTF-8"])
    except OSError as exc:
        return ValidationResult(errors=[f"berkas: gagal membaca berkas ({exc})"])

    return validate_json_text(text, require_answers=require_answers)
