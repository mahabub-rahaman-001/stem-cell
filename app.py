"""
Stemgerm — AI Safety & Quality Control Workspace
================================================

Sidebar-free Streamlit workspace for stem-cell, fertility-clinic and future IVG quality control.
Predicts Proliferation / Growth, Tumorigenicity Risk, and Longevity Potential from RNA-seq marker
panels (Bulk & scRNA-seq) and live-cell image-tracking baselines.

Run:  streamlit run app.py
"""

from __future__ import annotations

import base64
import html
import io
import json
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import predictor as P

# --------------------------------------------------------------------------- #
# Page setup & design tokens
# --------------------------------------------------------------------------- #
st.set_page_config(
    page_title="Stemgerm · AI Safety & QC Workspace",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="collapsed",
)

NAVY = "#1B2149"
INK = "#111827"
BODY = "#374151"
MUTED = "#6B7280"
LIGHT_MUTED = "#9CA3AF"
BORDER = "#ECEFF5"
PURPLE = "#7C3AED"
PURPLE_SOFT = "#F3F0FF"
INDIGO = "#6366F1"
ROSE = "#E11D48"
GREEN = "#10B981"
GREEN_DARK = "#059669"
TEAL = "#0E9F7E"
STATUS = {"safe": "#059669", "caution": "#D97706", "risk": "#E11D48", "neutral": "#6B7280"}
STATUS_BG = {"safe": "#ECFDF5", "caution": "#FFFBEB", "risk": "#FFF1F2", "neutral": "#F3F4F6"}
BAND_KEY = {"Safe Growth": "safe", "Moderate Risk": "caution", "High Risk": "risk"}

