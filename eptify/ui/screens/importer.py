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

AI_CONVERSION_PROMPT = """Anda adalah asisten konversi soal ujian bahasa Inggris (EPT / TOEFL ITP) ke format JSON standar aplikasi EPTify v1.0.

Tugas Anda: Ekstrak seluruh materi, teks bacaan, transkrip audio, butir soal, kunci jawaban, dan pembahasan dari dokumen yang saya lampirkan (PDF, DOCX, gambar, atau teks mentah) menjadi SATU blok kode JSON murni yang valid dan siap diimpor ke EPTify.

1. DAFTAR NILAI ENUM WAJIB (CASE-SENSITIVE, DILARANG DI LUAR DAFTAR)
Setiap field berikut HANYA boleh diisi dengan salah satu nilai persis di bawah ini:

- "schema_version" : "1.0"
- "kind"           : "question_set"
- "source.origin"  : "own" | "open_license" | "user_import"  (gunakan "user_import" secara default)
- "sections[].type":
    * "structure_written_expression"
    * "reading"          (JANGAN tulis "reading_comprehension")
    * "listening"        (JANGAN tulis "listening_comprehension")
- Pada "structure_written_expression" -> "items[].format":
    * "structure"          (untuk soal melengkapi kalimat rumpang)
    * "written_expression" (untuk soal mencari bagian kata yang salah)
- Pada "listening" -> "parts[].format":
    * "short_conversation" (JANGAN tulis "A" atau "Part A")
    * "long_conversation"  (JANGAN tulis "B" atau "Part B")
    * "talk"               (JANGAN tulis "C", "Part C", atau "monologue")
- Pada "turns[].speaker":
    * "man"
    * "woman"
    * "narrator"
- Pada "items[].answer":
    * "A" | "B" | "C" | "D"

2. CARA MENENTUKAN ENUM JIKA TIDAK TERTULIS EKSPLISIT DI DOKUMEN
Jika dokumen sumber tidak mencantumkan label bagian atau hanya menulis "Part A / B / C" atau "Section 1 / 2 / 3", tentukan nilai enum dari ciri-ciri konten berikut:

A. Penentuan "sections[].type":
   - "structure_written_expression": soal melengkapi kalimat rumpang atau mencari kata/frasa bergaris bawah yang salah.
   - "reading": soal yang merujuk pada teks bacaan (passage).
   - "listening": soal yang memiliki transkrip dialog/monolog atau instruksi mendengarkan rekaman.

B. Penentuan "format" pada "structure_written_expression":
   - "structure": kalimat memiliki bagian kosong (gunakan "____" tepat 4 garis bawah di dalam field "stem").
   - "written_expression": kalimat memiliki 4 kata/frasa yang ditandai sebagai pilihan A, B, C, D (pecah kalimat menjadi array "segments", JANGAN gunakan field "stem").

C. Penentuan "parts[].format" pada "listening":
   - "short_conversation": percakapan pendek (biasanya 2–3 giliran bicara antara 2 orang) dan 1 percakapan hanya diikuti 1 pertanyaan.
   - "long_conversation": percakapan panjang (lebih dari 4 giliran bicara / diskusi mendalam antara 2 pembicara) dan 1 percakapan diikuti 3–5 pertanyaan sekaligus.
   - "talk": monolog / ceramah / pengumuman oleh 1 pembicara utama (dosen, pemandu, penyiar) dan diikuti 3–5 pertanyaan sekaligus.

D. Penentuan "turns[].speaker":
   - Gunakan "man" atau "woman" untuk percakapan dua orang.
   - Untuk "talk" (monolog 1 pembicara), gunakan "narrator" (atau "man"/"woman" secara konsisten).
   - JANGAN masukkan teks pertanyaan soal ke dalam "turns" karena pertanyaan sudah ditulis di field "question" pada masing-masing item.

3. ATURAN STRUKTUR PER SECTION (WAJIB DIPATUHI)
1. Keluaran HARUS berupa JSON murni yang valid tanpa komentar, tanpa trailing comma, dan tanpa key ganda.
2. Root objek hanya memiliki: "schema_version", "kind", "title", "source", dan "sections" (minimal 1 section; jika dokumen hanya berisi sebagian jenis soal, sertakan section yang ada saja).
3. JANGAN tambahkan field "number" pada item maupun field "title" pada objek section.
4. Aturan detail tiap section:

   A. Section "structure_written_expression":
      - Hanya memiliki "type" dan "items": [ ... ].
      - Jika item berformat "structure":
        * Wajib memiliki: "id" (unik, misal "s1"), "format": "structure", "stem": "<kalimat dengan ____>", "choices": {"A": "...", "B": "...", "C": "...", "D": "..."}, "answer", dan "explanation".
      - Jika item berformat "written_expression":
        * Wajib memiliki: "id" (unik, misal "w1"), "format": "written_expression", "segments": [ ... ], "answer", dan "explanation" (tidak perlu field "choices" terpisah karena teks pilihan sudah ada di "segments", atau ikuti struktur segments di contoh bawah).
        * Di dalam "segments", pecah kalimat secara berurutan menjadi potongan teks biasa `{"text": "..."}` dan tepat 4 potongan kata/frasa yang diuji `{"text": "<kata>", "key": "A"}`, `{"text": "<kata>", "key": "B"}`, `{"text": "<kata>", "key": "C"}`, `{"text": "<kata>", "key": "D"}` sehingga jika seluruh `"text"` digabung akan membentuk kalimat lengkap yang utuh beserta spasinya.

   B. Section "reading":
      - Memiliki "type": "reading", "passages": [ ... ], dan "items": [ ... ].
      - SATU teks bacaan HANYA BOLEH ditulis SATU KALI di dalam "passages" dengan satu "id" unik (misal "p1"). JANGAN PERNAH menduplikasi teks bacaan yang sama dan JANGAN memasukkan isi teks bacaan ke dalam "question".
      - Setiap objek di "passages" berisi: "id", "title" (isi "" jika tidak ada judul), dan "paragraphs" (array 2 dimensi `list[list[str]]`, di mana setiap paragraf dipecah menjadi baris-baris string dengan panjang MAKSIMAL 90 karakter per baris tanpa memotong kata di tengah).
      - Setiap objek di "items" berisi: "id" (unik, misal "r1"), "passage_id" (merujuk ke "id" passage terkait), "question", "choices" (4 kunci "A"–"D"), "answer", dan "explanation".

   C. Section "listening":
      - Memiliki "type": "listening" dan "parts": [ ... ].
      - Kelompokkan berdasarkan jenisnya di dalam "parts", di mana setiap elemen "parts" memiliki: "format" ("short_conversation" | "long_conversation" | "talk"), "scripts": [ ... ], dan "items": [ ... ].
      - SATU naskah audio ditulis SATU KALI di "scripts" dengan "id" unik (misal "ls1"), "audio": "<huruf_kecil_angka_underscore>.mp3" (pola wajib: `^[a-z0-9_-]{1,60}\\.mp3$`), dan "turns": [ ... ].
      - Setiap objek di "items" berisi: "id" (unik, misal "l1"), "script_id" (merujuk ke "id" script terkait), "question_audio": "<nama_file>.mp3" (opsional, pola nama file sama), "question", "choices" (4 kunci "A"–"D"), "answer", dan "explanation".

4. CONTOH STRUKTUR JSON YANG BENAR
```json
{
  "schema_version": "1.0",
  "kind": "question_set",
  "title": "Contoh Set Latihan EPTify",
  "source": {
    "origin": "user_import"
  },
  "sections": [
    {
      "type": "structure_written_expression",
      "items": [
        {
          "id": "s1",
          "format": "structure",
          "stem": "The migration patterns of Arctic terns ____ researchers for decades because the birds travel from pole to pole each year.",
          "choices": {
            "A": "fascinating",
            "B": "have fascinated",
            "C": "they fascinate",
            "D": "to fascinate"
          },
          "answer": "B",
          "explanation": "Subjek kalimat jamak ('patterns') dengan keterangan waktu 'for decades' memerlukan bentuk present perfect 'have fascinated'."
        },
        {
          "id": "w1",
          "format": "written_expression",
          "segments": [
            { "text": "Solar panels " },
            { "text": "installed", "key": "A" },
            { "text": " on residential roofs can " },
            { "text": "significant", "key": "B" },
            { "text": " reduce monthly electricity " },
            { "text": "expenses", "key": "C" },
            { "text": " during " },
            { "text": "sunny", "key": "D" },
            { "text": " seasons." }
          ],
          "answer": "B",
          "explanation": "Kata 'significant' menerangkan kata kerja 'reduce', sehingga harus berbentuk adverbia 'significantly'."
        }
      ]
    },
    {
      "type": "reading",
      "passages": [
        {
          "id": "p1",
          "title": "Bioluminescence in the Deep Ocean",
          "paragraphs": [
            [
              "Below a depth of two hundred meters, sunlight fades into near-total darkness,",
              "creating an environment where vision relies on internally generated light."
            ],
            [
              "Deep-sea creatures use this glow for survival in remarkably diverse ways.",
              "Some species of squid eject luminous clouds to startle predators and escape."
            ]
          ]
        }
      ],
      "items": [
        {
          "id": "r1",
          "passage_id": "p1",
          "question": "What is the main topic of the passage?",
          "choices": {
            "A": "How sunlight penetrates deep ocean currents",
            "B": "The mechanism and survival roles of deep-sea bioluminescence",
            "C": "Why incandescent bulbs overheat underwater",
            "D": "The hunting habits of shallow-water squid"
          },
          "answer": "B",
          "explanation": "Paragraf pertama menjelaskan mekanisme bioluminesensi dan paragraf kedua memaparkan fungsi bertahannya."
        }
      ]
    },
    {
      "type": "listening",
      "parts": [
        {
          "format": "short_conversation",
          "scripts": [
            {
              "id": "ls1",
              "audio": "ls1_script.mp3",
              "turns": [
                { "speaker": "woman", "text": "Are you still planning to take the statistics seminar this afternoon?" },
                { "speaker": "man", "text": "Actually, the professor posted a notice that today's session has been postponed until Thursday." }
              ]
            }
          ],
          "items": [
            {
              "id": "l1",
              "script_id": "ls1",
              "question_audio": "l1_question.mp3",
              "question": "What does the man say about the statistics seminar?",
              "choices": {
                "A": "It has been moved to a larger room",
                "B": "It will take place on Thursday instead of today",
                "C": "The professor canceled the entire course",
                "D": "Attendance is optional this afternoon"
              },
              "answer": "B",
              "explanation": "Pria tersebut menjelaskan bahwa sesi hari ini ditunda hingga hari Kamis ('postponed until Thursday')."
            }
          ]
        },
        {
          "format": "long_conversation",
          "scripts": [
            {
              "id": "ls2",
              "audio": "ls2_script.mp3",
              "turns": [
                { "speaker": "woman", "text": "Excuse me, Professor Miller. Do you have a moment to discuss my research outline?" },
                { "speaker": "man", "text": "Of course, Clara. Come on in. I read your draft last night." },
                { "speaker": "woman", "text": "Thank you! I'm worried that my third section might be too broad." },
                { "speaker": "man", "text": "Why don't you focus exclusively on lithium-iron-phosphate systems?" }
              ]
            }
          ],
          "items": [
            {
              "id": "l2",
              "script_id": "ls2",
              "question_audio": "l2_question.mp3",
              "question": "What is the main purpose of the woman's visit?",
              "choices": {
                "A": "To request an extension on her final exam",
                "B": "To get feedback on her research paper outline",
                "C": "To apply for a lab assistant position",
                "D": "To borrow equipment from the engineering building"
              },
              "answer": "B",
              "explanation": "Clara menemui Profesor Miller untuk mendiskusikan kerangka makalah penelitiannya."
            }
          ]
        },
        {
          "format": "talk",
          "scripts": [
            {
              "id": "ls3",
              "audio": "ls3_script.mp3",
              "turns": [
                { "speaker": "narrator", "text": "Welcome to the university botanical conservatory. Before we begin our guided tour, please keep your camera lenses covered until they adjust to the warm air." }
              ]
            }
          ],
          "items": [
            {
              "id": "l3",
              "script_id": "ls3",
              "question_audio": "l3_question.mp3",
              "question": "Why does the speaker advise visitors to keep camera lenses covered at first?",
              "choices": {
                "A": "Photography is prohibited inside the conservatory",
                "B": "High humidity and warm air may fog the lenses",
                "C": "Bright flashes can harm delicate orchid petals",
                "D": "Sprinklers operate continuously along the walkway"
              },
              "answer": "B",
              "explanation": "Lensa kamera perlu ditutup sementara agar menyesuaikan diri dengan kelembapan tinggi dan udara hangat."
            }
          ]
        }
      ]
    }
  ]
}
Sekarang, konversikan seluruh soal dari dokumen yang saya lampirkan dengan mematuhi daftar enum dan aturan struktur JSON di atas secara ketat."""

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

        self._ai_expanded = False

        ai_card = ctk.CTkFrame(
            self,
            fg_color=C["white"],
            corner_radius=12,
            border_width=1,
            border_color=C["border"],
        )
        ai_card.pack(fill="x", padx=28, pady=(0, 16))

        # 1. Bagian Header (Selalu tampil ringkas)
        ai_header = ctk.CTkFrame(ai_card, fg_color="transparent")
        ai_header.pack(fill="x", padx=20, pady=12)

        ctk.CTkLabel(
            ai_header,
            text="Punya Soal PDF / DOCX? Konversi ke JSON via AI",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=C["text_primary"],
        ).pack(side="left")

        self.toggle_ai_btn = ctk.CTkButton(
            ai_header,
            text="Lihat Prompt ▼",
            width=130,
            height=30,
            fg_color=C["bg_primary"],
            hover_color=C["border"],
            text_color=C["accent"],
            border_width=1,
            border_color=C["accent"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            command=self._toggle_ai_card,
        )
        self.toggle_ai_btn.pack(side="right")

        # 2. Bagian Konten / Body (Tersembunyi secara default)
        self.ai_body = ctk.CTkFrame(ai_card, fg_color="transparent")

        body_top = ctk.CTkFrame(self.ai_body, fg_color="transparent")
        body_top.pack(fill="x", padx=20, pady=(0, 8))

        ctk.CTkLabel(
            body_top,
            text=(
                "Salin prompt berikut, lalu tempelkan ke ChatGPT, Gemini, atau Claude bersamaan "
                "dengan file soal Anda untuk menghasilkan file .json yang siap diimpor."
            ),
            font=ctk.CTkFont(family=FONT_SMALL, size=12),
            text_color=C["text_muted"],
            wraplength=580,
            justify="left",
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        self.copy_prompt_btn = ctk.CTkButton(
            body_top,
            text="Salin Prompt",
            width=120,
            height=30,
            fg_color=C["accent"],
            hover_color=C["accent_hover"],
            text_color=C["white"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            command=self._copy_ai_prompt,
        )
        self.copy_prompt_btn.pack(side="right", padx=(12, 0))

        self.prompt_textbox = ctk.CTkTextbox(
            self.ai_body,
            height=130,
            fg_color=C["bg_primary"],
            text_color=C["text_primary"],
            border_width=1,
            border_color=C["border"],
            font=ctk.CTkFont(family="Consolas", size=11),
            wrap="word",
        )
        self.prompt_textbox.pack(fill="x", padx=20, pady=(0, 16))
        self.prompt_textbox.insert("1.0", AI_CONVERSION_PROMPT)
        self.prompt_textbox.configure(state="disabled")

        self.progress_label = ctk.CTkLabel(
            action_row,
            text="",
            font=ctk.CTkFont(family=FONT_SMALL, size=13, weight="bold"),
            text_color=C["accent"],
        )
        self.progress_label.pack(side="left", padx=16)

        self._toggle_audio_options()

    def _toggle_ai_card(self) -> None:
        if self._ai_expanded:
            self.ai_body.pack_forget()
            self.toggle_ai_btn.configure(text="Lihat Prompt ▼")
            self._ai_expanded = False
        else:
            self.ai_body.pack(fill="x")
            self.toggle_ai_btn.configure(text="Sembunyikan ▲")
            self._ai_expanded = True

    def _copy_ai_prompt(self) -> None:
        root = self.winfo_toplevel()
        root.clipboard_clear()
        root.clipboard_append(AI_CONVERSION_PROMPT)
        root.update()

        self.copy_prompt_btn.configure(
            text="Tersalin!",
            fg_color="#64748B",       
            hover_color="#64748B",    
        )
        self.after(
            2000,
            lambda: self.copy_prompt_btn.configure(
                text="Salin Prompt AI",
                fg_color=C["accent"],
            ),
        )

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
