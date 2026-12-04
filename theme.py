"""Palet warna dan konstanta gaya AgroSiram.

Satu sumber kebenaran untuk UI Streamlit, grafik Plotly, PNG Matplotlib,
laporan PDF, dan salindia PPTX agar warna selalu konsisten.
"""

from __future__ import annotations

PALETTE: dict[str, str] = {
    "daun": "#2E7D32",        # primer
    "daun_tua": "#1B4332",    # judul, teks kuat
    "krem": "#FAF6EC",        # latar
    "krem_gelap": "#F0E9D6",  # latar sekunder / kartu
    "cabai": "#D62828",       # aksen
    "air": "#2A9FD6",         # info / Singkat
    "oranye": "#E85D04",      # peringatan / Lama
    "putih": "#FFFFFF",
    "abu": "#6B7B73",         # teks sekunder
    "kuning": "#E9A23B",      # kurva Kering
}

CATEGORY_COLOR: dict[str, str] = {
    "Singkat": PALETTE["air"],
    "Sedang": PALETTE["daun"],
    "Lama": PALETTE["oranye"],
}

CATEGORY_ICON: dict[str, str] = {
    "Singkat": "💧",
    "Sedang": "🌱",
    "Lama": "☀️",
}

CURVE_COLOR: dict[str, str] = {
    "Kering": PALETTE["kuning"],
    "Lembab": PALETTE["daun"],
    "Basah": PALETTE["air"],
    "Sejuk": PALETTE["air"],
    "Normal": PALETTE["daun"],
    "Panas": PALETTE["cabai"],
}

FONT_FAMILY_WEB = "Inter, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
FONT_FAMILY_EXPORT = "DejaVu Sans"
FONT_FAMILY_SLIDE = "Segoe UI"

FILL_ALPHA = 0.18
GRID_COLOR = "rgba(27, 67, 50, 0.10)"
MAX_DURATION_DISPLAY = 30  # batas atas indikator durasi (menit)


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Ubah kode warna '#RRGGBB' menjadi tuple (R, G, B) 0-255."""
    value = hex_color.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def hex_to_rgba(hex_color: str, alpha: float) -> str:
    """Ubah kode warna '#RRGGBB' menjadi string CSS 'rgba(r, g, b, a)'."""
    r, g, b = hex_to_rgb(hex_color)
    return f"rgba({r}, {g}, {b}, {alpha})"
