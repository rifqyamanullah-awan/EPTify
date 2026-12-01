"""Konfigurasi lokasi data dan pengaturan aplikasi."""
import json
from pathlib import Path

APP_DIR = Path.home() / ".eptify"
SETTINGS_FILE = APP_DIR / "settings.json"
FALLBACK_SETS_FILE = APP_DIR / "fallback_sets.json"

DEFAULT_SETTINGS = {
    "theme": "Light",
    "api_key": "",
    "base_url": "",
    "model_name": "",
    "daily_limit": 20,
}


def load_settings() -> dict:
    """Membaca pengaturan dari file lokal atau membuat pengaturan bawaan."""
    APP_DIR.mkdir(parents=True, exist_ok=True)
    if not SETTINGS_FILE.exists():
        save_settings(DEFAULT_SETTINGS)
        return DEFAULT_SETTINGS.copy()
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
        merged = {**DEFAULT_SETTINGS, **data}
        if merged.get("theme") == "System":
            merged["theme"] = "Light"
            save_settings(merged)
        return merged
    except (json.JSONDecodeError, OSError):
        return DEFAULT_SETTINGS.copy()


def save_settings(settings: dict) -> None:
    """Menyimpan pengaturan ke file JSON di folder pengguna."""
    APP_DIR.mkdir(parents=True, exist_ok=True)
    merged = {**DEFAULT_SETTINGS, **settings}
    with open(SETTINGS_FILE, "w", encoding="utf-8") as file:
        json.dump(merged, file, indent=2, ensure_ascii=False)