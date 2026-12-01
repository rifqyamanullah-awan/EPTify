"""Layar pengaturan aplikasi."""
import customtkinter as ctk

from eptify.config import load_settings, save_settings


class SettingsScreen(ctk.CTkFrame):
    """Layar pengaturan tema tampilan dan konfigurasi AI."""

    def __init__(self, master, app=None):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.settings = load_settings()

        ctk.CTkLabel(
            self,
            text="Pengaturan Aplikasi",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(anchor="w", padx=20, pady=(20, 16))

        form = ctk.CTkFrame(self)
        form.pack(fill="x", padx=20, pady=8)

        ctk.CTkLabel(form, text="Tema Tampilan:").grid(
            row=0, column=0, sticky="w", padx=16, pady=12
        )
        self.theme_var = ctk.StringVar(value=self.settings.get("theme", "System"))
        self.theme_menu = ctk.CTkOptionMenu(
            form,
            values=["System", "Light", "Dark"],
            variable=self.theme_var,
        )
        self.theme_menu.grid(row=0, column=1, sticky="w", padx=16, pady=12)

        ctk.CTkLabel(form, text="Kunci API AI:").grid(
            row=1, column=0, sticky="w", padx=16, pady=12
        )
        self.api_key_entry = ctk.CTkEntry(form, width=360, show="*")
        self.api_key_entry.insert(0, self.settings.get("api_key", ""))
        self.api_key_entry.grid(row=1, column=1, sticky="w", padx=16, pady=12)

        ctk.CTkLabel(form, text="Alamat Penyedia:").grid(
            row=2, column=0, sticky="w", padx=16, pady=12
        )
        self.base_url_entry = ctk.CTkEntry(
            form, width=360, placeholder_text="Contoh: https://api.groq.com/openai/v1"
        )
        self.base_url_entry.insert(0, self.settings.get("base_url", ""))
        self.base_url_entry.grid(row=2, column=1, sticky="w", padx=16, pady=12)

        ctk.CTkLabel(form, text="Nama Model AI:").grid(
            row=3, column=0, sticky="w", padx=16, pady=12
        )
        self.model_entry = ctk.CTkEntry(
            form, width=360, placeholder_text="Contoh: llama-3.3-70b-versatile"
        )
        self.model_entry.insert(0, self.settings.get("model_name", ""))
        self.model_entry.grid(row=3, column=1, sticky="w", padx=16, pady=12)

        ctk.CTkLabel(form, text="Batas Pemakaian Harian:").grid(
            row=4, column=0, sticky="w", padx=16, pady=12
        )
        self.limit_entry = ctk.CTkEntry(form, width=120)
        self.limit_entry.insert(0, str(self.settings.get("daily_limit", 20)))
        self.limit_entry.grid(row=4, column=1, sticky="w", padx=16, pady=12)

        self.status_label = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=13))
        self.status_label.pack(anchor="w", padx=20, pady=(12, 6))

        ctk.CTkButton(
            self,
            text="Simpan Pengaturan",
            command=self._handle_save,
        ).pack(anchor="w", padx=20, pady=8)

    def _handle_save(self) -> None:
        raw_limit = self.limit_entry.get().strip()
        if not raw_limit.isdigit() or int(raw_limit) <= 0:
            self.status_label.configure(
                text="Galat: Batas pemakaian harian harus berupa bilangan bulat positif.",
                text_color="#E74C3C",
            )
            return

        new_settings = {
            "theme": self.theme_var.get(),
            "api_key": self.api_key_entry.get().strip(),
            "base_url": self.base_url_entry.get().strip(),
            "model_name": self.model_entry.get().strip(),
            "daily_limit": int(raw_limit),
        }
        save_settings(new_settings)
        ctk.set_appearance_mode(new_settings["theme"])
        self.status_label.configure(
            text="Pengaturan berhasil disimpan ke perangkat Anda.",
            text_color="#2ECC71",
        )