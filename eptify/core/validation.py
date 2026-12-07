from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any
from pydantic import ValidationError

from eptify.core.schemas.question_set import QuestionSetDocument


@dataclass
class ValidationResult:
    document: QuestionSetDocument | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return self.document is not None and len(self.errors) == 0


def _no_duplicate_object_pairs_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f"Key ganda '{k}' ditemukan dalam satu objek JSON")
        obj[k] = v
    return obj


def _format_loc(loc: tuple[Any, ...]) -> str:
    parts: list[str] = []
    for item in loc:
        if isinstance(item, int):
            if parts:
                parts[-1] = f"{parts[-1]}[{item}]"
            else:
                parts.append(f"[{item}]")
        else:
            s = str(item)
            if s in (
                "StructureItem",
                "WrittenExpressionItem",
                "StructureWrittenExpressionSection",
                "ReadingSection",
                "ListeningSection",
            ):
                continue
            parts.append(s)
    return ".".join(parts) if parts else "dokumen"


def _translate_pydantic_error(err: dict[str, Any]) -> str:
    loc_str = _format_loc(err.get("loc", ()))
    err_type = err.get("type", "")
    msg = err.get("msg", "")

    if err_type == "extra_forbidden":
        return f"{loc_str}: key tidak dikenal tidak diizinkan"
    if err_type == "missing":
        return f"{loc_str}: kolom wajib tidak ditemukan"
    if err_type == "literal_error":
        ctx = err.get("ctx", {})
        expected = ctx.get("expected", "")
        return f"{loc_str}: nilai tidak valid (harus salah satu dari: {expected})"
    if err_type == "string_too_short":
        return f"{loc_str}: teks tidak boleh kosong"
    if err_type == "too_short":
        return f"{loc_str}: jumlah elemen terlalu sedikit"
    if err_type == "too_long":
        return f"{loc_str}: jumlah elemen melebihi batas maksimal"
    if msg.startswith("Value error, "):
        msg = msg[len("Value error, "):]
    return f"{loc_str}: {msg}"


def _collect_warnings(doc: QuestionSetDocument) -> list[str]:
    warnings: list[str] = []
    for s_idx, sec in enumerate(doc.sections):
        if sec.type == "reading":
            for p_idx, passage in enumerate(sec.passages):
                line_num = 0
                for para_idx, para in enumerate(passage.paragraphs):
                    for l_idx, line in enumerate(para):
                        line_num += 1
                        if len(line) > 120:
                            warnings.append(
                                f"sections[{s_idx}].passages[{p_idx}].paragraphs[{para_idx}][{l_idx}] "
                                f"(baris {line_num}): panjang baris {len(line)} karakter melebihi 120 karakter"
                            )
    return warnings


def validate_json_text(raw_text: str, require_answers: bool = True) -> ValidationResult:
    if not isinstance(raw_text, str):
        return ValidationResult(errors=["dokumen: masukan harus berupa teks JSON"])

    cleaned = raw_text.lstrip("\ufeff").strip()
    if not cleaned:
        return ValidationResult(errors=["dokumen: isi berkas JSON kosong"])

    try:
        parsed = json.loads(cleaned, object_pairs_hook=_no_duplicate_object_pairs_hook)
    except ValueError as exc:
        return ValidationResult(errors=[f"dokumen: format JSON tidak valid ({exc})"])

    if not isinstance(parsed, dict):
        return ValidationResult(errors=["dokumen: akar JSON harus berupa objek ({...}), bukan list atau nilai tunggal"])

    try:
        doc = QuestionSetDocument.model_validate(parsed)
    except ValidationError as exc:
        errors = [_translate_pydantic_error(e) for e in exc.errors()]
        unique_errors = list(dict.fromkeys(errors))
        return ValidationResult(errors=unique_errors)

    errors: list[str] = []
    if require_answers:
        for s_idx, sec in enumerate(doc.sections):
            if sec.type in ("structure_written_expression", "reading"):
                for i_idx, item in enumerate(sec.items):
                    if item.answer is None:
                        errors.append(
                            f"sections[{s_idx}].items[{i_idx}].answer: kunci jawaban wajib diisi pada set final"
                        )
            elif sec.type == "listening":
                for p_idx, part in enumerate(sec.parts):
                    for i_idx, item in enumerate(part.items):
                        if item.answer is None:
                            errors.append(
                                f"sections[{s_idx}].parts[{p_idx}].items[{i_idx}].answer: kunci jawaban wajib diisi pada set final"
                            )

    if errors:
        return ValidationResult(errors=errors)

    warnings = _collect_warnings(doc)
    return ValidationResult(document=doc, errors=[], warnings=warnings)
