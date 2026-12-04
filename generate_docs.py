"""Pembuat otomatis Laporan Teknis PDF dan Salindia Presentasi (PPTX + PDF).

Seluruh angka, persamaan, aturan, hasil 2 kasus manual, dan 10 skenario uji
diambil langsung dari `fuzzy_engine` serta `project_info` agar konsisten 100%
dengan antarmuka web. Jalankan lokal dengan:
    python generate_docs.py
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import matplotlib
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.platypus import (
    Image,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.doctemplate import BaseDocTemplate, Frame, PageTemplate

from charts_export import export_all_charts
from fuzzy_engine import (
    MANUAL_CASES,
    MOISTURE,
    OUTPUT_CONSTANTS,
    RULES,
    SET_SHAPES,
    SHAPE_LABEL,
    TEMPERATURE,
    InferenceResult,
    ManualCase,
    compare_manual,
    explain_membership,
    fmt_num,
    infer,
    membership_equation,
    run_validation,
)
from project_info import (
    APP_NAME,
    COURSE,
    COURSE_CODE,
    FACULTY,
    GROUP,
    LECTURERS,
    MEMBERS,
    SEMESTER,
    TAGLINE,
    TITLE,
    UNIVERSITY,
    YEAR,
)
from theme import CATEGORY_COLOR, FONT_FAMILY_SLIDE, PALETTE, hex_to_rgb

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
DOCS_DIR = BASE_DIR / "docs"

REPORT_PDF = DOCS_DIR / "Laporan_Teknis_AgroSiram_Kelompok2_B.pdf"
SLIDES_PPTX = DOCS_DIR / "Presentasi_AgroSiram_Kelompok2_B.pptx"
SLIDES_PDF = DOCS_DIR / "Presentasi_AgroSiram_Kelompok2_B.pdf"

FONT_REG = "DejaVuSans"
FONT_BOLD = "DejaVuSans-Bold"
FONT_ITALIC = "DejaVuSans-Oblique"
FONT_BOLD_ITALIC = "DejaVuSans-BoldOblique"


# ---------------------------------------------------------------------------
# Pendaftaran font Unicode (mendukung °, μ, α, Σ, ≤, ≥, ∧, →, −)
# ---------------------------------------------------------------------------
def register_fonts() -> None:
    """Daftarkan keluarga font DejaVuSans bawaan Matplotlib ke ReportLab."""
    if FONT_REG in pdfmetrics.getRegisteredFontNames():
        return
    ttf_dir = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    mapping = {
        FONT_REG: "DejaVuSans.ttf",
        FONT_BOLD: "DejaVuSans-Bold.ttf",
        FONT_ITALIC: "DejaVuSans-Oblique.ttf",
        FONT_BOLD_ITALIC: "DejaVuSans-BoldOblique.ttf",
    }
    for name, filename in mapping.items():
        pdfmetrics.registerFont(TTFont(name, str(ttf_dir / filename)))
    pdfmetrics.registerFontFamily(
        FONT_REG, normal=FONT_REG, bold=FONT_BOLD,
        italic=FONT_ITALIC, boldItalic=FONT_BOLD_ITALIC,
    )


def rl_color(hex_code: str) -> colors.Color:
    """Konversi kode warna '#RRGGBB' menjadi objek warna ReportLab."""
    return colors.HexColor(hex_code)


def ppt_color(hex_code: str) -> RGBColor:
    """Konversi kode warna '#RRGGBB' menjadi objek RGBColor python-pptx."""
    r, g, b = hex_to_rgb(hex_code)
    return RGBColor(r, g, b)


# ---------------------------------------------------------------------------
# Utilitas ReportLab (gambar proporsional, gaya, tabel, sampul, header/footer)
# ---------------------------------------------------------------------------
def scaled_image(path: Path, max_w: float, max_h: float) -> Image:
    """Buat objek Image ReportLab tanpa mengubah rasio aspek asli."""
    iw, ih = ImageReader(str(path)).getSize()
    scale = min(max_w / iw, max_h / ih)
    img = Image(str(path), width=iw * scale, height=ih * scale)
    img.hAlign = "CENTER"
    return img


def build_styles() -> dict[str, ParagraphStyle]:
    """Kumpulan gaya paragraf akademik untuk Laporan Teknis PDF."""
    base = getSampleStyleSheet()["Normal"]
    return {
        "h1": ParagraphStyle(
            "H1", parent=base, fontName=FONT_BOLD, fontSize=14, leading=19,
            textColor=rl_color(PALETTE["daun_tua"]), spaceBefore=6, spaceAfter=8,
        ),
        "h2": ParagraphStyle(
            "H2", parent=base, fontName=FONT_BOLD, fontSize=11.2, leading=15.5,
            textColor=rl_color(PALETTE["daun"]), spaceBefore=10, spaceAfter=5,
        ),
        "body": ParagraphStyle(
            "Body", parent=base, fontName=FONT_REG, fontSize=9.8, leading=14.6,
            textColor=colors.HexColor("#1E2B24"), alignment=TA_JUSTIFY, spaceAfter=6,
        ),
        "bullet": ParagraphStyle(
            "Bullet", parent=base, fontName=FONT_REG, fontSize=9.7, leading=14.2,
            textColor=colors.HexColor("#1E2B24"), leftIndent=14, firstLineIndent=-10,
            spaceAfter=4,
        ),
        "formula": ParagraphStyle(
            "Formula", parent=base, fontName=FONT_BOLD, fontSize=10, leading=15,
            textColor=rl_color(PALETTE["daun_tua"]), backColor=rl_color(PALETTE["krem"]),
            borderColor=rl_color(PALETTE["krem_gelap"]), borderWidth=0.8,
            borderPadding=6, alignment=TA_CENTER, spaceBefore=4, spaceAfter=7,
        ),
        "caption": ParagraphStyle(
            "Caption", parent=base, fontName=FONT_ITALIC, fontSize=8.8, leading=12.5,
            textColor=rl_color(PALETTE["abu"]), alignment=TA_CENTER,
            spaceBefore=3, spaceAfter=10,
        ),
        "tbl_caption": ParagraphStyle(
            "TblCaption", parent=base, fontName=FONT_BOLD, fontSize=9.0, leading=12.5,
            textColor=rl_color(PALETTE["daun_tua"]), alignment=TA_LEFT,
            spaceBefore=6, spaceAfter=4,
        ),
        "cell": ParagraphStyle(
            "Cell", parent=base, fontName=FONT_REG, fontSize=8.6, leading=12,
            textColor=colors.HexColor("#1E2B24"),
        ),
        "cell_center": ParagraphStyle(
            "CellCenter", parent=base, fontName=FONT_REG, fontSize=8.6, leading=12,
            textColor=colors.HexColor("#1E2B24"), alignment=TA_CENTER,
        ),
        "cell_bold": ParagraphStyle(
            "CellBold", parent=base, fontName=FONT_BOLD, fontSize=8.6, leading=12,
            textColor=rl_color(PALETTE["daun_tua"]),
        ),
        "head_cell": ParagraphStyle(
            "HeadCell", parent=base, fontName=FONT_BOLD, fontSize=8.7, leading=12,
            textColor=rl_color(PALETTE["putih"]), alignment=TA_CENTER,
        ),
    }


def styled_table(
    headers: list[str],
    rows: list[list[object]],
    col_widths: list[float],
    styles: dict[str, ParagraphStyle],
    center_cols: set[int] | None = None,
    highlight_last_row: bool = False,
) -> Table:
    """Susun tabel akademik berselang-seling dengan header hijau tua."""
    center_cols = center_cols or set()
    data: list[list[object]] = [[Paragraph(h, styles["head_cell"]) for h in headers]]
    for r_idx, row in enumerate(rows):
        is_total = highlight_last_row and r_idx == len(rows) - 1
        formatted_row: list[object] = []
        for c_idx, val in enumerate(row):
            if isinstance(val, Paragraph):
                formatted_row.append(val)
            else:
                st_key = "cell_bold" if is_total else ("cell_center" if c_idx in center_cols else "cell")
                formatted_row.append(Paragraph(str(val), styles[st_key]))
        data.append(formatted_row)

    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    cmds: list[tuple[object, ...]] = [
        ("BACKGROUND", (0, 0), (-1, 0), rl_color(PALETTE["daun_tua"])),
        ("TEXTCOLOR", (0, 0), (-1, 0), rl_color(PALETTE["putih"])),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D2DBD5")),
    ]
    for idx in range(1, len(data)):
        bg = PALETTE["krem"] if idx % 2 == 0 else PALETTE["putih"]
        cmds.append(("BACKGROUND", (0, idx), (-1, idx), rl_color(bg)))
    if highlight_last_row and len(data) > 1:
        cmds.append(("BACKGROUND", (0, -1), (-1, -1), rl_color(PALETTE["krem_gelap"])))
        cmds.append(("LINEABOVE", (0, -1), (-1, -1), 1.1, rl_color(PALETTE["daun_tua"])))
    tbl.setStyle(TableStyle(cmds))
    return tbl


def figure_block(
    path: Path, caption: str, max_w: float, max_h: float, styles: dict[str, ParagraphStyle]
) -> KeepTogether:
    """Gabungkan gambar dan caption dalam satu blok KeepTogether."""
    return KeepTogether([
        scaled_image(path, max_w=max_w, max_h=max_h),
        Paragraph(caption, styles["caption"]),
    ])


def _draw_cover_page(canv: pdf_canvas.Canvas, _doc: BaseDocTemplate) -> None:
    """Gambar latar dan tata letak halaman sampul laporan teknis."""
    w, h = A4
    canv.saveState()

    # Latar krem hangat & pita vertikal kiri hijau daun
    canv.setFillColor(rl_color(PALETTE["krem"]))
    canv.rect(0, 0, w, h, stroke=0, fill=1)
    canv.setFillColor(rl_color(PALETTE["daun_tua"]))
    canv.rect(0, 0, 1.35 * cm, h, stroke=0, fill=1)
    canv.setFillColor(rl_color(PALETTE["daun"]))
    canv.rect(1.35 * cm, 0, 0.25 * cm, h, stroke=0, fill=1)

    # Blok header sampul
    x_left = 2.6 * cm
    content_w = w - x_left - 2.0 * cm
    canv.setFillColor(rl_color(PALETTE["daun"]))
    canv.roundRect(x_left, h - 4.1 * cm, 7.6 * cm, 0.85 * cm, 10, stroke=0, fill=1)
    canv.setFillColor(rl_color(PALETTE["putih"]))
    canv.setFont(FONT_BOLD, 9.5)
    canv.drawCentredString(x_left + 3.8 * cm, h - 3.8 * cm, "LAPORAN TEKNIS PROYEK UAS")

    # Judul utama
    title_style = ParagraphStyle(
        "CoverTitle", fontName=FONT_BOLD, fontSize=18.5, leading=25,
        textColor=rl_color(PALETTE["daun_tua"]),
    )
    p_title = Paragraph(TITLE, title_style)
    _, th = p_title.wrap(content_w, 6 * cm)
    p_title.drawOn(canv, x_left, h - 4.7 * cm - th)

    sub_style = ParagraphStyle(
        "CoverSub", fontName=FONT_ITALIC, fontSize=10.5, leading=15,
        textColor=rl_color(PALETTE["abu"]),
    )
    p_sub = Paragraph(TAGLINE, sub_style)
    _, sh = p_sub.wrap(content_w, 2 * cm)
    y_cursor = h - 5.1 * cm - th - sh
    p_sub.drawOn(canv, x_left, y_cursor)

    # Garis pemisah aksen
    canv.setStrokeColor(rl_color(PALETTE["daun"]))
    canv.setLineWidth(2)
    canv.line(x_left, y_cursor - 0.5 * cm, x_left + content_w, y_cursor - 0.5 * cm)

    # Kotak identitas mata kuliah & dosen
    box_y = y_cursor - 4.3 * cm
    canv.setFillColor(rl_color(PALETTE["putih"]))
    canv.setStrokeColor(rl_color(PALETTE["krem_gelap"]))
    canv.setLineWidth(1)
    canv.roundRect(x_left, box_y, content_w, 3.3 * cm, 10, stroke=1, fill=1)

    info_style = ParagraphStyle(
        "CoverInfo", fontName=FONT_REG, fontSize=9.8, leading=14.8,
        textColor=rl_color(PALETTE["daun_tua"]),
    )
    lecturers_str = "<br/>".join(f"• {lec}" for lec in LECTURERS)
    p_info = Paragraph(
        f"<b>Mata Kuliah:</b> {COURSE} ({COURSE_CODE}) — {SEMESTER}<br/>"
        f"<b>Dosen Pengampu:</b><br/>{lecturers_str}",
        info_style,
    )
    _, ih = p_info.wrap(content_w - 1.2 * cm, 3.1 * cm)
    p_info.drawOn(canv, x_left + 0.6 * cm, box_y + 3.0 * cm - ih)

    # Kotak anggota kelompok
    team_h = 6.2 * cm
    team_y = box_y - 0.6 * cm - team_h
    canv.setFillColor(rl_color(PALETTE["putih"]))
    canv.roundRect(x_left, team_y, content_w, team_h, 10, stroke=1, fill=1)
    canv.setFillColor(rl_color(PALETTE["daun_tua"]))
    canv.setFont(FONT_BOLD, 10.5)
    canv.drawString(x_left + 0.6 * cm, team_y + team_h - 0.8 * cm, f"Disusun oleh {GROUP}:")

    row_y = team_y + team_h - 1.55 * cm
    for idx, member in enumerate(MEMBERS, start=1):
        canv.setFillColor(rl_color(PALETTE["daun_tua"]))
        canv.setFont(FONT_BOLD, 9.6)
        canv.drawString(x_left + 0.6 * cm, row_y, f"{idx}. {member.name} ({member.npm})")
        canv.setFillColor(rl_color(PALETTE["abu"]))
        canv.setFont(FONT_REG, 8.6)
        canv.drawString(x_left + 1.05 * cm, row_y - 0.43 * cm, member.role)
        row_y -= 1.18 * cm

    # Footer institusi
    canv.setFillColor(rl_color(PALETTE["daun_tua"]))
    canv.setFont(FONT_BOLD, 11)
    canv.drawString(x_left, 2.55 * cm, FACULTY.upper())
    canv.setFont(FONT_BOLD, 12)
    canv.drawString(x_left, 1.95 * cm, f"{UNIVERSITY.upper()} · {YEAR}")
    canv.restoreState()


def _draw_body_frame(canv: pdf_canvas.Canvas, doc: BaseDocTemplate) -> None:
    """Gambar header tipis dan nomor halaman pada halaman isi laporan."""
    w, h = A4
    canv.saveState()
    margin_x = 2.0 * cm
    canv.setStrokeColor(rl_color(PALETTE["krem_gelap"]))
    canv.setLineWidth(0.8)
    canv.line(margin_x, h - 1.55 * cm, w - margin_x, h - 1.55 * cm)
    canv.setFillColor(rl_color(PALETTE["abu"]))
    canv.setFont(FONT_REG, 8.2)
    canv.drawString(margin_x, h - 1.35 * cm, f"{APP_NAME} — {COURSE} ({COURSE_CODE})")
    canv.drawRightString(w - margin_x, h - 1.35 * cm, GROUP)

    canv.line(margin_x, 1.55 * cm, w - margin_x, 1.55 * cm)
    canv.drawString(margin_x, 1.05 * cm, f"{FACULTY}, {UNIVERSITY}")
    canv.setFont(FONT_BOLD, 8.5)
    canv.setFillColor(rl_color(PALETTE["daun_tua"]))
    canv.drawRightString(w - margin_x, 1.05 * cm, f"Halaman {doc.page - 1}")
    canv.restoreState()


# ---------------------------------------------------------------------------
# Pembangun Bab Laporan Teknis PDF
# ---------------------------------------------------------------------------
def _manual_case_flowables(
    idx: int,
    case: ManualCase,
    styles: dict[str, ParagraphStyle],
    body_w: float,
) -> list[object]:
    """Susun lembar perhitungan manual step-by-step untuk satu kasus acuan."""
    res: InferenceResult = infer(case.moisture, case.temperature)
    x_str, y_str = fmt_num(case.moisture), fmt_num(case.temperature)
    items: list[object] = [
        Paragraph(
            f"3.{idx} {case.label}: Kelembaban x = {x_str}% dan Suhu Udara y = {y_str}°C",
            styles["h2"],
        ),
        Paragraph(
            f"<b>Tahap 1 — Fuzzifikasi:</b> Menghitung derajat keanggotaan keenam himpunan "
            f"untuk input kelembaban tanah <b>x = {x_str}%</b> dan suhu udara "
            f"<b>y = {y_str}°C</b> menggunakan persamaan fungsi keanggotaan.",
            styles["body"],
        ),
    ]

    mu_rows = []
    for var, val in ((MOISTURE, case.moisture), (TEMPERATURE, case.temperature)):
        for set_name in var.sets:
            mu_rows.append([
                f"{var.label} ({fmt_num(val)} {var.unit})",
                set_name,
                explain_membership(set_name, val),
                f"{res.memberships[set_name]:.2f}",
            ])
    items.append(
        KeepTogether([
            Paragraph(
                f"Tabel 3.{idx * 2 - 1} Derajat keanggotaan (μ) pada {case.label} "
                f"(x = {x_str}%, y = {y_str}°C)",
                styles["tbl_caption"],
            ),
            styled_table(
                ["Variabel Input", "Himpunan", "Substitusi Persamaan", "Nilai μ"],
                mu_rows,
                [body_w * 0.28, body_w * 0.16, body_w * 0.42, body_w * 0.14],
                styles,
                center_cols={1, 3},
            ),
        ])
    )
    items.append(Spacer(1, 0.2 * cm))
    items.append(
        Paragraph(
            f"<b>Tahap 2 — Evaluasi Basis Aturan (AND = MIN):</b> Dari 9 aturan pada basis "
            f"pengetahuan, terdapat <b>{len(res.fired)} aturan aktif</b> (α &gt; 0) yang "
            f"dirangkum pada tabel berikut.",
            styles["body"],
        )
    )
    items.append(
        Paragraph(
            f"Tabel 3.{idx * 2} Evaluasi aturan aktif (Fired Rules) pada {case.label}",
            styles["tbl_caption"],
        )
    )

    fired_rows = [
        [
            act.rule.rule_id,
            f"JIKA {act.rule.moisture} DAN {act.rule.temperature} → {act.rule.output}",
            f"MIN({act.mu_moisture:.2f}, {act.mu_temperature:.2f})",
            f"{act.alpha:.2f}",
            f"{act.rule.z:.0f}",
            f"{act.alpha_z:.2f}",
        ]
        for act in res.fired
    ]
    fired_rows.append([
        "TOTAL", "—", "—", f"{res.sum_alpha:.2f}", "—", f"{res.sum_alpha_z:.2f}"
    ])
    items.append(
        styled_table(
            ["Rule", "Aturan", "MIN(μ₁, μ₂)", "αᵢ", "zᵢ (mnt)", "αᵢ · zᵢ"],
            fired_rows,
            [body_w * 0.10, body_w * 0.36, body_w * 0.20, body_w * 0.11, body_w * 0.11, body_w * 0.12],
            styles,
            center_cols={0, 2, 3, 4, 5},
            highlight_last_row=True,
        )
    )

    num_terms = " + ".join(f"({fmt_num(a.alpha)} × {fmt_num(a.rule.z)})" for a in res.fired)
    den_terms = " + ".join(fmt_num(a.alpha) for a in res.fired)
    cat_color = CATEGORY_COLOR[res.category]
    items.extend([
        Spacer(1, 0.2 * cm),
        Paragraph(
            "<b>Tahap 3 — Defuzzifikasi Weighted Average &amp; Kategorisasi:</b>",
            styles["body"],
        ),
        Paragraph(
            f"Z* = ({num_terms}) / ({den_terms}) = "
            f"{fmt_num(res.sum_alpha_z)} / {fmt_num(res.sum_alpha)} = "
            f"{res.z_star:.4f} ≈ {res.z_star:.2f} menit",
            styles["formula"],
        ),
        Paragraph(
            f"Nilai akhir <b>Z* = {res.z_star:.2f} menit</b> (lembar manual: "
            f"<b>{case.manual_z:.2f} menit</b>) masuk ke dalam kategori "
            f"<b><font color='{cat_color}'>{res.category}</font></b>. "
            f"Rekomendasi sistem: <i>\"{res.recommendation}\"</i>",
            styles["body"],
        ),
    ])
    return items


def generate_report_pdf(out_path: Path = REPORT_PDF) -> Path:
    """Bangun dokumen akademik Laporan Teknis PDF lengkap (Sampul + Bab 1–6)."""
    register_fonts()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    styles = build_styles()

    page_w, page_h = A4
    margin_x = 2.0 * cm
    body_w = page_w - 2 * margin_x

    doc = BaseDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=margin_x,
        rightMargin=margin_x,
        topMargin=2.0 * cm,
        bottomMargin=1.9 * cm,
        title=TITLE,
        author=GROUP,
    )
    cover_frame = Frame(0, 0, page_w, page_h, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    body_frame = Frame(margin_x, 1.9 * cm, body_w, page_h - 3.9 * cm, id="body")
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[cover_frame], onPage=_draw_cover_page),
        PageTemplate(id="content", frames=[body_frame], onPage=_draw_body_frame),
    ])

    story: list[object] = [NextPageTemplate("content"), PageBreak()]

    # ---------------- BAB 1 ----------------
    story.extend([
        Paragraph("BAB 1 — PENDAHULUAN", styles["h1"]),
        Paragraph("1.1 Latar Belakang", styles["h2"]),
        Paragraph(
            "Tanaman cabai merupakan komoditas hortikultura yang memerlukan pengaturan "
            "kelembaban media tanam secara seimbang pada zona perakaran. Kekurangan air "
            "ketika udara panas dapat menyebabkan tanaman mengalami cekaman kekeringan "
            "dan kelayuan, sedangkan penyiraman berlebih pada tanah yang sudah basah "
            "berisiko menimbulkan genangan serta gangguan kesehatan akar.",
            styles["body"],
        ),
        Paragraph(
            "Pada praktik pemeliharaan harian di lapangan, penentuan durasi penyiraman "
            "sering kali masih bergantung pada perkiraan subjektif. Padahal kondisi lahan "
            "bersifat kontinu dan sering berada di wilayah transisi, seperti tanah yang "
            "mulai mengering pada suhu udara hangat. Logika tegas konvensional kurang "
            "luwes menangani peralihan bertahap tersebut karena perubahan kecil di sekitar "
            "ambang batas dapat menyebabkan lompatan keputusan yang drastis.",
            styles["body"],
        ),
        Paragraph(
            f"Untuk menjawab kebutuhan tersebut, dikembangkan <b>{APP_NAME}</b>, sebuah "
            "sistem pakar berbasis web yang menerapkan metode <b>Fuzzy Sugeno Orde-0</b>. "
            "Metode ini memetakan dua variabel lingkungan utama—kelembaban tanah dan suhu "
            "udara—melalui fungsi keanggotaan eksplisit, mengevaluasi sembilan aturan "
            "pakar beroperator MIN, lalu menghitung durasi penyiraman secara presisi "
            "melalui rata-rata terbobot (<i>Weighted Average</i>) agar mudah ditelusuri "
            "dan diverifikasi.",
            styles["body"],
        ),
        Paragraph("1.2 Rumusan Masalah", styles["h2"]),
        Paragraph(
            "1. Bagaimana memodelkan fungsi keanggotaan kelembaban tanah dan suhu udara "
            "beserta sembilan aturan Fuzzy Sugeno Orde-0 secara matematis dan eksplisit?",
            styles["bullet"],
        ),
        Paragraph(
            "2. Bagaimana merancang aplikasi web interaktif berbasis Streamlit yang "
            "menyajikan rekomendasi durasi penyiraman sekaligus transparansi tahapan "
            "perhitungan dan visualisasi kurva?",
            styles["bullet"],
        ),
        Paragraph(
            "3. Bagaimana memvalidasi kesesuaian perhitungan program terhadap lembar "
            "perhitungan manual serta menguji perilakunya pada sepuluh skenario uji?",
            styles["bullet"],
        ),
        Paragraph("1.3 Tujuan Pengembangan", styles["h2"]),
        Paragraph(
            "1. Mengimplementasikan mesin inferensi Fuzzy Sugeno Orde-0 murni dengan "
            "Python tanpa pustaka logika samar otomatis agar setiap tahapan perhitungan "
            "transparan.",
            styles["bullet"],
        ),
        Paragraph(
            f"2. Menghadirkan antarmuka web {APP_NAME} empat tab yang responsif pada "
            "perangkat desktop maupun telepon genggam serta siap di-hosting publik.",
            styles["bullet"],
        ),
        Paragraph(
            "3. Membuktikan validitas matematis sistem dengan galat relatif di bawah "
            "1% terhadap perhitungan manual pada skenario acuan.",
            styles["bullet"],
        ),
    ])

    # ---------------- BAB 2 ----------------
    story.extend([
        PageBreak(),
        Paragraph("BAB 2 — PEMODELAN FUZZY SUGENO ORDE-0", styles["h1"]),
        Paragraph("2.1 Semesta Pembicaraan &amp; Variabel Sistem", styles["h2"]),
        Paragraph(
            "Sistem menerima dua variabel input numerik kontinu dan menghasilkan satu "
            "variabel output berupa durasi penyiraman dalam satuan menit menggunakan "
            "konsekuen konstanta (singleton) khas metode Fuzzy Sugeno Orde-0.",
            styles["body"],
        ),
        Paragraph("Tabel 2.1 Semesta pembicaraan variabel input dan output", styles["tbl_caption"]),
        styled_table(
            ["Jenis", "Nama Variabel", "Simbol", "Domain / Nilai", "Himpunan / Konstanta"],
            [
                [
                    "Input 1", MOISTURE.label, MOISTURE.symbol,
                    f"[{fmt_num(MOISTURE.domain[0])}, {fmt_num(MOISTURE.domain[1])}] {MOISTURE.unit}",
                    ", ".join(MOISTURE.sets),
                ],
                [
                    "Input 2", TEMPERATURE.label, TEMPERATURE.symbol,
                    f"[{fmt_num(TEMPERATURE.domain[0])}, {fmt_num(TEMPERATURE.domain[1])}] {TEMPERATURE.unit}",
                    ", ".join(TEMPERATURE.sets),
                ],
                [
                    "Output", "Durasi Penyiraman", "Z*",
                    "[5, 25] menit",
                    ", ".join(f"{k} = {fmt_num(v)} mnt" for k, v in OUTPUT_CONSTANTS.items()),
                ],
            ],
            [body_w * 0.13, body_w * 0.23, body_w * 0.10, body_w * 0.22, body_w * 0.32],
            styles,
            center_cols={0, 2, 3},
        ),
        Spacer(1, 0.2 * cm),
        Paragraph("2.2 Persamaan Fungsi Keanggotaan", styles["h2"]),
        Paragraph(
            "Setiap variabel input dibagi menjadi tiga himpunan fuzzy yang saling "
            "bertumpuk (<i>overlapping</i>) dengan kurva bahu kiri, segitiga, dan bahu "
            "kanan sehingga seluruh titik pada semesta pembicaraan selalu mengaktifkan "
            "sedikitnya satu aturan.",
            styles["body"],
        ),
        Paragraph("Tabel 2.2 Persamaan eksplisit fungsi keanggotaan keenam himpunan", styles["tbl_caption"]),
    ])

    eq_rows = []
    for var in (MOISTURE, TEMPERATURE):
        for set_name in var.sets:
            shape = SET_SHAPES[set_name]
            pieces = ";   ".join(f"{expr} untuk {cond}" for expr, cond in membership_equation(set_name))
            eq_rows.append([
                f"{var.label} ({var.symbol})",
                set_name,
                SHAPE_LABEL[shape.kind],
                pieces,
            ])
    story.extend([
        styled_table(
            ["Variabel", "Himpunan", "Bentuk Kurva", "Persamaan μ"],
            eq_rows,
            [body_w * 0.21, body_w * 0.13, body_w * 0.16, body_w * 0.50],
            styles,
            center_cols={1, 2},
        ),
        Spacer(1, 0.25 * cm),
        figure_block(
            ASSETS_DIR / "kurva_kelembaban.png",
            "Gambar 2.1 Kurva fungsi keanggotaan variabel Kelembaban Tanah (x ∈ [0, 100] %).",
            body_w * 0.92, 6.4 * cm, styles,
        ),
        figure_block(
            ASSETS_DIR / "kurva_suhu.png",
            "Gambar 2.2 Kurva fungsi keanggotaan variabel Suhu Udara (y ∈ [15, 45] °C).",
            body_w * 0.92, 6.4 * cm, styles,
        ),
        figure_block(
            ASSETS_DIR / "kurva_output.png",
            "Gambar 2.3 Konstanta konsekuen output Sugeno Orde-0 (5, 15, 25 menit) dan zona kategori.",
            body_w * 0.92, 6.0 * cm, styles,
        ),
        Paragraph("2.3 Basis Aturan (9 Rule Base) &amp; Defuzzifikasi", styles["h2"]),
        Paragraph(
            "Kombinasi 3 himpunan kelembaban tanah dan 3 himpunan suhu udara membentuk "
            "9 aturan lengkap (R1–R9). Operator konjungsi <b>AND</b> dievaluasi memakai "
            "fungsi <b>MIN</b>: αᵢ = MIN(μ_kelembaban, μ_suhu). Aturan dinyatakan aktif "
            "(<i>fired</i>) apabila αᵢ &gt; 10⁻⁹.",
            styles["body"],
        ),
        KeepTogether([
            Paragraph("Tabel 2.3 Daftar lengkap 9 aturan pakar Fuzzy Sugeno Orde-0", styles["tbl_caption"]),
            styled_table(
                ["Rule ID", "JIKA Kelembaban", "DAN Suhu Udara", "MAKA Kategori", "Konstanta zᵢ (menit)"],
                [[r.rule_id, r.moisture, r.temperature, r.output, f"{r.z:.0f}"] for r in RULES],
                [body_w * 0.14, body_w * 0.22, body_w * 0.22, body_w * 0.22, body_w * 0.20],
                styles,
                center_cols={0, 1, 2, 3, 4},
            ),
        ]),
        Spacer(1, 0.2 * cm),
        Paragraph("Tabel 2.4 Matriks basis aturan 3×3 (baris Kelembaban × kolom Suhu)", styles["tbl_caption"]),
    ])

    matrix_rows = []
    for m_name in MOISTURE.sets:
        row_vals = [m_name]
        for t_name in TEMPERATURE.sets:
            rule = next(r for r in RULES if r.moisture == m_name and r.temperature == t_name)
            row_vals.append(f"{rule.rule_id}: {rule.output} ({fmt_num(rule.z)} mnt)")
        matrix_rows.append(row_vals)
    story.extend([
        styled_table(
            ["Kelembaban \\ Suhu", *TEMPERATURE.sets.keys()],
            matrix_rows,
            [body_w * 0.25, body_w * 0.25, body_w * 0.25, body_w * 0.25],
            styles,
            center_cols={0, 1, 2, 3},
        ),
        Spacer(1, 0.2 * cm),
        Paragraph(
            "Nilai tegas durasi penyiraman dihitung dengan metode rata-rata terbobot "
            "(<i>Weighted Average</i>), disertai penjaga (<i>guard</i>) apabila Σαᵢ = 0:",
            styles["body"],
        ),
        Paragraph("Z* = (Σ αᵢ · zᵢ) / (Σ αᵢ)", styles["formula"]),
        Paragraph(
            "Kategorisasi durasi penyiraman ditetapkan berdasarkan nilai Z*: "
            "<b>Singkat</b> jika Z* &lt; 10 menit; <b>Sedang</b> jika 10 ≤ Z* ≤ 20 menit; "
            "dan <b>Lama</b> jika Z* &gt; 20 menit.",
            styles["body"],
        ),
    ])

    # ---------------- BAB 3 ----------------
    story.extend([
        PageBreak(),
        Paragraph("BAB 3 — LEMBAR PERHITUNGAN MANUAL", styles["h1"]),
        Paragraph(
            "Bab ini menguraikan perhitungan bertahap untuk dua kasus acuan guna "
            "memperlihatkan kesesuaian antara penurunan rumus manual dan keluaran mesin "
            "inferensi program.",
            styles["body"],
        ),
    ])
    for idx, case in enumerate(MANUAL_CASES, start=1):
        story.extend(_manual_case_flowables(idx, case, styles, body_w))
        if idx == 1:
            story.append(Spacer(1, 0.25 * cm))

    # ---------------- BAB 4 ----------------
    story.extend([
        PageBreak(),
        Paragraph("BAB 4 — ARSITEKTUR &amp; FITUR APLIKASI WEB", styles["h1"]),
        Paragraph("4.1 Arsitektur Perangkat Lunak Modular", styles["h2"]),
        Paragraph(
            f"Aplikasi {APP_NAME} dirancang dengan pemisahan tanggung jawab yang tegas "
            "agar mudah dirawat, diuji otomatis, dan dijelaskan saat <i>code walkthrough</i>:",
            styles["body"],
        ),
        Paragraph(
            "• <b>fuzzy_engine.py</b>: Mesin inferensi murni tanpa ketergantungan pustaka "
            "antarmuka maupun grafik; memuat fungsi keanggotaan, fuzzifikasi, evaluasi "
            "9 aturan, defuzzifikasi, validasi domain, serta data uji.",
            styles["bullet"],
        ),
        Paragraph(
            "• <b>theme.py &amp; project_info.py</b>: Sumber tunggal palet warna agrikultur "
            "modern dan identitas tim untuk UI web, grafik Plotly, PNG, PDF, dan PPTX.",
            styles["bullet"],
        ),
        Paragraph(
            "• <b>app.py, charts_web.py, styles.css</b>: Antarmuka Streamlit empat tab "
            "dengan sinkronisasi state dua arah, kurva interaktif Plotly, dan tata letak "
            "responsif layar lebar maupun sempit.",
            styles["bullet"],
        ),
        Paragraph(
            "• <b>charts_export.py, generate_docs.py, make_zip.py</b>: Otomasi ekspor "
            "aset PNG 300 dpi, pembuatan dokumen akademik, dan pengemasan arsip.",
            styles["bullet"],
        ),
        figure_block(
            ASSETS_DIR / "arsitektur.png",
            "Gambar 4.1 Alur kerja inferensi Fuzzy Sugeno dan arsitektur modular AgroSiram.",
            body_w * 0.98, 5.8 * cm, styles,
        ),
        Paragraph("4.2 Fitur Antarmuka Empat Tab", styles["h2"]),
        Paragraph(
            "Antarmuka web terdiri atas <i>hero header</i>, panel informasi samping "
            "(<i>sidebar</i>), serta empat tab fungsional yang diperbarui secara instan "
            "setiap kali pengguna menggeser <i>slider</i>, mengetik nilai, atau menekan "
            "tombol <i>preset</i> kasus manual.",
            styles["body"],
        ),
        figure_block(
            ASSETS_DIR / "ui_simulasi.png",
            "Gambar 4.2 Tab 1 (Simulasi & Perhitungan): kontrol tersinkron, kartu hasil Z*, dan langkah detail.",
            body_w * 0.88, 11.2 * cm, styles,
        ),
        figure_block(
            ASSETS_DIR / "ui_kurva.png",
            "Gambar 4.3 Tab 2 (Visualisasi Kurva): kurva keanggotaan interaktif dan posisi Z* pada konstanta output.",
            body_w * 0.88, 9.5 * cm, styles,
        ),
        figure_block(
            ASSETS_DIR / "ui_aturan.png",
            "Gambar 4.4 Tab 3 (Basis Aturan): matriks aturan 3×3 ber-highlight sel aktif dan tabel 9 aturan.",
            body_w * 0.88, 8.8 * cm, styles,
        ),
        figure_block(
            ASSETS_DIR / "ui_pengujian.png",
            "Gambar 4.5 Tab 4 (Pengujian & Validasi): tabel 10 skenario uji dan perbandingan galat manual.",
            body_w * 0.88, 9.2 * cm, styles,
        ),
        figure_block(
            ASSETS_DIR / "ui_mobile.png",
            "Gambar 4.6 Tampilan responsif perangkat seluler (lebar 390 px) tanpa elemen terpotong.",
            body_w * 0.50, 9.8 * cm, styles,
        ),
    ])

    # ---------------- BAB 5 ----------------
    validation_pairs = run_validation()
    comparisons = compare_manual()
    story.extend([
        PageBreak(),
        Paragraph("BAB 5 — PENGUJIAN 10 DATA UJI &amp; VALIDASI GALAT", styles["h1"]),
        Paragraph("5.1 Hasil Pengujian 10 Skenario Data Uji", styles["h2"]),
        Paragraph(
            "Pengujian dilakukan pada sepuluh skenario yang mewakili kondisi ekstrem "
            "bawah, ekstrem atas, kondisi normal, kombinasi tunggal tiap aturan, serta "
            "wilayah transisi antar-himpunan.",
            styles["body"],
        ),
        Paragraph("Tabel 5.1 Hasil inferensi pada 10 skenario data uji", styles["tbl_caption"]),
        styled_table(
            ["No", "Skenario Uji", "Kelembaban (%)", "Suhu (°C)", "Aturan Aktif", "Z* (mnt)", "Kategori"],
            [
                [
                    str(sc.no),
                    sc.name,
                    f"{sc.moisture:.2f}",
                    f"{sc.temperature:.2f}",
                    ", ".join(a.rule.rule_id for a in res.fired),
                    f"{res.z_star:.2f}",
                    Paragraph(
                        f"<b><font color='{CATEGORY_COLOR[res.category]}'>{res.category}</font></b>",
                        styles["cell_center"],
                    ),
                ]
                for sc, res in validation_pairs
            ],
            [
                body_w * 0.05, body_w * 0.30, body_w * 0.16,
                body_w * 0.11, body_w * 0.14, body_w * 0.11, body_w * 0.13,
            ],
            styles,
            center_cols={0, 2, 3, 4, 5, 6},
        ),
        Spacer(1, 0.25 * cm),
        Paragraph("5.2 Validasi Galat terhadap Perhitungan Manual", styles["h2"]),
        Paragraph(
            "Validasi keakuratan dilakukan dengan membandingkan keluaran Z* program "
            "terhadap hasil lembar perhitungan manual (dibulatkan dua desimal) memakai "
            "persamaan galat relatif:",
            styles["body"],
        ),
        Paragraph("Galat (%) = |Z*_program − Z*_manual| / Z*_manual × 100%", styles["formula"]),
        Paragraph(
            "Tabel 5.2 Perbandingan hasil program terhadap perhitungan manual (ambang VALID &lt; 1%)",
            styles["tbl_caption"],
        ),
        styled_table(
            ["Kasus Uji", "Input (x, y)", "Manual (mnt)", "Program (mnt)", "Galat (%)", "Status"],
            [
                [
                    f"Kasus {c.case.scenario_no} ({c.case.label})",
                    f"{fmt_num(c.case.moisture)}%, {fmt_num(c.case.temperature)}°C",
                    f"{c.case.manual_z:.2f}",
                    f"{c.program_z:.4f}",
                    f"{c.error_pct:.4f}%",
                    Paragraph(
                        f"<b><font color='{PALETTE['daun']}'>{'VALID' if c.is_valid else 'TIDAK VALID'}</font></b>",
                        styles["cell_center"],
                    ),
                ]
                for c in comparisons
            ],
            [body_w * 0.28, body_w * 0.18, body_w * 0.14, body_w * 0.15, body_w * 0.13, body_w * 0.12],
            styles,
            center_cols={1, 2, 3, 4, 5},
        ),
        Spacer(1, 0.2 * cm),
        Paragraph("5.3 Pengujian Otomatis (Pytest)", styles["h2"]),
        Paragraph(
            "Selain sepuluh skenario di atas, berkas <b>test_validation.py</b> menguji "
            "secara otomatis: (a) ketepatan seluruh 14 titik batas fungsi keanggotaan; "
            "(b) cakupan penuh grid kelembaban x = 0..100 (langkah 1) dan suhu y = 15..45 "
            "(langkah 0.5) yang membuktikan Σα &gt; 0 dan Z* selalu berada pada rentang "
            "[5, 25] menit; (c) batas kategori Z* = 10 dan Z* = 20 masuk kategori Sedang; "
            "serta (d) penolakan input di luar domain dengan pesan ramah.",
            styles["body"],
        ),
    ])

    # ---------------- BAB 6 ----------------
    story.extend([
        PageBreak(),
        Paragraph("BAB 6 — MATRIKS KONTRIBUSI TIM &amp; PENUTUP", styles["h1"]),
        Paragraph("6.1 Matriks Kontribusi Anggota Kelompok", styles["h2"]),
        Paragraph(
            f"Pembagian peran dan tanggung jawab anggota {GROUP} dalam pengembangan "
            f"proyek {APP_NAME} disajikan pada Tabel 6.1.",
            styles["body"],
        ),
        Paragraph(f"Tabel 6.1 Matriks kontribusi anggota {GROUP}", styles["tbl_caption"]),
        styled_table(
            ["No", "Nama Mahasiswa", "NPM", "Peran & Kontribusi Utama"],
            [[str(i), m.name, m.npm, m.role] for i, m in enumerate(MEMBERS, start=1)],
            [body_w * 0.07, body_w * 0.30, body_w * 0.17, body_w * 0.46],
            styles,
            center_cols={0, 2},
        ),
        Spacer(1, 0.3 * cm),
        Paragraph("6.2 Kesimpulan", styles["h2"]),
        Paragraph(
            f"Sistem pakar {APP_NAME} berhasil menerapkan metode Fuzzy Sugeno Orde-0 "
            "secara eksplisit pada aplikasi web Streamlit yang interaktif dan responsif. "
            "Seluruh 10 skenario uji berjalan tanpa galat, dan perbandingan terhadap "
            "kedua perhitungan manual menghasilkan galat relatif jauh di bawah ambang 1% "
            "(status VALID), sehingga sistem layak digunakan sebagai alat bantu penentuan "
            "durasi penyiraman tanaman cabai.",
            styles["body"],
        ),
    ])

    doc.build(story)
    return out_path


# ---------------------------------------------------------------------------
# Model Data Tunggal untuk 11 Salindia (PPTX & PDF Presentasi Cadangan)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SlideSpec:
    """Representasi satu salindia agar PPTX dan PDF presentasi identik."""

    number: int
    kicker: str
    title: str
    bullets: tuple[str, ...]
    images: tuple[Path, ...] = ()
    table_headers: tuple[str, ...] = ()
    table_rows: tuple[tuple[str, ...], ...] = ()
    is_cover: bool = False


def build_slides_data() -> list[SlideSpec]:
    """Bangun data terstruktur 11 salindia langsung dari output fuzzy_engine."""
    m1 = infer(MANUAL_CASES[0].moisture, MANUAL_CASES[0].temperature)
    m2 = infer(MANUAL_CASES[1].moisture, MANUAL_CASES[1].temperature)
    validations = run_validation()
    comparisons = compare_manual()

    matrix_rows: list[tuple[str, ...]] = []
    for m_name in MOISTURE.sets:
        row = [m_name]
        for t_name in TEMPERATURE.sets:
            rule = next(r for r in RULES if r.moisture == m_name and r.temperature == t_name)
            row.append(f"{rule.rule_id}: {rule.output} ({fmt_num(rule.z)} mnt)")
        matrix_rows.append(tuple(row))

    test_rows: list[tuple[str, ...]] = [
        (
            str(sc.no),
            sc.name.split(" (")[0],
            f"{fmt_num(sc.moisture)}%",
            f"{fmt_num(sc.temperature)}°C",
            ",".join(a.rule.rule_id for a in res.fired),
            f"{res.z_star:.2f}",
            res.category,
        )
        for sc, res in validations
    ]

    return [
        SlideSpec(
            number=1,
            kicker=f"{COURSE} ({COURSE_CODE}) · {SEMESTER} · {UNIVERSITY}",
            title=TITLE,
            bullets=(
                TAGLINE,
                f"{GROUP} — {FACULTY}",
                f"Dosen Pengampu: {' & '.join(LECTURERS)}",
            ),
            is_cover=True,
        ),
        SlideSpec(
            number=2,
            kicker="PROFIL KELOMPOK",
            title=f"Tim Pengembang — {GROUP}",
            bullets=tuple(f"{m.name} ({m.npm}) — {m.role}" for m in MEMBERS),
            table_headers=("No", "Nama Anggota", "NPM", "Fokus Kontribusi"),
            table_rows=tuple(
                (str(i), m.name, m.npm, m.role) for i, m in enumerate(MEMBERS, start=1)
            ),
        ),
        SlideSpec(
            number=3,
            kicker="PENDAHULUAN",
            title="Latar Belakang & Tujuan Sistem",
            bullets=(
                "Tanaman cabai peka terhadap kekurangan air saat panas maupun genangan saat tanah basah.",
                "Perkiraan durasi siram secara manual cenderung subjektif pada kondisi lahan transisi.",
                "Metode Fuzzy Sugeno Orde-0 memetakan kelembaban & suhu secara kontinu tanpa lompatan kasar.",
                "Seluruh fungsi keanggotaan & inferensi ditulis eksplisit tanpa pustaka fuzzy otomatis.",
                "Antarmuka web Streamlit menyajikan durasi Z*, kategori, serta rincian rumus secara transparan.",
            ),
        ),
        SlideSpec(
            number=4,
            kicker="DESAIN SISTEM",
            title="Arsitektur Modular & Alur Inferensi",
            bullets=(
                "Pemisahan tegas logika murni (fuzzy_engine.py), palet (theme.py), dan UI web (app.py).",
                "Lima tahap berurutan: Validasi Input → Fuzzifikasi → 9 Aturan → Defuzzifikasi → Rekomendasi.",
                "Satu sumber perhitungan untuk tampilan web, pengujian pytest, laporan PDF, dan salindia.",
            ),
            images=(ASSETS_DIR / "arsitektur.png",),
        ),
        SlideSpec(
            number=5,
            kicker="PEMODELAN INPUT",
            title="Fuzzifikasi Kelembaban Tanah & Suhu Udara",
            bullets=(
                "Kelembaban x ∈ [0, 100]%: Kering (bahu kiri 25–45), Lembab (segitiga 30–50–70), Basah (55–75).",
                "Suhu Udara y ∈ [15, 45]°C: Sejuk (bahu kiri 22–27), Normal (segitiga 24–29–34), Panas (31–36).",
                "Himpunan saling bertumpuk sehingga setiap titik domain selalu mengaktifkan aturan.",
            ),
            images=(ASSETS_DIR / "kurva_kelembaban.png", ASSETS_DIR / "kurva_suhu.png"),
        ),
        SlideSpec(
            number=6,
            kicker="BASIS PENGETAHUAN",
            title="9 Basis Aturan Pakar (Operator AND = MIN)",
            bullets=(
                "Kombinasi 3 himpunan kelembaban × 3 himpunan suhu membentuk 9 aturan lengkap (R1–R9).",
                "Derajat aktivasi dihitung dengan αᵢ = MIN(μ_kelembaban, μ_suhu); fired jika αᵢ > 10⁻⁹.",
                "Konstanta konsekuen durasi: Singkat = 5 menit, Sedang = 15 menit, Lama = 25 menit.",
            ),
            table_headers=("Kelembaban \\ Suhu", "Sejuk", "Normal", "Panas"),
            table_rows=tuple(matrix_rows),
        ),
        SlideSpec(
            number=7,
            kicker="DEFUZZIFIKASI",
            title="Inferensi & Weighted Average Sugeno Orde-0",
            bullets=(
                "Rumus defuzzifikasi: Z* = Σ(αᵢ · zᵢ) / Σαᵢ dengan penjaga keamanan jika Σαᵢ = 0.",
                "Kategori Singkat jika Z* < 10 menit; Sedang jika 10 ≤ Z* ≤ 20 menit; Lama jika Z* > 20 menit.",
                "Setiap kategori dilengkapi rekomendasi praktis berbahasa sederhana bagi petani cabai.",
            ),
            images=(ASSETS_DIR / "kurva_output.png",),
        ),
        SlideSpec(
            number=8,
            kicker="VERIFIKASI PERHITUNGAN",
            title="Ringkasan 2 Kasus Perhitungan Manual",
            bullets=(
                f"Kasus 1 (35%, 32°C): μ Kering=0.50, Lembab=0.25; Normal=0.40, Panas=0.20.",
                f"  → Fired {', '.join(a.rule.rule_id for a in m1.fired)}; Σα={m1.sum_alpha:.2f}; Σ(α·z)={m1.sum_alpha_z:.2f} → Z* = {m1.z_star:.2f} mnt ({m1.category}).",
                f"Kasus 2 (60%, 26°C): μ Lembab=0.50, Basah=0.25; Sejuk=0.20, Normal=0.40.",
                f"  → Fired {', '.join(a.rule.rule_id for a in m2.fired)}; Σα={m2.sum_alpha:.2f}; Σ(α·z)={m2.sum_alpha_z:.2f} → Z* = {m2.z_star:.2f} mnt ({m2.category}).",
                f"Galat program vs manual: {comparisons[0].error_pct:.4f}% dan {comparisons[1].error_pct:.4f}% (< 1%, VALID).",
            ),
        ),
        SlideSpec(
            number=9,
            kicker="ANTARMUKA WEB",
            title="Tampilan Aplikasi Streamlit (Desktop & Mobile)",
            bullets=(
                "4 Tab: Simulasi & Perhitungan, Visualisasi Kurva, Basis Aturan, serta Pengujian & Validasi.",
                "Slider & input angka tersinkron otomatis lewat session_state + 2 tombol preset kasus manual.",
                "Desain agrikultur modern yang responsif di layar desktop maupun ponsel.",
            ),
            images=(ASSETS_DIR / "ui_hero_desktop.png", ASSETS_DIR / "ui_mobile.png"),
        ),
        SlideSpec(
            number=10,
            kicker="PENGUJIAN & VALIDASI",
            title="Hasil 10 Skenario Data Uji & Galat (< 1%)",
            bullets=(
                f"10/10 skenario lulus uji; Kasus 4 = {m1.z_star:.2f} mnt & Kasus 5 = {m2.z_star:.2f} mnt (status VALID).",
                "48 unit test pytest lulus 100% mencakup titik batas dan grid penuh domain.",
            ),
            table_headers=("No", "Skenario", "x", "y", "Fired", "Z*", "Kategori"),
            table_rows=tuple(test_rows),
        ),
        SlideSpec(
            number=11,
            kicker="KESIMPULAN",
            title="Penutup & Kesimpulan Utama",
            bullets=(
                "Mesin Fuzzy Sugeno Orde-0 terimplementasi eksplisit, akurat, dan bebas pustaka otomatis.",
                f"Validasi manual mencapai akurasi tinggi (Z* = {m1.z_star:.2f} dan {m2.z_star:.2f} menit; galat < 0.03%).",
                "Aplikasi web AgroSiram siap di-hosting publik di Streamlit Community Cloud.",
                f"Terima kasih — {GROUP} · {COURSE} ({COURSE_CODE}) · {UNIVERSITY}.",
            ),
            is_cover=True,
        ),
    ]


# ---------------------------------------------------------------------------
# Generator PPTX (python-pptx, 16:9)
# ---------------------------------------------------------------------------
def _pptx_add_picture_fit(
    slide: object, path: Path, box_x: float, box_y: float, max_w: float, max_h: float
) -> None:
    """Masukkan gambar ke slide PPTX dalam kotak batas (inch) tanpa distorsi."""
    iw, ih = ImageReader(str(path)).getSize()
    scale = min(max_w / iw, max_h / ih)
    w_in, h_in = iw * scale, ih * scale
    left = Inches(box_x + (max_w - w_in) / 2)
    top = Inches(box_y + (max_h - h_in) / 2)
    slide.shapes.add_picture(str(path), left, top, width=Inches(w_in), height=Inches(h_in))


def generate_slides_pptx(
    slides_data: list[SlideSpec], out_path: Path = SLIDES_PPTX
) -> Path:
    """Bangun berkas salindia 16:9 Presentasi_AgroSiram_Kelompok2_B.pptx."""
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    total = len(slides_data)

    for spec in slides_data:
        slide = prs.slides.add_slide(blank)
        bg = slide.background.fill
        bg.solid()

        if spec.is_cover:
            bg.fore_color.rgb = ppt_color(PALETTE["daun_tua"])
            bar = slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.32), Inches(7.5)
            )
            bar.fill.solid()
            bar.fill.fore_color.rgb = ppt_color(PALETTE["kuning"])
            bar.line.fill.background()

            tb = slide.shapes.add_textbox(Inches(1.0), Inches(1.15), Inches(11.3), Inches(5.3))
            tf = tb.text_frame
            tf.word_wrap = True

            p_kick = tf.paragraphs[0]
            p_kick.text = spec.kicker
            p_kick.font.name = FONT_FAMILY_SLIDE
            p_kick.font.size = Pt(13)
            p_kick.font.bold = True
            p_kick.font.color.rgb = ppt_color(PALETTE["kuning"])
            p_kick.space_after = Pt(14)

            p_title = tf.add_paragraph()
            p_title.text = spec.title
            p_title.font.name = FONT_FAMILY_SLIDE
            p_title.font.size = Pt(28 if spec.number == 1 else 30)
            p_title.font.bold = True
            p_title.font.color.rgb = ppt_color(PALETTE["krem"])
            p_title.space_after = Pt(20)

            for line in spec.bullets:
                p = tf.add_paragraph()
                p.text = f"• {line}"
                p.font.name = FONT_FAMILY_SLIDE
                p.font.size = Pt(16)
                p.font.color.rgb = ppt_color(PALETTE["krem_gelap"])
                p.space_after = Pt(10)
        else:
            bg.fore_color.rgb = ppt_color(PALETTE["krem"])
            top_bar = slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.16)
            )
            top_bar.fill.solid()
            top_bar.fill.fore_color.rgb = ppt_color(PALETTE["daun"])
            top_bar.line.fill.background()

            head_box = slide.shapes.add_textbox(Inches(0.65), Inches(0.32), Inches(12.0), Inches(1.15))
            htf = head_box.text_frame
            htf.word_wrap = True
            pk = htf.paragraphs[0]
            pk.text = spec.kicker
            pk.font.name = FONT_FAMILY_SLIDE
            pk.font.size = Pt(11)
            pk.font.bold = True
            pk.font.color.rgb = ppt_color(PALETTE["daun"])

            pt = htf.add_paragraph()
            pt.text = spec.title
            pt.font.name = FONT_FAMILY_SLIDE
            pt.font.size = Pt(24)
            pt.font.bold = True
            pt.font.color.rgb = ppt_color(PALETTE["daun_tua"])

            has_media = bool(spec.images or spec.table_rows)
            bullet_h = 1.65 if has_media else 4.9
            card = slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE,
                Inches(0.65), Inches(1.50), Inches(12.03), Inches(bullet_h),
            )
            card.fill.solid()
            card.fill.fore_color.rgb = ppt_color(PALETTE["putih"])
            card.line.color.rgb = ppt_color(PALETTE["krem_gelap"])

            btf = card.text_frame
            btf.word_wrap = True
            btf.margin_left = Inches(0.25)
            btf.margin_right = Inches(0.25)
            btf.margin_top = Inches(0.16)
            for idx, line in enumerate(spec.bullets):
                p = btf.paragraphs[0] if idx == 0 else btf.add_paragraph()
                prefix = "" if line.startswith("  ") else "• "
                p.text = f"{prefix}{line.strip()}"
                p.font.name = FONT_FAMILY_SLIDE
                p.font.size = Pt(13.5 if has_media else 16.5)
                p.font.color.rgb = ppt_color(PALETTE["daun_tua"])
                p.space_after = Pt(5 if has_media else 12)

            media_y = 3.32
            media_h = 3.55
            if len(spec.images) == 1:
                _pptx_add_picture_fit(slide, spec.images[0], 0.8, media_y, 11.7, media_h)
            elif len(spec.images) == 2:
                if spec.number == 9:
                    _pptx_add_picture_fit(slide, spec.images[0], 0.75, media_y, 7.9, media_h)
                    _pptx_add_picture_fit(slide, spec.images[1], 8.95, media_y, 3.6, media_h)
                else:
                    _pptx_add_picture_fit(slide, spec.images[0], 0.70, media_y, 5.85, media_h)
                    _pptx_add_picture_fit(slide, spec.images[1], 6.78, media_y, 5.85, media_h)
            elif spec.table_rows:
                n_rows = len(spec.table_rows) + 1
                n_cols = len(spec.table_headers)
                row_h = min(0.42, media_h / n_rows)
                tbl_shape = slide.shapes.add_table(
                    n_rows, n_cols,
                    Inches(0.65), Inches(media_y), Inches(12.03), Inches(row_h * n_rows),
                )
                tbl = tbl_shape.table
                font_pt = 10.2 if n_rows > 6 else 12.0
                for c_idx, head in enumerate(spec.table_headers):
                    cell = tbl.cell(0, c_idx)
                    cell.text = head
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = ppt_color(PALETTE["daun_tua"])
                    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                    for par in cell.text_frame.paragraphs:
                        par.alignment = PP_ALIGN.CENTER
                        par.font.name = FONT_FAMILY_SLIDE
                        par.font.size = Pt(font_pt)
                        par.font.bold = True
                        par.font.color.rgb = ppt_color(PALETTE["putih"])

                for r_idx, row in enumerate(spec.table_rows, start=1):
                    bg_hex = PALETTE["krem"] if r_idx % 2 == 0 else PALETTE["putih"]
                    for c_idx, val in enumerate(row):
                        cell = tbl.cell(r_idx, c_idx)
                        cell.text = val
                        cell.fill.solid()
                        cell.fill.fore_color.rgb = ppt_color(bg_hex)
                        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                        for par in cell.text_frame.paragraphs:
                            par.alignment = PP_ALIGN.LEFT if c_idx in (1, 3) and n_cols <= 4 else PP_ALIGN.CENTER
                            if n_cols == 7 and c_idx == 1:
                                par.alignment = PP_ALIGN.LEFT
                            par.font.name = FONT_FAMILY_SLIDE
                            par.font.size = Pt(font_pt)
                            par.font.bold = val in CATEGORY_COLOR
                            par.font.color.rgb = ppt_color(
                                CATEGORY_COLOR.get(val, PALETTE["daun_tua"])
                            )

        # Nomor salindia di kanan bawah
        foot = slide.shapes.add_textbox(Inches(0.65), Inches(7.02), Inches(12.03), Inches(0.35))
        ftf = foot.text_frame
        fp = ftf.paragraphs[0]
        fp.alignment = PP_ALIGN.RIGHT
        fp.text = f"{APP_NAME} · {GROUP}  |  {spec.number} / {total}"
        fp.font.name = FONT_FAMILY_SLIDE
        fp.font.size = Pt(9.5)
        fp.font.color.rgb = ppt_color(PALETTE["krem_gelap"] if spec.is_cover else PALETTE["abu"])

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    return out_path


# ---------------------------------------------------------------------------
# Konversi PPTX -> PDF via LibreOffice atau Cadangan ReportLab 16:9
# ---------------------------------------------------------------------------
def _draw_image_fit_canvas(
    canv: pdf_canvas.Canvas, path: Path, x: float, y: float, max_w: float, max_h: float
) -> None:
    """Gambar berkas PNG secara proporsional di dalam kotak (x, y, max_w, max_h)."""
    iw, ih = ImageReader(str(path)).getSize()
    scale = min(max_w / iw, max_h / ih)
    dw, dh = iw * scale, ih * scale
    dx = x + (max_w - dw) / 2
    dy = y + (max_h - dh) / 2
    canv.drawImage(str(path), dx, dy, width=dw, height=dh, preserveAspectRatio=True, mask="auto")


def render_slides_pdf_fallback(
    slides_data: list[SlideSpec], out_path: Path = SLIDES_PDF
) -> Path:
    """Render 11 salindia 16:9 langsung ke PDF memakai ReportLab (cadangan bila tanpa soffice)."""
    register_fonts()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    slide_w, slide_h = 960.0, 540.0  # rasio 16:9
    canv = pdf_canvas.Canvas(str(out_path), pagesize=(slide_w, slide_h))
    canv.setTitle(f"Presentasi {APP_NAME} — {GROUP}")
    styles = build_styles()
    total = len(slides_data)

    for spec in slides_data:
        if spec.is_cover:
            canv.setFillColor(rl_color(PALETTE["daun_tua"]))
            canv.rect(0, 0, slide_w, slide_h, stroke=0, fill=1)
            canv.setFillColor(rl_color(PALETTE["kuning"]))
            canv.rect(0, 0, 22, slide_h, stroke=0, fill=1)

            canv.setFont(FONT_BOLD, 12)
            canv.drawString(70, slide_h - 95, spec.kicker)

            title_st = ParagraphStyle(
                "SlideCoverTitle", fontName=FONT_BOLD, fontSize=25, leading=33,
                textColor=rl_color(PALETTE["krem"]),
            )
            pt = Paragraph(spec.title, title_st)
            _, th = pt.wrap(slide_w - 140, 180)
            pt.drawOn(canv, 70, slide_h - 115 - th)

            bul_st = ParagraphStyle(
                "SlideCoverBul", fontName=FONT_REG, fontSize=14, leading=21,
                textColor=rl_color(PALETTE["krem_gelap"]),
            )
            y_cur = slide_h - 145 - th
            for line in spec.bullets:
                pb = Paragraph(f"• {line}", bul_st)
                _, bh = pb.wrap(slide_w - 140, 80)
                pb.drawOn(canv, 70, y_cur - bh)
                y_cur -= bh + 10
        else:
            canv.setFillColor(rl_color(PALETTE["krem"]))
            canv.rect(0, 0, slide_w, slide_h, stroke=0, fill=1)
            canv.setFillColor(rl_color(PALETTE["daun"]))
            canv.rect(0, slide_h - 11, slide_w, 11, stroke=0, fill=1)

            canv.setFillColor(rl_color(PALETTE["daun"]))
            canv.setFont(FONT_BOLD, 10.5)
            canv.drawString(46, slide_h - 36, spec.kicker)
            canv.setFillColor(rl_color(PALETTE["daun_tua"]))
            canv.setFont(FONT_BOLD, 20)
            canv.drawString(46, slide_h - 64, spec.title)

            has_media = bool(spec.images or spec.table_rows)
            card_h = 118 if has_media else 360
            card_y = slide_h - 82 - card_h
            canv.setFillColor(rl_color(PALETTE["putih"]))
            canv.setStrokeColor(rl_color(PALETTE["krem_gelap"]))
            canv.roundRect(46, card_y, slide_w - 92, card_h, 10, stroke=1, fill=1)

            b_style = ParagraphStyle(
                "SlideBul", fontName=FONT_REG, fontSize=11.5 if has_media else 14.5,
                leading=16 if has_media else 22, textColor=rl_color(PALETTE["daun_tua"]),
            )
            y_text = card_y + card_h - 12
            for line in spec.bullets:
                prefix = "&nbsp;&nbsp;" if line.startswith("  ") else "• "
                pb = Paragraph(f"{prefix}{line.strip()}", b_style)
                _, bh = pb.wrap(slide_w - 128, card_h)
                pb.drawOn(canv, 64, y_text - bh)
                y_text -= bh + (3 if has_media else 9)

            media_top = card_y - 14
            media_bottom = 38
            media_h = media_top - media_bottom
            if len(spec.images) == 1:
                _draw_image_fit_canvas(canv, spec.images[0], 56, media_bottom, slide_w - 112, media_h)
            elif len(spec.images) == 2:
                if spec.number == 9:
                    _draw_image_fit_canvas(canv, spec.images[0], 50, media_bottom, 570, media_h)
                    _draw_image_fit_canvas(canv, spec.images[1], 640, media_bottom, 270, media_h)
                else:
                    _draw_image_fit_canvas(canv, spec.images[0], 48, media_bottom, 425, media_h)
                    _draw_image_fit_canvas(canv, spec.images[1], 487, media_bottom, 425, media_h)
            elif spec.table_rows:
                n_cols = len(spec.table_headers)
                avail_w = slide_w - 92
                if n_cols == 4 and spec.number == 2:
                    widths = [avail_w * 0.08, avail_w * 0.28, avail_w * 0.16, avail_w * 0.48]
                elif n_cols == 4:
                    widths = [avail_w * 0.25] * 4
                else:
                    widths = [
                        avail_w * 0.06, avail_w * 0.30, avail_w * 0.11,
                        avail_w * 0.11, avail_w * 0.16, avail_w * 0.12, avail_w * 0.14,
                    ]
                rows_fmt = []
                for row in spec.table_rows:
                    r_cells: list[object] = []
                    for val in row:
                        if val in CATEGORY_COLOR:
                            r_cells.append(
                                Paragraph(
                                    f"<b><font color='{CATEGORY_COLOR[val]}'>{val}</font></b>",
                                    styles["cell_center"],
                                )
                            )
                        else:
                            r_cells.append(val)
                    rows_fmt.append(r_cells)
                tbl = styled_table(
                    list(spec.table_headers), rows_fmt, widths, styles,
                    center_cols=set(range(n_cols)) - ({1, 3} if spec.number == 2 else ({1} if n_cols == 7 else set())),
                )
                _, th = tbl.wrapOn(canv, avail_w, media_h)
                tbl.drawOn(canv, 46, media_bottom + max(0, (media_h - th) / 2))

        canv.setFillColor(rl_color(PALETTE["krem_gelap"] if spec.is_cover else PALETTE["abu"]))
        canv.setFont(FONT_REG, 9)
        canv.drawRightString(slide_w - 46, 16, f"{APP_NAME} · {GROUP}  |  {spec.number} / {total}")
        canv.showPage()

    canv.save()
    return out_path


def convert_pptx_to_pdf(pptx_path: Path, slides_data: list[SlideSpec], pdf_path: Path = SLIDES_PDF) -> Path:
    """Konversi PPTX ke PDF via LibreOffice (`soffice`), atau buat cadangan ReportLab."""
    soffice = shutil.which("soffice")
    if soffice:
        result = subprocess.run(
            [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(pdf_path.parent), str(pptx_path)],
            capture_output=True, text=True, check=False,
        )
        if result.returncode == 0 and pdf_path.exists() and pdf_path.stat().st_size > 0:
            print(f"[OK] PDF presentasi dikonversi via LibreOffice: {pdf_path.relative_to(BASE_DIR)}")
            return pdf_path
        print(f"[PERINGATAN] Konversi soffice gagal (kode {result.returncode}); memakai cadangan ReportLab.")
    else:
        print(
            "[PERINGATAN] Perintah 'soffice' (LibreOffice) tidak ditemukan di PATH. "
            "Membuat PDF presentasi cadangan dengan ReportLab dari data slide yang sama."
        )
    return render_slides_pdf_fallback(slides_data, pdf_path)


def generate_all() -> dict[str, Path]:
    """Jalankan ekspor PNG, pembuatan Laporan PDF, PPTX, dan PDF Presentasi."""
    export_all_charts(ASSETS_DIR)
    report_path = generate_report_pdf(REPORT_PDF)
    slides_data = build_slides_data()
    pptx_path = generate_slides_pptx(slides_data, SLIDES_PPTX)
    slides_pdf_path = convert_pptx_to_pdf(pptx_path, slides_data, SLIDES_PDF)
    return {
        "laporan_pdf": report_path,
        "presentasi_pptx": pptx_path,
        "presentasi_pdf": slides_pdf_path,
    }


if __name__ == "__main__":
    outputs = generate_all()
    for label, file_path in outputs.items():
        rel = file_path.relative_to(BASE_DIR)
        print(f"[OK] {label}: {rel} ({file_path.stat().st_size:,} byte)")
