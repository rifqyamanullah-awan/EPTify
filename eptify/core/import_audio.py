from __future__ import annotations

import asyncio
import shutil
from pathlib import Path
from typing import Callable

from eptify.config import (
    KECEPATAN_SUARA_DEFAULT,
    PEMETAAN_SUARA_DEFAULT,
    get_audio_root_dir,
)
from eptify.core.schemas.question_set import ListeningSection, QuestionSetDocument


def get_required_audio_files(doc: QuestionSetDocument) -> list[str]:
    files: list[str] = []
    for sec in doc.sections:
        if isinstance(sec, ListeningSection) or sec.type == "listening":
            for part in sec.parts:
                for sc in part.scripts:
                    if sc.audio not in files:
                        files.append(sc.audio)
                for it in part.items:
                    if it.question_audio and it.question_audio not in files:
                        files.append(it.question_audio)
    return files


def has_listening_section(doc: QuestionSetDocument) -> bool:
    return any(sec.type == "listening" for sec in doc.sections)


def get_set_audio_dir(set_id: str, audio_root: Path | None = None) -> Path:
    root = audio_root if audio_root is not None else get_audio_root_dir()
    target = root / set_id
    target.mkdir(parents=True, exist_ok=True)
    return target


def copy_set_audio_files(
    doc: QuestionSetDocument,
    source_dir: str | Path,
    set_id: str,
    audio_root: Path | None = None,
) -> list[str]:
    required = get_required_audio_files(doc)
    if not required:
        return []

    src = Path(source_dir)
    missing: list[str] = []
    for fname in required:
        candidate = src / fname
        if not candidate.exists() or not candidate.is_file():
            missing.append(f"audio: berkas audio '{fname}' tidak ditemukan di folder sumber '{src}'")

    if missing:
        return missing

    dest_dir = get_set_audio_dir(set_id, audio_root=audio_root)
    for fname in required:
        shutil.copy2(src / fname, dest_dir / fname)

    return []


async def _synthesize_text_to_mp3(text: str, voice: str, rate: str, out_path: Path) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await communicate.save(str(out_path))


def _concat_mp3_files(part_files: list[Path], out_path: Path) -> None:
    with out_path.open("wb") as out_f:
        for pf in part_files:
            with pf.open("rb") as in_f:
                out_f.write(in_f.read())


async def _generate_all_audio_async(
    doc: QuestionSetDocument,
    dest_dir: Path,
    voices: dict[str, str],
    rates: dict[str, str],
    progress_cb: Callable[[int, int, str], None] | None = None,
) -> None:
    tasks_list: list[tuple[str, list[tuple[str, str, str]]]] = []

    for sec in doc.sections:
        if sec.type != "listening":
            continue
        for part in sec.parts:
            for sc in part.scripts:
                segments: list[tuple[str, str, str]] = []
                for turn in sc.turns:
                    v = voices.get(turn.speaker, PEMETAAN_SUARA_DEFAULT["narrator"])
                    r = rates.get(turn.speaker, KECEPATAN_SUARA_DEFAULT["narrator"])
                    segments.append((turn.text, v, r))
                tasks_list.append((sc.audio, segments))

            for it in part.items:
                if it.question_audio:
                    v = voices.get("narrator", PEMETAAN_SUARA_DEFAULT["narrator"])
                    r = rates.get("narrator", KECEPATAN_SUARA_DEFAULT["narrator"])
                    tasks_list.append((it.question_audio, [(it.question, v, r)]))

    total = len(tasks_list)
    tmp_dir = dest_dir / "_tmp_tts"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    try:
        for idx, (filename, segments) in enumerate(tasks_list, start=1):
            if progress_cb:
                progress_cb(idx, total, f"Membuat audio {filename} ({idx}/{total})...")
            final_path = dest_dir / filename
            if len(segments) == 1:
                text, v, r = segments[0]
                await _synthesize_text_to_mp3(text, v, r, final_path)
            else:
                part_paths: list[Path] = []
                for s_i, (text, v, r) in enumerate(segments):
                    part_file = tmp_dir / f"{filename}.part{s_i}.mp3"
                    await _synthesize_text_to_mp3(text, v, r, part_file)
                    part_paths.append(part_file)
                _concat_mp3_files(part_paths, final_path)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def generate_set_audio_with_edge_tts(
    doc: QuestionSetDocument,
    set_id: str,
    voices: dict[str, str] | None = None,
    rates: dict[str, str] | None = None,
    audio_root: Path | None = None,
    progress_cb: Callable[[int, int, str], None] | None = None,
) -> None:
    v_map = dict(PEMETAAN_SUARA_DEFAULT)
    if voices:
        v_map.update(voices)
    r_map = dict(KECEPATAN_SUARA_DEFAULT)
    if rates:
        r_map.update(rates)

    dest_dir = get_set_audio_dir(set_id, audio_root=audio_root)
    asyncio.run(_generate_all_audio_async(doc, dest_dir, v_map, r_map, progress_cb=progress_cb))
