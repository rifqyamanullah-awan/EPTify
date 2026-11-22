"""Jendela utama dan navigasi aplikasi."""

import customtkinter as ctk


def run_app() -> None:
    """Buka jendela utama EPTify."""
    ctk.set_appearance_mode("System")
    ctk.set_default_color_theme("blue")

    app = ctk.CTk()
    app.title("EPTify")
    app.geometry("640x480")

    label = ctk.CTkLabel(app, text="Halo EPTify")
    label.pack(pady=20)

    app.mainloop()
