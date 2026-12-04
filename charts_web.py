"""Grafik interaktif Plotly untuk UI Streamlit AgroSiram.

Semua kurva memakai fungsi keanggotaan dari `fuzzy_engine` dan warna dari
`theme`, sehingga identik dengan perhitungan dan PNG laporan.
"""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from fuzzy_engine import (
    OUTPUT_CONSTANTS,
    SET_SHAPES,
    FuzzyVariable,
    InferenceResult,
    alpha_per_output,
    fmt_num,
)
from theme import (
    CATEGORY_COLOR,
    CURVE_COLOR,
    FILL_ALPHA,
    FONT_FAMILY_WEB,
    GRID_COLOR,
    MAX_DURATION_DISPLAY,
    PALETTE,
    hex_to_rgba,
)

PLOT_CONFIG: dict[str, object] = {"displayModeBar": False, "responsive": True}


def _sample_points(variable: FuzzyVariable) -> np.ndarray:
    """Titik sampel domain, termasuk semua titik sudut agar puncak kurva tajam."""
    low, high = variable.domain
    corners = [p for name in variable.sets for p in SET_SHAPES[name].points]
    return np.union1d(np.linspace(low, high, 401), corners)


def _base_layout(fig: go.Figure, title: str, x_title: str, y_title: str) -> None:
    """Terapkan gaya seragam AgroSiram pada sebuah figure."""
    fig.update_layout(
        title={"text": title, "x": 0.0, "xanchor": "left",
               "font": {"size": 16, "color": PALETTE["daun_tua"]}},
        font={"family": FONT_FAMILY_WEB, "color": PALETTE["daun_tua"], "size": 13},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=PALETTE["putih"],
        margin={"l": 10, "r": 10, "t": 70, "b": 10},
        height=380,
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.0, "x": 0.0,
                "bgcolor": "rgba(0,0,0,0)"},
        hoverlabel={"bgcolor": PALETTE["putih"], "font": {"family": FONT_FAMILY_WEB}},
    )
    fig.update_xaxes(title=x_title, gridcolor=GRID_COLOR, zeroline=False,
                     showline=True, linecolor=GRID_COLOR)
    fig.update_yaxes(title=y_title, gridcolor=GRID_COLOR, zeroline=False)


def membership_figure(variable: FuzzyVariable, value: float) -> go.Figure:
    """Kurva keanggotaan sebuah variabel beserta penanda nilai input."""
    xs = _sample_points(variable)
    fig = go.Figure()

    for name, fn in variable.sets.items():
        color = CURVE_COLOR[name]
        fig.add_trace(go.Scatter(
            x=xs, y=[fn(v) for v in xs], name=name, mode="lines",
            line={"color": color, "width": 3},
            fill="tozeroy", fillcolor=hex_to_rgba(color, FILL_ALPHA),
            hovertemplate=f"{name}: μ = %{{y:.2f}}<extra></extra>",
        ))

    for idx, (name, fn) in enumerate(variable.sets.items()):
        mu = fn(value)
        if mu <= 0:
            continue
        color = CURVE_COLOR[name]
        fig.add_trace(go.Scatter(
            x=[value], y=[mu], mode="markers", showlegend=False,
            marker={"size": 13, "color": color,
                    "line": {"color": PALETTE["putih"], "width": 2}},
            hoverinfo="skip",
        ))
        fig.add_annotation(
            x=value, y=mu, text=f"<b>μ {name} = {mu:.2f}</b>",
            showarrow=False, xanchor="left", xshift=9,
            yshift=10 if idx % 2 == 0 else -10,
            font={"color": color, "size": 11.5},
            bgcolor="rgba(255,255,255,0.88)", borderpad=2,
        )

    fig.add_vline(
        x=value, line={"color": PALETTE["daun_tua"], "width": 2, "dash": "dash"},
        annotation={"text": f"{variable.symbol} = {fmt_num(value)} {variable.unit}",
                    "font": {"color": PALETTE["daun_tua"]}, "bgcolor": PALETTE["krem"]},
        annotation_position="top left",
    )
    _base_layout(fig, f"Fungsi Keanggotaan {variable.label}",
                 f"{variable.label} ({variable.unit})", "Derajat keanggotaan μ")
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(range=[0, 1.12])
    fig.update_xaxes(range=list(variable.domain))
    return fig


def output_figure(result: InferenceResult) -> go.Figure:
    """Bar konstanta output (5, 15, 25) berbobot alpha beserta garis posisi Z*."""
    totals = alpha_per_output(result)
    labels = list(OUTPUT_CONSTANTS)
    positions = [OUTPUT_CONSTANTS[label] for label in labels]
    colors = [CATEGORY_COLOR[label] for label in labels]
    top = max(1.1, max(totals.values()) * 1.25)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=positions, y=[top] * 3, width=3.6, showlegend=False, hoverinfo="skip",
        marker={"color": [hex_to_rgba(c, 0.08) for c in colors],
                "line": {"color": [hex_to_rgba(c, 0.35) for c in colors], "width": 1}},
    ))
    fig.add_trace(go.Bar(
        x=positions, y=[totals[label] for label in labels], width=3.6, showlegend=False,
        marker={"color": colors},
        text=[f"{label}<br>z = {fmt_num(z)} mnt<br>Σα = {totals[label]:.2f}"
              for label, z in zip(labels, positions)],
        textposition="outside", cliponaxis=False,
        customdata=labels,
        hovertemplate="%{customdata} (z = %{x} menit)<br>Σα = %{y:.2f}<extra></extra>",
    ))
    fig.add_vline(
        x=result.z_star, line={"color": CATEGORY_COLOR[result.category], "width": 3,
                               "dash": "dash"},
        annotation={"text": f"Z* = {result.z_star:.2f} menit",
                    "font": {"color": PALETTE["putih"], "size": 13},
                    "bgcolor": CATEGORY_COLOR[result.category]},
        annotation_position="top",
    )
    _base_layout(fig, "Konstanta Output & Posisi Z*", "Durasi penyiraman (menit)",
                 "Bobot aktivasi Σα")
    fig.update_layout(barmode="overlay", height=400)
    fig.update_xaxes(range=[0, MAX_DURATION_DISPLAY], dtick=5)
    fig.update_yaxes(range=[0, top])
    return fig