LOGO_SVG = """<svg width="38" height="38" viewBox="0 0 44 44" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Stemgerm">
  <rect x="4" y="4" width="36" height="36" rx="11" fill="#FFF1ED"/>
  <path d="M13 14 V30 M18 11 V33 M23 15 V29 M28 11 V33 M33 14 V30" stroke="#EA580C" stroke-width="2.4" stroke-linecap="round"/>
  <path d="M13 18 L18 14 L23 22 L28 15 L33 19" stroke="#FB923C" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""

CSS = f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stApp, .stMarkdown, button, input, textarea, select {{
  font-family: 'Inter', system-ui, -apple-system, Segoe UI, Roboto, sans-serif !important;
  font-feature-settings: "tnum" 1;
}}
.stApp {{ background: #FFFFFF; color: {INK}; }}
.block-container {{ padding-top: 1.6rem; padding-bottom: 4rem; max-width: 1260px; }}

/* Remove left sidebar completely */
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
section[data-testid="stSidebar"] {{ display: none !important; }}
header[data-testid="stHeader"] {{ background: transparent; height: 0; min-height: 0; }}
#MainMenu, footer {{ visibility: hidden; }}
h1, h2, h3, h4 {{ color: {NAVY}; letter-spacing: -0.02em; }}

/* Clean white cards */
div[data-testid="stVerticalBlockBorderWrapper"], div[class*="st-key-sgcard"] {{
  border-radius: 16px !important;
  border: 1px solid {BORDER} !important;
  background: #FFFFFF;
  box-shadow: 0 4px 20px rgba(27, 33, 73, 0.03);
}}

/* Top pastel selector tiles */
div[class*="st-key-tile_"] button {{
  height: 110px !important;
  border-radius: 16px !important;
  border: 1.5px solid transparent !important;
  display: flex !important;
  flex-direction: column !important;
  align-items: center !important;
  justify-content: center !important;
  text-align: center !important;
  padding: 0.65rem 0.45rem !important;
  white-space: pre-line !important;
  line-height: 1.3 !important;
  transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease !important;
  box-shadow: 0 6px 18px rgba(17, 24, 39, 0.035) !important;
}}
div[class*="st-key-tile_"] button:hover {{
  transform: translateY(-2px);
  box-shadow: 0 10px 24px rgba(17, 24, 39, 0.07) !important;
}}
div[class*="st-key-tile_"] button p {{
  font-size: 0.78rem !important;
  margin: 0 !important;
  color: {NAVY} !important;
}}
div.st-key-tile_pluripotent button {{ background: #EAFBF0 !important; }}
div.st-key-tile_msc button {{ background: #EBF7FC !important; }}
div.st-key-tile_csc button {{ background: #F1EFFD !important; }}
div.st-key-tile_pgclc button {{ background: #FDF0EA !important; }}
div.st-key-tile_bulk button {{ background: #FDF6E7 !important; }}
div.st-key-tile_sc button {{ background: #EEF4FC !important; }}
div.st-key-tile_imaging button {{ background: #FCEFF9 !important; }}
div[class*="st-key-tile_active_"] button {{
  border-color: {PURPLE} !important;
  box-shadow: 0 10px 26px rgba(124, 58, 237, 0.16) !important;
}}

/* Larger, colorful top navigation inspired by the supplied reference */
.st-key-nav_data button:first-of-type,
.st-key-nav_geo button:first-of-type,
.st-key-nav_settings button:first-of-type,
.st-key-nav_data[data-testid="stPopover"] > button,
.st-key-nav_geo[data-testid="stPopover"] > button,
.st-key-nav_settings[data-testid="stPopover"] > button {{
  min-height: 54px !important;
  border-radius: 15px !important;
  font-size: 0.96rem !important;
  font-weight: 700 !important;
  padding: 0.72rem 1rem !important;
  box-shadow: 0 5px 14px rgba(17, 24, 39, 0.07) !important;
  transition: transform 180ms ease, box-shadow 180ms ease, background-color 180ms ease,
    border-color 180ms ease !important;
  animation: sg-nav-enter 480ms cubic-bezier(.2,.8,.2,1) both;
}}
.st-key-nav_data button:first-of-type,
.st-key-nav_data[data-testid="stPopover"] > button {{
  background: #FFF5DC !important; border: 1.5px solid #F3C75F !important; color: #6B4300 !important;
}}
.st-key-nav_geo button:first-of-type,
.st-key-nav_geo[data-testid="stPopover"] > button {{
  background: #E7F8FF !important; border: 1.5px solid #76D5EF !important; color: #07566E !important;
  animation-delay: 70ms;
}}
.st-key-nav_settings button:first-of-type,
.st-key-nav_settings[data-testid="stPopover"] > button {{
  background: #F1ECFF !important; border: 1.5px solid #BDA7FF !important; color: #4D2D9A !important;
  animation-delay: 140ms;
}}
.st-key-nav_data button:first-of-type:hover,
.st-key-nav_geo button:first-of-type:hover,
.st-key-nav_settings button:first-of-type:hover,
.st-key-nav_data[data-testid="stPopover"] > button:hover,
.st-key-nav_geo[data-testid="stPopover"] > button:hover,
.st-key-nav_settings[data-testid="stPopover"] > button:hover {{
  transform: translateY(-3px) scale(1.015);
  box-shadow: 0 11px 22px rgba(45, 56, 95, 0.15) !important;
}}
.st-key-nav_data button:first-of-type:focus-visible,
.st-key-nav_geo button:first-of-type:focus-visible,
.st-key-nav_settings button:first-of-type:focus-visible {{
  outline: 3px solid #6366F1 !important; outline-offset: 3px;
}}

/* Bright, roomier analysis section bar */
div[data-testid="stTabs"] [role="tablist"], div[data-baseweb="tab-list"] {{
  gap: 11px;
  border-bottom: 0 !important;
  margin-top: 1.15rem;
  margin-bottom: 1.25rem;
}}
div[data-testid="stTabs"] [role="tab"] {{
  min-height: 54px !important;
  border-radius: 15px !important;
  padding: 12px 20px !important;
  color: #334155 !important;
  background: #F3F6FB !important;
  border: 1.5px solid #E1E7F0 !important;
  box-shadow: 0 3px 10px rgba(27, 33, 73, 0.045);
  transition: transform 180ms ease, box-shadow 180ms ease, background 180ms ease !important;
}}
div[data-testid="stTabs"] [role="tab"] p {{
  font-weight: 600;
  font-size: 0.96rem;
  margin: 0;
  color: inherit !important;
}}
div[data-testid="stTabs"] [role="tab"]:nth-child(1) {{ background: #FFF5DC !important; border-color: #F3D28A !important; }}
div[data-testid="stTabs"] [role="tab"]:nth-child(2) {{ background: #EAF8FF !important; border-color: #A7DFF1 !important; }}
div[data-testid="stTabs"] [role="tab"]:nth-child(3) {{ background: #F1ECFF !important; border-color: #C9BAF6 !important; }}
div[data-testid="stTabs"] [role="tab"]:hover {{ transform: translateY(-2px); box-shadow: 0 8px 18px rgba(27, 33, 73, 0.11); }}
div[data-testid="stTabs"] [role="tab"][aria-selected="true"] {{
  background: linear-gradient(110deg, #4338CA, #7C3AED 58%, #C026D3) !important;
  color: #FFFFFF !important;
  border-color: #6D28D9 !important;
  box-shadow: 0 8px 22px rgba(109, 40, 217, 0.25);
  animation: sg-tab-arrive 320ms ease-out both;
}}
div[data-testid="stTabs"] [role="tab"][aria-selected="true"] p {{ color: #FFFFFF !important; }}
div[data-testid="stTabs"] [role="tab"]:focus-visible {{ outline: 3px solid #4338CA !important; outline-offset: 3px; }}
div[data-testid="stTabs"] .react-aria-SelectionIndicator,
div[data-baseweb="tab-highlight"],
div[data-baseweb="tab-border"] {{ display: none !important; }}
@media (max-width: 760px) {{
  div[data-testid="stTabs"] [role="tab"] {{ min-height: 50px !important; padding: 9px 12px !important; }}
  div[data-testid="stTabs"] [role="tab"] p {{ font-size: 0.86rem !important; }}
}}

@keyframes sg-nav-enter {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: translateY(0); }} }}
@keyframes sg-tab-arrive {{ from {{ opacity: .75; transform: translateY(3px) scale(.99); }} to {{ opacity: 1; transform: translateY(0) scale(1); }} }}
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation-duration: 0.01ms !important; animation-iteration-count: 1 !important; scroll-behavior: auto !important; transition-duration: 0.01ms !important; }}
}}

/* Buttons */
.stButton > button, .stDownloadButton > button {{
  border-radius: 10px;
  border: 1px solid {BORDER};
  font-weight: 600;
  color: {INK};
  background: #FFFFFF;
}}
.stButton > button[kind="primary"] {{
  background: {PURPLE};
  border: none;
  color: #FFFFFF;
}}

/* Header */
.sg-top-title {{
  display: flex; align-items: center; gap: 0.75rem;
}}
.sg-top-title h1 {{
  font-size: 1.75rem; font-weight: 800; color: {NAVY}; margin: 0; line-height: 1.15;
}}
.sg-top-title p {{
  margin: 2px 0 0 0; color: {MUTED}; font-size: 0.84rem;
}}
.sg-chip {{
  display: inline-flex; align-items: center; gap: .38rem;
  padding: .28rem .72rem; border-radius: 999px;
  border: 1px solid {BORDER}; background: #F9FAFB;
  font-size: .76rem; color: {NAVY}; font-weight: 500;
}}
.sg-dot {{ width: 7px; height: 7px; border-radius: 50%; display: inline-block; }}

/* Bordered crisp metric boxes (matching Strain / Onset / Origin / Symptoms / Cure) */
.sg-stat {{
  border: 1px solid {BORDER};
  border-radius: 12px;
  padding: 0.72rem 0.95rem;
  background: #FFFFFF;
  margin-bottom: 0.65rem;
}}
.sg-stat small {{
  display: block; color: {LIGHT_MUTED}; font-size: 0.74rem; font-weight: 500; margin-bottom: 0.2rem;
}}
.sg-stat .val {{
  color: {NAVY}; font-size: 1.02rem; font-weight: 700; line-height: 1.3;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}}

/* Big KPI figure + delta pill */
.sg-kpi-head {{
  display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.25rem;
}}
.sg-kpi-title {{ font-weight: 700; font-size: 0.96rem; color: {NAVY}; }}
.sg-kpi-sub {{ font-size: 0.76rem; color: {LIGHT_MUTED}; }}
.sg-kpi-num {{
  font-size: 2.05rem; font-weight: 800; color: {NAVY}; line-height: 1.1; letter-spacing: -0.02em;
}}
.sg-delta {{
  display: inline-flex; align-items: center; gap: 0.28rem; font-size: 0.8rem; font-weight: 700; margin-top: 0.25rem;
}}

/* Badges & notices */
.sg-badge {{
  display: inline-flex; align-items: center; gap: .3rem; padding: .22rem .62rem;
  border-radius: 999px; font-size: .75rem; font-weight: 700; white-space: nowrap;
}}
.sg-warn {{
  border-radius: 12px; padding: .65rem .95rem; background: #FFFBEB; border: 1px solid #FDE68A;
  color: #92400E; font-size: .86rem; margin: .35rem 0 .75rem 0;
}}
.sg-warn code {{ background: #FEF3C7; color: #92400E; border-radius: 6px; padding: .05rem .35rem; }}
.sg-note {{
  border-radius: 12px; padding: .7rem 1rem; background: #F9FAFB; border: 1px solid {BORDER};
  color: {MUTED}; font-size: .85rem; margin: .4rem 0 .8rem 0;
}}
.sg-empty {{
  border: 1px dashed #D1D5DB; border-radius: 18px; padding: 1.6rem 1.8rem;
  margin: 1rem 0; background: #FAFAFA;
}}

/* Biomarker alert cards */
.sg-mk {{
  display: flex; align-items: center; gap: .8rem; padding: .8rem .95rem; border-radius: 14px;
  background: #FFFFFF; border: 1px solid {BORDER}; margin-bottom: .6rem;
  transition: box-shadow .18s ease, transform .18s ease;
}}
.sg-mk:hover {{ box-shadow: 0 8px 22px rgba(27,33,73,0.06); transform: translateY(-1px); }}
.sg-mk .ic {{
  width: 40px; height: 40px; border-radius: 12px; display: flex; align-items: center;
  justify-content: center; font-size: 1.15rem; flex-shrink: 0;
}}
.sg-mk .body {{ flex: 1; min-width: 0; }}
.sg-mk .name {{ font-weight: 600; font-size: .94rem; color: {NAVY}; }}
.sg-mk .name span {{ font-weight: 400; font-size: .78rem; color: {MUTED}; margin-left: .25rem; }}
.sg-mk .desc {{ font-size: .76rem; color: {MUTED}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.sg-mk .val {{ font-size: .74rem; color: {MUTED}; margin-top: .12rem; }}
.sg-suite-head {{ display: flex; justify-content: space-between; align-items: center; margin: .9rem 0 .45rem 0; }}

/* Optimization recommendations */
.sg-big {{ text-align: center; font-size: 2.6rem; font-weight: 800; letter-spacing: -.02em; color: {NAVY}; }}
.sg-big-sub {{ text-align: center; color: {MUTED}; font-size: 0.86rem; margin-bottom: 0.4rem; }}
.sg-rec {{ display: flex; align-items: center; gap: .8rem; padding: .65rem .25rem; border-bottom: 1px solid #F3F4F6; }}
.sg-rec:last-child {{ border-bottom: none; }}
.sg-rec .ic {{
  width: 40px; height: 40px; border-radius: 12px; background: {PURPLE_SOFT}; display: flex;
  align-items: center; justify-content: center; font-size: 1.05rem; flex-shrink: 0;
}}
.sg-rec .t {{ font-weight: 600; color: {NAVY}; }}
.sg-rec .t em {{ color: {PURPLE}; font-style: normal; font-size: .74rem; margin-left: .35rem; }}
.sg-rec .s {{ color: {MUTED}; font-size: .78rem; }}
.sg-rec .r {{ margin-left: auto; font-weight: 700; color: {GREEN_DARK}; white-space: nowrap; }}

/* Clinical report */
.sg-report {{ border: 1px solid {BORDER}; border-radius: 16px; padding: 1.35rem 1.5rem; background: #FFFFFF; color: {INK}; }}
.sg-report h3 {{ margin: 0; font-size: 1.2rem; color: {NAVY}; }}
.sg-report .meta {{
  display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: .35rem 1.2rem; font-size: .84rem; margin: .8rem 0 1rem 0; padding: .8rem 0;
  border-top: 2px solid {NAVY}; border-bottom: 1px solid {BORDER};
}}
.sg-report table {{ width: 100%; border-collapse: collapse; font-size: .85rem; }}
.sg-report th {{ text-align: left; color: {MUTED}; font-weight: 600; border-bottom: 1px solid {BORDER}; padding: .45rem .3rem; }}
.sg-report td {{ padding: .42rem .3rem; border-bottom: 1px solid #F3F4F6; }}
.sg-report .sig {{ margin-top: 1rem; font-size: .76rem; color: {MUTED}; font-family: ui-monospace, Menlo, monospace; }}

@media print {{
  header, div[data-baseweb="tab-list"] {{ display: none !important; }}
}}
</style>"""
st.markdown(CSS, unsafe_allow_html=True)

