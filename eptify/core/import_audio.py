"""Pemeriksaan dan penyalinan berkas audio untuk set soal Listening."""

import re
import shutil
from pathlib import Path

from eptify.core.schemas.question_set import AUDIO_PATTERN, Listening, QuestionSet

_AUDIO_RE = re.compile(AUDIO_PATTERN)


def _resolve_safe_audio_path(base_dir: Path, filename: str) -> Path:
    """Memastikan nama berkas sesuai pola aman dan tidak keluar dari folder sumber."""
    if not _AUDIO_RE.fullmatch(filename):
        raise ValueError(f"Nama berkas audio tidak valid: {filename!r}")
    resolved_root = base_dir.resolve()
    resolved_file = (resolved_root / filename).resolve()
    if resolved_file.parent != resolved_root:
        raise ValueError(f"Jalur berkas audio keluar dari folder sumber: {filename!r}")
    return resolved_file


def collect_audio_names(document: QuestionSet) -> list[str]:
    """Mengumpulkan daftar nama berkas audio unik (naskah dan soal) dari dokumen."""
    names: list[str] = []
    seen: set[str] = set()

    for section in document.sections:
        if not isinstance(section, Listening):
            continue
        for part in section.parts:
            for script in part.scripts:
                if script.audio and script.audio not in seen:
                    seen.add(script.audio)
                    names.append(script.audio)
            for item in part.items:
                if item.question_audio and item.question_audio not in seen:
                    seen.add(item.question_audio)
                    names.append(item.question_audio)

    return names


def find_missing_audio(document: QuestionSet, source_dir: Path) -> list[str]:
    """Mengembalikan daftar nama berkas audio yang tidak ditemukan di folder sumber."""
    missing: list[str] = []
    for name in collect_audio_names(document):
        try:
            candidate = _resolve_safe_audio_path(source_dir, name)
        except ValueError:
            missing.append(name)
            continue
        if not candidate.is_file():
            missing.append(name)
    return missing


def copy_audio(document: QuestionSet, source_dir: Path, target_dir: Path) -> list[str]:
    """Memeriksa kelengkapan lalu menyalin seluruh berkas audio ke folder tujuan set.

    Melempar FileNotFoundError apabila ada satu atau lebih berkas audio yang hilang,
    sehingga penyalinan dibatalkan secara menyeluruh.
    """
    names = collect_audio_names(document)
    if not names:
        return []

    missing = find_missing_audio(document, source_dir)
    if missing:
        daftar = ", ".join(missing)
        raise FileNotFoundError(f"Berkas audio tidak ditemukan: {daftar}")

    target_dir.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for name in names:
        src_file = _resolve_safe_audio_path(source_dir, name)
        dst_file = _resolve_safe_audio_path(target_dir, name)
        shutil.copy2(src_file, dst_file)
        copied.append(name)

    return copied
