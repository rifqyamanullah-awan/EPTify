# EPTify — Aplikasi Desktop Persiapan & Simulasi English Proficiency Test (EPT)

**EPTify** adalah aplikasi desktop berbasis Python untuk membantu mahasiswa dan peserta ujian mempersiapkan _English Proficiency Test_ (EPT / TOEFL ITP) secara terstruktur, mandiri, dan menyerupai kondisi ujian sesungguhnya.

Aplikasi ini menyatukan paket soal berformat JSON tervalidasi, sintesis suara otomatis (_Text-to-Speech_) multi-pembicara untuk bagian _Listening_, dua mode pengerjaan (**Mode Latihan** & **Mode Simulasi**).

## Cara Menggunakan & Instalasi

Anda dapat menjalankan **EPTify** melalui dua cara sesuai kebutuhan Anda:

### Opsi 1: Pengguna Umum Windows (Tanpa Instalasi Python)

Bagi pengguna akhir di sistem operasi Windows yang ingin langsung menggunakan aplikasi tanpa mengatur lingkungan pemrograman:

1. Buka halaman [**Releases**](../../releases "null") pada repositori GitHub ini.
    
2. Unduh berkas arsip aplikasi terbaru (`EPTify-Windows.zip`).
    
3. Ekstrak seluruh isi file `.zip` ke dalam satu folder pilihan Anda.
    
4. Klik ganda **`EPTify.exe`** untuk langsung membuka aplikasi. _(Catatan: Jika muncul peringatan keamanan **Windows protected your PC / SmartScreen**, klik **More info** lalu pilih **Run anyway**)._
    

### Opsi 2: Developer (Menjalankan dari Source Code)

Bagi developer yang ingin meninjau kode sumber, menjalankan pengujian otomatis, atau memodifikasi aplikasi:

1. **Pastikan Python 3.12 sudah terpasang** di sistem Anda.
    
2. **Clone repositori ini dan masuk ke direktori proyek:**
    
    ```
    git clone <URL_REPOSITORI_GITHUB_ANDA>
    cd EPTify
    ```
    
3. **Buat dan aktifkan** _**virtual environment**_**:**
    
    - **Windows (PowerShell):**
        
        ```
        py -3.12 -m venv venv
        .\venv\Scripts\Activate.ps1
        ```
        
    - **macOS / Linux:**
        
        ```
        python3.12 -m venv venv
        source venv/bin/activate
        ```
        
4. **Instal seluruh dependensi:**
    
    ```
    pip install -r requirements.txt
    ```
    
5. **Jalankan aplikasi desktop:**
    
    ```
    python main.py
    ```
    
    _(Catatan: Pastikan koneksi internet aktif saat mengimpor soal Listening yang membutuhkan sintesis suara otomatis `edge-tts`; setelah terimpor, seluruh sesi ujian dapat dijalankan secara luring / offline)._
    
6. **Menjalankan Pengujian Otomatis (**_**Unit Tests**_**):**
    
    ```
    python -m pytest
    ```
    
7. **Membangun Berkas Eksekusi Mandiri Windows (`.exe`):**
    
    ```
    .\build_exe.bat
    ```
    

## Fitur Utama

1. **Impor & Validasi Paket Soal Terstruktur (`ImporterScreen`)**
    
    - Mendukung impor berkas paket soal `.json` (UTF-8, maksimal 5 MB) dengan validasi skema ketat menggunakan **Pydantic** (pemeriksaan kunci ganda, integritas referensi `passage_id` & `script_id`, serta batas panjang baris bacaan).
        
    - Dilengkapi kartu panduan **Konversi Dokumen via AI** (tombol salin _prompt_ terstandar) untuk memudahkan konversi soal dari berkas PDF atau DOCX menjadi JSON yang kompatibel dengan EPTify.
        
2. **Sintesis Audio Otomatis (`edge-tts` & `pygame.mixer`)**
    
    - Jika paket soal _Listening_ belum memiliki berkas `.mp3` fisik, EPTify secara otomatis membangkitkan rekaman percakapan (_short conversation_, _long conversation_, dan _talk_) sesuai peran pembicara (`man`, `woman`, `narrator`) ke direktori terisolasi `~/.eptify/audio/<set_id>/`.
        
    - Proses sintesis dijalankan di _background thread_ (`threading` + `queue`) sehingga antarmuka tetap responsif.
        
3. **Perpustakaan Paket Soal (`LibraryScreen`)**
    
    - Menampilkan daftar paket soal yang telah diimpor beserta metadata jumlah butir soal, status pengerjaan, dan opsi menghapus paket soal (termasuk pembersihan otomatis aset audio terkait).
        
4. **Dua Mode Pengerjaan (`PlayerScreen`)**
    
    - **Mode Latihan:** Bebas berpindah antar-nomor dan antar-bagian tanpa batas waktu untuk fokus belajar.
        
    - **Mode Simulasi:** Pewaktu hitung mundur ketat per bagian (_Structure & Written Expression_ 25 menit, _Reading Comprehension_ 55 menit, _Listening Comprehension_ 35 menit), penguncian navigasi mundur antar-seksi, dan perpindahan otomatis (_auto-advance_) saat waktu habis.
        
    - **Antarmuka Khusus per Bagian:** Tampilan _split-screen_ dengan penomoran baris kelipatan 5 dan stabilo (_highlight_) pada bagian _Reading_, pemutar audio otomatis terkelompok per naskah pada _Listening_, serta penanda ragu-ragu (_Flag_) pada panel navigasi nomor.
        