PLOTLY_CONFIG = {"displayModeBar": False}


def esc(x) -> str:
    return html.escape(str(x))


def badge(text: str, key: str) -> str:
    dot = "●" if key != "neutral" else "○"
    return (
        f"<span class='sg-badge' style='background:{STATUS_BG[key]};color:{STATUS[key]}'>"
        f"{dot} {esc(text)}</span>"
    )


def band_color(score: float) -> str:
    return STATUS["safe"] if score < 35 else STATUS["caution"] if score < 65 else STATUS["risk"]


def base_layout(fig: go.Figure, height: int = 240, **kw) -> go.Figure:
    kw.setdefault("margin", dict(l=6, r=6, t=12, b=6))
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=INK, size=11),
        hoverlabel=dict(bgcolor=NAVY, bordercolor=NAVY, font=dict(color="#FFFFFF", family="Inter")),
        **kw,
    )
    return fig


_CARD_N = [0]


def card():
    _CARD_N[0] += 1
    return st.container(border=True, key=f"sgcard_{_CARD_N[0]}")


def cell_sphere_svg(risk_score: float, risk_label: str) -> str:
    """3D-shaded glowing stem-cell / organoid sphere inspired by the reference focal graphic."""
    if risk_score < 35:
        c_hi, c_mid, c_deep, glow = "#A78BFA", "#6366F1", "#312E81", "rgba(99, 102, 241, 0.28)"
        accent = "#10B981"
    elif risk_score < 65:
        c_hi, c_mid, c_deep, glow = "#C084FC", "#7C3AED", "#4C1D95", "rgba(124, 58, 237, 0.30)"
        accent = "#F59E0B"
    else:
        c_hi, c_mid, c_deep, glow = "#E879F9", "#7C3AED", "#3B0764", "rgba(225, 29, 72, 0.28)"
        accent = "#E11D48"

    buds = []
    angles = [0, 28, 56, 86, 118, 146, 174, 206, 234, 265, 296, 328]
    for idx, deg in enumerate(angles):
        rad = np.deg2rad(deg)
        r1 = 56
        r2 = 79 if idx % 2 == 0 else 73
        x1, y1 = 110 + r1 * np.cos(rad), 106 + r1 * np.sin(rad)
        x2, y2 = 110 + r2 * np.cos(rad), 106 + r2 * np.sin(rad)
        buds.append(
            f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' "
            f"stroke='url(#stemStem)' stroke-width='5.5' stroke-linecap='round'/>"
            f"<circle cx='{x2:.1f}' cy='{y2:.1f}' r='{6.5 if idx % 2 == 0 else 5}' fill='url(#budGrad)'/>"
        )
    buds_svg = "".join(buds)
    return f"""<div style="display:flex;flex-direction:column;align-items:center;justify-content:center;padding:0.4rem 0">
<svg viewBox="0 0 220 220" width="215" height="215" xmlns="http://www.w3.org/2000/svg"
     style="filter:drop-shadow(0 20px 28px {glow})">
  <defs>
    <radialGradient id="sphereGrad" cx="34%" cy="30%" r="68%">
      <stop offset="0%" stop-color="{c_hi}"/>
      <stop offset="48%" stop-color="{c_mid}"/>
      <stop offset="100%" stop-color="{c_deep}"/>
    </radialGradient>
    <radialGradient id="budGrad" cx="35%" cy="30%" r="70%">
      <stop offset="0%" stop-color="#DDD6FE"/>
      <stop offset="55%" stop-color="{c_mid}"/>
      <stop offset="100%" stop-color="{c_deep}"/>
    </radialGradient>
    <linearGradient id="stemStem" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{c_mid}"/>
      <stop offset="100%" stop-color="{c_deep}"/>
    </linearGradient>
    <radialGradient id="coreGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.45"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </radialGradient>
  </defs>
  {buds_svg}
  <circle cx="110" cy="106" r="59" fill="url(#sphereGrad)"/>
  <ellipse cx="90" cy="84" rx="26" ry="18" fill="url(#coreGlow)" transform="rotate(-24 90 84)"/>
  <circle cx="88" cy="112" r="5.5" fill="#FDE68A" fill-opacity="0.9"/>
  <circle cx="128" cy="92" r="4.5" fill="#E9D5FF" fill-opacity="0.9"/>
  <circle cx="118" cy="130" r="5" fill="#C4B5FD" fill-opacity="0.85"/>
  <circle cx="105" cy="78" r="3.5" fill="#FFFFFF" fill-opacity="0.85"/>
  <circle cx="136" cy="122" r="3.8" fill="{accent}" fill-opacity="0.9"/>
</svg>
<div style="margin-top:-6px">{badge(risk_label, BAND_KEY[risk_label])}</div>
</div>"""


# --------------------------------------------------------------------------- #
# Session state & callbacks
# --------------------------------------------------------------------------- #
CT_KEYS = list(P.CELL_TYPES)
ASSAY_KEYS = list(P.ASSAYS)

DEFAULTS = {
    "cell_type": "pluripotent",
    "assay": "bulk",
    "csv_bytes": None,
    "source": None,
    "data_kind": None,
    "geo": None,
    "geo_error": None,
    "geo_input": "GSE75748",
    "upload_v": 0,
    "fetch_now": False,
    "passage": 20,
    "z_thr": 1.0,
    "runtime_choice": P.RUNTIME_MOCK,
    "model_path_input": "stemgerm_model.pkl",
}
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)


def set_data(csv_bytes: bytes | None, source: str | None, kind: str | None, geo: dict | None = None) -> None:
    st.session_state.csv_bytes = csv_bytes
    st.session_state.source = source
    st.session_state.data_kind = kind
    st.session_state.geo = geo
    st.session_state.geo_error = None


def load_preset(cell_type: str) -> None:
    st.session_state.cell_type = cell_type
    data, label = P.demo_csv_bytes(cell_type, st.session_state.assay)
    set_data(data, label, st.session_state.assay)


if st.session_state.csv_bytes is None and st.session_state.source is None:
    load_preset("pluripotent")


def select_cell_type(ct: str) -> None:
    st.session_state.cell_type = ct
    if (st.session_state.source or "").startswith("Demo"):
        load_preset(ct)


def select_assay(assay_key: str) -> None:
    st.session_state.assay = assay_key
    if (st.session_state.source or "").startswith("Demo"):
        load_preset(st.session_state.cell_type)


def on_upload() -> None:
    f = st.session_state.get(f"uploader_{st.session_state.upload_v}")
    if f is not None:
        set_data(f.getvalue(), f.name, st.session_state.assay)


def pick_accession() -> None:
    if st.session_state.get("geo_pill"):
        st.session_state.geo_input = st.session_state.geo_pill


def request_fetch(accession: str | None = None) -> None:
    if accession:
        st.session_state.geo_input = accession
    st.session_state.fetch_now = True


def run_fetch() -> None:
    acc = (st.session_state.geo_input or "").strip().upper()
    assay = "sc" if st.session_state.assay == "sc" else "bulk"
    bar = st.progress(0.0, text=f"Contacting NCBI GEO for {acc}")
    try:
        ds = P.fetch_ncbi_accession_data(
            acc, assay=assay, progress=lambda f, m: bar.progress(min(max(f, 0.0), 1.0), text=m)
        )
    except P.GeoFetchError as exc:
        bar.empty()
        st.session_state.geo_error = str(exc)
        return
    bar.empty()
    geo = {
        "accession": ds.accession,
        "title": ds.title,
        "summary": ds.summary,
        "url": ds.url,
        "kind": ds.kind,
        "files": ds.files,
        "note": ds.note,
        "sc_stats": None if ds.sc_stats is None else ds.sc_stats.to_json(),
    }
    set_data(ds.to_csv_bytes(), f"NCBI GEO {ds.accession}", "geo", geo)
    if st.session_state.assay == "imaging":
        st.session_state.assay = "bulk"
    st.rerun()


