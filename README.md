# EPTify Desktop

EPTify adalah aplikasi desktop Python untuk latihan EPT.

## Persyaratan

- Python 3.12

## Membuat lingkungan virtual

```powershell
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
```

Jika PowerShell menolak skrip aktivasi, gunakan Command Prompt:

```bat
venv\Scripts\activate.bat
```

## Memasang pustaka

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
```

## Menjalankan aplikasi

Pastikan lingkungan virtual sudah aktif, lalu jalankan:

```powershell
python main.py
```

Jendela berjudul **EPTify** akan menampilkan teks **Halo EPTify**.

## Menjalankan uji

```powershell
pytest
```
