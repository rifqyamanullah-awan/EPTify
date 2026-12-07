from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any
import customtkinter as ctk

from eptify.config import COLOR_PALETTE as C, FONT_FAMILY, FONT_SMALL
from eptify.core.schemas.question_set import QuestionSetDocument
from eptify.core.scoring import AttemptScore, SECTION_LABELS, extract_all_items
from eptify.ui.dialogs import LoadingOverlay

if TYPE_CHECKING:
    from eptify.ui.app import EPTifyApp


class ResultScreen(ctk.CTkFrame):
    BATCH_SIZE = 15

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        app: "EPTifyApp",
        doc: QuestionSetDocument,
        answers: dict[str, str | None],
        score: AttemptScore,
        mode: str,
        loading_overlay: LoadingOverlay | None = None,
    ) -> None:
        super().__init__(master, fg_color=C["bg_primary"], corner_radius=0)
        self.app = app
        self.doc = doc
        self.answers = answers
        self.score = score
        self.mode = mode
        self._loading_overlay = loading_overlay

        self._flat_items = extract_all_items(self.doc)
        self._render_cursor = 0
        self._build_ui()

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=28, pady=(24, 10))

        mode_lbl = "Mode Simulasi" if self.mode == "simulation" else "Mode Latihan"
        ctk.CTkLabel(
            header,
            text=f"Ringkasan Hasil — {self.doc.title} ({mode_lbl})",
            font=ctk.CTkFont(family=FONT_FAMILY, size=22, weight="bold"),
            text_color=C["text_primary"],
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="Kembali ke Perpustakaan",
            height=38,
            fg_color=C["accent"],
            hover_color=C["accent_hover"],
            text_color=C["white"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            command=lambda: self.app.navigate("library"),
        ).pack(side="right")

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.pack(fill="both", expand=True, padx=24, pady=(4, 24))

        summary_card = ctk.CTkFrame(
            self.scroll,
            fg_color=C["white"],
            corner_radius=12,
            border_width=1,
            border_color=C["border"],
        )
        summary_card.pack(fill="x", pady=8)

        ctk.CTkLabel(
            summary_card,
            text=f"Skor Total: {self.score.total_correct} / {self.score.total_questions} ({self.score.percentage:.1f}%)",
            font=ctk.CTkFont(family=FONT_FAMILY, size=20, weight="bold"),
            text_color=C["accent"],
        ).pack(anchor="w", padx=20, pady=(16, 10))

        for sec in self.score.by_section:
            ctk.CTkLabel(
                summary_card,
                text=f"• {sec.label}: {sec.correct} dari {sec.total} benar ({sec.percentage:.1f}%)",
                font=ctk.CTkFont(family=FONT_SMALL, size=14),
                text_color=C["text_primary"],
            ).pack(anchor="w", padx=24, pady=3)

        ctk.CTkLabel(summary_card, text="", height=8).pack()

        ctk.CTkLabel(
            self.scroll,
            text="Pembahasan Lengkap Setiap Soal",
            font=ctk.CTkFont(family=FONT_FAMILY, size=17, weight="bold"),
            text_color=C["text_primary"],
        ).pack(anchor="w", pady=(16, 8))

        self.after(10, self._render_next_batch)

    def _render_next_batch(self) -> None:
        if not self.winfo_exists():
            return

        total = len(self._flat_items)
        end = min(total, self._render_cursor + self.BATCH_SIZE)

        if self._loading_overlay is not None:
            self._loading_overlay.update_message(f"Menyiapkan pembahasan soal {end} dari {total}...")

        for idx in range(self._render_cursor, end):
            self._render_single_result_card(idx + 1, self._flat_items[idx])

        self._render_cursor = end
        if self._render_cursor < total:
            self.after(15, self._render_next_batch)
        else:
            if self._loading_overlay is not None:
                self._loading_overlay.close()
                self._loading_overlay = None

    def _render_single_result_card(self, display_idx: int, entry: dict[str, Any]) -> None:
        item = entry["item"]
        fmt = entry["format"]
        qid = item.id
        user_ans = self.answers.get(qid)
        is_corr = self.score.item_results.get(qid, False)
        sec_lbl = SECTION_LABELS.get(entry["section_type"], entry["section_type"])

        card = ctk.CTkFrame(
            self.scroll,
            fg_color=C["white"],
            corner_radius=12,
            border_width=1,
            border_color=C["success"] if is_corr else C["danger"],
        )
        card.pack(fill="x", pady=8)

        badge_text = "BENAR" if is_corr else ("TIDAK DIJAWAB" if user_ans is None else "SALAH")
        badge_col = C["success"] if is_corr else C["danger"]
        ans_str = user_ans if user_ans else "-"

        top_row = ctk.CTkFrame(card, fg_color="transparent")
        top_row.pack(fill="x", padx=18, pady=(14, 6))

        ctk.CTkLabel(
            top_row,
            text=f"Soal #{display_idx} ({sec_lbl})  —  {badge_text}",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=badge_col,
        ).pack(side="left")

        ctk.CTkLabel(
            top_row,
            text=f"Jawaban Anda: {ans_str}   |   Kunci Jawaban: {item.answer}",
            font=ctk.CTkFont(family=FONT_SMALL, size=13, weight="bold"),
            text_color=C["text_primary"],
        ).pack(side="right")

        if fmt == "structure":
            stem_display = re.sub(r"_{3,}", "________", item.stem)
            ctk.CTkLabel(
                card,
                text=f"Pertanyaan: {stem_display}",
                wraplength=820,
                justify="left",
                font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
                text_color=C["text_primary"],
            ).pack(anchor="w", padx=18, pady=(2, 8))
            self._render_options_list(card, item.choices.model_dump(), user_ans, item.answer)

        elif fmt == "written_expression":
            parts: list[str] = []
            seg_map: dict[str, str] = {}
            for seg in item.segments:
                if seg.key:
                    parts.append(f"[{seg.key}: {seg.text}]")
                    seg_map[seg.key] = seg.text
                else:
                    parts.append(seg.text)
            ctk.CTkLabel(
                card,
                text=f"Kalimat: {''.join(parts)}",
                wraplength=820,
                justify="left",
                font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
                text_color=C["text_primary"],
            ).pack(anchor="w", padx=18, pady=(2, 8))
            self._render_options_list(card, seg_map, user_ans, item.answer)

        elif fmt == "reading":
            ctk.CTkLabel(
                card,
                text=f"Pertanyaan: {item.question}",
                wraplength=820,
                justify="left",
                font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
                text_color=C["text_primary"],
            ).pack(anchor="w", padx=18, pady=(2, 8))
            self._render_options_list(card, item.choices.model_dump(), user_ans, item.answer)

        else:
            script = entry["script"]
            script_box = ctk.CTkFrame(
                card,
                fg_color=C["bg_primary"],
                corner_radius=8,
                border_width=1,
                border_color=C["border"],
            )
            script_box.pack(fill="x", padx=18, pady=(2, 8))
            script_lines = [f"{t.speaker.capitalize()}: {t.text}" for t in script.turns]
            ctk.CTkLabel(
                script_box,
                text="Naskah Audio:\n" + "\n".join(script_lines),
                wraplength=790,
                justify="left",
                font=ctk.CTkFont(family=FONT_SMALL, size=12),
                text_color=C["text_muted"],
            ).pack(anchor="w", padx=12, pady=8)

            ctk.CTkLabel(
                card,
                text=f"Pertanyaan Narator: {item.question}",
                wraplength=820,
                justify="left",
                font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
                text_color=C["text_primary"],
            ).pack(anchor="w", padx=18, pady=(2, 8))
            self._render_options_list(card, item.choices.model_dump(), user_ans, item.answer)

        if item.explanation:
            exp_box = ctk.CTkFrame(card, fg_color=C["bg_primary"], corner_radius=8)
            exp_box.pack(fill="x", padx=18, pady=(6, 14))
            ctk.CTkLabel(
                exp_box,
                text=f"Pembahasan: {item.explanation}",
                wraplength=790,
                justify="left",
                font=ctk.CTkFont(family=FONT_SMALL, size=13),
                text_color=C["text_primary"],
            ).pack(anchor="w", padx=12, pady=10)
        else:
            ctk.CTkLabel(card, text="", height=6).pack()

    def _render_options_list(
        self,
        parent: ctk.CTkBaseClass,
        options: dict[str, str],
        user_ans: str | None,
        correct_ans: str | None,
    ) -> None:
        opts_frame = ctk.CTkFrame(parent, fg_color="transparent")
        opts_frame.pack(fill="x", padx=22, pady=(0, 6))

        for letter in ("A", "B", "C", "D"):
            val = options.get(letter, "")
            tags: list[str] = []
            col = C["text_primary"]
            bg = "transparent"
            weight = "normal"

            if letter == correct_ans:
                tags.append("Kunci Benar")
                col = C["success"]
                bg = C["success_bg"]
                weight = "bold"
            if letter == user_ans:
                tags.append("Jawaban Anda")
                if letter != correct_ans:
                    col = C["danger"]
                    bg = C["danger_bg"]
                    weight = "bold"

            suffix = f"   [{', '.join(tags)}]" if tags else ""
            row = ctk.CTkFrame(opts_frame, fg_color=bg, corner_radius=6)
            row.pack(fill="x", pady=2)
            ctk.CTkLabel(
                row,
                text=f"({letter})  {val}{suffix}",
                anchor="w",
                justify="left",
                wraplength=780,
                font=ctk.CTkFont(family=FONT_SMALL, size=13, weight=weight),
                text_color=col,
            ).pack(anchor="w", padx=10, pady=4)