def clear_data() -> None:
    set_data(None, "__cleared__", None)
    st.session_state.upload_v += 1


@st.cache_resource(show_spinner=False)
def get_model_path(path: str, mtime: float):
    return P.load_trained_model(path)


@st.cache_data(show_spinner=False)
def run_analysis(
    csv_bytes: bytes,
    assay: str,
    cell_type: str,
    model_key: tuple | None,
    uploaded_model_bytes: bytes | None,
    uploaded_model_name: str | None,
):
    model = None
    if uploaded_model_bytes is not None and uploaded_model_name:
        buf = io.BytesIO(uploaded_model_bytes)
        buf.name = uploaded_model_name
        model = P.load_trained_model(buf)
    elif model_key:
        model = get_model_path(*model_key)
    return P.analyse_csv(csv_bytes, assay, cell_type, model)


# --------------------------------------------------------------------------- #
# Top Header Bar (replaces left sidebar cleanly)
# --------------------------------------------------------------------------- #
model_key = None
uploaded_model_bytes = None
uploaded_model_name = None

h_left, h_right = st.columns([1, 2], vertical_alignment="center")
with h_left:
    st.markdown(
        f"<div class='sg-top-title'>{LOGO_SVG}"
        "<div><h1>Stemgerm</h1>"
        "<p>AI Safety &amp; Quality Control Workspace · Stem Cell &amp; IVG Therapies</p></div></div>",
        unsafe_allow_html=True,
    )

with h_right:
    b1, b2, b3 = st.columns(3, gap="small")
    with b1, st.popover("📁 Data", width="stretch", key="nav_data"):
        st.file_uploader(
            "Upload CSV / TSV / TXT / GZ",
            type=["csv", "tsv", "txt", "gz"],
            key=f"uploader_{st.session_state.upload_v}",
            on_change=on_upload,
            help="RNA-seq expression matrix or live-cell tracking CSV.",
        )
        p1, p2 = st.columns(2)
        p1.button("🌱 Normal SC", width="stretch", on_click=load_preset, args=("pluripotent",))
        p2.button("⚠️ Cancer SC", width="stretch", on_click=load_preset, args=("csc",))
        if st.session_state.cell_type not in ("pluripotent", "csc"):
            st.button(
                f"Load {P.CELL_TYPES[st.session_state.cell_type]['short']} demo",
                width="stretch",
                on_click=load_preset,
                args=(st.session_state.cell_type,),
                key="preset_current",
            )
        st.download_button(
            "⬇ Sample template (.csv)",
            P.template_csv(st.session_state.assay),
            file_name=f"stemgerm_template_{st.session_state.assay}.csv",
            mime="text/csv",
            width="stretch",
        )
        if st.session_state.csv_bytes:
            st.button("Clear loaded data", width="stretch", on_click=clear_data)

    with b2, st.popover("🌐 GEO", width="stretch", key="nav_geo"):
        st.text_input("GEO accession", key="geo_input", placeholder="GSE75748")
        if hasattr(st, "pills"):
            st.pills(
                "Suggested series",
                options=list(P.GEO_SUGGESTED),
                key="geo_pill",
                on_change=pick_accession,
                help="\n\n".join(f"**{k}**: {v}" for k, v in P.GEO_SUGGESTED.items()),
            )
        st.button("Fetch Accession Data", type="primary", width="stretch", on_click=request_fetch, key="fetch_btn")
        st.caption("Cached locally after first download.")

    with b3, st.popover("⚙️ Settings", width="stretch", key="nav_settings"):
        st.slider("Current passage number", 1, 80, key="passage")
        st.slider("High/Low call threshold (|z|)", 0.5, 3.0, step=0.1, key="z_thr")
        st.radio("Scoring engine", [P.RUNTIME_MOCK, P.RUNTIME_TRAINED], key="runtime_choice")
        if st.session_state.runtime_choice == P.RUNTIME_TRAINED:
            mfile = st.file_uploader("Upload .pkl / .joblib / .json", type=["pkl", "pickle", "joblib", "json"])
            if mfile is not None:
                uploaded_model_bytes = mfile.getvalue()
                uploaded_model_name = mfile.name
                st.success(f"Loaded {mfile.name}")
            else:
                st.text_input("Or local model file path", key="model_path_input")
                mp = st.session_state.model_path_input
                if os.path.isfile(mp) and get_model_path(mp, os.path.getmtime(mp)) is not None:
                    model_key = (mp, os.path.getmtime(mp))
                    st.success(f"Loaded {os.path.basename(mp)}")
                else:
                    st.warning("No usable model file found; using mock engine.")

if st.session_state.fetch_now:
    st.session_state.fetch_now = False
    run_fetch()
if st.session_state.geo_error:
    st.error(st.session_state.geo_error)

passage = int(st.session_state.passage)
z_thr = float(st.session_state.z_thr)
cell_type = st.session_state.cell_type
assay = st.session_state.assay

# --------------------------------------------------------------------------- #
# Top 7 Pastel Tile Cards (Cell Lines + Assay Types)
# --------------------------------------------------------------------------- #
TILE_SPECS = [
    ("ct", "pluripotent", "🧬", "hESC / iPSC", "Pluripotent"),
    ("ct", "msc", "🦴", "MSC", "Stromal"),
    ("ct", "csc", "⚠️", "CSCs", "Tumor Risk"),
    ("ct", "pgclc", "🧫", "PGCLCs", "IVG Precursor"),
    ("assay", "bulk", "📊", "Bulk RNA-seq", "Expression"),
    ("assay", "sc", "🔬", "scRNA-seq", "Pseudobulk"),
    ("assay", "imaging", "🎥", "Live Tracking", "Morphology"),
]

tile_cols = st.columns(7, gap="small")
for col, (kind, key, icon, title, sub) in zip(tile_cols, TILE_SPECS):
    is_active = (cell_type == key) if kind == "ct" else (assay == key)
    wrap_cls = f"tile_{key}" + (f" tile_active_{key}" if is_active else "")
    with col, st.container(key=wrap_cls):
        st.button(
            f"{icon}\n\n**{title}**\n{sub}",
            key=f"btn_{kind}_{key}",
            width="stretch",
            on_click=select_cell_type if kind == "ct" else select_assay,
            args=(key,),
        )

cell_line_label = P.CELL_TYPES[cell_type]["short"]
assay_label = P.ASSAYS[assay]["short"]

# --------------------------------------------------------------------------- #
# Empty state
# --------------------------------------------------------------------------- #
if not st.session_state.csv_bytes:
    st.markdown(
        """<div class="sg-empty"><h3>Load data to start the safety check</h3>
        <p>Use <b>📁 Data &amp; Presets</b> or <b>🌐 NCBI GEO</b> in the top bar, or launch a preset below.</p></div>""",
        unsafe_allow_html=True,
    )
    e1, e2, e3, _ = st.columns([1, 1, 1, 1])
    e1.button("🌱 Load normal iPSC/hESC", on_click=load_preset, args=("pluripotent",), key="e_norm", type="primary", width="stretch")
    e2.button("⚠️ Load cancer stem cell", on_click=load_preset, args=("csc",), key="e_csc", width="stretch")
    e3.button("🌐 Fetch GSE75748", on_click=request_fetch, args=("GSE75748",), key="e_geo", width="stretch")
    st.stop()

# --------------------------------------------------------------------------- #
# Analysis & guards
# --------------------------------------------------------------------------- #
data_kind = st.session_state.data_kind
geo = st.session_state.geo
score_assay = "bulk" if data_kind == "geo" else data_kind

if data_kind == "geo" and assay == "imaging":
    st.markdown(
        "<div class='sg-note'>🎥 This GEO series is RNA-seq data. Select <b>Bulk RNA-seq</b> or "
        "<b>scRNA-seq</b> in the top cards, or upload a live-cell tracking CSV under <b>📁 Data &amp; Presets</b>.</div>",
        unsafe_allow_html=True,
    )
    st.stop()
if data_kind != "geo" and (data_kind == "imaging") != (assay == "imaging"):
    st.markdown(
        f"<div class='sg-note'>The loaded dataset is <b>{esc(P.ASSAYS[data_kind]['short'])}</b>. "
        f"Click that assay tile above or upload a <b>{esc(assay_label)}</b> CSV.</div>",
        unsafe_allow_html=True,
    )
    st.stop()
