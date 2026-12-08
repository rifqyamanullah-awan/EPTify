from __future__ import annotations

import re
import time
import tkinter as tk
from typing import TYPE_CHECKING, Any
import customtkinter as ctk

from eptify.config import COLOR_PALETTE as C, FONT_FAMILY, FONT_SMALL, get_audio_root_dir
from eptify.core.schemas.question_set import (
    ListeningItem,
    QuestionSetDocument,
    ReadingItem,
    StructureItem,
    WrittenExpressionItem,
)
from eptify.core.scoring import SECTION_LABELS, extract_all_items, score_attempt
from eptify.core.simulation import SimulationEngine
from eptify.core.status import build_status
from eptify.ui.audio_player import SequenceAudioPlayer
from eptify.ui.dialogs import LoadingOverlay, ask_confirm, show_info
from eptify.ui.tasks import BackgroundTaskRunner
from eptify.ui.widgets import CleanDropdown

if TYPE_CHECKING:
    from eptify.ui.app import EPTifyApp

class PlayerScreen(ctk.CTkFrame):
    def __init__(
        self,
        master: ctk.CTkBaseClass,
        app: "EPTifyApp",
        set_id: str,
        doc: QuestionSetDocument,
        mode: str,
    ) -> None:
        super().__init__(master, fg_color=C["bg_primary"], corner_radius=0)
        self.app = app
        self.set_id = set_id
        self.doc = doc
        self.mode = mode

        self.flat_items = extract_all_items(doc)
        self.item_by_id: dict[str, dict[str, Any]] = {it["id"]: it for it in self.flat_items}
        self.index_by_id: dict[str, int] = {it["id"]: idx for idx, it in enumerate(self.flat_items)}
        self.current_idx = 0

        self.answers: dict[str, str | None] = {it["id"]: None for it in self.flat_items}
        self.correct_map: dict[str, str | None] = {it["id"]: it["item"].answer for it in self.flat_items}
        self.attempt_id = self.app.repo.create_attempt(set_id, mode)
        self.flagged: set[str] = set()
        self.audio_player = SequenceAudioPlayer()
        self._runner = BackgroundTaskRunner(self)

        # Sorotan teks bersifat sementara hanya selama sesi berjalan (in-memory)
        self._session_highlights: dict[str, list[tuple[str, str]]] = {}

        self._played_scripts: set[str] = set()
        self._played_questions: set[str] = set()

        self._nav_buttons_pool: list[ctk.CTkButton] = []
        self._rendered_nav_ids: list[str] = []
        self._listening_item_widgets: dict[str, ctk.CTkFrame] = {}
        self._listening_scroll_frame: ctk.CTkScrollableFrame | None = None

        self.section_indices: dict[str, list[int]] = {}
        for idx, entry in enumerate(self.flat_items):
            self.section_indices.setdefault(entry["section_type"], []).append(idx)

        self.sim_engine: SimulationEngine | None = None
        self._timer_job: str | None = None

        if self.mode == "simulation":
            present_sections = list(self.section_indices.keys())
            self.sim_engine = SimulationEngine(present_sections, start_time=time.monotonic())
            first_sec = self.sim_engine.current_section
            self.current_idx = self.section_indices[first_sec][0]

        self._build_ui()
        self._rebuild_nav_grid()
        self._render_current_question()
        if self.mode == "simulation":
            self._start_timer_loop()

    def is_active_session(self) -> bool:
        if self.mode == "simulation":
            return self.sim_engine is not None and not self.sim_engine.finished
        return True

    def abort_session(self) -> None:
        self.audio_player.stop()
        self._session_highlights.clear()
        if self._timer_job:
            self.after_cancel(self._timer_job)
            self._timer_job = None
        if self.sim_engine:
            self.sim_engine.abort()
        self.app.repo.delete_attempt(self.attempt_id)

    
    def _build_ui(self) -> None:
        topbar = ctk.CTkFrame(
            self,
            fg_color=C["white"],
            height=58,
            corner_radius=0,
            border_width=1,
            border_color=C["border"],
        )
        topbar.pack(fill="x")
        topbar.pack_propagate(False)

        self.exit_btn = ctk.CTkButton(
            topbar,
            text="←",
            width=44,
            height=36,
            corner_radius=8,
            fg_color=C["white"],
            hover_color="#F1F5F9",
            border_width=1,
            border_color=C["border"],
            text_color=C["text_primary"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=18, weight="bold"),
            command=self._handle_exit_arrow,
        )
        self.exit_btn.pack(side="left", padx=(16, 12))

        self.timer_label = ctk.CTkLabel(
            topbar,
            text="Mode Latihan (Tanpa Batas Waktu)" if self.mode == "practice" else "Sisa Waktu: --:--",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=C["accent"] if self.mode == "simulation" else C["text_muted"],
        )
        self.timer_label.pack(side="left", padx=6)

        self.header_info_label = ctk.CTkLabel(
            topbar,
            text="",
            font=ctk.CTkFont(family=FONT_SMALL, size=13, weight="bold"),
            text_color=C["text_primary"],
        )
        self.header_info_label.pack(side="right", padx=20)

        main_area = ctk.CTkFrame(self, fg_color="transparent")
        main_area.pack(fill="both", expand=True, padx=16, pady=14)

        left_panel = ctk.CTkFrame(
            main_area,
            width=225,
            fg_color=C["white"],
            corner_radius=12,
            border_width=1,
            border_color=C["border"],
        )
        left_panel.pack(side="left", fill="y", padx=(0, 14))
        left_panel.pack_propagate(False)

        ctk.CTkLabel(
            left_panel,
            text="Status Soal",
            font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight="bold"),
            text_color=C["text_primary"],
        ).pack(anchor="w", padx=16, pady=(14, 6))

        self.summary_label = ctk.CTkLabel(
            left_panel,
            text="",
            justify="left",
            font=ctk.CTkFont(family=FONT_SMALL, size=12),
            text_color=C["text_muted"],
        )
        self.summary_label.pack(anchor="w", padx=16, pady=(0, 10))

        self.nav_grid = ctk.CTkScrollableFrame(left_panel, fg_color="transparent")
        self.nav_grid.pack(fill="both", expand=True, padx=10, pady=(0, 8))

        self.flag_btn = ctk.CTkButton(
            left_panel,
            text="Tandai Soal",
            height=36,
            fg_color=C["warning_bg"],
            hover_color="#FDE68A",
            text_color=C["warning"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            command=self._toggle_flag,
        )
        self.flag_btn.pack(fill="x", padx=14, pady=(4, 14))

        right_container = ctk.CTkFrame(main_area, fg_color="transparent")
        right_container.pack(side="left", fill="both", expand=True)

        self.content_area = ctk.CTkFrame(
            right_container,
            fg_color=C["white"],
            corner_radius=12,
            border_width=1,
            border_color=C["border"],
        )
        self.content_area.pack(fill="both", expand=True)

        bottom_bar = ctk.CTkFrame(right_container, fg_color="transparent", height=48)
        bottom_bar.pack(fill="x", pady=(12, 0))

        self.prev_btn = ctk.CTkButton(
            bottom_bar,
            text="< Sebelumnya",
            width=135,
            height=38,
            fg_color=C["white"],
            hover_color="#F1F5F9",
            border_width=1,
            border_color=C["border"],
            text_color=C["text_primary"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            command=self._go_prev,
        )
        self.prev_btn.pack(side="left")

        self.finish_btn = ctk.CTkButton(
            bottom_bar,
            text="Selesai & Lihat Skor",
            width=170,
            height=38,
            fg_color=C["accent"],
            hover_color=C["accent_hover"],
            text_color=C["white"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            command=self._finish_or_next_section,
        )
        self.finish_btn.pack(side="right", padx=(10, 0))

        self.next_btn = ctk.CTkButton(
            bottom_bar,
            text="Selanjutnya >",
            width=135,
            height=38,
            fg_color=C["white"],
            hover_color="#F1F5F9",
            border_width=1,
            border_color=C["border"],
            text_color=C["text_primary"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            command=self._go_next,
        )
        self.next_btn.pack(side="right")

    def _handle_exit_arrow(self) -> None:
        self.app.navigate("library")

    def _allowed_indices(self) -> list[int]:
        if self.mode == "simulation" and self.sim_engine is not None:
            return self.section_indices[self.sim_engine.current_section]
        return list(range(len(self.flat_items)))

    def _start_timer_loop(self) -> None:
        if self.sim_engine is None or self.sim_engine.finished:
            return
        now = time.monotonic()
        changed = self.sim_engine.tick(now)
        if changed:
            if self.sim_engine.finished:
                show_info(self, "Waktu Habis", "Waktu simulasi telah berakhir. Jawaban Anda akan dinilai.")
                self._finalize_attempt()
                return
            next_sec = self.sim_engine.current_section
            self.current_idx = self.section_indices[next_sec][0]
            show_info(
                self,
                "Bagian Berikutnya",
                f"Waktu bagian sebelumnya habis. Sekarang memasuki bagian: {SECTION_LABELS.get(next_sec, next_sec)}.",
            )
            self._rebuild_nav_grid()
            self._render_current_question()

        rem = self.sim_engine.remaining_seconds(now)
        mins, secs = divmod(rem, 60)
        sec_label = SECTION_LABELS.get(self.sim_engine.current_section, "")
        self.timer_label.configure(text=f"[{sec_label}] Sisa Waktu: {mins:02d}:{secs:02d}")
        self._timer_job = self.after(500, self._start_timer_loop)

    def _rebuild_nav_grid(self) -> None:
        for w in self.nav_grid.winfo_children():
            w.destroy()
        self._nav_buttons_pool.clear()
        self._rendered_nav_ids.clear()

        allowed = self._allowed_indices()
        cols = 3

        for col in range(cols):
            self.nav_grid.columnconfigure(col, weight=1)

        for pos, global_idx in enumerate(allowed):
            qid = self.flat_items[global_idx]["id"]
            self._rendered_nav_ids.append(qid)
            btn = ctk.CTkButton(
                self.nav_grid,
                text=str(pos + 1),
                width=46,
                height=38,
                corner_radius=19,
                fg_color=C["white"],
                hover_color="#DBEAFE",
                border_width=1,
                border_color=C["border"],
                text_color=C["text_primary"],
                font=ctk.CTkFont(family=FONT_SMALL, size=12, weight="bold"),
                command=lambda gi=global_idx: self._jump_to(gi),
            )
            btn.grid(row=pos // cols, column=pos % cols, padx=4, pady=4)
            self._nav_buttons_pool.append(btn)
    def _refresh_status_panel(self) -> None:
        allowed = self._allowed_indices()
        allowed_ids = [self.flat_items[i]["id"] for i in allowed]
        if allowed_ids != self._rendered_nav_ids:
            self._rebuild_nav_grid()

        summary = build_status(
            allowed_ids,
            self.answers,
            self.flagged,
            correct_answers=self.correct_map,
            practice_mode=(self.mode == "practice"),
        )
        self.summary_label.configure(
            text=(
                f"Terjawab   : {summary.answered_count}/{summary.total_count}\n"
                f"Belum      : {summary.unanswered_count}/{summary.total_count}\n"
                f"Ditandai   : {summary.flagged_count}/{summary.total_count}"
            )
        )

        cur_group = self.flat_items[self.current_idx]["group_key"]
        for pos, global_idx in enumerate(allowed):
            entry = self.flat_items[global_idx]
            qid = entry["id"]
            st = summary.states[qid]
            is_active = global_idx == self.current_idx or entry["group_key"] == cur_group

            if st == "flagged":
                bg = C["warning"]
                fg = C["white"]
                b_col = C["warning"]
            elif st == "correct":
                bg = C["success"]
                fg = C["white"]
                b_col = C["success"]
            elif st == "incorrect":
                bg = C["danger"]
                fg = C["white"]
                b_col = C["danger"]
            elif st == "answered":
                bg = C["success"]
                fg = C["white"]
                b_col = C["success"]
            else:
                bg = C["white"]
                fg = C["text_primary"]
                b_col = C["border"]

            if is_active:
                b_col = C["accent"]

            btn = self._nav_buttons_pool[pos]
            btn.configure(
                fg_color=bg,
                text_color=fg,
                border_color=b_col,
                border_width=2 if is_active else 1,
            )

        cur_qid = self.flat_items[self.current_idx]["id"]
        if cur_qid in self.flagged:
            self.flag_btn.configure(text="Hapus Tanda Soal", fg_color=C["warning"], text_color=C["white"])
        else:
            self.flag_btn.configure(text="Tandai Soal", fg_color=C["warning_bg"], text_color=C["warning"])

    def _jump_to(self, global_idx: int) -> None:
        if global_idx not in self._allowed_indices():
            return
        cur_group = self.flat_items[self.current_idx]["group_key"]
        target_entry = self.flat_items[global_idx]
        target_group = target_entry["group_key"]

        if cur_group == target_group and target_entry["format"] in ("long_conversation", "talk"):
            self.current_idx = global_idx
            self._refresh_status_panel()
            self._scroll_to_listening_item(target_entry["id"])
            return

        self.audio_player.stop()
        self.current_idx = global_idx
        self._render_current_question()

    def _scroll_to_listening_item(self, qid: str) -> None:
        if self._listening_scroll_frame is None:
            return
        target_widget = self._listening_item_widgets.get(qid)
        if target_widget is None:
            return
        try:
            self.update_idletasks()
            canvas = self._listening_scroll_frame._parent_canvas
            y_pos = target_widget.winfo_y()
            total_h = max(1, self._listening_scroll_frame.winfo_height())
            canvas.yview_moveto(min(1.0, max(0.0, y_pos / total_h)))
            target_widget.configure(border_color=C["accent"], border_width=2)
            self.after(
                900,
                lambda w=target_widget: w.configure(border_color=C["border"], border_width=1) if w.winfo_exists() else None,
            )
        except Exception:
            pass

    def _go_prev(self) -> None:
        allowed = self._allowed_indices()
        cur_group = self.flat_items[self.current_idx]["group_key"]
        pos = allowed.index(self.current_idx)
        for i in range(pos - 1, -1, -1):
            g_idx = allowed[i]
            if self.flat_items[g_idx]["group_key"] != cur_group:
                prev_group = self.flat_items[g_idx]["group_key"]
                first_of_group = next(idx for idx in allowed if self.flat_items[idx]["group_key"] == prev_group)
                self._jump_to(first_of_group)
                return

    def _go_next(self) -> None:
        allowed = self._allowed_indices()
        cur_group = self.flat_items[self.current_idx]["group_key"]
        pos = allowed.index(self.current_idx)
        for i in range(pos + 1, len(allowed)):
            g_idx = allowed[i]
            if self.flat_items[g_idx]["group_key"] != cur_group:
                self._jump_to(g_idx)
                return

    def _has_prev_group(self) -> bool:
        allowed = self._allowed_indices()
        cur_group = self.flat_items[self.current_idx]["group_key"]
        pos = allowed.index(self.current_idx)
        return any(self.flat_items[allowed[i]]["group_key"] != cur_group for i in range(0, pos))

    def _has_next_group(self) -> bool:
        allowed = self._allowed_indices()
        cur_group = self.flat_items[self.current_idx]["group_key"]
        pos = allowed.index(self.current_idx)
        return any(self.flat_items[allowed[i]]["group_key"] != cur_group for i in range(pos + 1, len(allowed)))

    def _finish_or_next_section(self) -> None:
        if self.mode == "simulation" and self.sim_engine is not None:
            if self.sim_engine.current_index + 1 < len(self.sim_engine.sections):
                next_sec = self.sim_engine.sections[self.sim_engine.current_index + 1]
                next_lbl = SECTION_LABELS.get(next_sec, next_sec)
                if ask_confirm(
                    self,
                    "Lanjut ke Bagian Berikutnya",
                    f"Anda akan berpindah ke bagian '{next_lbl}'.\n"
                    "Setelah berpindah, Anda TIDAK DAPAT kembali ke bagian ini. Lanjutkan?",
                    kind="warning",
                    yes_text="Ya, Lanjut",
                    no_text="Batal",
                ):
                    self.audio_player.stop()
                    self.sim_engine.advance_section(time.monotonic())
                    self.current_idx = self.section_indices[self.sim_engine.current_section][0]
                    self._rebuild_nav_grid()
                    self._render_current_question()
                return

        if ask_confirm(
            self,
            "Selesaikan Sesi",
            "Akhiri pengerjaan sekarang dan lihat ringkasan hasil penilaian?",
            kind="confirm",
            yes_text="Selesai",
            no_text="Batal",
        ):
            self._finalize_attempt()

    def _finalize_attempt(self) -> None:
        self.audio_player.stop()
        self._session_highlights.clear()
        if self._timer_job:
            self.after_cancel(self._timer_job)
            self._timer_job = None
        if self.sim_engine:
            self.sim_engine.finished = True

        overlay = LoadingOverlay(
            self.winfo_toplevel(),
            title="Menyusun Ringkasan Hasil...",
            subtitle="Menghitung skor dan menyiapkan pembahasan soal",
        )
        self.update_idletasks()

        def worker(_report):
            score = score_attempt(self.doc, self.answers)
            self.app.repo.complete_attempt(
                self.attempt_id,
                score_correct=score.total_correct,
                score_total=score.total_questions,
                status="completed",
            )
            return score

        def on_success(score) -> None:
            self.app.show_result(self.doc, self.answers, score, self.mode, loading_overlay=overlay)

        def on_error(_exc: Exception) -> None:
            overlay.close()

        self._runner.run(worker, on_success=on_success, on_error=on_error)

    def _toggle_flag(self) -> None:
        qid = self.flat_items[self.current_idx]["id"]
        if qid in self.flagged:
            self.flagged.remove(qid)
            self.app.repo.set_flag(self.attempt_id, qid, False)
        else:
            self.flagged.add(qid)
            self.app.repo.set_flag(self.attempt_id, qid, True)
        self._refresh_status_panel()

    def _select_answer_for_id(self, qid: str, choice: str | None) -> None:
        if self.mode == "practice" and self.answers.get(qid) is not None:
            return

        if choice is None:
            if self.mode == "simulation":
                self.answers[qid] = None
                self.app.repo.save_answer(self.attempt_id, qid, None, is_correct=False)
                self._refresh_status_panel()
            return

        entry = self.item_by_id[qid]
        item = entry["item"]
        self.answers[qid] = choice
        is_corr = bool(item.answer is not None and choice == item.answer)
        self.app.repo.save_answer(self.attempt_id, qid, choice, is_correct=is_corr)
        self._render_current_question()

    def _render_current_question(self) -> None:
        for w in self.content_area.winfo_children():
            w.destroy()

        allowed = self._allowed_indices()
        pos = allowed.index(self.current_idx)
        entry = self.flat_items[self.current_idx]
        sec_label = SECTION_LABELS.get(entry["section_type"], entry["section_type"])

        self.header_info_label.configure(
            text=f"Set: {self.doc.title}   |   Bagian: {sec_label}   |   Soal {pos + 1}/{len(allowed)}"
        )

        self.prev_btn.configure(state="normal" if self._has_prev_group() else "disabled")
        self.next_btn.configure(state="normal" if self._has_next_group() else "disabled")

        if self.mode == "simulation" and self.sim_engine is not None and (
            self.sim_engine.current_index + 1 < len(self.sim_engine.sections)
        ):
            self.finish_btn.configure(text="Lanjut Bagian Berikutnya >", fg_color=C["accent"])
        else:
            self.finish_btn.configure(text="Selesai & Lihat Skor", fg_color=C["accent"])

        self._refresh_status_panel()

        fmt = entry["format"]
        if fmt == "structure":
            self._render_structure(entry["item"])
        elif fmt == "written_expression":
            self._render_written_expression(entry["item"])
        elif fmt == "reading":
            self._render_reading(entry["item"], entry["passage"])
        else:
            self._render_listening_group(entry)

    def _render_structure(self, item: StructureItem) -> None:
        wrap = ctk.CTkScrollableFrame(self.content_area, fg_color="transparent")
        wrap.pack(fill="both", expand=True, padx=28, pady=24)
      
        ctk.CTkLabel(
            wrap,
            text="Pilih jawaban yang tepat untuk melengkapi bagian rumpang.",
            font=ctk.CTkFont(family=FONT_SMALL, size=13),
            text_color=C["text_muted"],
        ).pack(anchor="w", pady=(0, 14))
        
        card = ctk.CTkFrame(
            wrap,
            fg_color=C["white"],
            corner_radius=12,
            border_width=1,
            border_color=C["border"],
        )
        card.pack(fill="x", pady=(0, 16))

        parts = re.split(r"_{3,}", item.stem, maxsplit=1)
        before_text = parts[0] if len(parts) > 0 else ""
        after_text = parts[1] if len(parts) > 1 else ""
        
        choices_dict = item.choices.model_dump()
        placeholder = "— select a choice —"
        option_labels = [placeholder] + [f"{k}. {choices_dict[k]}" for k in ("A", "B", "C", "D")]
        
        selected = self.answers.get(item.id)
        initial_display = f"{selected}. {choices_dict[selected]}" if selected else placeholder
        
        is_locked = self.mode == "practice" and selected is not None
    
        inline_box = tk.Text(
            card,
            height=4,
            wrap="word",
            bg=C["white"],
            fg=C["text_primary"],
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            font=(FONT_FAMILY, 14),
            cursor="arrow",
        )
        inline_box.pack(fill="x", padx=20, pady=20)
        
        if before_text:
            inline_box.insert("end", before_text)

        dd_fg = C["white"]
        dd_text = C["text_primary"]
        dd_border = C["border"]
        if is_locked:
            if selected == item.answer:
                dd_fg = C["success_bg"]
                dd_text = C["success"]
                dd_border = C["success"]
            else:
                dd_fg = C["danger_bg"]
                dd_text = C["danger"]
                dd_border = C["danger"]
        
        var = ctk.StringVar(value=initial_display)

        def on_dropdown_change(val: str) -> None:
            if val == placeholder:
                self._select_answer_for_id(item.id, None)
                return
            letter = val.split(".", 1)[0].strip()
            if letter in ("A", "B", "C", "D"):
                self._select_answer_for_id(item.id, letter)
           
        dropdown = CleanDropdown(
            inline_box,
            values=option_labels,
            variable=var,
            width=255,
            height=34,
            show_arrow=False,
            font_size=13,
            bold=bool(selected),
            fg_color=dd_fg,
            text_color=dd_text,
            border_color=dd_border,
            command=on_dropdown_change,
        )
        # 
        if is_locked:
            dropdown.configure_style(state="disabled")

        inline_box.window_create("end", window=dropdown, padx=6, pady=2)

        if after_text:
            inline_box.insert("end", after_text)

        inline_box.configure(state="disabled") # agar user tdk bisa mengedit soalnya

        if is_locked:
            self._render_practice_feedback_box(wrap, item, selected)

    def _render_written_expression(self, item: WrittenExpressionItem) -> None:
        wrap = ctk.CTkScrollableFrame(self.content_area, fg_color="transparent")
        wrap.pack(fill="both", expand=True, padx=28, pady=24)

        ctk.CTkLabel(
            wrap,
            text="Klik bagian kalimat bergaris bawah (A, B, C, atau D) yang menurut Anda salah.",
            font=ctk.CTkFont(family=FONT_SMALL, size=13),
            text_color=C["text_muted"],
        ).pack(anchor="w", pady=(0, 14))

        card = ctk.CTkFrame(
            wrap,
            fg_color=C["white"],
            corner_radius=12,
            border_width=1,
            border_color=C["border"],
        )
        card.pack(fill="x", pady=(0, 16))

        selected = self.answers.get(item.id)
        is_locked = self.mode == "practice" and selected is not None

        text_w = tk.Text(
            card,
            height=4,
            wrap="word",
            bg=C["white"],
            fg=C["text_primary"],
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            font=(FONT_FAMILY, 15),
            spacing1=6,
            spacing3=6,
            cursor="arrow",
        )
        text_w.pack(fill="x", padx=22, pady=22)

        text_w.tag_configure("plain", foreground=C["text_primary"], font=(FONT_FAMILY, 15))

        for seg in item.segments:
            if seg.key is None:
                text_w.insert("end", seg.text, ("plain",))
            else:
                k = seg.key
                tag_name = f"seg_{k}"
                sup_tag = f"sup_{k}"

                fg_col = C["text_primary"]
                bg_col = C["white"]
                badge = ""

                if is_locked:
                    if k == item.answer:
                        fg_col = C["success"]
                        bg_col = C["success_bg"]
                        badge = " ✓"
                    elif k == selected and k != item.answer:
                        fg_col = C["danger"]
                        bg_col = C["danger_bg"]
                        badge = " ✕"
                elif selected == k:
                    fg_col = C["accent"]
                    bg_col = "#DBEAFE"

                text_w.tag_configure(
                    tag_name,
                    underline=True,
                    foreground=fg_col,
                    background=bg_col,
                    font=(FONT_FAMILY, 15, "bold" if (selected == k or (is_locked and k == item.answer)) else "normal"),
                )
                text_w.tag_configure(
                    sup_tag,
                    offset=6,
                    foreground=fg_col,
                    background=bg_col,
                    font=(FONT_SMALL, 9, "bold"),
                )

                text_w.insert("end", seg.text, (tag_name,))
                text_w.insert("end", f"{k}{badge}", (sup_tag,))

                if not is_locked:
                    for t in (tag_name, sup_tag):
                        text_w.tag_bind(t, "<Button-1>", lambda _e, choice=k: self._select_answer_for_id(item.id, choice))
                        text_w.tag_bind(t, "<Enter>", lambda _e: text_w.configure(cursor="hand2"))
                        text_w.tag_bind(t, "<Leave>", lambda _e: text_w.configure(cursor="arrow"))

        text_w.configure(state="disabled")

        if is_locked:
            self._render_practice_feedback_box(wrap, item, selected)

    def _render_reading(self, item: ReadingItem, passage: Any) -> None:
        split = ctk.CTkFrame(self.content_area, fg_color="transparent")
        split.pack(fill="both", expand=True, padx=14, pady=14)

        left_p = ctk.CTkFrame(
            split,
            fg_color=C["bg_primary"],
            corner_radius=10,
            border_width=1,
            border_color=C["border"],
        )
        left_p.pack(side="left", fill="both", expand=True, padx=(0, 8))

        p_header = ctk.CTkFrame(left_p, fg_color="transparent")
        p_header.pack(fill="x", padx=14, pady=(10, 4))
        ctk.CTkLabel(
            p_header,
            text=passage.title or "Reading Passage",
            font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight="bold"),
            text_color=C["text_primary"],
        ).pack(side="left")

        btn_group = ctk.CTkFrame(p_header, fg_color="transparent")
        btn_group.pack(side="right")

        ctk.CTkButton(
            btn_group,
            text="Sorot",
            width=72,
            height=28,
            fg_color=C["highlight"],
            hover_color="#FDE047",
            text_color=C["text_primary"],
            font=ctk.CTkFont(family=FONT_SMALL, size=12, weight="bold"),
            command=lambda: self._highlight_selection(passage.id),
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            btn_group,
            text="Hapus",
            width=72,
            height=28,
            fg_color=C["white"],
            hover_color="#F1F5F9",
            border_width=1,
            border_color=C["border"],
            text_color=C["text_primary"],
            font=ctk.CTkFont(family=FONT_SMALL, size=12, weight="bold"),
            command=lambda: self._unhighlight_selection(passage.id),
        ).pack(side="left")

        self.passage_textbox = ctk.CTkTextbox(
            left_p,
            fg_color=C["white"],
            text_color=C["text_primary"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=13),
            wrap="word",
        )
        self.passage_textbox.pack(fill="both", expand=True, padx=12, pady=(4, 12))
        self.passage_textbox.tag_config("user_hl", background=C["highlight"])
        self.passage_textbox.tag_config("line_num", foreground=C["text_muted"])

        line_no = 0
        for p_idx, para in enumerate(passage.paragraphs):
            if p_idx > 0:
                self.passage_textbox.insert("end", "\n")
            for line_text in para:
                line_no += 1
                prefix = f"{line_no:>3}   " if line_no % 5 == 0 else "      "
                start_idx = self.passage_textbox.index("end-1c")
                self.passage_textbox.insert("end", prefix)
                end_prefix = self.passage_textbox.index("end-1c")
                self.passage_textbox.tag_add("line_num", start_idx, end_prefix)
                self.passage_textbox.insert("end", f"{line_text}\n")

        for s_idx, e_idx in self._session_highlights.get(passage.id, []):
            self.passage_textbox.tag_add("user_hl", s_idx, e_idx)

        self.passage_textbox.configure(state="disabled")

        right_q = ctk.CTkScrollableFrame(split, fg_color="transparent")
        right_q.pack(side="left", fill="both", expand=True, padx=(8, 0))

        ctk.CTkLabel(
            right_q,
            text=item.question,
            wraplength=370,
            justify="left",
            font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight="bold"),
            text_color=C["text_primary"],
        ).pack(anchor="w", pady=(6, 14))

        self._render_choice_buttons(right_q, item)

    def _apply_clean_text_highlight(self, sel_start: str, sel_end: str, add: bool) -> None:
        s_line, s_col = map(int, sel_start.split("."))
        e_line, e_col = map(int, sel_end.split("."))
        MARGIN_COLS = 6

        for ln in range(s_line, e_line + 1):
            line_text = self.passage_textbox.get(f"{ln}.0", f"{ln}.end")
            if len(line_text) <= MARGIN_COLS:
                continue

            c_start = max(MARGIN_COLS, s_col if ln == s_line else MARGIN_COLS)
            c_end = min(len(line_text), e_col if ln == e_line else len(line_text))
            if c_start < c_end: 
                if add:
                    self.passage_textbox.tag_add("user_hl", f"{ln}.{c_start}", f"{ln}.{c_end}")
                else:
                    self.passage_textbox.tag_remove("user_hl", f"{ln}.{c_start}", f"{ln}.{c_end}")

    def _sync_session_highlights(self, passage_id: str) -> None:
        ranges = self.passage_textbox.tag_ranges("user_hl")
        saved: list[tuple[str, str]] = []
        for i in range(0, len(ranges), 2):
            saved.append((str(ranges[i]), str(ranges[i + 1])))
        self._session_highlights[passage_id] = saved

    def _highlight_selection(self, passage_id: str) -> None:
        try:
            sel_start = self.passage_textbox.index("sel.first")
            sel_end = self.passage_textbox.index("sel.last")
        except Exception:
            show_info(self, "Sorot Teks", "Blok terlebih dahulu kata atau kalimat bacaan yang ingin disorot.")
            return

        self.passage_textbox.configure(state="normal")
        self._apply_clean_text_highlight(sel_start, sel_end, add=True)
        self._sync_session_highlights(passage_id)
        self.passage_textbox.configure(state="disabled")

    def _unhighlight_selection(self, passage_id: str) -> None:
        try:
            sel_start = self.passage_textbox.index("sel.first")
            sel_end = self.passage_textbox.index("sel.last")
        except Exception:
            show_info(self, "Hapus Sorot", "Blok bagian teks yang disorot untuk menghapus tanda sorotnya.")
            return

        self.passage_textbox.configure(state="normal")
        self._apply_clean_text_highlight(sel_start, sel_end, add=False)
        self._sync_session_highlights(passage_id)
        self.passage_textbox.configure(state="disabled")

    def _render_listening_group(self, current_entry: dict[str, Any]) -> None:
        cur_group = current_entry["group_key"]
        group_entries = [e for e in self.flat_items if e["group_key"] == cur_group]
        script = current_entry["script"]
        fmt = current_entry["format"]

        wrap = ctk.CTkScrollableFrame(self.content_area, fg_color="transparent")
        wrap.pack(fill="both", expand=True, padx=24, pady=20)
        self._listening_scroll_frame = wrap
        self._listening_item_widgets.clear()

        format_names = {
            "short_conversation": "Short Conversation",
            "long_conversation": "Long Conversation",
            "talk": "Talk / Monolog",
        }
        ctk.CTkLabel(
            wrap,
            text=f"Listening Comprehension — {format_names.get(fmt, fmt)}",
            font=ctk.CTkFont(family=FONT_SMALL, size=14, weight="bold"),
            text_color=C["text_muted"],
        ).pack(anchor="w", pady=(0, 12))

        audio_box = ctk.CTkFrame(
            wrap,
            fg_color=C["bg_primary"],
            corner_radius=10,
            border_width=1,
            border_color=C["border"],
        )
        audio_box.pack(fill="x", pady=(0, 16))

        script_already_played = script.id in self._played_scripts
        status_default = (
            "Audio naskah sudah diputar."
            if script_already_played
            else "Klik tombol di bawah untuk memutar audio (hanya diputar 1 kali tanpa jeda/ulang)."
        )
        audio_status_lbl = ctk.CTkLabel(
            audio_box,
            text=status_default,
            font=ctk.CTkFont(family=FONT_SMALL, size=13),
            text_color=C["text_primary"],
        )
        audio_status_lbl.pack(anchor="w", padx=16, pady=(12, 8))

        play_main_btn = ctk.CTkButton(
            audio_box,
            text="Audio Telah Diputar" if script_already_played else "Putar Audio",
            height=36,
            fg_color=C["accent"],
            hover_color=C["accent_hover"],
            text_color=C["white"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            state="disabled" if script_already_played else "normal",
        )
        play_main_btn.pack(anchor="w", padx=16, pady=(0, 14))

        question_audio_controls: list[tuple[ListeningItem, ctk.CTkButton]] = []

        def sync_audio_buttons_state() -> None:
            if not self.winfo_exists():
                return
            busy = self.audio_player.is_playing
            if busy or script.id in self._played_scripts:
                play_main_btn.configure(
                    state="disabled",
                    text="Sedang Memutar..." if busy and script.id in self._played_scripts else (
                        "Audio Telah Diputar" if script.id in self._played_scripts else "Putar Audio"
                    ),
                )
            else:
                play_main_btn.configure(state="normal", text="Putar Audio")

            for it_obj, btn_w in question_audio_controls:
                if not btn_w.winfo_exists():
                    continue
                if it_obj.id in self._played_questions:
                    btn_w.configure(state="disabled", text="Pertanyaan Diputar")
                elif busy:
                    btn_w.configure(state="disabled", text="Putar Pertanyaan")
                else:
                    btn_w.configure(state="normal", text="Putar Pertanyaan")

        def start_main_audio() -> None:
            if self.audio_player.is_playing or script.id in self._played_scripts:
                return
            audio_dir = get_audio_root_dir() / self.set_id
            seq = [audio_dir / script.audio]
            self._played_scripts.add(script.id)
            if fmt == "short_conversation" and group_entries[0]["item"].question_audio:
                first_it = group_entries[0]["item"]
                seq.append(audio_dir / first_it.question_audio)
                self._played_questions.add(first_it.id)

            def on_st(msg: str) -> None:
                if self.winfo_exists():
                    self.after(0, lambda: audio_status_lbl.configure(text=msg))

            def on_done() -> None:
                if self.winfo_exists():
                    self.after(
                        0,
                        lambda: (
                            audio_status_lbl.configure(text="Pemutaran audio selesai."),
                            sync_audio_buttons_state(),
                        ),
                    )

            started = self.audio_player.play_sequence(
                seq,
                on_start=sync_audio_buttons_state,
                on_status=on_st,
                on_finished=on_done,
            )
            if started:
                sync_audio_buttons_state()

        play_main_btn.configure(command=start_main_audio)

        allowed = self._allowed_indices()
        for entry in group_entries:
            item: ListeningItem = entry["item"]
            global_idx = self.index_by_id[item.id]
            display_no = allowed.index(global_idx) + 1 if global_idx in allowed else 0

            q_card = ctk.CTkFrame(
                wrap,
                fg_color=C["white"],
                corner_radius=10,
                border_width=1,
                border_color=C["border"],
            )
            q_card.pack(fill="x", pady=8)
            self._listening_item_widgets[item.id] = q_card

            q_top = ctk.CTkFrame(q_card, fg_color="transparent")
            q_top.pack(fill="x", padx=16, pady=(14, 8))

            ctk.CTkLabel(
                q_top,
                text=f"Soal #{display_no} — Dengarkan pertanyaan dan pilih jawaban yang paling tepat:",
                font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
                text_color=C["text_primary"],
            ).pack(side="left")

            if item.question_audio and fmt in ("long_conversation", "talk"):
                q_played = item.id in self._played_questions
                q_btn = ctk.CTkButton(
                    q_top,
                    text="Pertanyaan Diputar" if q_played else "Putar Pertanyaan",
                    width=145,
                    height=30,
                    fg_color=C["white"],
                    hover_color="#F1F5F9",
                    border_width=1,
                    border_color=C["border"],
                    text_color=C["text_primary"],
                    font=ctk.CTkFont(family=FONT_SMALL, size=12, weight="bold"),
                    state="disabled" if (q_played or self.audio_player.is_playing) else "normal",
                )
                q_btn.pack(side="right")
                question_audio_controls.append((item, q_btn))

                def play_q(it_obj: ListeningItem = item, btn_ref: ctk.CTkButton = q_btn) -> None:
                    if self.audio_player.is_playing or it_obj.id in self._played_questions:
                        return
                    audio_dir = get_audio_root_dir() / self.set_id
                    self._played_questions.add(it_obj.id)

                    def on_q_done() -> None:
                        if self.winfo_exists():
                            self.after(0, sync_audio_buttons_state)

                    started = self.audio_player.play_sequence(
                        [audio_dir / it_obj.question_audio],
                        on_start=sync_audio_buttons_state,
                        on_finished=on_q_done,
                    )
                    if started:
                        btn_ref.configure(state="disabled", text="Memutar...")
                        sync_audio_buttons_state()

                q_btn.configure(command=play_q)

            choices_holder = ctk.CTkFrame(q_card, fg_color="transparent")
            choices_holder.pack(fill="x", padx=16, pady=(0, 14))

            transcript = "\n".join(f"{t.speaker.capitalize()}: {t.text}" for t in script.turns)
            transcript += f"\nQuestion: {item.question}"
            self._render_choice_buttons(choices_holder, item, extra_practice_info=transcript)

        if current_entry["id"] in self._listening_item_widgets:
            self.after(80, lambda: self._scroll_to_listening_item(current_entry["id"]))

    def _render_choice_buttons(
        self,
        parent: ctk.CTkBaseClass,
        item: Any,
        extra_practice_info: str | None = None,
    ) -> None:
        selected = self.answers.get(item.id)
        is_locked = self.mode == "practice" and selected is not None
        choices_dict = item.choices.model_dump()

        for letter in ("A", "B", "C", "D"):
            text_val = choices_dict[letter]
            is_sel = selected == letter

            bg = C["bg_primary"]
            border = C["border"]
            text_col = C["text_primary"]

            if is_locked:
                if letter == item.answer:
                    bg = C["success_bg"]
                    border = C["success"]
                    text_col = C["success"]
                elif is_sel and letter != item.answer:
                    bg = C["danger_bg"]
                    border = C["danger"]
                    text_col = C["danger"]
            elif is_sel:
                bg = "#DBEAFE"
                border = C["accent"]
                text_col = C["accent"]

            btn = ctk.CTkButton(
                parent,
                text=f"  ({letter})   {text_val}",
                anchor="w",
                height=40,
                fg_color=bg,
                hover_color=bg if is_locked else "#E2E8F0",
                border_width=2 if (is_sel or (is_locked and letter == item.answer)) else 1,
                border_color=border,
                text_color=text_col,
                text_color_disabled=text_col,
                font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold" if is_sel else "normal"),
                state="disabled" if is_locked else "normal",
                command=lambda qid=item.id, ch=letter: self._select_answer_for_id(qid, ch),
            )
            btn.pack(fill="x", pady=4)

        if is_locked:
            self._render_practice_feedback_box(parent, item, selected, extra_practice_info=extra_practice_info)

    def _render_practice_feedback_box(
        self,
        parent: ctk.CTkBaseClass,
        item: Any,
        selected: str | None,
        extra_practice_info: str | None = None,
    ) -> None:
        is_correct = selected == item.answer
        fb_bg = C["success_bg"] if is_correct else C["danger_bg"]
        fb_fg = C["success"] if is_correct else C["danger"]
        fb_title = (
            f"Benar! Kunci Jawaban: {item.answer}"
            if is_correct
            else f"Kurang Tepat — Kunci Jawaban: {item.answer}"
        )

        fb_box = ctk.CTkFrame(parent, fg_color=fb_bg, corner_radius=10)
        fb_box.pack(fill="x", pady=(12, 4))

        ctk.CTkLabel(
            fb_box,
            text=fb_title,
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=fb_fg,
        ).pack(anchor="w", padx=14, pady=(10, 4))

        exp_text = item.explanation.strip() if item.explanation else "Pembahasan belum tersedia untuk soal ini."
        ctk.CTkLabel(
            fb_box,
            text=f"Pembahasan: {exp_text}",
            wraplength=680,
            justify="left",
            font=ctk.CTkFont(family=FONT_SMALL, size=13),
            text_color=C["text_primary"],
        ).pack(anchor="w", padx=14, pady=(0, 10))

        if extra_practice_info:
            script_box = ctk.CTkFrame(
                parent,
                fg_color=C["bg_primary"],
                corner_radius=10,
                border_width=1,
                border_color=C["border"],
            )
            script_box.pack(fill="x", pady=(8, 4))
            ctk.CTkLabel(
                script_box,
                text="Transkrip Percakapan & Pertanyaan:",
                font=ctk.CTkFont(family=FONT_SMALL, size=13, weight="bold"),
                text_color=C["text_primary"],
            ).pack(anchor="w", padx=14, pady=(10, 4))
            ctk.CTkLabel(
                script_box,
                text=extra_practice_info,
                wraplength=680,
                justify="left",
                font=ctk.CTkFont(family=FONT_SMALL, size=13),
                text_color=C["text_muted"],
            ).pack(anchor="w", padx=14, pady=(0, 10))

    