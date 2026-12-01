import re

import customtkinter as ctk

from eptify.ui.screens.player.card_common import build_card_shell, show_feedback
from eptify.ui.theme import COLORS, FONTS

BLANK_PATTERN = re.compile(r"_{3,}|\.{3,}")
PLACEHOLDER = "Pilih jawaban..."


def render_structure_card(parent, question, user_answers, mode="latihan", on_answer=None):
    qid = question["id"]
    flow, result = build_card_shell(parent)

    # label dropdown -> huruf, mis. "(A) sleep" -> "A"
    options = {f"({k}) {v}": k for k, v in question["choices"].items()}
    longest = max(len(text) for text in options)

    dropdown = ctk.CTkOptionMenu(
        flow,
        values=list(options),
        font=FONTS["body"],
        dropdown_font=FONTS["body"],
        fg_color=COLORS["dropdown"],
        button_color=COLORS["dropdown_button"],
        button_hover_color=COLORS["dropdown_hover"],
        text_color=COLORS["text"],
        dropdown_fg_color=COLORS["card"],
        dropdown_text_color=COLORS["text"],
        width=min(420, max(190, longest * 9 + 40)),
        height=30,
        dynamic_resizing=False,
        command=lambda label: choose(options[label]),
    )

    def choose(letter, notify=True):
        user_answers[qid] = letter
        show_feedback(result, question, letter, mode)
        if notify and on_answer:
            on_answer(qid, letter)

    # kalimat dipecah di titik-titik; dropdown menggantikan tempat kosong
    parts = BLANK_PATTERN.split(question["stem"], maxsplit=1)
    for word in parts[0].split():
        flow.add_word(word)
    flow.add(dropdown)
    if len(parts) == 2:
        for word in parts[1].split():
            flow.add_word(word)

    previous = user_answers.get(qid)
    if previous in question["choices"]:
        dropdown.set(f"({previous}) {question['choices'][previous]}")
        choose(previous, notify=False)
    else:
        dropdown.set(PLACEHOLDER)