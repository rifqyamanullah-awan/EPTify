"""Semua warna dan font aplikasi. Ubah di sini, seluruh tampilan ikut berubah."""
import json
from pathlib import Path

COLORS = {
    # bilah atas dan sub-header
    "bg": "#E8B923",
    "topbar": "#1B568A",
    "topbar_text": "#FFFFFF",
    "topbar_subtext": "#E0E7FF",
    "header": "#D9A714",
    "header_text": "#3B2E04",
    "accent_text": "#854D0E",
    # kotak pewaktu
    "timer": "#10B981",
    "timer_text": "#FFFFFF",
    # sidebar
    "panel_header": "#C4C4C4",
    "panel_header_text": "#1F2937",
    "list_bg": "#E3B322",
    "item": "#D9A714",
    "item_hover": "#C9980E",
    "item_active": "#1B568A",
    "item_active_hover": "#15436B",
    "item_active_text": "#FFFFFF",
    "filter_bg": "#E5E7EB",
    "filter_on": "#6B7280",
    "filter_on_text": "#FFFFFF",
    "filter_off": "#F3F4F6",
    "filter_off_text": "#374151",
    "flag": "#B45309",
    "disabled_text": "#8C6D11",
    # kartu soal
    "card": "#FFFFFF",
    "card_border": "#D0D5DD",
    "text": "#1D2939",
    "info_bg": "#D9EFE3",
    "info_border": "#8CC6A5",
    "info_text": "#1E5631",
    "correct": "#15803D",
    "wrong": "#B91C1C",
    "dropdown": "#F2F4F7",
    "dropdown_button": "#D0D5DD",
    "dropdown_hover": "#98A2B3",
    "check_fill": "#1D2939",
    "check_hover": "#475467",
    "check_border": "#667085",
}

FONTS = {
    "title": ("Arial", 16, "bold"),
    "header": ("Arial", 13, "bold"),
    "small": ("Arial", 10),
    "body": ("Arial", 12),
    "bold": ("Arial", 12, "bold"),
    "question": ("Arial", 15),
    "question_underline": ("Arial", 15, "underline"),
    "feedback": ("Arial", 13, "bold"),
}


def load_overrides(path):
    """Timpa warna dari berkas JSON (opsional). Kunci tidak dikenal diabaikan."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    for key, value in data.items():
        if key in COLORS and isinstance(value, str):
            COLORS[key] = value
    return True