5. **Evaluasi Skor & Pembahasan (`ResultScreen`)**
    
    - Menampilkan rekap skor total, ketepatan per bagian, perbandingan jawaban pengguna dengan kunci jawaban, serta penjelasan pembahasan untuk setiap butir soal.
        
6. **Kustomisasi Suara (`SettingsScreen`)**
    
    - Pengaturan profil suara _Text-to-Speech_ yang tersimpan secara persisten di `~/.eptify/settings.json`.
    
## Arsitektur Sistem & Teknologi

EPTify menerapkan **Arsitektur Tiga Lapisan (**_**Layered Architecture**_**)** untuk memisahkan logika bisnis, penyimpanan data, dan antarmuka pengguna:

```
EPTify/
├── main.py                     # Titik masuk (entry point) aplikasi desktop
├── build_exe.bat               # Skrip packaging aplikasi mandiri Windows (PyInstaller)
├── requirements.txt            # Daftar dependensi Python
├── eptify/
│   ├── config.py               # Manajemen direktori data lokal (~/.eptify/) & settings.json
│   ├── schemas/
│   │   └── question_set.py     # Kontrak model data Pydantic (QuestionSetDocument)
│   ├── core/                   # Lapisan Logika Inti (murni tanpa ketergantungan GUI)
│   │   ├── import_json.py      # Pembacaan dan parsing aman berkas JSON
│   │   ├── import_audio.py     # Penyalinan MP3 lokal & sintesis audio edge-tts
│   │   ├── validation.py       # Validasi skema, referensi ID, dan aturan panjang baris
│   │   ├── scoring.py          # Ekstraksi butir soal & kalkulasi skor per bagian
│   │   ├── simulation.py       # Aturan pewaktu & batas navigasi Mode Simulasi
│   │   └── status.py           # Pelacakan status pengerjaan & penanda (flag) soal
│   ├── storage/                # Lapisan Persistensi Data
│   │   ├── db.py               # Inisialisasi skema database SQLite (~/.eptify/eptify.db)
│   │   └── repository.py       # Operasi CRUD paket soal, sesi pengerjaan, & riwayat
│   └── ui/                     # Lapisan Antarmuka Pengguna (CustomTkinter)
│       ├── app.py              # Kerangka jendela utama & navigasi antar-layar
│       ├── theme.py            # Konfigurasi palet warna dan tipografi
│       ├── threading_utils.py  # BackgroundTaskRunner (threading + queue)
│       └── screens/
│           ├── library.py      # Layar perpustakaan paket soal
│           ├── importer.py     # Layar impor JSON & salin prompt konversi AI
│           ├── player.py       # Layar pengerjaan soal (Latihan & Simulasi)
│           ├── result.py       # Layar hasil skor & pembahasan
│           ├── history.py      # Layar riwayat pengerjaan
│           └── settings.py     # Layar pengaturan suara TTS
└── tests/                      # Pengujian otomatis (pytest)
```

### Teknologi Utama yang Digunakan

- **Python 3.12** — Bahasa pemrograman utama.
    
- **CustomTkinter** — Antarmuka grafis (_GUI_) desktop modern.
    
- **Pydantic** — Validasi tipe dan kontrak struktur data paket soal JSON.
    
- **SQLite (`sqlite3`)** — Penyimpanan relasional lokal untuk paket soal, sesi ujian, jawaban, dan penanda soal (`ON DELETE CASCADE`).
    
- **edge-tts** — Sintesis suara _Text-to-Speech_ multi-pembicara untuk soal _Listening_.
    
- **pygame (`pygame.mixer`)** — Pemutaran berkas audio MP3 di dalam aplikasi.
    
- **PyInstaller** — Pengemasan aplikasi menjadi berkas eksekusi mandiri (`.exe`).
    

## Penyimpanan Data Lokal

Seluruh data pengguna disimpan secara terisolasi pada direktori home pengguna (`~/.eptify/`):

- `~/.eptify/eptify.db` — Database SQLite berisi daftar paket soal, riwayat pengerjaan, dan jawaban.
    
- `~/.eptify/settings.json` — Konfigurasi suara _Text-to-Speech_ pilihan pengguna.
    
- `~/.eptify/audio/<set_id>/` — Direktori berkas audio MP3 yang diisolasi berdasarkan UUID masing-masing paket soal.
    

## Tim Pengembang

Proyek ini dikembangkan untuk memenuhi Tugas Proyek Akhir mata kuliah **Dasar-Dasar Pemrograman 1 (DDP 1)**, Fakultas Ilmu Komputer, Universitas Indonesia:

- **Rifqy Amanullah Hermawan (Core & Storage):** Validasi skema Pydantic, impor JSON & audio (`edge-tts`), serta arsitektur database SQLite & repositori.
    
- **Danish Nabil Rahman Simanungkalit (Session, Timer & Audio):** Mesin aturan Mode Simulasi, pemutar audio `pygame.mixer`, serta skrip _packaging_ aplikasi.
    
- **Laesya Fataha Rani Mulyadi (UI Screens & Packaging):** Desain dan implementasi seluruh layar antarmuka CustomTkinter serta alur navigasi.