if data_kind in ("bulk", "sc") and assay in ("bulk", "sc"):
    score_assay = assay

try:
    out = run_analysis(st.session_state.csv_bytes, score_assay, cell_type, model_key, uploaded_model_bytes, uploaded_model_name)
except Exception as exc:
    st.error(f"Could not analyse this file: {exc}")
    st.stop()

results: list[P.SampleResult] = out["results"]
is_img = score_assay == "imaging"
report_assay = "sc" if geo and geo["kind"] == "sc" else score_assay
signature = P.data_signature(st.session_state.csv_bytes)
n_items = len(results)
names = [r.sample for r in results]
rank_df = P.prioritise(results)

# Active sample selector + compact source chips
sel_col, chip_col = st.columns([1.4, 2.2], vertical_alignment="center")
with sel_col:
    default_idx = int(np.argmax([r.risk_score for r in results]))
    sample = st.selectbox(
        "Active sample / track",
        names,
        index=default_idx,
        label_visibility="collapsed",
    ) if len(names) > 1 else names[0]

res = next(r for r in results if r.sample == sample)
decision = rank_df.set_index("sample").loc[res.sample, "decision"]
rank_no = int(rank_df.set_index("sample").loc[res.sample, "rank"])
gm = res.gene_metrics.set_index("gene")
z_series = out["z"][res.sample]

core_list = P.IMAGING_KEYS if is_img else P.core_genes_for(cell_type)
missing = out["missing"]
present_count = len(core_list) - len(missing)
coverage = present_count / max(len(core_list), 1)
confidence = "High" if coverage >= 0.9 else "Moderate" if coverage >= 0.6 else "Low"

with chip_col:
    src_color = GREEN if data_kind == "geo" or not str(st.session_state.source).startswith("Demo") else "#D97706"
    st.markdown(
        f"""<div style="display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end;align-items:center">
          <span class="sg-chip"><span class="sg-dot" style="background:{src_color}"></span>{esc(st.session_state.source)}</span>
          <span class="sg-chip"><span class="sg-dot" style="background:{INDIGO}"></span>{esc(res.runtime.split(' (')[0])}</span>
          <span class="sg-chip">MD5 <code>{signature[:8]}</code></span>
        </div>""",
        unsafe_allow_html=True,
    )

if out.get("model_note"):
    st.warning(out["model_note"])
if missing:
    chips = " ".join(
        f"<code>{esc(P.IMAGING_FEATURES[m][0] if is_img else (P.GENE_INFO[m][0] if P.GENE_INFO[m][0] != m else m))}</code>"
        for m in missing
    )
    st.markdown(
        f"<div class='sg-warn'>⚠️ <b>Missing {'features' if is_img else 'markers'} ({len(missing)})</b> — {chips} "
        f"({present_count}/{len(core_list)} detected · confidence: <b>{confidence}</b>).</div>",
        unsafe_allow_html=True,
    )

prolif, tumor = float(res.proliferation_score), float(res.risk_score)
band = res.risk_label
tp53_z = float(z_series.get("TP53", np.nan)) if not is_img else float(-z_series.get("intensity_cv", 0.0))
age = P.estimate_culture_age(passage, prolif, tumor, tp53_z)
longevity = P.longevity_potential(prolif, tumor, coverage)

# Identify top key biomarker drivers for the summary box
z_valid = z_series.reindex(core_list).dropna()
top_drivers = z_valid.reindex(z_valid.abs().sort_values(ascending=False).index).head(3)
if top_drivers.empty or float(top_drivers.abs().max()) < z_thr:
    driver_summary = "Balanced (within ±1 SD)"
else:
    parts = []
    for k, v in top_drivers.items():
        if abs(v) >= z_thr:
            lbl = P.IMAGING_FEATURES[k][0] if is_img else P.GENE_INFO[k][0]
            parts.append(f"{lbl} {'▲' if v > 0 else '▼'}")
    driver_summary = ", ".join(parts) if parts else "Within baseline"


# --------------------------------------------------------------------------- #
# Chart builders (matching the airy reference visual style)
# --------------------------------------------------------------------------- #
def risk_spline_chart() -> go.Figure:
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
        fillcolor="rgba(225, 29, 72, 0.08)",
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


def longevity_bar_chart() -> go.Figure:
    """Soft lavender vertical bars with vibrant purple highlight on the active sample."""
    if n_items >= 2:
        x_vals = [r.sample[:12] for r in results]
        y_vals = [P.longevity_potential(r.proliferation_score, r.risk_score, coverage) for r in results]
        colors = [PURPLE if r.sample == sample else "#F3F0FF" for r in results]
    else:
        x_vals = ["Safety", "Prolif Fit", "Coverage", "Pathway", "Overall"]
        prolif_fit = (1.0 - min(abs(prolif - 55.0) / 55.0, 1.0)) * 100.0
        pw_bal = float(np.clip(100.0 - np.mean([abs(v - 50.0) for v in res.pathways.values()]) * 1.5, 0, 100))
        y_vals = [100.0 - tumor, prolif_fit, coverage * 100.0, pw_bal, longevity]
        colors = ["#F3F0FF", "#F3F0FF", "#F3F0FF", "#F3F0FF", PURPLE]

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


def trajectory_line_chart() -> go.Figure:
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
        line=dict(color=INDIGO, width=2),
        marker=dict(size=5, color=INDIGO),
        fill="tozeroy",
        fillcolor="rgba(99, 102, 241, 0.08)",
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


# --------------------------------------------------------------------------- #
# Hero Overview Section (matches reference screenshot structure)
# --------------------------------------------------------------------------- #
m_left, m_mid, m_right = st.columns([1.05, 0.9, 1.95], gap="medium")

with m_left:
    st.markdown(cell_sphere_svg(tumor, band), unsafe_allow_html=True)

with m_mid:
    delta_p = age["delta"]
    delta_txt = f"{'+' if delta_p > 0 else '−' if delta_p < 0 else '±'}{abs(delta_p):.1f}p"
    st.markdown(
        f"""<div class="sg-stat"><small>Active Sample</small><div class="val" title="{esc(sample)}">{esc(sample)}</div></div>
        <div class="sg-stat"><small>Molecular Culture Age</small><div class="val">P{age['molecular_passage']:.1f} <span style="font-size:.78rem;color:{MUTED};font-weight:500">(Actual P{age['passage']:.0f} · {delta_txt})</span></div></div>
        <div class="sg-stat"><small>Transplant Decision</small><div class="val">{esc(decision)} <span style="font-size:.78rem;color:{MUTED};font-weight:500">· Rank {rank_no}/{n_items}</span></div></div>""",
        unsafe_allow_html=True,
    )

with m_right:
    r_top1, r_top2 = st.columns(2, gap="small")
    with r_top1:
        st.markdown(
            f"<div class='sg-stat'><small>Key Drivers (|z| ≥ {z_thr:.1f})</small>"
            f"<div class='val' title='{esc(driver_summary)}'>{esc(driver_summary)}</div></div>",
            unsafe_allow_html=True,
        )
    with r_top2:
        st.markdown(
            f"<div class='sg-stat'><small>Reference &amp; Confidence</small>"
            f"<div class='val'>{esc(cell_line_label)} · {confidence} ({coverage * 100:.0f}%)</div></div>",
            unsafe_allow_html=True,
        )

    with card():
        risk_diff = tumor - 35.0
        risk_delta_color = ROSE if risk_diff > 0 else GREEN_DARK
        risk_arrow = "▲" if risk_diff > 0 else "▼"
        risk_delta_lbl = f"{risk_arrow} {abs(risk_diff):.1f}% {'above' if risk_diff > 0 else 'below'} 35% limit"
        k_l, k_r = st.columns([1, 1.85], vertical_alignment="center")
        with k_l:
            st.markdown(
                f"""<div class="sg-kpi-title">Tumorigenicity Risk</div>
                <div class="sg-kpi-sub" style="margin-bottom:.6rem">{esc(band)}</div>
                <div class="sg-kpi-num">{tumor:.1f}%</div>
                <div class="sg-delta" style="color:{risk_delta_color}">{esc(risk_delta_lbl)}</div>""",
                unsafe_allow_html=True,
            )
        with k_r:
            st.plotly_chart(risk_spline_chart(), width="stretch", config=PLOTLY_CONFIG, key="hero_risk_spline")

