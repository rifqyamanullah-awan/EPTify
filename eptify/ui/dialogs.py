from __future__ import annotations

import tkinter as tk
from typing import Literal
import customtkinter as ctk
from PIL import Image

from eptify.config import COLOR_PALETTE as C, FONT_FAMILY, FONT_SMALL, get_assets_dir

DialogKind = Literal["warning", "confirm", "info", "error"]

ICON_FILES: dict[DialogKind, str] = {
    "warning": "warning_icon.png",
    "confirm": "confirm_icon.png",
    "info": "info_icon.png",
    "error": "error_icon.png",
}


class LoadingOverlay(ctk.CTkFrame):
    def __init__(self, master: tk.Misc, title: str = "Memproses Data...", subtitle: str = "Mohon tunggu sebentar") -> None:
        super().__init__(master, fg_color="#E2E8F0", corner_radius=0)
        self.place(relx=0, rely=0, relwidth=1, relheight=1)

        card = ctk.CTkFrame(
            self,
            fg_color=C["white"],
            corner_radius=14,
            border_width=1,
            border_color=C["border"],
        )
        card.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            card,
            text=title,
            font=ctk.CTkFont(family=FONT_FAMILY, size=17, weight="bold"),
            text_color=C["text_primary"],
        ).pack(padx=36, pady=(24, 6))

        self.sub_label = ctk.CTkLabel(
            card,
            text=subtitle,
            font=ctk.CTkFont(family=FONT_SMALL, size=13),
            text_color=C["text_muted"],
        )
        self.sub_label.pack(padx=36, pady=(0, 14))

        self.bar = ctk.CTkProgressBar(
            card,
            width=280,
            height=8,
            mode="indeterminate",
            progress_color=C["accent"],
            fg_color="#E2E8F0",
        )
        self.bar.pack(padx=36, pady=(0, 24))
        self.bar.start()

    def update_message(self, subtitle: str) -> None:
        if self.winfo_exists():
            self.sub_label.configure(text=subtitle)

    def close(self) -> None:
        if self.winfo_exists():
            try:
                self.bar.stop()
            except Exception:
                pass
            self.destroy()


class CustomDialog(ctk.CTkToplevel):
    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        message: str,
        kind: DialogKind = "info",
        is_confirm: bool = False,
        yes_text: str = "Ya, Lanjutkan",
        no_text: str = "Batal",
        ok_text: str = "Mengerti",
    ) -> None:
        super().__init__(parent)
        self.result: bool = False
        self.title(title)
        self.configure(fg_color=C["bg_primary"])
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())

        card = ctk.CTkFrame(
            self,
            fg_color=C["white"],
            corner_radius=14,
            border_width=1,
            border_color=C["border"],
        )
        card.pack(fill="both", expand=True, padx=16, pady=16)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=22, pady=(20, 12))

        icon_path = get_assets_dir() / ICON_FILES.get(kind, "info_icon.png")
        if icon_path.exists():
            try:
                pil_img = Image.open(icon_path)
                ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(48, 48))
                icon_lbl = ctk.CTkLabel(top, text="", image=ctk_img)
                icon_lbl.image = ctk_img
                icon_lbl.pack(side="left", padx=(0, 16), anchor="n")
            except Exception:
                pass

        text_col = ctk.CTkFrame(top, fg_color="transparent")
        text_col.pack(side="left", fill="both", expand=True)

        ctk.CTkLabel(
            text_col,
            text=title,
            font=ctk.CTkFont(family=FONT_FAMILY, size=16, weight="bold"),
            text_color=C["text_primary"],
            anchor="w",
            justify="left",
        ).pack(fill="x", pady=(0, 6))

        ctk.CTkLabel(
            text_col,
            text=message,
            font=ctk.CTkFont(family=FONT_SMALL, size=13),
            text_color=C["text_muted"],
            wraplength=380,
            anchor="w",
            justify="left",
        ).pack(fill="x")

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=22, pady=(8, 18))

        if is_confirm:
            ctk.CTkButton(
                btn_row,
                text=yes_text,
                height=36,
                fg_color=C["accent"],
                hover_color=C["accent_hover"],
                text_color=C["white"],
                font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
                command=self._on_yes,
            ).pack(side="right", padx=(8, 0))

            ctk.CTkButton(
                btn_row,
                text=no_text,
                height=36,
                fg_color=C["white"],
                hover_color="#F1F5F9",
                border_width=1,
                border_color=C["border"],
                text_color=C["text_primary"],
                font=ctk.CTkFont(family=FONT_FAMILY, size=13),
                command=self._on_no,
            ).pack(side="right")
        else:
            ctk.CTkButton(
                btn_row,
                text=ok_text,
                height=36,
                width=110,
                fg_color=C["accent"],
                hover_color=C["accent_hover"],
                text_color=C["white"],
                font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
                command=self._on_yes,
            ).pack(side="right")

        self.protocol("WM_DELETE_WINDOW", self._on_no)
        self.update_idletasks()

        root = parent.winfo_toplevel()
        rx = root.winfo_rootx()
        ry = root.winfo_rooty()
        rw = root.winfo_width()
        rh = root.winfo_height()
        ww = self.winfo_reqwidth()
        wh = self.winfo_reqheight()
        x = rx + max(20, (rw - ww) // 2)
        y = ry + max(20, (rh - wh) // 2)
        self.geometry(f"+{x}+{y}")

        self.grab_set()
        self.focus_force()

    def _on_yes(self) -> None:
        self.result = True
        self.destroy()

    def _on_no(self) -> None:
        self.result = False
        self.destroy()


def show_info(parent: tk.Misc, title: str, message: str) -> None:
    dlg = CustomDialog(parent, title, message, kind="info", is_confirm=False)
    parent.wait_window(dlg)


def show_warning(parent: tk.Misc, title: str, message: str) -> None:
    dlg = CustomDialog(parent, title, message, kind="warning", is_confirm=False)
    parent.wait_window(dlg)


def show_error(parent: tk.Misc, title: str, message: str) -> None:
    dlg = CustomDialog(parent, title, message, kind="error", is_confirm=False)
    parent.wait_window(dlg)


def ask_confirm(
    parent: tk.Misc,
    title: str,
    message: str,
    kind: DialogKind = "confirm",
    yes_text: str = "Ya",
    no_text: str = "Batal",
) -> bool:
    dlg = CustomDialog(
        parent,
        title,
        message,
        kind=kind,
        is_confirm=True,
        yes_text=yes_text,
        no_text=no_text,
    )
    parent.wait_window(dlg)
    return dlg.result
