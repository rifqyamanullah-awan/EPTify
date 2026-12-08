from __future__ import annotations

from typing import TYPE_CHECKING
import customtkinter as ctk

from eptify.config import (
    COLOR_PALETTE as C,
    FONT_FAMILY,
    FONT_SMALL,
    KECEPATAN_SUARA_DEFAULT,
    PEMETAAN_SUARA_DEFAULT,
    PILIHAN_SUARA_TERSEDIA,
    load_settings,
    save_settings,
)
from eptify.ui.dialogs import show_info
from eptify.ui.widgets import CleanDropdown

if TYPE_CHECKING:
    from eptify.ui.app import EPTifyApp


class SettingsScreen(ctk.CTkFrame):
    def __init__(self, master: ctk.CTkBaseClass, app: "EPTifyApp") -> None:
        super().__init__(master, fg_color=C["bg_primary"], corner_radius=0)
        self.app = app
        self.settings = load_settings()

        self.man_var = ctk.StringVar(value=self.settings["voices"].get("man", PEMETAAN_SUARA_DEFAULT["man"]))
        self.woman_var = ctk.StringVar(value=self.settings["voices"].get("woman", PEMETAAN_SUARA_DEFAULT["woman"]))
        self.narrator_var = ctk.StringVar(
            value=self.settings["voices"].get("narrator", PEMETAAN_SUARA_DEFAULT["narrator"])
        )

        self._build_ui()

    def _build_ui(self) -> None:
        ctk.CTkLabel(
            self,
            text="Pengaturan Aplikasi",
            font=ctk.CTkFont(family=FONT_FAMILY, size=24, weight="bold"),
            text_color=C["text_primary"],
        ).pack(anchor="w", padx=28, pady=(24, 12))

        card = ctk.CTkFrame(
            self,
            fg_color=C["white"],
            corner_radius=12,
            border_width=1,
            border_color=C["border"],
        )
        card.pack(fill="x", padx=28, pady=8)

        ctk.CTkLabel(
            card,
            text="Pemetaan Suara Default edge-tts (Listening)",
            font=ctk.CTkFont(family=FONT_FAMILY, size=16, weight="bold"),
            text_color=C["text_primary"],
        ).pack(anchor="w", padx=20, pady=(16, 10))

        for label, var, vals in [
            (
                f"Pembicara Man (Kecepatan {KECEPATAN_SUARA_DEFAULT['man']}):",
                self.man_var,
                PILIHAN_SUARA_TERSEDIA["man"],
            ),
            (
                f"Pembicara Woman (Kecepatan {KECEPATAN_SUARA_DEFAULT['woman']}):",
                self.woman_var,
                PILIHAN_SUARA_TERSEDIA["woman"],
            ),
            (
                f"Pembicara Narrator (Kecepatan {KECEPATAN_SUARA_DEFAULT['narrator']}):",
                self.narrator_var,
                PILIHAN_SUARA_TERSEDIA["narrator"],
            ),
        ]:
            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=20, pady=6)
            ctk.CTkLabel(
                row,
                text=label,
                width=290,
                anchor="w",
                font=ctk.CTkFont(family=FONT_SMALL, size=13),
                text_color=C["text_primary"],
            ).pack(side="left")

            dd = CleanDropdown(
                row,
                values=vals,
                variable=var,
                width=280,
                height=36,
                show_arrow=True,
                font_size=13,
            )
            dd.pack(side="left")

        ctk.CTkButton(
            card,
            text="Simpan Pengaturan",
            height=38,
            fg_color=C["accent"],
            hover_color=C["accent_hover"],
            text_color=C["white"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            command=self._save,
        ).pack(anchor="w", padx=20, pady=(16, 20))

    def _save(self) -> None:
        self.settings["voices"] = {
            "man": self.man_var.get(),
            "woman": self.woman_var.get(),
            "narrator": self.narrator_var.get(),
        }
        self.settings["rates"] = dict(KECEPATAN_SUARA_DEFAULT)
        save_settings(self.settings)
        show_info(self, "Tersimpan", "Pengaturan suara edge-tts berhasil disimpan.")
