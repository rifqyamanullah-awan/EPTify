import json
import uuid
from tkinter import filedialog, messagebox

import customtkinter as ctk

from eptify.config import APP_DIR, FALLBACK_SETS_FILE
from eptify.ui.screens.simulation import check_ept_standard


def _validate_json_adapter(raw_text: str):
    """Memanggil fungsi validate_json_text milik Peran A jika sudah tersedia."""
    try:
        from eptify.core.import_json import validate_json_text

        doc, errors, warnings = validate_json_text(raw_text)
        return doc, errors, warnings
    except ImportError:
        try:
            doc = json.loads(raw_text.lstrip("\ufeff"))
            if not isinstance(doc, dict) or "sections" not in doc:
                return None, ["Struktur JSON tidak memiliki bagian sections."], []
            if not doc.get("title"):
                return None, ["Judul paket soal wajib diisi pada kolom title."], []
            return doc, [], []
        except json.JSONDecodeError as exc:
            return None, [f"Format JSON rusak pada baris {exc.lineno}: {exc.msg}"], []


def _save_set_adapter(doc: dict, raw_text: str) -> None:
    """Menyimpan paket soal melalui repository Peran A atau cadangan lokal."""
    try:
        from eptify.storage.repository import save_question_set
        save_question_set(
            title=doc.get("title", "Tanpa Judul"),
            origin=doc.get("source", {}).get("origin", "user_import"),
            document_json=raw_text,
        )
    except ImportError:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        existing = []
        if FALLBACK_SETS_FILE.exists():
            with open(FALLBACK_SETS_FILE, "r", encoding="utf-8") as file:
                existing = json.load(file)
        existing.append(
            {
                "id": str(uuid.uuid4())[:8],
                "title": doc.get("title", "Tanpa Judul"),
                "origin": doc.get("source", {}).get("origin", "user_import"),
                "document": doc,
            }
        )
        with open(FALLBACK_SETS_FILE, "w", encoding="utf-8") as file:
            json.dump(existing, file, indent=2, ensure_ascii=False)


class ImporterScreen(ctk.CTkFrame):
    """Layar untuk memeriksa dan mengimpor set soal berformat JSON."""

    def __init__(self, master, app=None):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.validated_doc = None
        self.validated_raw = ""
        self.is_ept_standard = False
        self.standard_mismatches = []

        ctk.CTkLabel(
            self,
            text="Impor Set Soal JSON",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(anchor="w", padx=20, pady=(20, 8))

        ctk.CTkLabel(
            self,
            text="Pilih file .json dari komputer atau tempelkan teks JSON di bawah ini.",
            text_color="gray",
        ).pack(anchor="w", padx=20, pady=(0, 12))

        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.pack(fill="x", padx=20, pady=(0, 8))

        ctk.CTkButton(
            top_bar,
            text="Pilih File JSON",
            fg_color="#1B4F9C",
            hover_color="#163E7A",
            command=self._pick_file,
        ).pack(side="left", padx=(0, 10))

        self.file_label = ctk.CTkLabel(top_bar, text="Belum ada file dipilih")
        self.file_label.pack(side="left")

        self.textbox = ctk.CTkTextbox(self, height=250)
        self.textbox.pack(fill="both", expand=True, padx=20, pady=8)

        self.feedback_box = ctk.CTkTextbox(self, height=105, state="disabled")
        self.feedback_box.pack(fill="x", padx=20, pady=8)

        action_bar = ctk.CTkFrame(self, fg_color="transparent")
        action_bar.pack(fill="x", padx=20, pady=(4, 16))

        ctk.CTkButton(
            action_bar,
            text="Periksa Format",
            fg_color="#1B4F9C",
            hover_color="#163E7A",
            command=self._check_json,
        ).pack(side="left", padx=(0, 10))

        self.save_btn = ctk.CTkButton(
            action_bar,
            text="Simpan ke Perpustakaan",
            state="disabled",
            fg_color="#16A34A",
            hover_color="#15803D",
            command=self._save_json,
        )
        self.save_btn.pack(side="left")

    def _set_feedback(self, message: str) -> None:
        self.feedback_box.configure(state="normal")
        self.feedback_box.delete("1.0", "end")
        self.feedback_box.insert("1.0", message)
        self.feedback_box.configure(state="disabled")

    def _pick_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Pilih File Soal JSON",
            filetypes=[("File JSON", "*.json")],
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8-sig") as file:
                content = file.read()
            self.textbox.delete("1.0", "end")
            self.textbox.insert("1.0", content)
            self.file_label.configure(text=path)
            self.save_btn.configure(state="disabled")
            self._set_feedback("File berhasil dimuat. Tekan tombol Periksa Format.")
        except OSError as exc:
            self._set_feedback(f"Gagal membaca file: {exc}")

    def _check_json(self) -> None:
        raw_text = self.textbox.get("1.0", "end").strip()
        if not raw_text:
            self._set_feedback("Kotak teks masih kosong. Masukkan teks JSON terlebih dahulu.")
            self.save_btn.configure(state="disabled")
            return

        doc, errors, warnings = _validate_json_adapter(raw_text)
        if errors:
            error_lines = "\n".join(f"- {err}" for err in errors)
            self._set_feedback(f"Ditemukan kesalahan format:\n{error_lines}")
            self.validated_doc = None
            self.save_btn.configure(state="disabled")
            return

        total_items = 0
        for section in doc.get("sections", []):
            total_items += len(section.get("items", []))
            for part in section.get("parts", []):
                total_items += len(part.get("items", []))

        is_standard, mismatches = check_ept_standard(doc)
        self.validated_doc = doc
        self.validated_raw = raw_text
        self.is_ept_standard = is_standard
        self.standard_mismatches = mismatches
        self.save_btn.configure(state="normal")

        lines = [
            "Validasi berhasil.",
            f"Judul: {doc.get('title', '-')} | Total butir soal: {total_items}",
        ]
        if warnings:
            lines.append("Peringatan format:")
            lines.extend(f"- {w}" for w in warnings)

        if not is_standard:
            lines.append("Catatan: Jumlah soal tidak sesuai standar EPT, hanya tersedia di Mode Latihan.")
            mismatch_text = "\n".join(f"- {m}" for m in mismatches)
            messagebox.showwarning(
                "Peringatan Jumlah Soal Non-Standar EPT",
                "Jumlah soal pada berkas ini belum sesuai standar simulasi EPT:\n"
                f"{mismatch_text}\n\n"
                "Set soal tetap dapat disimpan, tetapi hanya bisa dikerjakan melalui Mode Latihan.",
            )

        self._set_feedback("\n".join(lines))

    def _save_json(self) -> None:
        if not self.validated_doc:
            return
        if not self.is_ept_standard:
            proceed = messagebox.askyesno(
                "Konfirmasi Simpan Set Non-Standar",
                "Set soal ini tidak memenuhi standar simulasi EPT dan hanya bisa dipakai di Mode Latihan.\n\n"
                "Tetap simpan ke Perpustakaan?",
            )
            if not proceed:
                return

        _save_set_adapter(self.validated_doc, self.validated_raw)
        self.save_btn.configure(state="disabled")
        self._set_feedback("Paket soal berhasil disimpan ke Perpustakaan.")