"""Plotly builders and theme. Owner: Terminal Agent."""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

import predictor as P
from ui.tokens import *  # noqa: F401,F403

PLOTLY_CONFIG = {"displayModeBar": False}


def band_color(score: float) -> str:
    return STATUS["safe"] if score < 35 else STATUS["caution"] if score < 65 else STATUS["risk"]


def base_layout(fig: go.Figure, height: int = 240, **kw) -> go.Figure:
    kw.setdefault("margin", dict(l=6, r=6, t=12, b=6))
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Fira Sans, sans-serif", color=BODY, size=11),
        hoverlabel=dict(bgcolor=NAVY, bordercolor=NAVY, font=dict(color="#FFFFFF", family="Fira Sans")),
        **kw,
    )
    return fig


def risk_spline_chart(res, prolif: float, tumor: float, is_img: bool) -> go.Figure:
    """Smooth rose-pink spline curve across pathway/phenotype risk axes with dark callout pill."""
    cats = list(res.pathways)
    vals = [float(res.pathways[c]) for c in cats]
    short_cats = [c.replace(" Signaling", "").replace(" Targets", "").replace("Nuclear ", "") for c in cats]
    if is_img:
        x_labels = short_cats + ["Prolif", "Risk"]
        y_vals = vals + [prolif, tumor]
    else:
        x_labels = short_cats + ["Prolif", "Risk"]
        y_vals = vals + [prolif, tumor]

    peak_idx = int(np.argmax(y_vals))
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=x_labels,
        y=y_vals,
        mode="lines",
        line=dict(color=ROSE, width=2.6, shape="spline", smoothing=1.25),
        fill="tozeroy",
        fillcolor="rgba(225, 29, 72, 0.07)",
        hovertemplate="<b>%{x}</b>: %{y:.1f}%<extra></extra>",
        showlegend=False,
    ))
    fig.add_trace(go.Scatter(
        x=[x_labels[peak_idx]],
        y=[y_vals[peak_idx]],
        mode="markers",
        marker=dict(size=9, color="#FFFFFF", line=dict(color=ROSE, width=2.5)),
        hoverinfo="skip",
        showlegend=False,
    ))
    fig.add_annotation(
        x=x_labels[peak_idx],
        y=min(y_vals[peak_idx] + 15, 108),
        text=f"<b>{y_vals[peak_idx]:.1f}%</b>",
        showarrow=False,
        bgcolor=NAVY,
        borderpad=5,
        font=dict(color="#FFFFFF", size=11),
    )
    fig.update_xaxes(showgrid=False, zeroline=False, tickfont=dict(size=10, color=LIGHT_MUTED))
    fig.update_yaxes(visible=False, range=[0, 122])
    return base_layout(fig, height=145, margin=dict(l=4, r=4, t=12, b=4))


def longevity_bar_chart(results, sample: str, res, prolif: float, tumor: float, coverage: float, longevity: float, n_items: int) -> go.Figure:
    """Soft lavender vertical bars with vibrant purple highlight on the active sample."""
    if n_items >= 2:
        x_vals = [r.sample[:12] for r in results]
        y_vals = [P.longevity_potential(r.proliferation_score, r.risk_score, coverage) for r in results]
        colors = [PRIMARY if r.sample == sample else "#DCE6FB" for r in results]
    else:
        x_vals = ["Safety", "Prolif Fit", "Coverage", "Pathway", "Overall"]
        prolif_fit = (1.0 - min(abs(prolif - 55.0) / 55.0, 1.0)) * 100.0
        pw_bal = float(np.clip(100.0 - np.mean([abs(v - 50.0) for v in res.pathways.values()]) * 1.5, 0, 100))
        y_vals = [100.0 - tumor, prolif_fit, coverage * 100.0, pw_bal, longevity]
        colors = ["#DCE6FB", "#DCE6FB", "#DCE6FB", "#DCE6FB", PRIMARY]

    fig = go.Figure(go.Bar(
        x=x_vals,
        y=y_vals,
        marker=dict(color=colors, cornerradius=6),
        hovertemplate="<b>%{x}</b>: %{y:.1f}%<extra></extra>",
        showlegend=False,
    ))
    fig.update_xaxes(showgrid=False, zeroline=False, tickfont=dict(size=10, color=LIGHT_MUTED))
    fig.update_yaxes(visible=False, range=[0, 108])
    return base_layout(fig, height=175, margin=dict(l=4, r=4, t=8, b=4), bargap=0.32)


def trajectory_line_chart(is_img: bool, z_series, core_list, gm) -> go.Figure:
    """Crisp indigo line chart with light area fill (markers z-score profile or sample comparison)."""
    if is_img:
        x_labels = [P.IMAGING_FEATURES[k][0][:10] for k in P.IMAGING_KEYS]
        y_vals = [float(z_series.get(k, 0.0)) for k in P.IMAGING_KEYS]
        y_title = "z-score"
        y_range = [-4.2, 4.2]
    else:
        keys = core_list
        x_labels = [P.GENE_INFO[g][0] for g in keys]
        y_vals = [float(gm.loc[g, "log2_expression"]) if gm.loc[g, "status"] != "Missing" else 0.0 for g in keys]
        y_title = "log2"
        y_range = [0, max(14.0, max(y_vals) + 1.5)]

    fig = go.Figure(go.Scatter(
        x=x_labels,
        y=y_vals,
        mode="lines+markers",
        line=dict(color=SECONDARY, width=2),
        marker=dict(size=5, color=SECONDARY),
        fill="tozeroy",
        fillcolor="rgba(59, 130, 246, 0.10)",
        hovertemplate="<b>%{x}</b>: %{y:.2f}<extra></extra>",
        showlegend=False,
    ))
    fig.update_xaxes(showgrid=False, zeroline=False, tickfont=dict(size=10, color=LIGHT_MUTED))
    fig.update_yaxes(
        range=y_range,
        gridcolor="#F3F4F6",
        zeroline=False,
        tickfont=dict(size=10, color=LIGHT_MUTED),
        title=dict(text=y_title, font=dict(size=10, color=LIGHT_MUTED)),
    )
    return base_layout(fig, height=175, margin=dict(l=10, r=6, t=10, b=4))
