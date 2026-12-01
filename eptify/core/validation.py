"""Memeriksa data set soal dan menerjemahkan galat ke bahasa Indonesia.

Berkas ini tidak membaca apa pun dari disk (itu tugas import_json.py): ia hanya
menerima dict hasil json.loads lalu mengembalikan ValidationResult.

Isi, dari atas ke bawah:
  - penerjemah galat Pydantic -> bahasa Indonesia
  - _SetChecker: aturan antar-bagian (ID unik, struktur Listening, dan sebagainya)
  - validate_document: fungsi yang dipanggil bagian lain aplikasi
"""

from collections import Counter
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

from pydantic import ValidationError

from eptify.core.schemas.question_set import (
    KEYS,
    ListeningPart,
    QuestionSet,
    Reading,
    StructureWrittenExpression,
    Turn,
)

MAX_QUESTIONS = 300
MAX_ERRORS = 50  # daftar galat dipotong agar layar tidak banjir
SOFT_LINE_LENGTH = 120  # baris Reading lebih panjang dari ini hanya diberi peringatan

# ---------------------------------------------------------------------------
# Penerjemah galat Pydantic -> bahasa Indonesia
# ---------------------------------------------------------------------------
# Nama yang hanya muncul di jalur galat sebagai "label union", bukan key sungguhan.
UNION_LABELS = {
    "structure_written_expression",
    "reading",
    "listening",
    "structure",
    "written_expression",
}


def _format_location(location: tuple[str | int, ...]) -> str:
    """Ubah lokasi Pydantic menjadi jalur seperti sections[1].items[0].answer."""
    result = ""
    for part in location:
        if isinstance(part, str) and part in UNION_LABELS:
            continue
        if isinstance(part, int):
            result += f"[{part}]"
        elif result:
            result += f".{part}"
        else:
            result = str(part)
    return result or "dokumen"


def _join(location: str, key: str) -> str:
    return key if location == "dokumen" else f"{location}.{key}"


def _unquote(text: Any) -> str:
    return str(text).strip("'")


def _format_error(error: dict) -> str:
    loc = tuple(error["loc"])
    location = _format_location(loc)
    kind = error["type"]
    ctx = error.get("ctx") or {}
    value = error.get("input")
    last = loc[-1] if loc else None

    if kind == "union_tag_not_found":
        return f'{location}: key "{_unquote(ctx.get("discriminator"))}" wajib diisi'
    if kind == "union_tag_invalid":
        key = _unquote(ctx.get("discriminator"))
        expected = str(ctx.get("expected_tags", "")).replace("'", "")
        return (
            f'{_join(location, key)}: nilai "{ctx.get("tag")}" tidak dikenal; '
            f"gunakan salah satu dari {expected}"
        )
    if kind == "extra_forbidden":
        parent = _format_location(loc[:-1])
        if len(loc) >= 2 and loc[-2] == "choices":
            return (
                f'{parent}: key "{last}" tidak diperbolehkan; pilihan hanya A sampai D'
            )
        return f'{parent}: key "{last}" tidak dikenal'
    if kind == "missing":
        return f"{location}: nilai wajib diisi"
    if kind == "literal_error":
        expected = str(ctx.get("expected", "")).replace(" or ", " atau ")
        return f'{location}: nilai "{value}" tidak diizinkan; pilihan yang valid: {expected}'
    if kind == "string_pattern_mismatch":
        if last in ("audio", "question_audio"):
            return (
                f"{location}: nama berkas audio hanya boleh huruf kecil, angka, "
                "garis bawah, atau tanda hubung, dan berakhiran .mp3 "
                "(tanpa folder)"
            )
        return (
            f"{location}: ID harus 1–40 karakter berupa huruf, angka, "
            "garis bawah, atau tanda hubung"
        )
    if kind == "string_too_short":
        minimum = ctx.get("min_length", 1)
        if minimum <= 1:
            return f"{location}: teks tidak boleh kosong"
        return f"{location}: teks minimal {minimum} karakter"
    if kind == "string_too_long":
        return f"{location}: teks melebihi batas {ctx.get('max_length')} karakter"
    if kind == "too_short":
        return f"{location}: minimal {ctx.get('min_length')} elemen"
    if kind == "too_long":
        return f"{location}: maksimal {ctx.get('max_length')} elemen"
    if kind == "string_type":
        return f"{location}: nilai harus berupa teks (string)"
    if kind == "list_type":
        return f"{location}: nilai harus berupa daftar (list)"
    if kind in ("dict_type", "model_type", "model_attributes_type"):
        return f"{location}: nilai harus berupa objek ({{ ... }})"
    if kind == "value_error":
        return f"{location}: {error['msg'].removeprefix('Value error, ')}"
    return f"{location}: nilai tidak sesuai format yang diharapkan ({kind})"


