from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Callable


class SequenceAudioPlayer:
    def __init__(self) -> None:
        self._initialized = False
        self._playing = False
        self._stop_flag = False
        self._lock = threading.Lock()

    def _ensure_mixer(self) -> bool:
        if self._initialized:
            return True
        try:
            import pygame

            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self._initialized = True
            return True
        except Exception:
            return False

    @property
    def is_playing(self) -> bool:
        return self._playing

    def stop(self) -> None:
        self._stop_flag = True
        try:
            import pygame

            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
        except Exception:
            pass
        self._playing = False

    def play_sequence(
        self,
        files: list[Path],
        on_start: Callable[[], None] | None = None,
        on_status: Callable[[str], None] | None = None,
        on_finished: Callable[[], None] | None = None,
    ) -> bool:
        with self._lock:
            if self._playing:
                return False
            self._stop_flag = False
            self._playing = True

        if on_start:
            on_start()

        def worker() -> None:
            try:
                if not self._ensure_mixer():
                    if on_status:
                        on_status("Perangkat audio tidak tersedia.")
                    return

                import pygame

                for idx, fpath in enumerate(files):
                    if self._stop_flag:
                        break
                    if not fpath.exists():
                        if on_status:
                            on_status(f"Berkas audio belum tersedia: {fpath.name}. Impor ulang set dengan edge-tts.")
                        continue
                    if on_status:
                        label = (
                            "Memutar percakapan/monolog..."
                            if idx == 0 and len(files) > 1
                            else "Memutar audio..."
                        )
                        on_status(label)
                    pygame.mixer.music.load(str(fpath))
                    pygame.mixer.music.play()
                    while pygame.mixer.music.get_busy() and not self._stop_flag:
                        time.sleep(0.05)
                    if not self._stop_flag and idx + 1 < len(files):
                        time.sleep(0.4)
            finally:
                with self._lock:
                    self._playing = False
                if on_finished:
                    on_finished()

        threading.Thread(target=worker, daemon=True).start()
        return True
