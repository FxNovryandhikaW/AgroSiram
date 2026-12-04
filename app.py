"""AgroSiram: antarmuka web Streamlit untuk Sistem Pakar Fuzzy Sugeno.

Jalankan dengan: streamlit run app.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from charts_web import PLOT_CONFIG, membership_figure, output_figure
from fuzzy_engine import (
    MANUAL_CASES,
    MOISTURE,
    RULES,
    TEMPERATURE,
    AgroSiramError,
    InferenceResult,
    compare_manual,
    explain_membership,
    fmt_num,
    infer,
    run_validation,
)
from project_info import (
    APP_NAME,
    COURSE,
    COURSE_CODE,
    GROUP,
    LECTURERS,
    MEMBERS,
    TAGLINE,
    UNIVERSITY,
)
from theme import CATEGORY_COLOR, CATEGORY_ICON, MAX_DURATION_DISPLAY, PALETTE, hex_to_rgba

BASE_DIR = Path(__file__).parent
DEFAULT_MOISTURE = 35.0
DEFAULT_TEMPERATURE = 32.0
MOISTURE_STEP = 0.5
TEMPERATURE_STEP = 0.1

st.set_page_config(page_title="AgroSiram", page_icon="🌶️", layout="wide")


# ---------------------------------------------------------------------------
# Utilitas
# ---------------------------------------------------------------------------
def load_css() -> None:
    """Muat CSS kustom dari styles.css."""
    css = (BASE_DIR / "styles.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def init_state() -> None:
    """Isi nilai awal slider dan number input bila belum ada."""
    defaults = {
        "x_slider": DEFAULT_MOISTURE, "x_input": DEFAULT_MOISTURE,
        "y_slider": DEFAULT_TEMPERATURE, "y_input": DEFAULT_TEMPERATURE,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def sync_widget(source: str, target: str) -> None:
    """Salin nilai widget sumber ke widget pasangannya (slider <-> number input)."""
    st.session_state[target] = st.session_state[source]


def apply_preset(moisture: float, temperature: float) -> None:
    """Setel keempat kontrol ke nilai kasus preset."""
    st.session_state.x_slider = st.session_state.x_input = float(moisture)
    st.session_state.y_slider = st.session_state.y_input = float(temperature)


def category_badge(category: str) -> str:
    """HTML badge kategori berwarna."""
    color = CATEGORY_COLOR[category]
    return f'<span class="badge" style="background:{color}">{CATEGORY_ICON[category]} {category}</span>'


# ---------------------------------------------------------------------------
# Header dan sidebar
# ---------------------------------------------------------------------------
def render_hero() -> None:
    """Hero section di bagian atas halaman."""
    st.html(
        '<div class="hero">'
        '<div class="hero-icon">🌶️</div>'
        '<div>'
        '<div class="hero-kicker">Sistem Pakar · Fuzzy Sugeno Orde-0</div>'
        f'<h1>{APP_NAME}</h1>'
        f'<p>{TAGLINE}</p>'
        '<div class="hero-chips">'
        '<span class="hero-chip">🌱 2 variabel input</span>'
        '<span class="hero-chip">📋 9 aturan pakar</span>'
        '<span class="hero-chip">⚖️ Weighted Average</span>'
        '</div></div></div>'
    )


def render_sidebar() -> None:
    """Sidebar berisi info kelompok, dosen, dan ringkasan metode."""
    with st.sidebar:
        members = "".join(
            f"<li><b>{m.name}</b><br><span class='side-npm'>{m.npm}</span></li>" for m in MEMBERS
        )
        lecturers = "".join(f"<li>{name}</li>" for name in LECTURERS)
        legend = "".join(
            f"<li><span class='legend-dot' style='background:{CATEGORY_COLOR[c]}'></span>"
            f"<b>{c}</b>: {rng}</li>"
            for c, rng in (("Singkat", "Z* &lt; 10 menit"), ("Sedang", "10 – 20 menit"),
                           ("Lama", "Z* &gt; 20 menit"))
        )
        st.html(
            f'<div class="side-brand">🌶️ {APP_NAME}</div>'
            f'<div class="side-card"><b>{COURSE} ({COURSE_CODE})</b><br>{UNIVERSITY}<br>{GROUP}</div>'
            '<div class="side-card"><b>Metode Fuzzy Sugeno</b><ol>'
            '<li><b>Fuzzifikasi</b>: kelembaban &amp; suhu diubah menjadi derajat μ.</li>'
            '<li><b>Inferensi</b>: 9 aturan JIKA–MAKA, α = MIN(μ₁, μ₂).</li>'
            '<li><b>Defuzzifikasi</b>: Z* = Σ(α·z) / Σα.</li></ol></div>'
            f'<div class="side-card"><b>Kategori Durasi</b><ul style="list-style:none;margin-left:0">{legend}</ul></div>'
            f'<div class="side-card"><b>Anggota {GROUP}</b><ol>{members}</ol></div>'
            f'<div class="side-card"><b>Dosen Pengampu</b><ul>{lecturers}</ul></div>'
        )


# ---------------------------------------------------------------------------
# Tab 1: Simulasi & Perhitungan
# ---------------------------------------------------------------------------
def render_input_panel() -> tuple[float, float]:
    """Panel input kelembaban & suhu (slider dan number input tersinkron)."""
    with st.container(key="input_panel"):
        st.html('<p class="panel-title">🌾 Kondisi Lahan</p>'
                '<p class="panel-sub">Geser slider atau ketik angka; hasil diperbarui otomatis.</p>')
        x_low, x_high = MOISTURE.domain
        y_low, y_high = TEMPERATURE.domain

        st.slider("💧 Kelembaban Tanah (%)", x_low, x_high, step=MOISTURE_STEP,
                  key="x_slider", on_change=sync_widget, args=("x_slider", "x_input"))
        st.number_input("Kelembaban tanah (%) — ketik manual", x_low, x_high, step=MOISTURE_STEP,
                        format="%.1f", key="x_input", on_change=sync_widget,
                        args=("x_input", "x_slider"))
        st.slider("🌡️ Suhu Udara (°C)", y_low, y_high, step=TEMPERATURE_STEP,
                  key="y_slider", on_change=sync_widget, args=("y_slider", "y_input"))
        st.number_input("Suhu udara (°C) — ketik manual", y_low, y_high, step=TEMPERATURE_STEP,
                        format="%.1f", key="y_input", on_change=sync_widget,
                        args=("y_input", "y_slider"))

        st.html('<p class="panel-sub" style="margin-top:.4rem">⚡ Coba kasus perhitungan manual:</p>')
        for case in MANUAL_CASES:
            st.button(
                f"{case.label} ({fmt_num(case.moisture)}%, {fmt_num(case.temperature)}°C)",
                on_click=apply_preset, args=(case.moisture, case.temperature),
                width="stretch", wrap=True, key=f"preset_{case.scenario_no}",
            )
    return float(st.session_state.x_slider), float(st.session_state.y_slider)


def render_result_card(result: InferenceResult) -> None:
    """Kartu hasil: Z*, badge kategori, indikator durasi, dan rekomendasi."""
    color = CATEGORY_COLOR[result.category]
    pct = min(result.z_star / MAX_DURATION_DISPLAY, 1.0) * 100
    zones = "".join(
        f"<span style='color:{CATEGORY_COLOR[c]}'>{c}</span>" for c in ("Singkat", "Sedang", "Lama")
    )
    st.html(
        '<div class="card">'
        '<div class="result-label">Rekomendasi Durasi Penyiraman</div>'
        '<div class="z-row">'
        f'<span class="z-value" style="color:{color}">{result.z_star:.2f}</span>'
        '<span class="z-unit">menit</span>'
        f'{category_badge(result.category)}</div>'
        '<div class="input-chips">'
        f'<span class="input-chip">💧 Kelembaban {fmt_num(result.moisture)}%</span>'
        f'<span class="input-chip">🌡️ Suhu {fmt_num(result.temperature)}°C</span></div>'
        '<div class="duration"><div class="duration-track">'
        f'<div class="duration-fill" style="width:{pct:.1f}%;background:{hex_to_rgba(color, 0.85)}"></div>'
        f'<div class="duration-marker" style="left:{pct:.1f}%;border-color:{color}"></div>'
        '</div>'
        '<div class="duration-scale"><span>0</span><span>10</span><span>20</span>'
        f'<span>{MAX_DURATION_DISPLAY} menit</span></div>'
        f'<div class="duration-zones">{zones}</div></div>'
        f'<div class="reco" style="border-left-color:{color}">'
        f'<span class="reco-icon">{CATEGORY_ICON[result.category]}</span>'
        f'<p><b style="color:{color}">Saran untuk petani cabai</b>{result.recommendation}</p></div>'
        '<div class="mini-stats">'
        f'<div class="mini-stat"><div class="v">{len(result.fired)}/{len(RULES)}</div>'
        '<div class="k">Aturan aktif</div></div>'
        f'<div class="mini-stat"><div class="v">{fmt_num(result.sum_alpha)}</div>'
        '<div class="k">Σα</div></div>'
        f'<div class="mini-stat"><div class="v">{fmt_num(result.sum_alpha_z)}</div>'
        '<div class="k">Σ(α·z)</div></div>'
        '</div></div>'
    )


def membership_table(result: InferenceResult) -> pd.DataFrame:
    """Tabel derajat keanggotaan keenam himpunan."""
    rows = []
    for variable, value in ((MOISTURE, result.moisture), (TEMPERATURE, result.temperature)):
        for name in variable.sets:
            rows.append({
                "Variabel": f"{variable.label} ({fmt_num(value)} {variable.unit})",
                "Himpunan": name,
                "Perhitungan": explain_membership(name, value),
                "μ": result.memberships[name],
            })
    return pd.DataFrame(rows)


def fired_rules_table(result: InferenceResult) -> pd.DataFrame:
    """Tabel aturan aktif beserta baris total."""
    rows = [{
        "Rule ID": act.rule.rule_id,
        "Kondisi": f"JIKA {act.rule.moisture} DAN {act.rule.temperature}",
        "α = MIN(μ₁, μ₂)": f"MIN({act.mu_moisture:.2f}, {act.mu_temperature:.2f})",
        "α": act.alpha,
        "zᵢ (menit)": f"{act.rule.z:.0f}",
        "αᵢ · zᵢ": act.alpha_z,
    } for act in result.fired]
    rows.append({"Rule ID": "TOTAL", "Kondisi": "—", "α = MIN(μ₁, μ₂)": "—",
                 "α": result.sum_alpha, "zᵢ (menit)": "—", "αᵢ · zᵢ": result.sum_alpha_z})
    return pd.DataFrame(rows)


def render_calculation_steps(result: InferenceResult) -> None:
    """Langkah perhitungan detail: fuzzifikasi, fired rules, defuzzifikasi."""
    with st.expander("🧮 Langkah Perhitungan Detail", expanded=True):
        st.html('<p class="step-title">a. Fuzzifikasi: derajat keanggotaan (μ)</p>')
        mu_style = (
            membership_table(result).style
            .format({"μ": "{:.2f}"})
            .map(lambda v: f"background-color:{hex_to_rgba(PALETTE['daun'], 0.15)};font-weight:700"
                 if v > 0 else "color:#9AA5A0", subset=["μ"])
        )
        st.dataframe(mu_style, hide_index=True, width="stretch")

        st.html('<p class="step-title">b. Inferensi: aturan aktif (Fired Rules)</p>')
        fired_df = fired_rules_table(result)
        last = len(fired_df) - 1
        fired_style = (
            fired_df.style
            .format({"α": "{:.2f}", "αᵢ · zᵢ": "{:.2f}"})
            .apply(lambda row: [f"background-color:{PALETTE['krem_gelap']};font-weight:700"
                                if row.name == last else "" for _ in row], axis=1)
        )
        st.dataframe(fired_style, hide_index=True, width="stretch")

        st.html('<p class="step-title">c. Defuzzifikasi: Weighted Average</p>')
        numerator = " + ".join(
            rf"({fmt_num(a.alpha)} \times {fmt_num(a.rule.z)})" for a in result.fired)
        denominator = " + ".join(fmt_num(a.alpha) for a in result.fired)
        st.latex(r"Z^{*} = \frac{\sum_{i} \alpha_i \, z_i}{\sum_{i} \alpha_i}")
        st.latex(rf"Z^{{*}} = \frac{{{numerator}}}{{{denominator}}}")
        st.latex(rf"Z^{{*}} = \frac{{{fmt_num(result.sum_alpha_z)}}}{{{fmt_num(result.sum_alpha)}}}"
                 rf" = \mathbf{{{result.z_star:.2f}}}\ \text{{menit}}")
        st.html(
            f'<p>Hasil akhir: <b>{result.z_star:.2f} menit</b> → kategori '
            f'{category_badge(result.category)} (Singkat &lt; 10 ≤ Sedang ≤ 20 &lt; Lama).</p>'
        )


# ---------------------------------------------------------------------------
# Tab 2: Visualisasi Kurva
# ---------------------------------------------------------------------------
def render_curves_tab(result: InferenceResult) -> None:
    """Kurva keanggotaan input dan bar konstanta output."""
    st.html('<p class="section-title">📈 Kurva Fungsi Keanggotaan</p>'
            '<p class="section-sub">Garis putus-putus menunjukkan nilai input saat ini; '
            'arahkan kursor untuk melihat nilai μ.</p>')
    col1, col2 = st.columns(2, gap="medium")
    col1.plotly_chart(membership_figure(MOISTURE, result.moisture), config=PLOT_CONFIG)
    col2.plotly_chart(membership_figure(TEMPERATURE, result.temperature), config=PLOT_CONFIG)
    st.html('<p class="section-title">🎯 Konstanta Output Sugeno</p>'
            '<p class="section-sub">Tinggi batang = jumlah α aturan yang menuju konstanta '
            'tersebut; garis menunjukkan posisi Z*.</p>')
    st.plotly_chart(output_figure(result), config=PLOT_CONFIG)


# ---------------------------------------------------------------------------
# Tab 3: Basis Aturan
# ---------------------------------------------------------------------------
def rule_matrix_html(result: InferenceResult) -> str:
    """Matriks 3x3 (Kelembaban x Suhu) dengan sel aturan aktif di-highlight."""
    activation = {act.rule.rule_id: act for act in result.activations}
    header = "".join(f"<th>{name}</th>" for name in TEMPERATURE.sets)
    body = []
    for moisture in MOISTURE.sets:
        cells = []
        for temperature in TEMPERATURE.sets:
            rule = next(r for r in RULES if r.moisture == moisture and r.temperature == temperature)
            act = activation[rule.rule_id]
            color = CATEGORY_COLOR[rule.output]
            fired = act.fired
            style = (f"background:{hex_to_rgba(color, 0.32 if fired else 0.10)};color:{color};"
                     f"border-color:{color if fired else 'transparent'}")
            alpha = f"<div><span class='alpha'>α = {act.alpha:.2f}</span></div>" if fired else ""
            cells.append(
                f"<td class='{'fired' if fired else ''}' style='{style}'>"
                f"<div class='rid'>{rule.rule_id}</div><div class='lbl'>{rule.output}</div>"
                f"<div class='z'>{fmt_num(rule.z)} menit</div>{alpha}</td>"
            )
        body.append(f"<tr><th class='row-head'>{moisture}</th>{''.join(cells)}</tr>")
    return (
        "<div class='card'><table class='matrix'>"
        f"<tr><th class='corner'>Kelembaban ↓ / Suhu →</th>{header}</tr>{''.join(body)}</table>"
        "<div class='legend-row'><span>Sel bergaris tebal = aturan aktif untuk input saat ini.</span>"
        + "".join(f"<span><span class='legend-dot' style='background:{CATEGORY_COLOR[c]}'></span>"
                  f"{c}</span>" for c in ("Singkat", "Sedang", "Lama"))
        + "</div></div>"
    )


def rules_table(result: InferenceResult) -> pd.DataFrame:
    """Tabel 9 aturan beserta alpha untuk input saat ini."""
    return pd.DataFrame([{
        "Rule": act.rule.rule_id,
        "Kondisi (JIKA)": act.rule.condition,
        "Konsekuen": act.rule.output,
        "z (mnt)": act.rule.z,
        "α": act.alpha,
        "Status": "● Aktif" if act.fired else "–",
    } for act in result.activations])


def render_rules_tab(result: InferenceResult) -> None:
    """Tabel aturan dan matriks 3x3."""
    st.html('<p class="section-title">📋 Basis Aturan (9 Aturan, AND = MIN)</p>'
            f'<p class="section-sub">Input saat ini: kelembaban {fmt_num(result.moisture)}%, '
            f'suhu {fmt_num(result.temperature)}°C → {len(result.fired)} aturan aktif.</p>')
    col1, col2 = st.columns([1, 1.15], gap="medium")
    with col1:
        st.html(rule_matrix_html(result))
    with col2:
        table = rules_table(result)
        highlight = hex_to_rgba(PALETTE["daun"], 0.16)
        styled = (
            table.style
            .format({"z (mnt)": "{:.0f}", "α": "{:.2f}"})
            .apply(lambda row: [f"background-color:{highlight};font-weight:700"
                                if row["Status"] != "–" else "" for _ in row], axis=1)
            .map(lambda v: f"color:{CATEGORY_COLOR[v]};font-weight:700", subset=["Konsekuen"])
        )
        st.dataframe(styled, hide_index=True, width="stretch", height=370)


# ---------------------------------------------------------------------------
# Tab 4: Pengujian & Validasi
# ---------------------------------------------------------------------------
@st.cache_data
def validation_table() -> pd.DataFrame:
    """Hasil inferensi untuk 10 skenario data uji."""
    return pd.DataFrame([{
        "No": sc.no,
        "Skenario": sc.name,
        "Kelembaban (%)": sc.moisture,
        "Suhu (°C)": sc.temperature,
        "Aturan Aktif": ", ".join(act.rule.rule_id for act in res.fired),
        "Z* (menit)": res.z_star,
        "Kategori": res.category,
    } for sc, res in run_validation()])


@st.cache_data
def manual_table() -> pd.DataFrame:
    """Perbandingan hasil program terhadap perhitungan manual."""
    return pd.DataFrame([{
        "Kasus Uji": f"Kasus {c.case.scenario_no} ({c.case.label})",
        "Input": f"{fmt_num(c.case.moisture)}%, {fmt_num(c.case.temperature)}°C",
        "Manual (menit)": c.case.manual_z,
        "Program (menit)": c.program_z,
        "Galat (%)": c.error_pct,
        "Status": "VALID" if c.is_valid else "TIDAK VALID",
    } for c in compare_manual()])


def category_cell(value: str) -> str:
    """Gaya sel kategori berwarna untuk Styler."""
    return f"background-color:{CATEGORY_COLOR[value]};color:white;font-weight:700"


def render_validation_tab() -> None:
    """Tabel 10 data uji dan validasi galat terhadap perhitungan manual."""
    data = validation_table()
    manual = manual_table()
    valid_count = int((manual["Status"] == "VALID").sum())
    st.html(
        '<p class="section-title">✅ Pengujian 10 Skenario Data Uji</p>'
        '<p class="section-sub">Skenario mencakup kondisi ekstrem, normal, dan transisi '
        'antar-himpunan.</p>'
        '<div class="stat-grid">'
        f'<div class="stat-card"><div class="v">{len(data)}/10</div><div class="k">Skenario diuji tanpa error</div></div>'
        f'<div class="stat-card"><div class="v">{data["Z* (menit)"].min():.2f}–{data["Z* (menit)"].max():.2f}</div>'
        '<div class="k">Rentang Z* (menit)</div></div>'
        f'<div class="stat-card"><div class="v">{manual["Galat (%)"].max():.4f}%</div>'
        '<div class="k">Galat maksimum vs manual</div></div>'
        f'<div class="stat-card"><div class="v">{valid_count}/{len(manual)}</div>'
        '<div class="k">Kasus manual VALID (&lt; 1%)</div></div>'
        '</div>'
    )
    styled = (
        data.style
        .format({"Kelembaban (%)": "{:.2f}", "Suhu (°C)": "{:.2f}", "Z* (menit)": "{:.2f}"})
        .map(category_cell, subset=["Kategori"])
    )
    st.dataframe(styled, hide_index=True, width="stretch", height=388)

    st.html('<p class="section-title">🔍 Validasi Kasus 4 & 5 terhadap Perhitungan Manual</p>'
            '<p class="section-sub">Galat (%) = |program − manual| / manual × 100; '
            'VALID jika galat &lt; 1%.</p>')
    valid_color = PALETTE["daun"]
    manual_styled = (
        manual.style
        .format({"Manual (menit)": "{:.2f}", "Program (menit)": "{:.4f}", "Galat (%)": "{:.4f}"})
        .map(lambda v: f"background-color:{valid_color if v == 'VALID' else PALETTE['cabai']};"
             "color:white;font-weight:700", subset=["Status"])
    )
    st.dataframe(manual_styled, hide_index=True, width="stretch")


# ---------------------------------------------------------------------------
# Halaman utama
# ---------------------------------------------------------------------------
def main() -> None:
    """Susun seluruh halaman AgroSiram."""
    load_css()
    init_state()
    render_hero()
    render_sidebar()

    tab_sim, tab_curve, tab_rule, tab_test = st.tabs([
        "🧮 Simulasi & Perhitungan", "📈 Visualisasi Kurva",
        "📋 Basis Aturan", "✅ Pengujian & Validasi",
    ])

    with tab_sim:
        col_input, col_result = st.columns([1, 1.25], gap="large")
        with col_input:
            moisture, temperature = render_input_panel()
        try:
            result = infer(moisture, temperature)
        except AgroSiramError as err:
            col_result.error(f"⚠️ {err}")
            st.stop()
        with col_result:
            render_result_card(result)
        render_calculation_steps(result)

    with tab_curve:
        render_curves_tab(result)
    with tab_rule:
        render_rules_tab(result)
    with tab_test:
        render_validation_tab()

    st.html(f'<div class="app-footer">© 2026 {APP_NAME} · {GROUP} · {COURSE} ({COURSE_CODE}), '
            f'{UNIVERSITY}</div>')


main()
