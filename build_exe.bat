@echo off
setlocal
cd /d "%~dp0"
title Membangun EPTify.exe

if not exist "venv\Scripts\python.exe" (
    py -3.12 -m venv venv 2>nul
    if %errorlevel% neq 0 python -m venv venv
)
"venv\Scripts\python.exe" -m pip install --upgrade pip
"venv\Scripts\python.exe" -m pip install -r requirements.txt -r requirements-dev.txt

"venv\Scripts\pyinstaller.exe" --noconfirm --onefile --windowed ^
  --name "EPTify" ^
  --add-data "data;data" ^
  --add-data "assets;assets" ^
  --collect-all customtkinter ^
  --collect-all edge_tts ^
  --collect-all pygame ^
  main.py

echo.
echo Selesai! Berkas aplikasi mandiri tersedia di folder dist\EPTify.exe
pause
