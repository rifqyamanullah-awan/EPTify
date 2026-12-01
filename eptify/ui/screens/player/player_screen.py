import json

import customtkinter as ctk

from eptify.ui.screens.player.structure_card import render_structure_card
from eptify.ui.screens.player.written_card import render_written_card
from eptify.ui.theme import COLORS, FONTS

SECTION_TITLES = {
    "structure_written_expression": "Structure & Written Expression",
    "reading": "Reading",
    "listening": "Listening",
}
RENDERERS = {
    "structure": render_structure_card,
    "written_expression": render_written_card,
    # "reading": render_reading_card, "short_conversation": ..., menyusul
}


def flatten_items(document):
    """Ratakan dokumen soal menjadi daftar soal berurutan (tanpa mengubah dokumen asli)."""
    items = []
    for section in document["sections"]:
        sec_type = section["type"]
        title = SECTION_TITLES.get(sec_type, sec_type)
        base = {"_section": sec_type, "_section_title": title}

        if sec_type == "listening":
            for part in section.get("parts", []):
                scripts = {s["id"]: s for s in part.get("scripts", [])}
                for item in part.get("items", []):
                    items.append({**item, **base, "format": part["format"],
                                  "_script": scripts.get(item.get("script_id"))})
        elif sec_type == "reading":
            passages = {p["id"]: p for p in section.get("passages", [])}
            for item in section.get("items", []):
                items.append({**item, **base, "format": "reading",
                              "_passage": passages.get(item.get("passage_id"))})
        else:
            for item in section.get("items", []):
                items.append({**item, **base})
    return items


def format_time(seconds):
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


