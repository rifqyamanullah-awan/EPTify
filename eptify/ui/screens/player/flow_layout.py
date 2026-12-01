import tkinter as tk
import customtkinter as ctk

from eptify.ui.theme import COLORS, FONTS


class FlowFrame(ctk.CTkFrame):
    """Wadah yang menyusun widget mengalir ke kanan lalu turun baris otomatis."""

    def __init__(self, parent, v_gap=3, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self._items = []
        self._rows = []
        self._v_gap = v_gap
        self._last_width = 0
        self._job = None
        self.bind("<Configure>", self._on_configure)

    def add(self, widget):
        """Daftarkan widget (harus anak dari FlowFrame ini)."""
        self._items.append(widget)

    def add_word(self, word, font=None, color=None):
        label = ctk.CTkLabel(
            self,
            text=f"{word} ",
            font=font or FONTS["question"],
            text_color=color or COLORS["text"],
        )
        self.add(label)

    def _on_configure(self, event):
        # hanya susun ulang kalau LEBAR berubah (tinggi berubah akibat susunan sendiri)
        if event.width == self._last_width:
            return
        self._last_width = event.width
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(20, self.relayout)

    
    def relayout(self):
        self._job = None
        self.update_idletasks()
        max_width = max(self._last_width, 1)

        # lepas widget dari baris lama, lalu buang bingkai baris lama
        for widget in self._items:
            widget.pack_forget()
        for row in self._rows:
            row.destroy()
        self._rows = []

        row = None
        used = 0
        for widget in self._items:
            need = widget.winfo_reqwidth()
            if row is None or used + need > max_width:
                row = ctk.CTkFrame(self, fg_color="transparent")
                # bingkai baris harus di bawah widget, kalau tidak widget tertutup
                tk.Misc.lower(row)
                row.pack(anchor="w", pady=self._v_gap)
                self._rows.append(row)
                used = 0
            widget.pack(in_=row, side="left")
            used += need