# Bottom KPI row (Recovery-style purple bars + Cases-style indigo line)
b_left, b_right = st.columns([1, 1.15], gap="medium")
with b_left, card():
    st.markdown(
        f"<div class='sg-kpi-head'><span class='sg-kpi-title'>Longevity Potential</span>"
        f"<span class='sg-kpi-sub'>Safe expansion capacity</span></div>",
        unsafe_allow_html=True,
    )
    bl1, bl2 = st.columns([0.9, 1.8], vertical_alignment="center")
    with bl1:
        lg_diff = longevity - 70.0
        lg_col = GREEN_DARK if lg_diff >= 0 else "#D97706"
        lg_arr = "▲" if lg_diff >= 0 else "▼"
        st.markdown(
            f"""<div class="sg-kpi-num">{longevity:.1f}%</div>
            <div class="sg-delta" style="color:{lg_col}">{lg_arr} {abs(lg_diff):.0f}% vs 70% target</div>""",
            unsafe_allow_html=True,
        )
    with bl2:
        st.plotly_chart(longevity_bar_chart(), width="stretch", config=PLOTLY_CONFIG, key="hero_longevity_bars")

with b_right, card():
    st.markdown(
        f"<div class='sg-kpi-head'><span class='sg-kpi-title'>Proliferation &amp; {'Feature' if is_img else 'Marker'} Profile</span>"
        f"<span class='sg-kpi-sub'>Growth {prolif:.1f}% · {esc(assay_label)}</span></div>",
        unsafe_allow_html=True,
    )
    st.plotly_chart(trajectory_line_chart(), width="stretch", config=PLOTLY_CONFIG, key="hero_traj_line")


# --------------------------------------------------------------------------- #
# Scientific Drill-Down Tabs (Ranking · Biomarkers · Optimization & Report)
# --------------------------------------------------------------------------- #
tab_rank, tab_bio, tab_opt = st.tabs([
    "📋  Candidates & Comparison",
    "🧬  Biomarkers & Pathways",
    "📈  Optimization & Report",
])

with tab_rank:
    rc1, rc2 = st.columns([1.1, 1], gap="medium")
    with rc1, card():
        st.markdown("**Candidate Cell-Track Ranking** (lowest risk first)")
        ranking_rows = []
        for _, rrow in rank_df.iterrows():
            rr = next(r for r in results if r.sample == rrow["sample"])
            lg = P.longevity_potential(rr.proliferation_score, rr.risk_score, coverage)
            ranking_rows.append({
                "rank": int(rrow["rank"]),
                "sample": rr.sample,
                "decision": rrow["decision"],
                "tumorigenicity_score": rr.risk_score,
                "proliferation_score": rr.proliferation_score,
                "longevity_potential": round(lg, 1),
                "risk_band": rr.risk_label,
            })
        st.dataframe(
            pd.DataFrame(ranking_rows),
            width="stretch",
            hide_index=True,
            column_config={
                "rank": st.column_config.NumberColumn("Rank", width="small"),
                "sample": "Sample / track",
                "decision": "Decision",
                "tumorigenicity_score": st.column_config.ProgressColumn("Tumorigenicity", min_value=0, max_value=100, format="%.1f%%"),
                "proliferation_score": st.column_config.ProgressColumn("Proliferation", min_value=0, max_value=100, format="%.1f%%"),
                "longevity_potential": st.column_config.ProgressColumn("Longevity", min_value=0, max_value=100, format="%.1f%%"),
                "risk_band": "Band",
            },
        )

    with rc2, card():
        st.markdown("**Proliferation vs Tumorigenicity Matrix**")
        frame = P.results_to_frame(results)
        fig_comp = go.Figure()
        fig_comp.add_trace(go.Bar(
            x=frame["sample"], y=frame["proliferation_score"], name="Proliferation",
            marker=dict(color=INDIGO, cornerradius=4),
        ))
        fig_comp.add_trace(go.Bar(
            x=frame["sample"], y=frame["risk_score"], name="Tumorigenicity",
            marker=dict(color=[band_color(v) for v in frame["risk_score"]], cornerradius=4),
        ))
        for y in (35, 65):
            fig_comp.add_hline(y=y, line=dict(color="#9CA3AF", dash="dot", width=1))
        fig_comp.update_yaxes(range=[0, 100], title="Score (%)", gridcolor="#F3F4F6")
        fig_comp.update_xaxes(showgrid=False, tickangle=-25 if n_items > 5 else 0)
        st.plotly_chart(
            base_layout(fig_comp, height=300, barmode="group", bargap=0.28,
                        legend=dict(orientation="h", y=1.08, x=0)),
            width="stretch",
            config=PLOTLY_CONFIG,
        )

    sc_stats = pd.read_json(io.StringIO(geo["sc_stats"])) if geo and geo.get("sc_stats") else None
    if out["sc"] is not None or sc_stats is not None:
        with card():
            st.markdown("**Single-Cell Pseudobulk Metrics**")
            if out["sc"] is not None:
                sc = out["sc"]
                m1, m2, m3 = st.columns(3)
                m1.metric("Cells pooled", f"{sc.n_cells:,}")
                m2.metric("Cycling cells", f"{sc.cycling_fraction:.1f}%")
                m3.metric("Median UMIs / cell", f"{sc.median_umis:,.0f}")
                pct = sc.pct_expressing.reindex([g for g in core_list if g in sc.pct_expressing.index])
                st.caption(sc.note)
            else:
                srow = sc_stats.loc[res.sample] if res.sample in sc_stats.index else sc_stats.iloc[0]
                m1, m2 = st.columns(2)
                m1.metric(f"Cells in {res.sample[:24]}", f"{int(srow['n_cells']):,}")
                m2.metric("Cycling cells", f"{srow['cycling_pct']:.1f}%" if pd.notna(srow.get("cycling_pct")) else "n/a")
                pct_cols = [f"pct_{g}" for g in core_list if f"pct_{g}" in srow.index]
                pct = srow[pct_cols].rename(lambda c: c.removeprefix("pct_")).astype(float)
            fig_sc = go.Figure(go.Bar(
                x=[P.GENE_INFO[g][0] for g in pct.index], y=pct.values,
                marker=dict(color=PURPLE, cornerradius=4),
            ))
            fig_sc.update_yaxes(range=[0, 100], title="% of cells expressing", gridcolor="#F3F4F6")
            st.plotly_chart(base_layout(fig_sc, height=250), width="stretch", config=PLOTLY_CONFIG)

