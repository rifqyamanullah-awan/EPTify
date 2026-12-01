import json
from pathlib import Path

import customtkinter as ctk

from eptify.config import FALLBACK_SETS_FILE
from eptify.ui.screens.simulation import check_ept_standard


def _load_all_sets() -> list:
    """Mengambil daftar set soal dari repository Peran A atau cadangan lokal."""
    try:
        from eptify.storage.repository import get_question_set, list_question_sets
        summaries = list_question_sets()
        results = []
        for item in summaries:
            full = get_question_set(item["id"])
            doc = full.get("document")
            if isinstance(doc, str):
                doc = json.loads(doc)
            results.append(
                {
                    "id": item["id"],
                    "title": item.get("title", "Paket Soal"),
                    "origin": item.get("origin", "campus"),
                    "document": doc,
                }
            )
        return results
    except ImportError:
        sets = []
        if FALLBACK_SETS_FILE.exists():
            with open(FALLBACK_SETS_FILE, "r", encoding="utf-8") as file:
                sets.extend(json.load(file))
        sample_dir = Path("data/samples")
        if not sets and sample_dir.exists():
            for sample_file in sample_dir.glob("*.json"):
                try:
                    with open(sample_file, "r", encoding="utf-8") as file:
                        doc = json.load(file)
                    sets.append(
                        {
                            "id": sample_file.stem,
                            "title": doc.get("title", sample_file.stem),
                            "origin": "contoh_bawaan",
                            "document": doc,
                        }
                    )
                except (json.JSONDecodeError, OSError):
                    continue
        return sets


def _delete_set_by_id(set_id: str) -> None:
    try:
        from eptify.storage.repository import delete_question_set
        delete_question_set(set_id)
    except ImportError:
        if FALLBACK_SETS_FILE.exists():
            with open(FALLBACK_SETS_FILE, "r", encoding="utf-8") as file:
                sets = json.load(file)
            filtered = [item for item in sets if str(item.get("id")) != str(set_id)]
            with open(FALLBACK_SETS_FILE, "w", encoding="utf-8") as file:
                json.dump(filtered, file, indent=2, ensure_ascii=False)


class LibraryScreen(ctk.CTkFrame):
    """Layar Perpustakaan untuk melihat, memulai latihan/simulasi, atau menghapus set soal."""

    def __init__(self, master, app=None):
        super().__init__(master, fg_color="transparent")
        self.app = app

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(20, 12))

        ctk.CTkLabel(
            header,
            text="Perpustakaan Set Soal",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="Impor Soal Baru",
            fg_color="#1B4F9C",
            hover_color="#163E7A",
            command=lambda: self.app.show_screen("importer") if self.app else None,
        ).pack(side="right")

        self.list_container = ctk.CTkScrollableFrame(self)
        self.list_container.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        self._render_sets()

    def _render_sets(self) -> None:
        for widget in self.list_container.winfo_children():
            widget.destroy()

        question_sets = _load_all_sets()
        if not question_sets:
            ctk.CTkLabel(
                self.list_container,
                text="Belum ada set soal tersimpan. Silakan impor file JSON terlebih dahulu.",
                text_color="gray",
                font=ctk.CTkFont(size=14),
            ).pack(pady=40)
            return

        for qset in question_sets:
            doc = qset.get("document", {})
            is_standard, _mismatches = check_ept_standard(doc)
            mode_label = (
                "Standar EPT - Latihan & Simulasi"
                if is_standard
                else "Non-Standar EPT - Khusus Mode Latihan"
            )

            card = ctk.CTkFrame(self.list_container)
            card.pack(fill="x", pady=6, padx=4)

            info = ctk.CTkFrame(card, fg_color="transparent")
            info.pack(side="left", fill="both", expand=True, padx=14, pady=10)

            ctk.CTkLabel(
                info,
                text=qset.get("title", "Tanpa Judul"),
                font=ctk.CTkFont(size=15, weight="bold"),
            ).pack(anchor="w")

            ctk.CTkLabel(
                info,
                text=f"Sumber: {qset.get('origin', '-')} | {mode_label}",
                font=ctk.CTkFont(size=12),
                text_color="gray",
            ).pack(anchor="w")

            btn_group = ctk.CTkFrame(card, fg_color="transparent")
            btn_group.pack(side="right", padx=14, pady=10)

            ctk.CTkButton(
                btn_group,
                text="Mulai Latihan",
                width=115,
                fg_color="#16A34A",
                hover_color="#15803D",
                command=lambda s=qset: self._start_practice(s),
            ).pack(side="left", padx=4)

            if is_standard:
                ctk.CTkButton(
                    btn_group,
                    text="Mulai Simulasi",
                    width=115,
                    fg_color="#1B4F9C",
                    hover_color="#163E7A",
                    command=lambda s=qset: self._start_simulation(s),
                ).pack(side="left", padx=4)

            ctk.CTkButton(
                btn_group,
                text="Hapus",
                width=75,
                fg_color="#C0392B",
                hover_color="#922B21",
                command=lambda sid=qset["id"]: self._delete_set(sid),
            ).pack(side="left", padx=4)

    def _start_practice(self, question_set: dict) -> None:
        if self.app:
            self.app.show_screen("practice", question_set=question_set)

    def _start_simulation(self, question_set: dict) -> None:
        if self.app:
            self.app.show_screen("simulation", question_set=question_set)

    def _delete_set(self, set_id: str) -> None:
        _delete_set_by_id(set_id)
        self._render_sets()