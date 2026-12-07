from __future__ import annotations

import queue
import threading
from typing import Any, Callable
import customtkinter as ctk


class BackgroundTaskRunner:
    def __init__(self, widget: ctk.CTkBaseClass) -> None:
        self.widget = widget
        self._q: queue.Queue[tuple[str, Any]] = queue.Queue()
        self._polling = False

    def run(
        self,
        worker: Callable[[Callable[[str], None]], Any],
        on_progress: Callable[[str], None] | None = None,
        on_success: Callable[[Any], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
    ) -> None:
        def report(msg: str) -> None:
            self._q.put(("progress", msg))

        def target() -> None:
            try:
                res = worker(report)
                self._q.put(("success", res))
            except Exception as exc:
                self._q.put(("error", exc))

        threading.Thread(target=target, daemon=True).start()
        if not self._polling:
            self._polling = True
            self._poll(on_progress, on_success, on_error)

    def _poll(
        self,
        on_progress: Callable[[str], None] | None,
        on_success: Callable[[Any], None] | None,
        on_error: Callable[[Exception], None] | None,
    ) -> None:
        try:
            while True:
                kind, payload = self._q.get_nowait()
                if kind == "progress" and on_progress:
                    on_progress(payload)
                elif kind == "success":
                    self._polling = False
                    if on_success:
                        on_success(payload)
                    return
                elif kind == "error":
                    self._polling = False
                    if on_error:
                        on_error(payload)
                    return
        except queue.Empty:
            pass

        if self.widget.winfo_exists():
            self.widget.after(60, lambda: self._poll(on_progress, on_success, on_error))
        else:
            self._polling = False
