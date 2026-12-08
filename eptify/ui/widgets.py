from __future__ import annotations

import tkinter as tk
from typing import Callable
import customtkinter as ctk

from eptify.config import COLOR_PALETTE as C, FONT_FAMILY


class CleanDropdown(ctk.CTkFrame):
    def __init__(
        self,
        master: tk.Misc,
        values: list[str],
        variable: ctk.StringVar | None = None,
        width: int = 230,
        height: int = 36,
        show_arrow: bool = True,
        font_size: int = 13,
        bold: bool = False,
        fg_color: str = C["white"],
        text_color: str = C["text_primary"],
        border_color: str = C["border"],
        command: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(
            master,
            width=width,
            height=height,
            corner_radius=8,
            fg_color=fg_color,
            border_width=1,
            border_color=border_color,
        )
        self.pack_propagate(False)

        self._values = list(values)
        self._variable = variable or ctk.StringVar(value=self._values[0] if self._values else "")
        self._show_arrow = show_arrow
        self._font_size = font_size
        self._bold = bold
        self._fg_color = fg_color
        self._text_color = text_color
        self._border_color = border_color
        self._command = command
        self._state = "normal"
        self._popup: ctk.CTkToplevel | None = None

        self._inner = ctk.CTkFrame(self, fg_color="transparent")
        self._inner.pack(fill="both", expand=True, padx=10, pady=2)

        self._lbl = ctk.CTkLabel(
            self._inner,
            textvariable=self._variable,
            anchor="w",
            text_color=self._text_color,
            font=ctk.CTkFont(
                family=FONT_FAMILY,
                size=self._font_size,
                weight="bold" if self._bold else "normal",
            ),
        )
        self._lbl.pack(side="left", fill="both", expand=True)

        self._arrow_lbl: ctk.CTkLabel | None = None
        if self._show_arrow:
            self._arrow_lbl = ctk.CTkLabel(
                self._inner,
                text="▾",
                width=18,
                anchor="e",
                text_color=C["text_muted"],
                font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            )
            self._arrow_lbl.pack(side="right", padx=(4, 0))

        self._bind_clicks(self)
        self._bind_clicks(self._inner)
        self._bind_clicks(self._lbl)
        if self._arrow_lbl is not None:
            self._bind_clicks(self._arrow_lbl)

    def _bind_clicks(self, widget: tk.Misc) -> None:
        widget.bind("<Button-1>", self._toggle_popup)
        widget.bind("<Enter>", self._on_enter)
        widget.bind("<Leave>", self._on_leave)

    def _on_enter(self, _event: tk.Event) -> None:
        if self._state == "normal":
            self.configure(border_color=C["accent"], cursor="hand2")
            self._lbl.configure(cursor="hand2")

    def _on_leave(self, _event: tk.Event) -> None:
        if self._state == "normal":
            self.configure(border_color=self._border_color, cursor="arrow")
            self._lbl.configure(cursor="arrow")

    def configure_style(
        self,
        fg_color: str | None = None,
        text_color: str | None = None,
        border_color: str | None = None,
        bold: bool | None = None,
        state: str | None = None,
    ) -> None:
        if fg_color is not None:
            self._fg_color = fg_color
            self.configure(fg_color=fg_color)
        if text_color is not None:
            self._text_color = text_color
            self._lbl.configure(text_color=text_color)
        if border_color is not None:
            self._border_color = border_color
            self.configure(border_color=border_color)
        if bold is not None:
            self._bold = bold
            self._lbl.configure(
                font=ctk.CTkFont(
                    family=FONT_FAMILY,
                    size=self._font_size,
                    weight="bold" if bold else "normal",
                )
            )
        if state is not None:
            self._state = state
            if state == "disabled":
                self.configure(cursor="arrow")
                self._lbl.configure(cursor="arrow")

    def _close_popup(self) -> None:
        if self._popup is not None and self._popup.winfo_exists():
            try:
                self._popup.grab_release()
            except Exception:
                pass
            self._popup.destroy()
        self._popup = None

    def _toggle_popup(self, _event: tk.Event | None = None) -> None:
        if self._state != "normal":
            return
        if self._popup is not None and self._popup.winfo_exists():
            self._close_popup()
            return
        self._open_popup()

    def _open_popup(self) -> None:
        self.update_idletasks()
        popup = ctk.CTkToplevel(self)
        popup.overrideredirect(True)
        popup.configure(fg_color=C["border"])
        popup.transient(self.winfo_toplevel())
        self._popup = popup

        container = ctk.CTkFrame(
            popup,
            fg_color=C["white"],
            corner_radius=8,
            border_width=1,
            border_color=C["border"],
        )
        container.pack(fill="both", expand=True, padx=1, pady=1)

        cur_val = self._variable.get()
        item_h = 34
        total_h = len(self._values) * (item_h + 2) + 8
        req_w = max(self.winfo_width(), 200)

        for val in self._values:
            is_selected = val == cur_val
            opt_btn = ctk.CTkButton(
                container,
                text=val,
                anchor="w",
                height=item_h,
                corner_radius=6,
                fg_color="#EFF6FF" if is_selected else C["white"],
                hover_color="#DBEAFE",
                text_color=C["accent"] if is_selected else C["text_primary"],
                font=ctk.CTkFont(
                    family=FONT_FAMILY,
                    size=self._font_size,
                    weight="bold" if is_selected else "normal",
                ),
                command=lambda v=val: self._select_value(v),
            )
            opt_btn.pack(fill="x", padx=4, pady=1)

        rx = self.winfo_rootx()
        ry = self.winfo_rooty() + self.winfo_height() + 3
        screen_h = self.winfo_screenheight()
        if ry + total_h > screen_h - 30:
            ry = max(10, self.winfo_rooty() - total_h - 3)

        popup.geometry(f"{req_w}x{total_h}+{rx}+{ry}")
        popup.lift()
        popup.focus_force()
        popup.grab_set()
        popup.bind("<Escape>", lambda _e: self._close_popup())
        popup.bind("<Button-1>", self._on_popup_outside_click)

    def _on_popup_outside_click(self, event: tk.Event) -> None:
        if self._popup is None or not self._popup.winfo_exists():
            return
        px = self._popup.winfo_rootx()
        py = self._popup.winfo_rooty()
        pw = self._popup.winfo_width()
        ph = self._popup.winfo_height()
        if not (px <= event.x_root <= px + pw and py <= event.y_root <= py + ph):
            self._close_popup()

    def _select_value(self, val: str) -> None:
        self._variable.set(val)
        self._close_popup()
        if self._command:
            self._command(val)
