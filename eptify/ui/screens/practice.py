import customtkinter as ctk

from eptify.ui.screens.simulation import _extract_questions


class PracticeScreen(ctk.CTkFrame):
    """Layar mode latihan tanpa batas waktu dengan umpan balik langsung."""

    def __init__(self, master, app=None, question_set=None):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.question_set = question_set or {}
        self.questions = _extract_questions(self.question_set.get("document", {}))
        self.current_index = 0
        self.user_answers = {}

        if not self.questions:
            ctk.CTkLabel(
                self,
                text="Set soal ini tidak memiliki butir pertanyaan.",
                font=ctk.CTkFont(size=15),
            ).pack(expand=True)
            return

        self._render_question()

    def _clear(self) -> None:
        for widget in self.winfo_children():
            widget.destroy()

    def _render_question(self) -> None:
        self._clear()
        q = self.questions[self.current_index]

        top_bar = ctk.CTkFrame(self, fg_color=("#1B4F9C", "#162436"), corner_radius=6)
        top_bar.pack(fill="x", padx=16, pady=(12, 8))

        ctk.CTkLabel(
            top_bar,
            text=(
                f"Mode Latihan: {self.question_set.get('title', 'EPT')} | "
                f"Soal {self.current_index + 1} dari {len(self.questions)}"
            ),
            text_color="#FFFFFF",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(side="left", padx=14, pady=8)

        ctk.CTkButton(
            top_bar,
            text="Keluar Latihan",
            width=110,
            fg_color="#64748B",
            hover_color="#475569",
            command=lambda: self.app.show_screen("library") if self.app else None,
        ).pack(side="right", padx=12, pady=6)

        body = ctk.CTkScrollableFrame(
            self, fg_color=("#FFFFFF", "#2B2B2B"), border_width=1, border_color="#CBD5E1"
        )
        body.pack(fill="both", expand=True, padx=16, pady=8)

        if q["passage"]:
            ctk.CTkLabel(
                body,
                text="Teks Bacaan:",
                font=ctk.CTkFont(size=13, weight="bold"),
            ).pack(anchor="w", padx=12, pady=(8, 2))
            ctk.CTkLabel(
                body,
                text=q["passage"],
                wraplength=760,
                justify="left",
            ).pack(anchor="w", padx=12, pady=(0, 14))

        ctk.CTkLabel(
            body,
            text=q["prompt"],
            wraplength=760,
            justify="left",
            font=ctk.CTkFont(size=15),
        ).pack(anchor="w", padx=12, pady=(8, 12))

        chosen = self.user_answers.get(q["id"], "")
        selected_var = ctk.StringVar(value=chosen)
        for option_key in ["A", "B", "C", "D"]:
            option_text = q["choices"].get(option_key, "-")
            rb = ctk.CTkRadioButton(
                body,
                text=f"{option_key}. {option_text}",
                variable=selected_var,
                value=option_key,
                command=lambda qid=q["id"], k=option_key: self._select_answer(qid, k),
            )
            rb.pack(anchor="w", padx=18, pady=6)

        if chosen:
            is_correct = chosen == q["answer"]
            status_title = (
                f"Jawaban Anda Benar ({chosen})"
                if is_correct
                else f"Jawaban Anda Kurang Tepat ({chosen}) | Kunci Jawaban: {q['answer']}"
            )
            box_color = ("#DCFCE7", "#14532D") if is_correct else ("#FEE2E2", "#7F1D1D")
            text_color = ("#166534", "#BBF7D0") if is_correct else ("#991B1B", "#FECACA")

            fb_frame = ctk.CTkFrame(body, fg_color=box_color, corner_radius=8)
            fb_frame.pack(fill="x", padx=12, pady=(14, 10))

            ctk.CTkLabel(
                fb_frame,
                text=status_title,
                text_color=text_color,
                font=ctk.CTkFont(size=14, weight="bold"),
            ).pack(anchor="w", padx=14, pady=(10, 4))

            ctk.CTkLabel(
                fb_frame,
                text=f"Pembahasan: {q['explanation']}",
                wraplength=730,
                justify="left",
            ).pack(anchor="w", padx=14, pady=(0, 10))

        nav_bar = ctk.CTkFrame(self, fg_color="transparent")
        nav_bar.pack(fill="x", padx=16, pady=(6, 14))

        if self.current_index > 0:
            ctk.CTkButton(
                nav_bar,
                text="Sebelumnya",
                fg_color="#1B4F9C",
                hover_color="#163E7A",
                command=self._prev_question,
            ).pack(side="left")

        if self.current_index < len(self.questions) - 1:
            ctk.CTkButton(
                nav_bar,
                text="Selanjutnya",
                fg_color="#1B4F9C",
                hover_color="#163E7A",
                command=self._next_question,
            ).pack(side="right")
        else:
            ctk.CTkButton(
                nav_bar,
                text="Selesai Latihan & Lihat Skor",
                fg_color="#16A34A",
                hover_color="#15803D",
                command=self._finish_practice,
            ).pack(side="right")

    def _select_answer(self, question_id: str, choice: str) -> None:
        self.user_answers[question_id] = choice
        self._render_question()

    def _prev_question(self) -> None:
        self.current_index -= 1
        self._render_question()

    def _next_question(self) -> None:
        self.current_index += 1
        self._render_question()

    def _finish_practice(self) -> None:
        if self.app:
            self.app.show_screen(
                "result",
                question_set=self.question_set,
                answers=self.user_answers,
            )