with tab_bio:
    if is_img:
        suites: dict[str, list[str]] = {}
        for k in P.IMAGING_KEYS:
            suites.setdefault(P.IMAGING_FEATURES[k][2], []).append(k)
        suite_icons = {"Morphology": "🔬", "Kinetics": "⏱️", "Motility": "🏃"}
    else:
        suites = P.marker_groups_for(cell_type)
        suite_icons = {
            "Pluripotency": "🧬",
            "Proliferation": "⏱️",
            "Oncogenes & suppressors": "🛡️",
            "Wnt & Notch signalling": "🌀",
            "Germline identity": "🧫",
        }

    suite_names = list(suites)
    for i in range(0, len(suite_names), 2):
        cols = st.columns(2, gap="medium")
        for col, sname in zip(cols, suite_names[i : i + 2]):
            keys = suites[sname]
            icon = suite_icons.get(sname, "🧬")
            cards_html = [
                f"<div class='sg-suite-head'><b>{icon} {esc(sname)}</b>"
                f"<span style='color:{MUTED};font-size:.8rem'>vs {esc(cell_line_label)} baseline</span></div>"
            ]
            for k in keys:
                row_m = gm.loc[k]
                is_missing = row_m["status"] == "Missing"
                zval = np.nan if is_missing else float(row_m["z_score"])
                status = P.marker_status(zval, z_thr)
                level = P.marker_alert_level(k, status, cell_type, score_assay)
                val = row_m["log2_expression"]
                if is_img:
                    title = esc(P.IMAGING_FEATURES[k][0])
                    sub_sym = ""
                    desc = P.IMAGING_FEATURES[k][4]
                    vtxt = "Not detected — baseline imputed" if is_missing else f"{val:.3g} {P.IMAGING_FEATURES[k][1]} · z {zval:+.2f}"
                else:
                    alias, _, desc = P.GENE_INFO[k]
                    title = esc(alias)
                    sub_sym = f"<span>({esc(k)})</span>" if alias != k else ""
                    vtxt = "Not detected — baseline imputed" if is_missing else f"log2 {val:.2f} · z {zval:+.2f}"
                arrow = {"High": "▲ High", "Low": "▼ Low", "Normal": "Normal", "Missing": "Missing"}[status]
                cards_html.append(
                    f"""<div class="sg-mk">
                      <div class="ic" style="background:{STATUS_BG[level]};color:{STATUS[level]}">{icon}</div>
                      <div class="body">
                        <div class="name">{title}{sub_sym}</div>
                        <div class="desc">{esc(desc)}</div>
                        <div class="val">{esc(vtxt)}</div>
                      </div>
                      {badge(arrow, level)}
                    </div>"""
                )
            col.markdown("".join(cards_html), unsafe_allow_html=True)

    v1, v2 = st.columns([1.2, 1], gap="medium")
    with v1, card():
        st.markdown(f"**{'Features vs Baseline' if is_img else 'Expression Spectrum vs Control'}**")
        d = res.gene_metrics.copy()
        if is_img:
            d["label"] = [P.IMAGING_FEATURES[k][0] for k in d["gene"]]
            d = d.iloc[::-1]
            cols_bar = [GREEN if abs(z) < 1 else "#D97706" if abs(z) < 2 else ROSE for z in d["z_score"]]
            fig_ex = go.Figure(go.Bar(x=d["z_score"], y=d["label"], orientation="h", marker=dict(color=cols_bar, cornerradius=4)))
            fig_ex.add_vline(x=0, line_color=NAVY, line_width=1.4)
            fig_ex.update_xaxes(title="z-score", range=[-4.3, 4.3], gridcolor="#F3F4F6")
            st.plotly_chart(base_layout(fig_ex, height=360), width="stretch", config=PLOTLY_CONFIG)
        else:
            if st.toggle("Core markers only", value=True):
                d = d[d["gene"].isin(core_list)]
            d = d[d["status"] != "Missing"]
            d["label"] = [f"{P.GENE_INFO[g][0]} ({g})" if P.GENE_INFO[g][0] != g else g for g in d["gene"]]
            d = d.iloc[::-1]
            base_tbl = P.baseline_for(cell_type)
            sds = [base_tbl[g][1] for g in d["gene"]]
            fig_ex = go.Figure()
            fig_ex.add_trace(go.Bar(
                y=d["label"], x=d["log2_expression"], orientation="h", name=sample[:24],
                marker=dict(color=INDIGO, cornerradius=4),
            ))
            fig_ex.add_trace(go.Scatter(
                y=d["label"], x=d["baseline_median"], mode="markers", name=f"Control ({cell_line_label})",
                marker=dict(symbol="line-ns-open", size=16, color=NAVY, line=dict(width=3)),
                error_x=dict(type="data", array=sds, color="#9CA3AF", thickness=1.5, width=0),
            ))
            fig_ex.update_xaxes(title="log2(CPM/TPM + 1)", gridcolor="#F3F4F6")
            st.plotly_chart(
                base_layout(fig_ex, height=max(370, 25 * len(d) + 60), bargap=0.35, legend=dict(orientation="h", y=1.06, x=0)),
                width="stretch",
                config=PLOTLY_CONFIG,
            )

    with v2, card():
        st.markdown("**360° Pathway Radar** (50 = control)")
        others = [n for n in names if n != res.sample]
        overlay = st.multiselect("Overlay samples", others, default=others[:1], max_selections=3) if others else []
        cats = list(res.pathways)
        fig_rad = go.Figure()
        fig_rad.add_trace(go.Scatterpolar(
            r=[50] * (len(cats) + 1), theta=cats + cats[:1], name="Control (50)",
            line=dict(color="#9CA3AF", dash="dash", width=2), hoverinfo="skip",
        ))
        pal = ["#64748B", TEAL, "#F59E0B"]
        for i, oname in enumerate(overlay):
            rr = next(r for r in results if r.sample == oname)
            ov = [rr.pathways[c] for c in cats]
            fig_rad.add_trace(go.Scatterpolar(r=ov + ov[:1], theta=cats + cats[:1], name=oname[:22], line=dict(color=pal[i % 3], width=1.6)))
        vals_r = [res.pathways[c] for c in cats]
        fig_rad.add_trace(go.Scatterpolar(
            r=vals_r + vals_r[:1], theta=cats + cats[:1], name=sample[:22], fill="toself",
            fillcolor="rgba(124, 58, 237, 0.16)", line=dict(color=PURPLE, width=2.4),
        ))
        fig_rad.update_layout(polar=dict(
            bgcolor="rgba(0,0,0,0)",
            radialaxis=dict(range=[0, 100], tickvals=[25, 50, 75], gridcolor=BORDER, tickfont=dict(size=10, color=MUTED)),
            angularaxis=dict(gridcolor=BORDER, tickfont=dict(size=11, color=NAVY)),
        ))
        st.plotly_chart(
            base_layout(fig_rad, height=370, margin=dict(l=45, r=45, t=35, b=25), legend=dict(orientation="h", y=1.1, x=0)),
            width="stretch",
            config=PLOTLY_CONFIG,
        )

    with st.expander("Driver contributions, z-score heatmap & full table"):
        contrib = P.driver_contributions(z_series, cell_type, score_assay)
        contrib.index = [
            P.IMAGING_FEATURES[k][0] if is_img else (f"{P.GENE_INFO[k][0]} ({k})" if P.GENE_INFO[k][0] != k else k)
            for k in contrib.index
        ]
        st.dataframe(contrib.round(3).to_frame(), width="stretch")
        if n_items >= 2:
            z_mat = out["z"].T
            if not is_img:
                z_mat = z_mat[[g for g in core_list if g in z_mat.columns]]
                z_mat = z_mat.rename(columns={g: P.GENE_INFO[g][0] for g in z_mat.columns})
            else:
                z_mat = z_mat.rename(columns={k: P.IMAGING_FEATURES[k][0] for k in z_mat.columns})
            hm = go.Figure(go.Heatmap(
                z=z_mat.T.values, x=[str(c)[:22] for c in z_mat.index], y=list(z_mat.columns),
                zmid=0, zmin=-4, zmax=4, colorscale=[[0, "#2563EB"], [0.5, "#FFFFFF"], [1, ROSE]],
                xgap=2, ygap=2,
            ))
            hm.update_yaxes(autorange="reversed")
            st.plotly_chart(base_layout(hm, height=max(280, 24 * len(z_mat.columns) + 60)), width="stretch", config=PLOTLY_CONFIG)
        st.dataframe(res.gene_metrics, width="stretch", hide_index=True)

