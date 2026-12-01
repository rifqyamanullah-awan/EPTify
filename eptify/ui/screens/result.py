"""Layar hasil percobaan."""
import customtkinter as ctk

from eptify.ui.screens.simulation import _extract_questions


def _score_adapter(questions: list, answers: dict) -> dict:
    """Memanggil score_attempt milik Peran A jika sudah tersedia."""
    try:
        from eptify.core.scoring import score_attempt
        return score_attempt(questions, answers)
    except ImportError:
        by_section = {}
        total_correct = 0
        for q in questions:
            sec = q["section"]
            by_section.setdefault(sec, {"correct": 0, "total": 0})
            by_section[sec]["total"] += 1
            if answers.get(q["id"]) == q["answer"]:
                by_section[sec]["correct"] += 1
                total_correct += 1
        return {
            "total_correct": total_correct,
            "total_questions": len(questions),
            "by_section": by_section,
        }


class ResultScreen(ctk.CTkFrame):
    """Layar hasil pengerjaan ujian beserta daftar pembahasan tiap soal."""

    def __init__(self, master, app=None, question_set=None, answers=None):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.question_set = question_set or {}
        self.answers = answers or {}
        self.questions = _extract_questions(self.question_set.get("document", {}))
        score_data = _score_adapter(self.questions, self.answers)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(20, 10))

        ctk.CTkLabel(
            header,
            text=f"Hasil Ujian: {self.question_set.get('title', 'EPT')}",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="Kembali ke Perpustakaan",
            command=lambda: self.app.show_screen("library") if self.app else None,
        ).pack(side="right")

        summary_card = ctk.CTkFrame(self)
        summary_card.pack(fill="x", padx=20, pady=8)

        total_c = score_data.get("total_correct", 0)
        total_q = score_data.get("total_questions", len(self.questions))
        lines = [f"Skor Total: {total_c} benar dari {total_q} soal"]
        for sec_name, stats in score_data.get("by_section", {}).items():
            lines.append(f"- Bagian {sec_name}: {stats['correct']} dari {stats['total']}")

        ctk.CTkLabel(
            summary_card,
            text="\n".join(lines),
            justify="left",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(anchor="w", padx=16, pady=12)

        scroll = ctk.CTkScrollableFrame(self)
        scroll.pack(fill="both", expand=True, padx=20, pady=(8, 20))

        for idx, q in enumerate(self.questions, start=1):
            user_ans = self.answers.get(q["id"], "Tidak dijawab")
            is_correct = user_ans == q["answer"]
            status_text = "Benar" if is_correct else "Salah"
            status_color = "#2ECC71" if is_correct else "#E74C3C"

            item_card = ctk.CTkFrame(scroll)
            item_card.pack(fill="x", pady=6, padx=4)

            ctk.CTkLabel(
                item_card,
                text=f"Soal {idx} [{status_text}]",
                text_color=status_color,
                font=ctk.CTkFont(size=14, weight="bold"),
            ).pack(anchor="w", padx=14, pady=(10, 4))

            ctk.CTkLabel(
                item_card,
                text=q["prompt"],
                wraplength=740,
                justify="left",
            ).pack(anchor="w", padx=14, pady=2)

            ctk.CTkLabel(
                item_card,
                text=f"Jawaban Anda: {user_ans}   |   Kunci Jawaban: {q['answer']}",
                font=ctk.CTkFont(size=13, weight="bold"),
            ).pack(anchor="w", padx=14, pady=4)

            ctk.CTkLabel(
                item_card,
                text=f"Pembahasan: {q['explanation']}",
                wraplength=740,
                justify="left",
                text_color="gray",
            ).pack(anchor="w", padx=14, pady=(2, 10))