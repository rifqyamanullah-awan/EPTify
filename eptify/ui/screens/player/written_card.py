import customtkinter as ctk

from eptify.ui.screens.player.card_common import build_card_shell, show_feedback
from eptify.ui.theme import COLORS, FONTS


def render_written_card(parent, question, user_answers, mode="latihan", on_answer=None):
    qid = question["id"]
    flow, result = build_card_shell(parent)
    boxes = {}

    def choose(letter, notify=True):
        # memilih bagian lain menggantikan pilihan sebelumnya
        for key, box in boxes.items():
            box.select() if key == letter else box.deselect()
        user_answers[qid] = letter
        show_feedback(result, question, letter, mode)
        if notify and on_answer:
            on_answer(qid, letter)

    for segment in question["segments"]:
        key = segment.get("key")
        if key is None:
            for word in segment["text"].split():
                flow.add_word(word)
            continue
        box = ctk.CTkCheckBox(
            flow,
            text=f"({key}) {segment['text']}",
            font=FONTS["question_underline"],
            text_color=COLORS["text"],
            fg_color=COLORS["check_fill"],
            hover_color=COLORS["check_hover"],
            checkmark_color="#FFFFFF",
            checkbox_width=15,
            checkbox_height=15,
            corner_radius=2,
            border_width=1.5,
            border_color=COLORS["check_border"],
            command=lambda k=key: choose(k),
        )
        boxes[key] = box
        flow.add(box)

    previous = user_answers.get(qid)
    if previous in boxes:
        choose(previous, notify=False)