class PlayerScreen(ctk.CTkFrame):
    def __init__(self, parent, document, mode="latihan"):
        super().__init__(parent, fg_color=COLORS["bg"], corner_radius=0)
        self.title = document.get("title", "TOEFL ITP® Practice Test")
        self.mode = mode
        self.items = flatten_items(document)

        # indeks soal per section, urutan section tetap
        self.section_indices = {}
        for i, item in enumerate(self.items):
            self.section_indices.setdefault(item["_section"], []).append(i)

        self.index = 0
        self.answers = {}
        self.flagged = set()
        self.seen = set()
        self.filter = "all"
        self.current_section = None
        self.total_seconds = 0
        self.section_seconds = 0
        self._timer_job = None
        self.page_buttons = []

        self.grid_columnconfigure(0, minsize=240, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_topbar()
        self._build_subheader()
        self._build_sidebar()
        self._build_question_area()
        self._build_footer()

        if not self.items:
            ctk.CTkLabel(self.question_area, text="Set soal ini belum berisi soal.",
                         font=FONTS["question"]).pack(pady=30)
            return
        self._build_page_buttons()
        self.show_question()
        self._tick()

    # ------------------------------------------------------------ pembangunan UI
    def _build_topbar(self):
        bar = ctk.CTkFrame(self, fg_color=COLORS["topbar"], corner_radius=0, height=42)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew")
        bar.grid_propagate(False)
        ctk.CTkLabel(bar, text="  EPTify CBT", font=FONTS["title"],
                     text_color=COLORS["topbar_text"]).pack(side="left", padx=15)
        ctk.CTkLabel(bar, text=f"Mode: {self.mode.capitalize()}  |  Peserta Ujian",
                     font=FONTS["body"], text_color=COLORS["topbar_subtext"]).pack(side="right", padx=20)

    def _timer_box(self, parent, caption):
        box = ctk.CTkFrame(parent, fg_color=COLORS["timer"], corner_radius=4)
        box.pack(side="right", padx=6, pady=4)
        caption_label = ctk.CTkLabel(box, text=caption, font=FONTS["small"],
                                     text_color=COLORS["timer_text"])
        caption_label.pack(padx=12, pady=(2, 0))
        value_label = ctk.CTkLabel(box, text="00:00:00", font=FONTS["header"],
                                   text_color=COLORS["timer_text"])
        value_label.pack(padx=12, pady=(0, 2))
        return caption_label, value_label

    def _build_subheader(self):
        header = ctk.CTkFrame(self, fg_color=COLORS["header"], corner_radius=0, height=48)
        header.grid(row=1, column=0, columnspan=2, sticky="ew")
        header.grid_propagate(False)
        ctk.CTkLabel(header, text=self.title, font=FONTS["header"],
                     text_color=COLORS["header_text"]).pack(side="left", padx=18)
        self.lbl_page = ctk.CTkLabel(header, text="", font=FONTS["bold"],
                                     text_color=COLORS["header_text"])
        self.lbl_page.pack(side="right", padx=20)
        # urutan pack: yang dibuat lebih dulu berada paling kanan
        self.lbl_section_timer_name, self.lbl_section_timer = self._timer_box(header, "Section")
        _, self.lbl_total_timer = self._timer_box(header, "Total Waktu")

    def _status_row(self, parent, icon, text):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=2)
        ctk.CTkLabel(row, text=f"{icon}  {text}", font=FONTS["body"],
                     text_color=COLORS["header_text"]).pack(side="left")
        value = ctk.CTkLabel(row, text="0/0", font=FONTS["bold"], text_color=COLORS["accent_text"])
        value.pack(side="right")
        return value

    def _build_sidebar(self):
        side = ctk.CTkFrame(self, fg_color=COLORS["header"], corner_radius=0,
                            border_width=1, border_color=COLORS["item_hover"])
        side.grid(row=2, column=0, sticky="nsew", padx=(12, 6), pady=12)

        head = ctk.CTkFrame(side, fg_color=COLORS["panel_header"], corner_radius=0, height=30)
        head.pack(fill="x")
        head.pack_propagate(False)
        ctk.CTkLabel(head, text="Status tes", font=FONTS["bold"],
                     text_color=COLORS["panel_header_text"]).pack(side="left", padx=10)

        summary = ctk.CTkFrame(side, fg_color="transparent")
        summary.pack(fill="x", padx=10, pady=8)
        self.lbl_seen = self._status_row(summary, "👁", "Dilihat")
        self.lbl_answered = self._status_row(summary, "◉", "Sudah dijawab")
        self.lbl_unanswered = self._status_row(summary, "○", "Belum terjawab")
        self.lbl_flagged = self._status_row(summary, "⚑", "Ditandai")

        tabs = ctk.CTkFrame(side, fg_color=COLORS["filter_bg"], corner_radius=4)
        tabs.pack(fill="x", padx=10, pady=(6, 8))
        tabs.grid_columnconfigure((0, 1, 2), weight=1)
        self.filter_buttons = {}
        for col, (key, text) in enumerate([("all", "All"), ("unanswered", "○"), ("flagged", "⚑")]):
            btn = ctk.CTkButton(tabs, text=text, height=26, corner_radius=3, font=FONTS["bold"],
                                command=lambda k=key: self.set_filter(k))
            btn.grid(row=0, column=col, sticky="ew", padx=2, pady=2)
            self.filter_buttons[key] = btn

        sec_bar = ctk.CTkFrame(side, fg_color="transparent")
        sec_bar.pack(fill="x", padx=10, pady=(2, 4))
        self.lbl_section_side = ctk.CTkLabel(sec_bar, text="Section", font=FONTS["bold"],
                                             text_color=COLORS["header_text"])
        self.lbl_section_side.pack(side="left")
        self.lbl_section_ratio = ctk.CTkLabel(sec_bar, text="0/0", font=FONTS["bold"],
                                              text_color=COLORS["accent_text"])
        self.lbl_section_ratio.pack(side="right")

        self.page_list = ctk.CTkScrollableFrame(side, fg_color=COLORS["list_bg"], corner_radius=0)
        self.page_list.pack(fill="both", expand=True, padx=4, pady=(0, 6))

    def _build_question_area(self):
        self.question_area = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.question_area.grid(row=2, column=1, sticky="nsew", padx=(6, 16), pady=12)

    def _build_footer(self):
        footer = ctk.CTkFrame(self, fg_color=COLORS["header"], corner_radius=0, height=44)
        footer.grid(row=3, column=0, columnspan=2, sticky="ew")
        footer.grid_propagate(False)

        def footer_button(text, command, side, padx, width=110):
            btn = ctk.CTkButton(
                footer, text=text, command=command, width=width, fg_color="transparent",
                hover_color=COLORS["item_hover"], text_color=COLORS["header_text"],
                text_color_disabled=COLORS["disabled_text"], font=FONTS["bold"],
            )
            btn.pack(side=side, padx=padx, pady=6)
            return btn

        self.btn_flag = footer_button("⚑  Tandai untuk ditinjau kembali", self.toggle_flag, "left", 20, 220)
        self.btn_next = footer_button("Selanjutnya  »", lambda: self.go_to(self.index + 1), "right", (5, 25))
        self.btn_prev = footer_button("«  Sebelumnya", lambda: self.go_to(self.index - 1), "right", 5)

    def _build_page_buttons(self):
        """Tombol halaman dibuat SEKALI; selanjutnya hanya di-configure."""
        for i in range(len(self.items)):
            self.page_buttons.append(ctk.CTkButton(
                self.page_list, anchor="w", height=30, corner_radius=2,
                command=lambda idx=i: self.go_to(idx),
            ))

    # ------------------------------------------------------------------ aksi
    def go_to(self, index):
        if 0 <= index < len(self.items):
            self.index = index
            self.show_question()

    def set_filter(self, key):
        self.filter = key
        self.refresh_status()

    def toggle_flag(self):
        qid = self.items[self.index]["id"]
        self.flagged.symmetric_difference_update({qid})
        self.refresh_status()

    def _on_answer(self, qid, letter):
        self.refresh_status()

    def show_question(self):
        for widget in self.question_area.winfo_children():
            widget.destroy()

        item = self.items[self.index]
        self.seen.add(item["id"])
        self._enter_section(item["_section"], item["_section_title"])

        renderer = RENDERERS.get(item.get("format"))
        if renderer:
            renderer(self.question_area, item, self.answers, mode=self.mode, on_answer=self._on_answer)
        else:
            ctk.CTkLabel(
                self.question_area,
                text=f"[Kartu {item.get('format')} — {item.get('question', '')}]",
                font=FONTS["question"],
            ).pack(anchor="w", pady=20)

        self.lbl_page.configure(text=f"Halaman {self.index + 1} dari {len(self.items)}")
        self.btn_prev.configure(state="normal" if self.index > 0 else "disabled")
        self.btn_next.configure(state="normal" if self.index < len(self.items) - 1 else "disabled")
        self.refresh_status()

    def _enter_section(self, section, title):
        if section != self.current_section:
            self.current_section = section
            self.section_seconds = 0
            self.lbl_section_timer_name.configure(text=title[:18])
            self.lbl_section_side.configure(text=title[:24])

    # ------------------------------------------------------- status dan sidebar
    def refresh_status(self):
        indices = self.section_indices[self.current_section]
        ids = [self.items[i]["id"] for i in indices]
        total = len(ids)
        answered = sum(1 for q in ids if q in self.answers)

        self.lbl_seen.configure(text=f"{sum(1 for q in ids if q in self.seen)}/{total}")
        self.lbl_answered.configure(text=f"{answered}/{total}")
        self.lbl_unanswered.configure(text=f"{total - answered}/{total}")
        self.lbl_flagged.configure(text=f"{sum(1 for q in ids if q in self.flagged)}/{total}")
        self.lbl_section_ratio.configure(text=f"{answered}/{total}")

        for key, btn in self.filter_buttons.items():
            on = key == self.filter
            btn.configure(fg_color=COLORS["filter_on"] if on else COLORS["filter_off"],
                          text_color=COLORS["filter_on_text"] if on else COLORS["filter_off_text"])

        if self.items[self.index]["id"] in self.flagged:
            self.btn_flag.configure(text="⚑  Batal tandai soal ini",
                                    fg_color=COLORS["flag"], text_color="#FFFFFF")
        else:
            self.btn_flag.configure(text="⚑  Tandai untuk ditinjau kembali",
                                    fg_color="transparent", text_color=COLORS["header_text"])
        self._refresh_sidebar(indices)

    def _refresh_sidebar(self, indices):
        for btn in self.page_buttons:
            btn.pack_forget()
        for number, i in enumerate(indices, start=1):
            qid = self.items[i]["id"]
            answered, flagged = qid in self.answers, qid in self.flagged
            if self.filter == "unanswered" and answered:
                continue
            if self.filter == "flagged" and not flagged:
                continue

            icon = "⚑" if flagged else "◉" if answered else "👁" if qid in self.seen else "○"
            active = i == self.index
            self.page_buttons[i].configure(
                text=f"  {icon}  Hal. {number}",
                fg_color=COLORS["item_active"] if active else COLORS["item"],
                hover_color=COLORS["item_active_hover"] if active else COLORS["item_hover"],
                text_color=COLORS["item_active_text"] if active else COLORS["header_text"],
                font=FONTS["bold"] if active else FONTS["body"],
            )
            self.page_buttons[i].pack(fill="x", pady=1)

    # ---------------------------------------------------------------- pewaktu
    def _tick(self):
        self.lbl_total_timer.configure(text=format_time(self.total_seconds))
        self.lbl_section_timer.configure(text=format_time(self.section_seconds))
        self.total_seconds += 1
        self.section_seconds += 1
        self._timer_job = self.after(1000, self._tick)

    def destroy(self):
        if self._timer_job:
            self.after_cancel(self._timer_job)
        super().destroy()


if __name__ == "__main__":
    with open("tests/fixtures/contoh_mini.json", encoding="utf-8") as file:
        document = json.load(file)

    ctk.set_appearance_mode("light")
    app = ctk.CTk()
    app.title("EPTify - CBT Player")
    app.geometry("1124x600")
    app.minsize(880, 500)
    PlayerScreen(app, document).pack(fill="both", expand=True)
    app.mainloop()