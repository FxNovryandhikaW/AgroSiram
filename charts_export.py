"""Ekspor grafik statis beresolusi tinggi (PNG 300 dpi) untuk dokumen AgroSiram.

Memakai backend non-interaktif Matplotlib ("Agg"), fungsi keanggotaan dari
`fuzzy_engine`, dan palet warna dari `theme`.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np

from fuzzy_engine import MOISTURE, OUTPUT_CONSTANTS, SET_SHAPES, TEMPERATURE, FuzzyVariable, fmt_num
from theme import (
    CATEGORY_COLOR,
    CURVE_COLOR,
    FILL_ALPHA,
    FONT_FAMILY_EXPORT,
    MAX_DURATION_DISPLAY,
    PALETTE,
)

EXPORT_DPI = 300
BASE_DIR = Path(__file__).resolve().parent
DEFAULT_ASSETS_DIR = BASE_DIR / "assets"


def _apply_rc_style() -> None:
    """Atur gaya global Matplotlib agar selaras dengan tema AgroSiram."""
    plt.rcParams.update({
        "font.family": FONT_FAMILY_EXPORT,
        "font.size": 10.5,
        "axes.edgecolor": "#CBD5CE",
        "axes.linewidth": 0.9,
        "axes.labelcolor": PALETTE["daun_tua"],
        "axes.titlecolor": PALETTE["daun_tua"],
        "xtick.color": PALETTE["daun_tua"],
        "ytick.color": PALETTE["daun_tua"],
        "figure.facecolor": PALETTE["putih"],
        "axes.facecolor": PALETTE["putih"],
    })


def _corner_ticks(variable: FuzzyVariable) -> list[float]:
    """Gabungkan batas domain dan titik-titik sudut himpunan untuk sumbu-x."""
    low, high = variable.domain
    points = {low, high}
    for name in variable.sets:
        points.update(SET_SHAPES[name].points)
    return sorted(points)


def export_membership_png(variable: FuzzyVariable, out_path: Path) -> Path:
    """Simpan kurva fungsi keanggotaan sebuah variabel ke berkas PNG 300 dpi."""
    _apply_rc_style()
    low, high = variable.domain
    corners = _corner_ticks(variable)
    xs = np.union1d(np.linspace(low, high, 601), corners)

    fig, ax = plt.subplots(figsize=(7.4, 4.0), dpi=EXPORT_DPI)
    for pt in corners[1:-1]:
        ax.axvline(pt, color="#D8E0DA", linestyle=":", linewidth=0.9, zorder=1)

    for name, fn in variable.sets.items():
        ys = np.array([fn(float(v)) for v in xs])
        color = CURVE_COLOR[name]
        ax.plot(xs, ys, label=name, color=color, linewidth=2.6, zorder=3)
        ax.fill_between(xs, 0, ys, color=color, alpha=FILL_ALPHA, zorder=2)

    ax.set_title(
        f"Fungsi Keanggotaan {variable.label} ({variable.symbol} ∈ [{fmt_num(low)}, {fmt_num(high)}] {variable.unit})",
        fontsize=12, fontweight="bold", pad=26,
    )
    ax.set_xlabel(f"{variable.label} ({variable.unit})", fontweight="bold", labelpad=7)
    ax.set_ylabel("Derajat Keanggotaan (μ)", fontweight="bold", labelpad=7)
    ax.set_xlim(low, high)
    ax.set_ylim(0, 1.08)
    ax.set_xticks(corners)
    ax.set_xticklabels([fmt_num(v) for v in corners], fontsize=9)
    ax.set_yticks([0.0, 0.25, 0.5, 0.75, 1.0])
    ax.grid(axis="y", color="#E6ECE8", linewidth=0.8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(
        loc="upper center", bbox_to_anchor=(0.5, 1.13), ncol=3,
        frameon=False, fontsize=10, handlelength=2.2,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=EXPORT_DPI, bbox_inches="tight")
    plt.close(fig)
    return out_path


def export_output_png(out_path: Path) -> Path:
    """Simpan kurva singleton konstanta output Sugeno Orde-0 ke PNG 300 dpi."""
    _apply_rc_style()
    fig, ax = plt.subplots(figsize=(7.4, 3.8), dpi=EXPORT_DPI)

    zones = [
        (0.0, 10.0, "Zona Singkat (< 10)", CATEGORY_COLOR["Singkat"]),
        (10.0, 20.0, "Zona Sedang (10–20)", CATEGORY_COLOR["Sedang"]),
        (20.0, float(MAX_DURATION_DISPLAY), "Zona Lama (> 20)", CATEGORY_COLOR["Lama"]),
    ]
    for start, end, zone_label, color in zones:
        ax.axvspan(start, end, color=color, alpha=0.07, zorder=1)
        ax.text(
            (start + end) / 2, 1.13, zone_label,
            ha="center", va="center", fontsize=8.8, fontweight="bold", color=color,
        )

    for boundary in (10.0, 20.0):
        ax.axvline(boundary, color="#BDC8C1", linestyle="--", linewidth=1.0, zorder=2)

    for label, z_val in OUTPUT_CONSTANTS.items():
        color = CATEGORY_COLOR[label]
        ax.vlines(z_val, 0, 1.0, colors=color, linewidth=4.2, zorder=4)
        ax.scatter([z_val], [1.0], color=color, s=75, zorder=5, edgecolors=PALETTE["putih"], linewidths=1.5)
        ax.annotate(
            f"{label}\nz = {fmt_num(z_val)} menit",
            xy=(z_val, 0.62), xytext=(0, 0), textcoords="offset points",
            ha="center", va="center", fontsize=9.5, fontweight="bold", color=color, zorder=6,
            bbox={"boxstyle": "round,pad=0.35", "fc": PALETTE["putih"], "ec": color, "lw": 1.3},
        )

    ax.set_title(
        "Konstanta Konsekuen Output Sugeno Orde-0 & Batas Kategori Durasi",
        fontsize=11.8, fontweight="bold", pad=16,
    )
    ax.set_xlabel("Durasi Penyiraman z (menit)", fontweight="bold", labelpad=7)
    ax.set_ylabel("Bobot Singleton", fontweight="bold", labelpad=7)
    ax.set_xlim(0, MAX_DURATION_DISPLAY)
    ax.set_ylim(0, 1.22)
    ax.set_xticks([0, 5, 10, 15, 20, 25, 30])
    ax.set_yticks([0.0, 0.5, 1.0])
    ax.grid(axis="y", color="#E6ECE8", linewidth=0.8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=EXPORT_DPI, bbox_inches="tight")
    plt.close(fig)
    return out_path


def export_architecture_png(out_path: Path) -> Path:
    """Simpan diagram alur arsitektur sistem pakar AgroSiram ke PNG 300 dpi."""
    _apply_rc_style()
    fig, ax = plt.subplots(figsize=(13.0, 4.2), dpi=EXPORT_DPI)
    ax.set_xlim(0, 13.0)
    ax.set_ylim(0, 4.2)
    ax.axis("off")

    steps = [
        ("1. Input Lahan", "Kelembaban x: 0–100%\nSuhu Udara y: 15–45°C\nValidasi domain", PALETTE["air"]),
        ("2. Fuzzifikasi", "6 Himpunan Fuzzy\nKering · Lembab · Basah\nSejuk · Normal · Panas", PALETTE["daun"]),
        ("3. Inferensi Sugeno", "9 Aturan (R1–R9)\nOperator AND = MIN\nz ∈ {5, 15, 25} mnt", "#2D6A4F"),
        ("4. Defuzzifikasi", "Weighted Average\nZ* = Σ(αᵢ · zᵢ) / Σαᵢ\nPenjaga Σα > 0", PALETTE["oranye"]),
        ("5. Rekomendasi", "Singkat · Sedang · Lama\nDurasi Z* (menit)\nSaran Petani Cabai", PALETTE["daun_tua"]),
    ]

    box_w = 2.12
    box_h = 1.95
    y_top = 1.45
    xs = [0.30 + i * 2.57 for i in range(len(steps))]

    for idx, ((title, body, color), x0) in enumerate(zip(steps, xs)):
        card = mpatches.FancyBboxPatch(
            (x0, y_top), box_w, box_h,
            boxstyle="round,pad=0.05,rounding_size=0.14",
            facecolor=PALETTE["krem"], edgecolor=color, linewidth=1.8,
        )
        header = mpatches.FancyBboxPatch(
            (x0, y_top + box_h - 0.50), box_w, 0.50,
            boxstyle="round,pad=0.03,rounding_size=0.12",
            facecolor=color, edgecolor=color, linewidth=1.0,
        )
        ax.add_patch(card)
        ax.add_patch(header)
        ax.text(
            x0 + box_w / 2, y_top + box_h - 0.25, title,
            ha="center", va="center", color=PALETTE["putih"], fontsize=10.2, fontweight="bold",
        )
        ax.text(
            x0 + box_w / 2, y_top + (box_h - 0.50) / 2, body,
            ha="center", va="center", color=PALETTE["daun_tua"], fontsize=9.2, linespacing=1.45,
        )
        if idx < len(steps) - 1:
            ax.annotate(
                "", xy=(xs[idx + 1] - 0.06, y_top + box_h / 2),
                xytext=(x0 + box_w + 0.06, y_top + box_h / 2),
                arrowprops={"arrowstyle": "-|>,head_width=0.28,head_length=0.36",
                            "lw": 2.0, "color": PALETTE["daun_tua"]},
            )

    footer = mpatches.FancyBboxPatch(
        (0.30, 0.22), 12.40, 0.88,
        boxstyle="round,pad=0.05,rounding_size=0.14",
        facecolor=PALETTE["krem_gelap"], edgecolor="#D5CCB4", linewidth=1.2,
    )
    ax.add_patch(footer)
    ax.text(
        6.5, 0.66,
        "Arsitektur Modular Python\n"
        "fuzzy_engine.py (logika murni)  ·  theme.py (palet tunggal)  ·  "
        "app.py + charts_web.py (UI & Plotly)  ·  charts_export.py + generate_docs.py (PNG, PDF, PPTX)",
        ha="center", va="center", color=PALETTE["daun_tua"], fontsize=9.2,
        fontweight="bold", linespacing=1.45,
    )
    ax.text(
        6.5, 3.82, "Alur Kerja Mesin Inferensi & Arsitektur Modular AgroSiram",
        ha="center", va="center", color=PALETTE["daun_tua"], fontsize=13.5, fontweight="bold",
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=EXPORT_DPI, bbox_inches="tight")
    plt.close(fig)
    return out_path


def export_all_charts(assets_dir: Path = DEFAULT_ASSETS_DIR) -> dict[str, Path]:
    """Ekspor seluruh aset grafik PNG 300 dpi ke folder assets/."""
    assets_dir.mkdir(parents=True, exist_ok=True)
    outputs = {
        "kelembaban": export_membership_png(MOISTURE, assets_dir / "kurva_kelembaban.png"),
        "suhu": export_membership_png(TEMPERATURE, assets_dir / "kurva_suhu.png"),
        "output": export_output_png(assets_dir / "kurva_output.png"),
        "arsitektur": export_architecture_png(assets_dir / "arsitektur.png"),
    }
    return outputs


if __name__ == "__main__":
    generated = export_all_charts()
    for key, path in generated.items():
        print(f"[OK] {key}: {path.relative_to(BASE_DIR)} ({path.stat().st_size:,} byte)")
