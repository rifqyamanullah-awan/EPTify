import customtkinter as ctk

EPT_SECTION_RULES = [
    ("structure_written_expression", "Structure and Written Expression", 40, 25 * 60),
    ("reading", "Reading", 50, 55 * 60),
    ("listening", "Listening", 50, 35 * 60),
]


def _extract_questions(doc: dict) -> list:
    """Mengumpulkan daftar soal dari dokumen JSON."""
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
                    "id": item.get("id", f"q_{len(questions) + 1}"),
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
                        "id": item.get("id", f"q_{len(questions) + 1}"),
                        "section": sec_type,
                        "passage": "",
                        "prompt": item.get("question", ""),
                        "choices": item.get("choices", {"A": "-", "B": "-", "C": "-", "D": "-"}),
                        "answer": item.get("answer", ""),
                        "explanation": item.get("explanation", "Tidak ada pembahasan."),
                    }
                )
    return questions


def check_ept_standard(doc: dict) -> tuple[bool, list[str]]:
    """Memeriksa apakah jumlah soal per bagian memenuhi standar EPT."""
    questions = _extract_questions(doc)
    counts = {}
    for q in questions:
        sec = q["section"]
        counts[sec] = counts.get(sec, 0) + 1

    mismatches = []
    for sec_key, sec_label, expected_count, _duration in EPT_SECTION_RULES:
        actual = counts.get(sec_key, 0)
        if actual != expected_count:
            mismatches.append(f"{sec_label}: {actual} soal, standar {expected_count} soal")

    return len(mismatches) == 0, mismatches


class SimulationScreen(ctk.CTkFrame):
    """Layar mode simulasi standar EPT dengan pewaktu per bagian dan tanpa kembali."""

    def __init__(self, master, app=None, question_set=None):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.question_set = question_set or {}
        self.doc = self.question_set.get("document", {})
        self.is_standard, self.mismatches = check_ept_standard(self.doc)

        all_questions = _extract_questions(self.doc)
        self.section_queues = []
        for sec_key, sec_label, _expected, duration in EPT_SECTION_RULES:
            sec_items = [q for q in all_questions if q["section"] == sec_key]
            if sec_items:
                self.section_queues.append(
                    {
                        "key": sec_key,
                        "label": sec_label,
                        "duration": duration,
                        "questions": sec_items,
                    }
                )

        self.section_index = 0
        self.question_index = 0
        self.user_answers = {}
        self.remaining_seconds = 0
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
            text=f"Simulasi Ujian EPT: {self.question_set.get('title', 'EPT')}",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(padx=30, pady=(24, 10))

        if not self.is_standard:
            detail = "\n".join(f"- {item}" for item in self.mismatches)
            warning_text = (
                "Set soal ini tidak memenuhi standar jumlah soal simulasi EPT:\n"
                f"{detail}\n\n"
                "Silakan gunakan Mode Latihan untuk mengerjakan set soal ini."
            )
            ctk.CTkLabel(
                box, text=warning_text, justify="left", text_color="#DC2626"
            ).pack(padx=30, pady=12)

            btn_row = ctk.CTkFrame(box, fg_color="transparent")
            btn_row.pack(pady=(12, 24))

            ctk.CTkButton(
                btn_row,
                text="Kembali ke Perpustakaan",
                fg_color="#64748B",
                command=lambda: self.app.show_screen("library") if self.app else None,
            ).pack(side="left", padx=8)

            ctk.CTkButton(
                btn_row,
                text="Buka Mode Latihan",
                fg_color="#1B4F9C",
                command=lambda: self.app.show_screen(
                    "practice", question_set=self.question_set
                )
                if self.app
                else None,
            ).pack(side="left", padx=8)
            return

        info_text = (
            "Aturan Simulasi Standar EPT:\n"
            "1. Structure and Written Expression: 40 soal - waktu 25 menit\n"
            "2. Reading: 50 soal - waktu 55 menit\n"
            "3. Listening: 50 soal - waktu 35 menit\n\n"
            "Perhatian: Waktu berjalan mundur per bagian dan otomatis berpindah ke bagian\n"
            "berikutnya saat waktu habis. Anda tidak dapat kembali ke soal atau bagian sebelumnya."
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

        ctk.CTkButton(
            btn_row,
            text="Mulai Simulasi Sekarang",
            fg_color="#1B4F9C",
            hover_color="#163E7A",
            command=self._start_exam,
        ).pack(side="left", padx=8)

    def _start_exam(self) -> None:
        self.section_index = 0
        self.question_index = 0
        self.remaining_seconds = self.section_queues[0]["duration"]
        self.timer_running = True
        self._render_question()
        self._tick()

    def _advance_section(self) -> None:
        if self.section_index + 1 < len(self.section_queues):
            self.section_index += 1
            self.question_index = 0
            self.remaining_seconds = self.section_queues[self.section_index]["duration"]
            self._render_question()
        else:
            self._finish_exam()

    def _tick(self) -> None:
        if not self.timer_running or not self.winfo_exists():
            return
        if self.remaining_seconds <= 0:
            self._advance_section()
            if self.timer_running:
                self.after(1000, self._tick)
            return
        self.remaining_seconds -= 1
        mins, secs = divmod(self.remaining_seconds, 60)
        if hasattr(self, "timer_label") and self.timer_label.winfo_exists():
            self.timer_label.configure(text=f"Sisa Waktu Bagian: {mins:02d}:{secs:02d}")
        self.after(1000, self._tick)

    def _render_question(self) -> None:
        self._clear()
        current_sec = self.section_queues[self.section_index]
        sec_questions = current_sec["questions"]
        q = sec_questions[self.question_index]

        top_bar = ctk.CTkFrame(self, fg_color=("#E6B800", "#3A3214"), corner_radius=6)
        top_bar.pack(fill="x", padx=16, pady=(12, 8))

        ctk.CTkLabel(
            top_bar,
            text=(
                f"Bagian {self.section_index + 1}/{len(self.section_queues)}: "
                f"{current_sec['label']} | Soal {self.question_index + 1} dari {len(sec_questions)}"
            ),
            text_color=("#1E293B", "#F8FAFC"),
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(side="left", padx=14, pady=8)

        mins, secs = divmod(self.remaining_seconds, 60)
        self.timer_label = ctk.CTkLabel(
            top_bar,
            text=f"Sisa Waktu Bagian: {mins:02d}:{secs:02d}",
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#16A34A",
            text_color="#FFFFFF",
            corner_radius=6,
            padx=10,
            pady=4,
        )
        self.timer_label.pack(side="right", padx=14, pady=6)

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

        is_last_in_section = self.question_index == len(sec_questions) - 1
        is_last_section = self.section_index == len(self.section_queues) - 1

        if not is_last_in_section:
            ctk.CTkButton(
                nav_bar,
                text="Soal Selanjutnya",
                fg_color="#1B4F9C",
                hover_color="#163E7A",
                command=self._next_question,
            ).pack(side="right")
        elif not is_last_section:
            ctk.CTkButton(
                nav_bar,
                text="Lanjut ke Bagian Berikutnya",
                fg_color="#D97706",
                hover_color="#B45309",
                command=self._advance_section,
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

    def _next_question(self) -> None:
        self.question_index += 1
        self._render_question()

    def _finish_exam(self) -> None:
        self.timer_running = False
        if self.app:
            self.app.show_screen(
                "result",
                question_set=self.question_set,
                answers=self.user_answers,
            )