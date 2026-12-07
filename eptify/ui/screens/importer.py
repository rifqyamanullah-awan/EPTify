from __future__ import annotations

import uuid
from pathlib import Path
from tkinter import filedialog
from typing import TYPE_CHECKING
import customtkinter as ctk

from eptify.config import (
    COLOR_PALETTE as C,
    FONT_FAMILY,
    FONT_SMALL,
    KECEPATAN_SUARA_DEFAULT,
    PEMETAAN_SUARA_DEFAULT,
    PILIHAN_SUARA_TERSEDIA,
    get_bundle_dir,
    load_settings,
)
from eptify.core.import_audio import (
    copy_set_audio_files,
    generate_set_audio_with_edge_tts,
    get_required_audio_files,
    has_listening_section,
)
from eptify.core.import_json import import_json_file
from eptify.core.schemas.question_set import QuestionSetDocument
from eptify.core.simulation import check_simulation_eligibility
from eptify.ui.dialogs import show_error, show_info, show_warning
from eptify.ui.tasks import BackgroundTaskRunner
from eptify.ui.widgets import CleanDropdown

if TYPE_CHECKING:
    from eptify.ui.app import EPTifyApp


class ImporterScreen(ctk.CTkFrame):
    def __init__(self, master: ctk.CTkBaseClass, app: "EPTifyApp") -> None:
        super().__init__(master, fg_color=C["bg_primary"], corner_radius=0)
        self.app = app
        self._selected_json_path: Path | None = None
        self._validated_doc: QuestionSetDocument | None = None
        self._runner = BackgroundTaskRunner(self)
        self._settings = load_settings()

        self.audio_mode_var = ctk.StringVar(value="edge_tts")
        self.audio_folder_var = ctk.StringVar(value="Belum ada folder dipilih")
        self._raw_audio_folder: str = ""

        self.man_voice_var = ctk.StringVar(value=self._settings["voices"].get("man", PEMETAAN_SUARA_DEFAULT["man"]))
        self.woman_voice_var = ctk.StringVar(value=self._settings["voices"].get("woman", PEMETAAN_SUARA_DEFAULT["woman"]))
        self.narrator_voice_var = ctk.StringVar(
            value=self._settings["voices"].get("narrator", PEMETAAN_SUARA_DEFAULT["narrator"])
        )

        self._build_ui()

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=28, pady=(24, 6))
        ctk.CTkLabel(
            header,
            text="Impor Set Soal JSON",
            font=ctk.CTkFont(family=FONT_FAMILY, size=24, weight="bold"),
            text_color=C["text_primary"],
        ).pack(side="left")

        ctk.CTkLabel(
            self,
            text="Unggah berkas JSON soal EPT, pilih metode penyediaan audio Listening, lalu simpan ke perpustakaan.",
            font=ctk.CTkFont(family=FONT_SMALL, size=13),
            text_color=C["text_muted"],
        ).pack(anchor="w", padx=28, pady=(0, 12))

        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=(0, 20))

        step1 = ctk.CTkFrame(
            body,
            fg_color=C["white"],
            corner_radius=12,
            border_width=1,
            border_color=C["border"],
        )
        step1.pack(fill="x", pady=6)

        ctk.CTkLabel(
            step1,
            text="Langkah 1 — Pilih Berkas Soal (.json)",
            font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight="bold"),
            text_color=C["text_primary"],
        ).pack(anchor="w", padx=20, pady=(16, 10))

        row1 = ctk.CTkFrame(step1, fg_color="transparent")
        row1.pack(fill="x", padx=20, pady=(0, 16))

        ctk.CTkButton(
            row1,
            text="Pilih Berkas .json",
            height=36,
            fg_color=C["accent"],
            hover_color=C["accent_hover"],
            text_color=C["white"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            command=self._choose_json_file,
        ).pack(side="left")

        ctk.CTkButton(
            row1,
            text="Muat Contoh Set Bawaan (30 Soal)",
            height=36,
            fg_color=C["white"],
            hover_color="#F1F5F9",
            border_width=1,
            border_color=C["border"],
            text_color=C["text_primary"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            command=self._load_builtin_sample,
        ).pack(side="left", padx=(10, 0))

        self.file_badge = ctk.CTkFrame(
            row1,
            fg_color=C["bg_primary"],
            corner_radius=8,
            border_width=1,
            border_color=C["border"],
        )
        self.file_badge.pack(side="left", padx=14, fill="x", expand=True)

        self.file_label = ctk.CTkLabel(
            self.file_badge,
            text="Belum ada berkas JSON dipilih",
            font=ctk.CTkFont(family=FONT_SMALL, size=13),
            text_color=C["text_muted"],
            anchor="w",
        )
        self.file_label.pack(fill="x", padx=12, pady=7)

        step2 = ctk.CTkFrame(
            body,
            fg_color=C["white"],
            corner_radius=12,
            border_width=1,
            border_color=C["border"],
        )
        step2.pack(fill="x", pady=6)

        ctk.CTkLabel(
            step2,
            text="Langkah 2 — Konfigurasi Audio Listening",
            font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight="bold"),
            text_color=C["text_primary"],
        ).pack(anchor="w", padx=20, pady=(16, 10))

        ctk.CTkRadioButton(
            step2,
            text="Generate audio MP3 otomatis dari naskah script menggunakan edge-tts",
            variable=self.audio_mode_var,
            value="edge_tts",
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            text_color=C["text_primary"],
            fg_color=C["accent"],
            command=self._toggle_audio_options,
        ).pack(anchor="w", padx=20, pady=(2, 6))

        self.tts_panel = ctk.CTkFrame(
            step2,
            fg_color=C["bg_primary"],
            corner_radius=10,
            border_width=1,
            border_color=C["border"],
        )
        self.tts_panel.pack(fill="x", padx=36, pady=(0, 12))

        voice_grid = ctk.CTkFrame(self.tts_panel, fg_color="transparent")
        voice_grid.pack(fill="x", padx=14, pady=12)

        for col, (label, var, options) in enumerate(
            [
                ("Suara Man (+0%):", self.man_voice_var, PILIHAN_SUARA_TERSEDIA["man"]),
                ("Suara Woman (+0%):", self.woman_voice_var, PILIHAN_SUARA_TERSEDIA["woman"]),
                ("Suara Narrator (-5%):", self.narrator_voice_var, PILIHAN_SUARA_TERSEDIA["narrator"]),
            ]
        ):
            sub = ctk.CTkFrame(voice_grid, fg_color="transparent")
            sub.grid(row=0, column=col, padx=8, sticky="ew")
            voice_grid.columnconfigure(col, weight=1)
            ctk.CTkLabel(
                sub,
                text=label,
                font=ctk.CTkFont(family=FONT_SMALL, size=12, weight="bold"),
                text_color=C["text_primary"],
            ).pack(anchor="w")

            dd = CleanDropdown(
                sub,
                values=options,
                variable=var,
                width=240,
                height=36,
                show_arrow=True,
                font_size=13,
            )
            dd.pack(fill="x", pady=(4, 0))

        ctk.CTkRadioButton(
            step2,
            text="Gunakan file audio MP3 milik sendiri dari folder lokal",
            variable=self.audio_mode_var,
            value="local_mp3",
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            text_color=C["text_primary"],
            fg_color=C["accent"],
            command=self._toggle_audio_options,
        ).pack(anchor="w", padx=20, pady=(4, 6))

        self.local_audio_panel = ctk.CTkFrame(
            step2,
            fg_color=C["bg_primary"],
            corner_radius=10,
            border_width=1,
            border_color=C["border"],
        )
        self.local_audio_panel.pack(fill="x", padx=36, pady=(0, 16))

        local_row = ctk.CTkFrame(self.local_audio_panel, fg_color="transparent")
        local_row.pack(fill="x", padx=14, pady=10)

        ctk.CTkButton(
            local_row,
            text="Pilih Folder Audio MP3",
            width=170,
            height=34,
            fg_color=C["white"],
            hover_color="#F1F5F9",
            border_width=1,
            border_color=C["border"],
            text_color=C["text_primary"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            command=self._choose_audio_folder,
        ).pack(side="left")

        ctk.CTkLabel(
            local_row,
            textvariable=self.audio_folder_var,
            font=ctk.CTkFont(family=FONT_SMALL, size=12),
            text_color=C["text_muted"],
        ).pack(side="left", padx=12)

        step3 = ctk.CTkFrame(
            body,
            fg_color=C["white"],
            corner_radius=12,
            border_width=1,
            border_color=C["border"],
        )
        step3.pack(fill="x", pady=6)

        ctk.CTkLabel(
            step3,
            text="Langkah 3 — Ringkasan Validasi & Simpan",
            font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight="bold"),
            text_color=C["text_primary"],
        ).pack(anchor="w", padx=20, pady=(16, 10))

        self.status_box = ctk.CTkTextbox(
            step3,
            height=155,
            fg_color=C["bg_primary"],
            text_color=C["text_primary"],
            border_width=1,
            border_color=C["border"],
            font=ctk.CTkFont(family=FONT_SMALL, size=13),
        )
        self.status_box.pack(fill="x", padx=20, pady=(0, 14))
        self.status_box.insert("1.0", "Silakan pilih berkas JSON pada Langkah 1 untuk melihat hasil pemeriksaan.")
        self.status_box.configure(state="disabled")

        action_row = ctk.CTkFrame(step3, fg_color="transparent")
        action_row.pack(fill="x", padx=20, pady=(0, 18))

        self.import_btn = ctk.CTkButton(
            action_row,
            text="Simpan Set Soal ke Perpustakaan",
            height=40,
            fg_color=C["accent"],
            hover_color=C["accent_hover"],
            text_color=C["white"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            state="disabled",
            command=self._execute_import,
        )
        self.import_btn.pack(side="left")

        self.progress_label = ctk.CTkLabel(
            action_row,
            text="",
            font=ctk.CTkFont(family=FONT_SMALL, size=13, weight="bold"),
            text_color=C["accent"],
        )
        self.progress_label.pack(side="left", padx=16)

        self._toggle_audio_options()

    def _toggle_audio_options(self) -> None:
        is_tts = self.audio_mode_var.get() == "edge_tts"
        if is_tts:
            self.local_audio_panel.pack_forget()
            self.tts_panel.pack(fill="x", padx=36, pady=(0, 12))
        else:
            self.tts_panel.pack_forget()
            self.local_audio_panel.pack(fill="x", padx=36, pady=(0, 16))

    def _set_status_text(self, text: str) -> None:
        self.status_box.configure(state="normal")
        self.status_box.delete("1.0", "end")
        self.status_box.insert("1.0", text)
        self.status_box.configure(state="disabled")

    def _load_builtin_sample(self) -> None:
        sample_path = get_bundle_dir() / "data" / "samples" / "contoh_set_eptify.json"
        if not sample_path.exists():
            show_error(self, "Galat", "Berkas contoh bawaan tidak ditemukan.")
            return
        self._load_and_validate_path(sample_path)

    def _choose_json_file(self) -> None:
        chosen = filedialog.askopenfilename(
            title="Pilih Berkas JSON Soal EPT",
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")],
        )
        if not chosen:
            return
        self._load_and_validate_path(Path(chosen))

    def _load_and_validate_path(self, path: Path) -> None:
        self._selected_json_path = path
        self.file_label.configure(text=path.name, text_color=C["text_primary"])
        if not self._raw_audio_folder:
            self._raw_audio_folder = str(path.parent)
            self.audio_folder_var.set(self._raw_audio_folder)

        res = import_json_file(path, require_answers=True)
        if not res.is_valid or res.document is None:
            self._validated_doc = None
            self.import_btn.configure(state="disabled")
            err_lines = ["VALIDASI GAGAL — Ditemukan galat berikut:\n"]
            for e in res.errors:
                err_lines.append(f"• {e}")
            self._set_status_text("\n".join(err_lines))
            return

        doc = res.document
        self._validated_doc = doc
        self.import_btn.configure(state="normal")

        sim_check = check_simulation_eligibility(doc)
        if not sim_check.eligible:
            show_warning(self, "Peringatan Jumlah Soal Mode Simulasi", sim_check.warnings[0])

        counts = {"structure_written_expression": 0, "reading": 0, "listening": 0}
        for sec in doc.sections:
            if sec.type == "structure_written_expression":
                counts["structure_written_expression"] += len(sec.items)
            elif sec.type == "reading":
                counts["reading"] += len(sec.items)
            elif sec.type == "listening":
                for p in sec.parts:
                    counts["listening"] += len(p.items)

        req_audio = get_required_audio_files(doc)
        lines = [
            "VALIDASI BERHASIL!",
            f"Judul Set : {doc.title}",
            f"Asal      : {doc.source.origin}",
            f"Rincian   : SWE = {counts['structure_written_expression']} soal  |  "
            f"Reading = {counts['reading']} soal  |  Listening = {counts['listening']} soal",
            f"Berkas Audio Dibutuhkan ({len(req_audio)}): {', '.join(req_audio) if req_audio else 'Tidak ada'}",
        ]
        if not sim_check.eligible:
            lines.append(f"\nCatatan Simulasi: {sim_check.warnings[0]}")
        if res.warnings:
            lines.append("\nPeringatan Format:")
            for w in res.warnings:
                lines.append(f"• {w}")

        self._set_status_text("\n".join(lines))

    def _choose_audio_folder(self) -> None:
        folder = filedialog.askdirectory(title="Pilih Folder yang Berisi File MP3 Listening")
        if folder:
            self._raw_audio_folder = folder
            self.audio_folder_var.set(folder)

    def _execute_import(self) -> None:
        if self._validated_doc is None:
            return
        doc = self._validated_doc
        set_id = str(uuid.uuid4())

        if not has_listening_section(doc):
            self.app.repo.save_question_set(doc, set_id=set_id)
            show_info(self, "Impor Berhasil", f"Set soal '{doc.title}' berhasil disimpan ke perpustakaan!")
            self.app.navigate("library")
            return

        mode = self.audio_mode_var.get()
        if mode == "local_mp3":
            src_folder = self._raw_audio_folder.strip()
            if not src_folder:
                show_error(self, "Folder Audio Kosong", "Silakan pilih folder sumber file MP3 terlebih dahulu.")
                return
            errors = copy_set_audio_files(doc, Path(src_folder), set_id)
            if errors:
                show_error(
                    self,
                    "Impor Ditolak — Audio Hilang",
                    "Set ditolak karena ada berkas audio yang tidak ditemukan:\n\n" + "\n".join(errors),
                )
                return
            self.app.repo.save_question_set(doc, set_id=set_id)
            show_info(self, "Impor Berhasil", f"Set soal '{doc.title}' dan file audionya berhasil disimpan!")
            self.app.navigate("library")
            return

        voices = {
            "man": self.man_voice_var.get(),
            "woman": self.woman_voice_var.get(),
            "narrator": self.narrator_voice_var.get(),
        }
        rates = dict(KECEPATAN_SUARA_DEFAULT)

        self.import_btn.configure(state="disabled")
        self.progress_label.configure(text="Menyiapkan pembuatan audio edge-tts...")

        def worker(report_cb):
            generate_set_audio_with_edge_tts(
                doc=doc,
                set_id=set_id,
                voices=voices,
                rates=rates,
                progress_cb=lambda idx, total, msg: report_cb(msg),
            )
            return set_id

        def on_progress(msg: str) -> None:
            self.progress_label.configure(text=msg)

        def on_success(created_id: str) -> None:
            self.app.repo.save_question_set(doc, set_id=created_id)
            self.progress_label.configure(text="")
            self.import_btn.configure(state="normal")
            show_info(
                self,
                "Impor & Sintesis Audio Berhasil",
                f"Seluruh audio Listening berhasil dibuat dan set '{doc.title}' siap digunakan!",
            )
            self.app.navigate("library")

        def on_error(exc: Exception) -> None:
            self.progress_label.configure(text="")
            self.import_btn.configure(state="normal")
            show_error(
                self,
                "Gagal Membuat Audio edge-tts",
                f"Terjadi kesalahan saat mengonversi naskah ke MP3 (pastikan koneksi internet aktif):\n\n{exc}",
            )

        self._runner.run(worker, on_progress=on_progress, on_success=on_success, on_error=on_error)
