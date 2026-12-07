import json
import sys
from pathlib import Path
from typing import Any

PEMETAAN_SUARA_DEFAULT: dict[str, str] = {
    "man": "en-US-AndrewNeural",
    "woman": "en-US-AvaNeural",
    "narrator": "en-US-ChristopherNeural",
}

KECEPATAN_SUARA_DEFAULT: dict[str, str] = {
    "man": "+0%",
    "woman": "+0%",
    "narrator": "-5%",
}

PILIHAN_SUARA_TERSEDIA: dict[str, list[str]] = {
    "man": [
        "en-US-AndrewNeural",
        "en-US-GuyNeural",
        "en-US-ChristopherNeural",
        "en-GB-RyanNeural",
    ],
    "woman": [
        "en-US-AvaNeural",
        "en-US-JennyNeural",
        "en-US-AriaNeural",
        "en-GB-SoniaNeural",
    ],
    "narrator": [
        "en-US-ChristopherNeural",
        "en-US-AndrewNeural",
        "en-US-AriaNeural",
        "en-GB-RyanNeural",
    ],
}

FONT_FAMILY = "Open Sans"
FONT_SMALL = "Segoe UI"

COLOR_PALETTE: dict[str, str] = {
    "bg_primary": "#FAFBFD",
    "bg_secondary": "#E3E6EA",
    "text_primary": "#0F172A",
    "text_muted": "#475569",
    "accent": "#2E40FF",
    "accent_hover": "#0015FF",
    "white": "#FFFFFF",
    "border": "#CBD5E1",
    "success": "#16A34A",
    "success_bg": "#DCFCE7",
    "warning": "#D97706",
    "warning_bg": "#FEF3C7",
    "danger": "#DC2626",
    "danger_bg": "#FEE2E2",
    "highlight": "#FEF08A",
}


def get_bundle_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def get_assets_dir() -> Path:
    return get_bundle_dir() / "assets"


def get_data_dir() -> Path:
    data_dir = Path.home() / ".eptify"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_db_path() -> Path:
    return get_data_dir() / "eptify.db"


def get_audio_root_dir() -> Path:
    audio_dir = get_data_dir() / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    return audio_dir


def get_settings_path() -> Path:
    return get_data_dir() / "settings.json"


def load_settings() -> dict[str, Any]:
    path = get_settings_path()
    defaults: dict[str, Any] = {
        "voices": dict(PEMETAAN_SUARA_DEFAULT),
        "rates": dict(KECEPATAN_SUARA_DEFAULT),
        "api_key": "",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    }
    if not path.exists():
        return defaults
    try:
        with path.open("r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            voices = dict(PEMETAAN_SUARA_DEFAULT)
            if isinstance(loaded.get("voices"), dict):
                voices.update(loaded["voices"])
            rates = dict(KECEPATAN_SUARA_DEFAULT)
            if isinstance(loaded.get("rates"), dict):
                rates.update(loaded["rates"])
            defaults.update(loaded)
            defaults["voices"] = voices
            defaults["rates"] = rates
    except Exception:
        pass
    return defaults


def save_settings(settings: dict[str, Any]) -> None:
    path = get_settings_path()
    with path.open("w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)
