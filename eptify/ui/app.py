"""Jendela utama dan navigasi aplikasi."""

import customtkinter as ctk
from eptify.config import load_settings


class EPTifyApp(ctk.CTk):
    """Jendela utama aplikasi EPTify."""

    def __init__(self):
        super().__init__()
        settings = load_settings()
        ctk.set_appearance_mode(settings.get("theme", "Light"))
        ctk.set_default_color_theme("blue")

        self.title("EPTify - Latihan Ujian EPT")
        self.geometry("1080x680")
        self.minsize(900, 580)
        self.configure(fg_color=("#F3F4F6", "#1E1E1E"))

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Panel menu di sisi kiri (nuansa biru LBI)
        self.sidebar = ctk.CTkFrame(
            self, width=215, corner_radius=0, fg_color=("#1B4F9C", "#162436")
        )
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        title_label = ctk.CTkLabel(
            self.sidebar,
            text="EPTify",
            text_color="#FFFFFF",
            font=ctk.CTkFont(size=24, weight="bold"),
        )
        title_label.pack(pady=(24, 4))

        subtitle_label = ctk.CTkLabel(
            self.sidebar,
            text="Persiapan Tes EPT",
            font=ctk.CTkFont(size=12),
            text_color="#E6B800",
        )
        subtitle_label.pack(pady=(0, 24))

        self.btn_library = ctk.CTkButton(
            self.sidebar,
            text="Perpustakaan",
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            text_color="#FFFFFF",
            command=lambda: self.show_screen("library"),
        )
        self.btn_library.pack(pady=6, padx=16, fill="x")

        self.btn_importer = ctk.CTkButton(
            self.sidebar,
            text="Impor Soal",
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            text_color="#FFFFFF",
            command=lambda: self.show_screen("importer"),
        )
        self.btn_importer.pack(pady=6, padx=16, fill="x")

        self.btn_settings = ctk.CTkButton(
            self.sidebar,
            text="Pengaturan",
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            text_color="#FFFFFF",
            command=lambda: self.show_screen("settings"),
        )
        self.btn_settings.pack(pady=6, padx=16, fill="x")

        # Area konten utama di sisi kanan (latar putih bersih)
        self.content_area = ctk.CTkFrame(
            self, corner_radius=10, fg_color=("#FFFFFF", "#242424")
        )
        self.content_area.grid(row=0, column=1, sticky="nsew", padx=16, pady=16)
        self.current_screen = None

        self.show_screen("library")

    def show_screen(self, name: str, **kwargs) -> None:
        """Menghapus layar aktif dan menampilkan layar tujuan."""
        if self.current_screen is not None:
            self.current_screen.destroy()
            self.current_screen = None

        try:
            if name == "settings":
                from eptify.ui.screens.settings import SettingsScreen
                self.current_screen = SettingsScreen(self.content_area, app=self)
            elif name == "importer":
                from eptify.ui.screens.importer import ImporterScreen
                self.current_screen = ImporterScreen(self.content_area, app=self)
            elif name == "simulation":
                from eptify.ui.screens.simulation import SimulationScreen
                self.current_screen = SimulationScreen(
                    self.content_area,
                    app=self,
                    question_set=kwargs.get("question_set", {}),
                )
            elif name == "result":
                from eptify.ui.screens.result import ResultScreen
                self.current_screen = ResultScreen(
                    self.content_area,
                    app=self,
                    question_set=kwargs.get("question_set", {}),
                    answers=kwargs.get("answers", {}),
                )
            else:
                from eptify.ui.screens.library import LibraryScreen
                self.current_screen = LibraryScreen(self.content_area, app=self)
        except ModuleNotFoundError as exc:
            placeholder = ctk.CTkFrame(self.content_area, fg_color="transparent")
            ctk.CTkLabel(
                placeholder,
                text=f"Layar '{name}' belum dibuat ({exc.name}).",
                font=ctk.CTkFont(size=15),
            ).pack(expand=True)
            self.current_screen = placeholder

        self.current_screen.pack(fill="both", expand=True)