def _cap(messages: list[str]) -> list[str]:
    if len(messages) <= MAX_ERRORS:
        return messages
    hidden = len(messages) - MAX_ERRORS
    return messages[:MAX_ERRORS] + [f"... dan {hidden} galat lainnya"]


# ---------------------------------------------------------------------------
# Aturan antar-bagian
# ---------------------------------------------------------------------------
class _SetChecker:
    """Memeriksa aturan yang melibatkan beberapa bagian sekaligus."""

    def __init__(self, document: QuestionSet, *, final: bool, prefix: str = ""):
        self.document = document
        self.final = final
        self.prefix = prefix  # "document." untuk draf AI
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.ids: dict[str, str] = {}  # id -> jalur tempat id pertama kali dipakai

    # -- alat bantu --

    def error(self, path: str, message: str) -> None:
        self.errors.append(f"{self.prefix}{path}: {message}")

    def warn(self, path: str, message: str) -> None:
        self.warnings.append(f"{self.prefix}{path}: {message}")

    def claim_id(self, value: str, path: str) -> None:
        """ID soal, teks, dan naskah harus unik di seluruh dokumen."""
        if value in self.ids:
            self.error(f"{path}.id", f"ID {value!r} sudah dipakai di {self.ids[value]}")
        else:
            self.ids[value] = path

    def check_question(self, item: Any, path: str) -> None:
        """Pemeriksaan yang berlaku untuk semua jenis soal."""
        self.claim_id(item.id, path)
        if self.final and item.answer is None:
            self.error(f"{path}.answer", "kunci jawaban wajib diisi pada set final")
        choices = getattr(item, "choices", None)
        if choices is not None:
            texts = [getattr(choices, key).strip().lower() for key in KEYS]
            if len(set(texts)) < len(texts):
                self.warn(f"{path}.choices", "ada pilihan jawaban yang isinya sama")

    # -- alur utama --

    def run(self) -> None:
        types = [section.type for section in self.document.sections]
        for index, section_type in enumerate(types):
            if section_type in types[:index]:
                self.error(
                    f"sections[{index}].type", "tipe bagian tidak boleh berulang"
                )

        total = 0
        for s_index, section in enumerate(self.document.sections):
            base = f"sections[{s_index}]"
            if isinstance(section, StructureWrittenExpression):
                total += len(section.items)
                for i_index, item in enumerate(section.items):
                    self.check_question(item, f"{base}.items[{i_index}]")
            elif isinstance(section, Reading):
                total += len(section.items)
                self.check_reading(section, base)
            else:
                for p_index, part in enumerate(section.parts):
                    total += len(part.items)
                    self.check_listening_part(part, f"{base}.parts[{p_index}]")
        if total > MAX_QUESTIONS:
            self.error(
                "sections", f"jumlah soal ({total}) melebihi batas {MAX_QUESTIONS}"
            )

    # -- Reading --

    def check_reading(self, section: Reading, base: str) -> None:
        passage_ids: set[str] = set()
        for p_index, passage in enumerate(section.passages):
            path = f"{base}.passages[{p_index}]"
            self.claim_id(passage.id, path)
            passage_ids.add(passage.id)
            for para_index, paragraph in enumerate(passage.paragraphs):
                for line_index, line in enumerate(paragraph):
                    if len(line) > SOFT_LINE_LENGTH:
                        self.warn(
                            f"{path}.paragraphs[{para_index}][{line_index}]",
                            f"baris sangat panjang ({len(line)} karakter); "
                            "mungkin lupa dipecah",
                        )
        used: set[str] = set()
        for i_index, item in enumerate(section.items):
            path = f"{base}.items[{i_index}]"
            self.check_question(item, path)
            if item.passage_id not in passage_ids:
                self.error(
                    f"{path}.passage_id", f"ID teks {item.passage_id!r} tidak ditemukan"
                )
            used.add(item.passage_id)
        for p_index, passage in enumerate(section.passages):
            if passage.id not in used:
                self.warn(
                    f"{base}.passages[{p_index}]", "teks tidak dipakai soal mana pun"
                )

    # -- Listening --

    def check_turns(self, part_format: str, turns: list[Turn], path: str) -> None:
        speakers = [turn.speaker for turn in turns]
        if "narrator" in speakers:
            self.error(
                path,
                "narator tidak boleh ada di naskah Listening (narator hanya membacakan soal)",
            )
            return
        if part_format == "talk":
            if len(set(speakers)) != 1:
                self.error(path, "talk harus dibacakan satu pembicara saja")
            return
        if part_format == "short_conversation":
            if len(turns) != 2 or speakers[0] == speakers[1]:
                self.error(
                    path, "percakapan pendek harus 2 giliran oleh pembicara berbeda"
                )
        else:  # long_conversation
            alternating = all(a != b for a, b in pairwise(speakers))
            if len(turns) < 4 or not alternating:
                self.error(
                    path,
                    "percakapan panjang harus minimal 4 giliran dan bergantian man/woman",
                )

    def check_listening_part(self, part: ListeningPart, base: str) -> None:
        script_ids = {script.id for script in part.scripts}
        for s_index, script in enumerate(part.scripts):
            path = f"{base}.scripts[{s_index}]"
            self.claim_id(script.id, path)
            if self.final and not script.audio:
                self.error(
                    f"{path}.audio",
                    "wajib diisi pada set final (pemutar memakai berkas audio)",
                )
            if script.turns:
                self.check_turns(part.format, script.turns, f"{path}.turns")

        per_script: Counter[str] = Counter()
        previous: str | None = None
        for i_index, item in enumerate(part.items):
            path = f"{base}.items[{i_index}]"
            self.check_question(item, path)
            if (
                self.final
                and not item.question_audio
                and part.format != "short_conversation"
            ):
                self.error(
                    f"{path}.question_audio",
                    "wajib diisi pada set final (kecuali percakapan pendek "
                    "yang audionya sudah memuat pertanyaan)",
                )
            if item.script_id not in script_ids:
                self.error(
                    f"{path}.script_id",
                    f"ID naskah {item.script_id!r} tidak ditemukan di bagian ini",
                )
            else:
                # Soal dari naskah yang sama harus berdekatan: naskah diputar
                # sebelum soal pertamanya, jadi soal yang terpisah merusak urutan.
                if item.script_id != previous and per_script[item.script_id] > 0:
                    self.error(
                        f"{path}.script_id",
                        f"soal dari naskah {item.script_id!r} harus berurutan "
                        "(tidak boleh diselingi naskah lain)",
                    )
                per_script[item.script_id] += 1
            previous = item.script_id

        for s_index, script in enumerate(part.scripts):
            path = f"{base}.scripts[{s_index}]"
            count = per_script[script.id]
            if count == 0:
                self.error(path, "naskah tidak dipakai soal mana pun")
            elif part.format == "short_conversation" and count != 1:
                self.error(
                    path, "percakapan pendek harus memiliki tepat 1 soal per naskah"
                )


# ---------------------------------------------------------------------------
# Fungsi publik
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ValidationResult:
    """Hasil validasi: model yang sudah diurai (jika lolos), galat, dan peringatan."""

    document: QuestionSet | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def validate_document(raw: Any, *, final: bool = True) -> ValidationResult:
    """Validasi set soal hasil json.loads.

    final=True  -> set siap pakai: kunci jawaban dan audio wajib ada.
    final=False -> draf: kunci jawaban dan audio boleh kosong.
    """
    if not isinstance(raw, dict):
        return ValidationResult(
            errors=["dokumen teratas harus berupa objek JSON ({ ... })"]
        )
    try:
        parsed = QuestionSet.model_validate(raw)
    except ValidationError as error:
        return ValidationResult(errors=_cap([_format_error(d) for d in error.errors()]))

    checker = _SetChecker(parsed, final=final)
    checker.run()
    return ValidationResult(
        None if checker.errors else parsed, _cap(checker.errors), checker.warnings
    )
