import customtkinter as ctk

from eptify.ui.screens.player.flow_layout import FlowFrame
from eptify.ui.theme import COLORS, FONTS

HINT_ONE_CHOICE = "✓  Anda harus memilih dengan tepat 1 pilihan"


def build_card_shell(parent, hint=HINT_ONE_CHOICE):
    """Banner hijau + kartu putih + label hasil. Mengembalikan (flow, result_label)."""
    banner = ctk.CTkFrame(
        parent, fg_color=COLORS["info_bg"], border_width=1,
        border_color=COLORS["info_border"], corner_radius=6,
    )
    banner.pack(fill="x", pady=(0, 12))
    ctk.CTkLabel(
        banner, text=hint, font=FONTS["header"], text_color=COLORS["info_text"]
    ).pack(anchor="w", padx=12, pady=6)

    card = ctk.CTkFrame(
        parent, fg_color=COLORS["card"], border_width=1,
        border_color=COLORS["card_border"], corner_radius=8,
    )
    card.pack(fill="x", pady=(0, 10))

    flow = FlowFrame(card)
    flow.pack(fill="x", padx=18, pady=20)

    result = ctk.CTkLabel(
        parent, text="", font=FONTS["feedback"], wraplength=500, justify="left"
    )
    result.pack(anchor="w", pady=(5, 10))

    last = {"width": 0}

    def on_resize(event):
        if event.width != last["width"]:
            last["width"] = event.width
            result.configure(wraplength=max(260, event.width - 25))

    card.bind("<Configure>", on_resize, add="+")
    return flow, result


def show_feedback(label, question, letter, mode):
    """Tampilkan benar/salah + pembahasan (hanya di mode latihan)."""
    if mode != "latihan":
        label.configure(text="")
        return
    key = question.get("answer")
    explanation = question.get("explanation", "Tidak ada pembahasan.")
    if letter == key:
        label.configure(text=f"Benar! {explanation}", text_color=COLORS["correct"])
    else:
        label.configure(
            text=f"Salah! Jawaban yang benar adalah ({key}). {explanation}",
            text_color=COLORS["wrong"],
        )