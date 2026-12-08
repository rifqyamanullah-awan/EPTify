@echo off
setlocal
cd /d "%~dp0"
title EPTify Launcher

if not exist "venv\Scripts\python.exe" (
    echo Menyiapkan lingkungan aplikasi EPTify untuk pertama kali...
    py -3.12 -m venv venv 2>nul
    if %errorlevel% neq 0 (
        python -m venv venv
    )
    if %errorlevel% neq 0 (
        echo [GALAT] Python tidak ditemukan. Silakan pasang Python 3.12+ terlebih dahulu.
        pause
        exit /b 1
    )
    echo Mengunduh dan memasang pustaka yang diperlukan...
    "venv\Scripts\python.exe" -m pip install --upgrade pip
    "venv\Scripts\python.exe" -m pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo.
        echo [GALAT] Gagal memasang pustaka. Pastikan koneksi internet aktif.
        pause
        exit /b 1
    )
)

"venv\Scripts\python.exe" main.py
if %errorlevel% neq 0 (
    echo.
    echo [GALAT] Aplikasi berhenti karena terjadi kesalahan di atas.
    pause
)