with tab_opt:
    plan, cf_summary = P.optimization_plan(z_series, cell_type, score_assay, missing=missing)
    total_gain = cf_summary["total_gain"]
    opt_tumor = max(tumor - total_gain, 0.0)
    opt_prolif = cf_summary["opt_prolif"]
    opt_long = P.longevity_potential(opt_prolif, opt_tumor, coverage)

    o1, o2 = st.columns([1.05, 1], gap="medium")
    with o1, card():
        st.markdown(
            f"<div class='sg-big'>−{total_gain:.1f} pts</div>"
            f"<div class='sg-big-sub'>Potential tumorigenicity reduction · {tumor:.0f}% → {opt_tumor:.0f}%</div>",
            unsafe_allow_html=True,
        )
        fig_pet = go.Figure()
        top_p = plan.head(7)
        if not top_p.empty:
            n_p = len(top_p)
            theta = [i * 360 / n_p for i in range(n_p)]
            w = [360 / n_p * 0.78] * n_p
            pk = max(float(top_p["risk_reduction"].max()), 2.0)
            r_fg = (0.28 + 0.72 * top_p["risk_reduction"] / pk).tolist()
            fig_pet.add_trace(go.Barpolar(r=[1.0] * n_p, theta=theta, width=w, hoverinfo="skip", showlegend=False,
                                          marker=dict(color="rgba(124,58,237,0.10)", line=dict(width=0))))
            fig_pet.add_trace(go.Barpolar(r=r_fg, theta=theta, width=w, showlegend=False,
                                          marker=dict(color=PURPLE, line=dict(width=0))))
            fig_pet.add_trace(go.Scatterpolar(
                r=[1.42] * n_p, theta=theta, mode="text", showlegend=False, hoverinfo="skip",
                text=[f"<b>{r['lever']}</b><br>−{r['risk_reduction']:.1f} pts" for _, r in top_p.iterrows()],
                textfont=dict(size=10, color=NAVY),
            ))
            fig_pet.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)", barmode="overlay",
                                             radialaxis=dict(visible=False, range=[0, 1.72]),
                                             angularaxis=dict(visible=False, rotation=90, direction="clockwise")))
        st.plotly_chart(base_layout(fig_pet, height=340, margin=dict(l=35, r=35, t=15, b=15)), width="stretch", config=PLOTLY_CONFIG)

    with o2:
        with card():
            st.markdown("**Top Recommendations**")
            recs = []
            for _, rr in plan.head(4).iterrows():
                share = (rr["risk_reduction"] / total_gain * 100) if total_gain > 0 else 0.0
                recs.append(
                    f"""<div class="sg-rec"><div class="ic">{rr['icon']}</div>
                      <div><div class="t">{esc(rr['lever'])}<em>{share:.0f}% of gain</em></div>
                      <div class="s">{esc(rr['action'])}</div></div>
                      <div class="r">−{rr['risk_reduction']:.1f} pts</div></div>"""
                )
            st.markdown("".join(recs) if recs else "<p style='color:#6B7280'>Already near optimal profile.</p>", unsafe_allow_html=True)

        with card():
            st.markdown("**Before vs After Optimization**")
            fig_ba = go.Figure()
            cats_ba = ["Tumorigenicity", "Longevity"]
            fig_ba.add_trace(go.Bar(y=cats_ba, x=[tumor, longevity], name="Current", orientation="h",
                                    marker=dict(color="#E5E7EB", cornerradius=4), text=[f"{tumor:.0f}%", f"{longevity:.0f}%"], textposition="outside"))
            fig_ba.add_trace(go.Bar(y=cats_ba, x=[opt_tumor, opt_long], name="Optimized", orientation="h",
                                    marker=dict(color=PURPLE, cornerradius=4), text=[f"{opt_tumor:.0f}%", f"{opt_long:.0f}%"], textposition="outside"))
            fig_ba.update_xaxes(range=[0, 118], showgrid=False, showticklabels=False, zeroline=False)
            fig_ba.update_yaxes(showgrid=False, autorange="reversed")
            st.plotly_chart(base_layout(fig_ba, height=195, barmode="group", bargap=0.35, legend=dict(orientation="h", y=1.15, x=0)),
                            width="stretch", config=PLOTLY_CONFIG)

    # Verification suite & exports
    payload = P.verification_payload(res, signature, st.session_state.source or "", report_assay)
    qr_bytes = P.qr_png(payload)
    qr64 = base64.b64encode(qr_bytes).decode()
    report_id = f"SG-{signature[:6].upper()}-{names.index(res.sample) + 1:03d}"
    bar_uri = P.barcode_svg_data_uri(report_id)

    q1, q2 = st.columns([1, 2.5], gap="medium")
    with q1, card():
        st.markdown("**Dataset Verification**")
        st.image(qr_bytes, width="stretch", caption=f"Scan to verify {report_id}")
        st.markdown(f"<div style='font-size:.76rem;color:{MUTED};word-break:break-all'>MD5 <code>{signature}</code></div>",
                    unsafe_allow_html=True)

    with q2:
        rows_src = res.gene_metrics if is_img else res.gene_metrics[res.gene_metrics["gene"].isin(core_list)]
        mr = []
        for _, rrow in rows_src.iterrows():
            k = rrow["gene"]
            val_txt = "—" if rrow["status"] == "Missing" else f"{rrow['log2_expression']:.3g}"
            z_txt = "—" if rrow["status"] == "Missing" else f"{rrow['z_score']:+.2f}"
            st_txt = P.marker_status(np.nan if rrow["status"] == "Missing" else float(rrow["z_score"]), z_thr)
            lvl = P.marker_alert_level(k, st_txt, cell_type, score_assay)
            label = P.IMAGING_FEATURES[k][0] if is_img else (
                f"{P.GENE_INFO[k][0]} ({k})" if P.GENE_INFO[k][0] != k else k
            )
            mr.append(f"<tr><td>{esc(label)}</td><td>{val_txt}</td><td>{z_txt}</td><td>{badge(st_txt, lvl)}</td></tr>")

        bar_tag = f"<img src='{bar_uri}' alt='Barcode {report_id}' style='height:34px;margin-top:8px'/>" if bar_uri else ""
        report_inner = f"""<div class="sg-report">
          <img src="data:image/png;base64,{qr64}" width="104" style="float:right"/>
          <h3>🧬 Stemgerm Diagnostic Report</h3>
          <div style="color:{MUTED};font-size:.84rem">AI Safety &amp; Quality Control · Research use only · {report_id}</div>
          <div class="meta">
            <div><b>Sample ID:</b> {esc(sample)}</div>
            <div><b>Cell line:</b> {esc(cell_line_label)}</div>
            <div><b>Assay:</b> {esc(payload['assay'])}</div>
            <div><b>Source:</b> {esc(st.session_state.source)}</div>
            <div><b>Passage:</b> P{age['passage']:.0f} (molecular P{age['molecular_passage']:.1f})</div>
            <div><b>Generated:</b> {esc(payload['timestamp_utc'])}</div>
          </div>
          <table>
            <tr><th>Test</th><th>Result</th><th>Reference</th><th>Flag</th></tr>
            <tr><td>Proliferation / Growth</td><td><b>{prolif:.1f}%</b></td><td>&lt;35% safe growth</td><td>{badge(P.risk_label(prolif), BAND_KEY[P.risk_label(prolif)])}</td></tr>
            <tr><td>Tumorigenicity / Risk</td><td><b>{tumor:.1f}%</b></td><td>&lt;35% safe growth</td><td>{badge(band, BAND_KEY[band])}</td></tr>
            <tr><td>Longevity potential</td><td><b>{longevity:.1f}%</b></td><td>≥70% optimal</td><td>{badge('Optimal' if longevity >= 70 else 'Review', 'safe' if longevity >= 70 else 'caution')}</td></tr>
          </table>
          <div style="margin-top:1rem;font-weight:600">{'Tracking features' if is_img else 'Biomarker panel'} (vs {esc(cell_line_label)} baseline)</div>
          <table><tr><th>{'Feature' if is_img else 'Marker'}</th><th>Value</th><th>z-score</th><th>Status</th></tr>{''.join(mr)}</table>
          <div style="margin-top:.8rem;font-size:.84rem"><b>Missing:</b> {esc(', '.join(missing) or 'None')}</div>
          {bar_tag}
          <div class="sig">Model: {esc(res.runtime)}<br/>Dataset MD5: {signature}<br/>Report ID: {report_id}</div>
          <div style="margin-top:.5rem;font-size:.74rem;color:{MUTED}">Research use only. Not a validated clinical diagnostic.</div>
        </div>"""

        with st.expander("📄 Stemgerm Diagnostic Report (print-ready)", expanded=False):
            st.markdown(report_inner, unsafe_allow_html=True)

        printable = (
            f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Stemgerm Report · {esc(sample)}</title>"
            f"<style>body{{font-family:Inter,Arial,sans-serif;max-width:860px;margin:30px auto;color:#111827}}</style>"
            f"{CSS}</head><body onload='window.print()'>{report_inner}</body></html>"
        )
        full_json = P.full_report(results, signature, st.session_state.source or "", out["transform"], report_assay)
        if geo:
            full_json["geo"] = {k: geo[k] for k in ("accession", "title", "url", "files", "note")}

        d1, d2, d3, d4 = st.columns(4)
        d1.download_button("⬇ Results (.csv)", P.report_csv(results), f"stemgerm_{signature[:8]}.csv", "text/csv", width="stretch")
        d2.download_button("⬇ Report (.json)", json.dumps(full_json, indent=2, default=str), f"stemgerm_{signature[:8]}.json", "application/json", width="stretch")
        d3.download_button("⬇ QR (.png)", qr_bytes, f"{report_id}_qr.png", "image/png", width="stretch")
        d4.download_button("🖨 Printable (.html)", printable, f"{report_id}.html", "text/html", width="stretch", type="primary")
