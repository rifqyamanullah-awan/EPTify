from __future__ import annotations

import customtkinter as ctk

from eptify.config import COLOR_PALETTE as C, FONT_FAMILY, FONT_SMALL
from eptify.core.schemas.question_set import QuestionSetDocument
from eptify.core.scoring import AttemptScore
from eptify.storage.repository import Repository
from eptify.ui.dialogs import LoadingOverlay, ask_confirm, show_error
from eptify.ui.screens.importer import ImporterScreen
from eptify.ui.screens.library import LibraryScreen
from eptify.ui.screens.player import PlayerScreen
from eptify.ui.screens.result import ResultScreen
from eptify.ui.screens.settings import SettingsScreen


class EPTifyApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("light")

        self.title("EPTify — Latihan & Simulasi Tes EPT")
        self.geometry("1180x750")
        self.minsize(980, 640)
        self.configure(fg_color=C["bg_primary"])

        self.repo = Repository()
        self._current_screen: ctk.CTkFrame | None = None
        self._nav_buttons: dict[str, ctk.CTkButton] = {}
        self._sidebar_visible: bool = True

        self.protocol("WM_DELETE_WINDOW", self._on_close_window)
        self._build_layout()
        self.navigate("library")

    def _build_layout(self) -> None:
        self.sidebar = ctk.CTkFrame(
            self,
            width=220,
            fg_color=C["bg_secondary"],
            corner_radius=0,
        )
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        brand = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=20, pady=(24, 24))

        ctk.CTkLabel(
            brand,
            text="EPTify",
            font=ctk.CTkFont(family=FONT_FAMILY, size=26, weight="bold"),
            text_color=C["accent"],
        ).pack(anchor="w")

        ctk.CTkLabel(
            brand,
            text="Persiapan Tes EPT",
            font=ctk.CTkFont(family=FONT_SMALL, size=12),
            text_color=C["text_muted"],
        ).pack(anchor="w")

        for key, label in [
            ("library", "Perpustakaan"),
            ("importer", "Impor Soal"),
            ("settings", "Pengaturan"),
        ]:
            btn = ctk.CTkButton(
                self.sidebar,
                text=label,
                anchor="w",
                height=42,
                corner_radius=8,
                fg_color="transparent",
                hover_color="#CBD5E1",
                text_color=C["text_primary"],
                font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
                command=lambda k=key: self.navigate(k),
            )
            btn.pack(fill="x", padx=14, pady=4)
            self._nav_buttons[key] = btn

        self.content_container = ctk.CTkFrame(self, fg_color=C["bg_primary"], corner_radius=0)
        self.content_container.pack(side="left", fill="both", expand=True)

    def _show_sidebar(self) -> None:
        if not self._sidebar_visible:
            self.content_container.pack_forget()
            self.sidebar.pack(side="left", fill="y")
            self.content_container.pack(side="left", fill="both", expand=True)
            self._sidebar_visible = True

    def _hide_sidebar(self) -> None:
        if self._sidebar_visible:
            self.sidebar.pack_forget()
            self._sidebar_visible = False

    def _confirm_leave_active_session(self) -> bool:
        if isinstance(self._current_screen, PlayerScreen) and self._current_screen.is_active_session():
            if self._current_screen.mode == "simulation":
                msg = (
                    "Mode Simulasi sedang berlangsung!\n"
                    "Jika Anda keluar sekarang, simulasi dianggap HANGUS/BATAL dan tidak disimpan.\n\n"
                    "Tetap keluar ke Perpustakaan?"
                )
            else:
                msg = (
                    "Sesi latihan sedang berlangsung!\n"
                    "Jika Anda keluar sekarang, progres latihan ini akan DIBATALKAN dan dibuang.\n\n"
                    "Tetap keluar ke Perpustakaan?"
                )
            ok = ask_confirm(
                self,
                "Konfirmasi Keluar Sesi",
                msg,
                kind="warning",
                yes_text="Ya, Keluar",
                no_text="Lanjutkan Soal",
            )
            if not ok:
                return False
            self._current_screen.abort_session()
        return True

    def _on_close_window(self) -> None:
        if not self._confirm_leave_active_session():
            return
        if isinstance(self._current_screen, PlayerScreen):
            self._current_screen.audio_player.stop()
        self.destroy()

    def _set_screen(self, screen: ctk.CTkFrame) -> None:
        if self._current_screen is not None:
            if isinstance(self._current_screen, PlayerScreen):
                self._current_screen.audio_player.stop()
            self._current_screen.destroy()
        self._current_screen = screen
        self._current_screen.pack(fill="both", expand=True)

    def navigate(self, route: str) -> None:
        if not self._confirm_leave_active_session():
            return

        self._show_sidebar()
        for k, btn in self._nav_buttons.items():
            if k == route:
                btn.configure(fg_color=C["accent"], text_color=C["white"])
            else:
                btn.configure(fg_color="transparent", text_color=C["text_primary"])

        if route == "library":
            self._set_screen(LibraryScreen(self.content_container, self))
        elif route == "importer":
            self._set_screen(ImporterScreen(self.content_container, self))
        elif route == "settings":
            self._set_screen(SettingsScreen(self.content_container, self))

    def start_session(self, set_id: str, mode: str) -> None:
        overlay = LoadingOverlay(
            self,
            title="Memuat Sesi Soal...",
            subtitle="Menyiapkan lembar kerja dan soal EPT",
        )
        self.update_idletasks()

        loaded = self.repo.get_question_set(set_id)
        if not loaded:
            overlay.close()
            show_error(self, "Galat", "Set soal tidak ditemukan.")
            return
        _, doc = loaded
        self._hide_sidebar()
        self._set_screen(PlayerScreen(self.content_container, self, set_id, doc, mode))
        self.after(80, overlay.close)

    def show_result(
        self,
        doc: QuestionSetDocument,
        answers: dict[str, str | None],
        score: AttemptScore,
        mode: str,
        loading_overlay: LoadingOverlay | None = None,
    ) -> None:
        self._show_sidebar()
        for k, btn in self._nav_buttons.items():
            btn.configure(fg_color="transparent", text_color=C["text_primary"])
        self._set_screen(
            ResultScreen(
                self.content_container,
                self,
                doc,
                answers,
                score,
                mode,
                loading_overlay=loading_overlay,
            )
        )
