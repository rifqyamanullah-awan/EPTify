import customtkinter as ctk


def _extract_questions(doc: dict) -> list:
    """Mengumpulkan daftar soal secara berurutan dari dokumen JSON."""
    questions = []
    for section in doc.get("sections", []):
        sec_type = section.get("type", "umum")
        passages = {p["id"]: p for p in section.get("passages", [])}

        for item in section.get("items", []):
            passage_text = ""
            pid = item.get("passage_id")
            if pid and pid in passages:
                paragraphs = passages[pid].get("paragraphs", [])
                joined = [" ".join(p) if isinstance(p, list) else str(p) for p in paragraphs]
                passage_text = "\n\n".join(joined)

            stem = item.get("stem") or item.get("question") or ""
            if not stem and "segments" in item:
                parts = []
                for seg in item["segments"]:
                    if "key" in seg:
                        parts.append(f"[{seg['key']}: {seg['text']}]")
                    else:
                        parts.append(seg.get("text", ""))
                stem = "".join(parts)

            questions.append(
                {
                    "id": item.get("id", f"q_{len(questions)+1}"),
                    "section": sec_type,
                    "passage": passage_text,
                    "prompt": stem,
                    "choices": item.get("choices", {"A": "-", "B": "-", "C": "-", "D": "-"}),
                    "answer": item.get("answer", ""),
                    "explanation": item.get("explanation", "Tidak ada pembahasan."),
                }
            )

        for part in section.get("parts", []):
            for item in part.get("items", []):
                questions.append(
                    {
                        "id": item.get("id", f"q_{len(questions)+1}"),
                        "section": sec_type,
                        "passage": "",
                        "prompt": item.get("question", ""),
                        "choices": item.get("choices", {"A": "-", "B": "-", "C": "-", "D": "-"}),
                        "answer": item.get("answer", ""),
                        "explanation": item.get("explanation", "Tidak ada pembahasan."),
                    }
                )
    return questions


class SimulationScreen(ctk.CTkFrame):
    """Layar mode simulasi dengan pewaktu mundur dan tanpa umpan balik langsung."""

    def __init__(self, master, app=None, question_set=None):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.question_set = question_set or {}
        self.doc = self.question_set.get("document", {})
        self.questions = _extract_questions(self.doc)
        self.current_index = 0
        self.user_answers = {}
        self.remaining_seconds = max(len(self.questions) * 60, 120)
        self.timer_running = False

        self._show_intro()

    def _clear(self) -> None:
        for widget in self.winfo_children():
            widget.destroy()

    def _show_intro(self) -> None:
        self._clear()
        box = ctk.CTkFrame(
            self, fg_color=("#F8FAFC", "#2B2B2B"), border_width=1, border_color="#CBD5E1"
        )
        box.pack(expand=True, padx=40, pady=40)

        ctk.CTkLabel(
            box,
            text=f"Simulasi Ujian: {self.question_set.get('title', 'EPT')}",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(padx=30, pady=(24, 10))

        info_text = (
            f"Jumlah soal: {len(self.questions)} butir\n"
            f"Batas waktu: {self.remaining_seconds // 60} menit\n"
            "Urutan pengerjaan: Structure dan Written Expression, Reading, lalu Listening.\n"
            "Kunci jawaban dan pembahasan baru akan ditampilkan setelah ujian selesai."
        )
        ctk.CTkLabel(box, text=info_text, justify="left").pack(padx=30, pady=12)

        btn_row = ctk.CTkFrame(box, fg_color="transparent")
        btn_row.pack(pady=(12, 24))

        ctk.CTkButton(
            btn_row,
            text="Kembali",
            fg_color="#64748B",
            hover_color="#475569",
            command=lambda: self.app.show_screen("library") if self.app else None,
        ).pack(side="left", padx=8)

        if self.questions:
            ctk.CTkButton(
                btn_row,
                text="Mulai Simulasi Sekarang",
                fg_color="#1B4F9C",
                hover_color="#163E7A",
                command=self._start_exam,
            ).pack(side="left", padx=8)

    def _start_exam(self) -> None:
        self.timer_running = True
        self._render_question()
        self._tick()

    def _tick(self) -> None:
        if not self.timer_running or not self.winfo_exists():
            return
        if self.remaining_seconds <= 0:
            self._finish_exam()
            return
        self.remaining_seconds -= 1
        mins, secs = divmod(self.remaining_seconds, 60)
        if hasattr(self, "timer_label") and self.timer_label.winfo_exists():
            self.timer_label.configure(text=f"Sisa Waktu: {mins:02d}:{secs:02d}")
        self.after(1000, self._tick)

    def _render_question(self) -> None:
        self._clear()
        q = self.questions[self.current_index]

        # Bilah header kuning emas khas CBT LBI
        top_bar = ctk.CTkFrame(self, fg_color=("#E6B800", "#3A3214"), corner_radius=6)
        top_bar.pack(fill="x", padx=16, pady=(12, 8))

        ctk.CTkLabel(
            top_bar,
            text=f"Soal {self.current_index + 1} dari {len(self.questions)} | Bagian: {q['section']}",
            text_color=("#1E293B", "#F8FAFC"),
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(side="left", padx=14, pady=8)

        mins, secs = divmod(self.remaining_seconds, 60)
        self.timer_label = ctk.CTkLabel(
            top_bar,
            text=f"Sisa Waktu: {mins:02d}:{secs:02d}",
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#16A34A",
            text_color="#FFFFFF",
            corner_radius=6,
            padx=10,
            pady=4,
        )
        self.timer_label.pack(side="right", padx=14, pady=6)

        # Kartu soal putih bersih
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

        selected_var = ctk.StringVar(value=self.user_answers.get(q["id"], ""))
        for option_key in ["A", "B", "C", "D"]:
            option_text = q["choices"].get(option_key, "-")
            rb = ctk.CTkRadioButton(
                body,
                text=f"{option_key}. {option_text}",
                variable=selected_var,
                value=option_key,
                command=lambda qid=q["id"], k=option_key: self._record_answer(qid, k),
            )
            rb.pack(anchor="w", padx=18, pady=6)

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
                text="Selesai Ujian",
                fg_color="#16A34A",
                hover_color="#15803D",
                command=self._finish_exam,
            ).pack(side="right")

    def _record_answer(self, question_id: str, choice: str) -> None:
        self.user_answers[question_id] = choice

    def _prev_question(self) -> None:
        self.current_index -= 1
        self._render_question()

    def _next_question(self) -> None:
        self.current_index += 1
        self._render_question()

    def _finish_exam(self) -> None:
        self.timer_running = False
        if self.app:
            self.app.show_screen(
                "result",
                question_set=self.question_set,
                answers=self.user_answers,
            )