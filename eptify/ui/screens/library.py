from __future__ import annotations

from typing import TYPE_CHECKING
import customtkinter as ctk

from eptify.config import COLOR_PALETTE as C, FONT_FAMILY, FONT_SMALL
from eptify.core.simulation import check_simulation_eligibility
from eptify.ui.dialogs import ask_confirm, show_warning

if TYPE_CHECKING:
    from eptify.ui.app import EPTifyApp


class LibraryScreen(ctk.CTkFrame):
    def __init__(self, master: ctk.CTkBaseClass, app: "EPTifyApp") -> None:
        super().__init__(master, fg_color=C["bg_primary"], corner_radius=0)
        self.app = app
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=28, pady=(24, 10))

        ctk.CTkLabel(
            header,
            text="Perpustakaan Set Soal",
            font=ctk.CTkFont(family=FONT_FAMILY, size=24, weight="bold"),
            text_color=C["text_primary"],
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="+ Impor Soal Baru",
            height=38,
            fg_color=C["accent"],
            hover_color=C["accent_hover"],
            text_color=C["white"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            command=lambda: self.app.navigate("importer"),
        ).pack(side="right")

        ctk.CTkLabel(
            self,
            text="Pilih set soal untuk memulai Mode Latihan (umpan balik langsung) atau Mode Simulasi (pewaktu resmi EPT).",
            font=ctk.CTkFont(family=FONT_SMALL, size=13),
            text_color=C["text_muted"],
        ).pack(anchor="w", padx=28, pady=(0, 14))

        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_frame.pack(fill="both", expand=True, padx=24, pady=(0, 24))

    def refresh(self) -> None:
        for child in self.scroll_frame.winfo_children():
            child.destroy()

        sets = self.app.repo.list_question_sets()
        if not sets:
            empty_card = ctk.CTkFrame(
                self.scroll_frame,
                fg_color=C["white"],
                corner_radius=12,
                border_width=1,
                border_color=C["border"],
            )
            empty_card.pack(fill="x", pady=12, padx=4)
            ctk.CTkLabel(
                empty_card,
                text="Belum ada set soal di perpustakaan.",
                font=ctk.CTkFont(family=FONT_FAMILY, size=16, weight="bold"),
                text_color=C["text_primary"],
            ).pack(pady=(24, 6))
            ctk.CTkLabel(
                empty_card,
                text="Silakan klik '+ Impor Soal Baru' untuk memasukkan berkas JSON soal EPT Anda.",
                font=ctk.CTkFont(family=FONT_SMALL, size=13),
                text_color=C["text_muted"],
            ).pack(pady=(0, 24))
            return

        for item in sets:
            self._render_set_card(item)

    def _render_set_card(self, item: dict) -> None:
        card = ctk.CTkFrame(
            self.scroll_frame,
            fg_color=C["white"],
            corner_radius=12,
            border_width=1,
            border_color=C["border"],
        )
        card.pack(fill="x", pady=8, padx=4)

        left = ctk.CTkFrame(card, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True, padx=20, pady=16)

        ctk.CTkLabel(
            left,
            text=item["title"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=17, weight="bold"),
            text_color=C["text_primary"],
        ).pack(anchor="w")

        counts = item["counts"]
        detail = (
            f"Total: {item['total_questions']} soal  •  "
            f"SWE: {counts['structure_written_expression']}  •  "
            f"Reading: {counts['reading']}  •  "
            f"Listening: {counts['listening']}  •  "
            f"Asal: {item['origin']}"
        )
        ctk.CTkLabel(
            left,
            text=detail,
            font=ctk.CTkFont(family=FONT_SMALL, size=12),
            text_color=C["text_muted"],
        ).pack(anchor="w", pady=(4, 0))

        right = ctk.CTkFrame(card, fg_color="transparent")
        right.pack(side="right", padx=20, pady=16)

        sid = item["id"]
        ctk.CTkButton(
            right,
            text="Mode Latihan",
            width=125,
            height=36,
            fg_color=C["accent"],
            hover_color=C["accent_hover"],
            text_color=C["white"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            command=lambda s=sid: self.app.start_session(s, mode="practice"),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            right,
            text="Mode Simulasi",
            width=125,
            height=36,
            fg_color=C["white"],
            hover_color="#F1F5F9",
            border_width=1,
            border_color=C["border"],
            text_color=C["text_primary"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            command=lambda s=sid: self._try_start_simulation(s),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            right,
            text="Hapus",
            width=72,
            height=36,
            fg_color=C["danger_bg"],
            hover_color="#FECACA",
            text_color=C["danger"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            command=lambda s=sid, t=item["title"]: self._delete_set(s, t),
        ).pack(side="left", padx=(8, 0))

    def _try_start_simulation(self, set_id: str) -> None:
        loaded = self.app.repo.get_question_set(set_id)
        if not loaded:
            return
        _, doc = loaded
        elig = check_simulation_eligibility(doc)
        if not elig.eligible:
            show_warning(self, "Tidak Memenuhi Syarat Mode Simulasi", elig.warnings[0])
            return
        self.app.start_session(set_id, mode="simulation")

    def _delete_set(self, set_id: str, title: str) -> None:
        if ask_confirm(
            self,
            "Konfirmasi Hapus Set Soal",
            f"Apakah Anda yakin ingin menghapus set soal '{title}' beserta seluruh file audionya?",
            kind="warning",
            yes_text="Hapus Set",
            no_text="Batal",
        ):
            self.app.repo.delete_question_set(set_id)
            self.refresh()
