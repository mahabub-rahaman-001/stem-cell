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

NAVY = "#0F1E4A"
INK = "#0F172A"
BODY = "#334155"
MUTED = "#5B6478"
LIGHT_MUTED = "#8A93A6"
BORDER = "#E3E8F2"
PRIMARY = "#1E40AF"
PRIMARY_SOFT = "#EAF0FF"
SECONDARY = "#3B82F6"
CYAN = "#0891B2"
ACCENT = "#D97706"
ROSE = "#E11D48"
GREEN = "#10B981"
GREEN_DARK = "#059669"
TEAL = "#0E9F7E"
STATUS = {"safe": "#047857", "caution": "#B45309", "risk": "#BE123C", "neutral": "#5B6478"}
STATUS_BG = {"safe": "#ECFDF5", "caution": "#FFFBEB", "risk": "#FFF1F2", "neutral": "#F1F5F9"}
BAND_KEY = {"Safe Growth": "safe", "Moderate Risk": "caution", "High Risk": "risk"}
DECISION_KEY = {"Advance": "safe", "Review": "caution", "Exclude": "risk"}

LOGO_SVG = """<svg width="42" height="42" viewBox="0 0 44 44" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Stemgerm logo">
  <defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#1E40AF"/><stop offset=".6" stop-color="#3B82F6"/><stop offset="1" stop-color="#06B6D4"/></linearGradient></defs>
  <rect x="2" y="2" width="40" height="40" rx="12" fill="url(#lg)"/>
  <path d="M15 11c0 8 14 8 14 11s-14 3-14 11M29 11c0 8-14 8-14 11s14 3 14 11" stroke="#fff" stroke-width="2.4" fill="none" stroke-linecap="round"/>
  <path d="M17 15.5h10M17 28.5h10" stroke="#BFDBFE" stroke-width="2" stroke-linecap="round"/>
</svg>"""

# Inline Lucide-style icons (no emoji as UI icons)
_IC = {
    "dna": '<path d="M2 15c6.667-6 13.333 0 20-6"/><path d="M9 22c1.798-1.998 2.518-3.995 2.807-5.993"/><path d="M15 2c-1.798 1.998-2.518 3.995-2.807 5.993"/><path d="m17 6-2.5-2.5"/><path d="m14 8-1-1"/><path d="m7 18 2.5 2.5"/><path d="m3.5 14.5.5.5"/><path d="m20 9 .5.5"/><path d="m6.5 12.5 1 1"/><path d="m16.5 10.5 1 1"/><path d="m10 16 1.5 1.5"/><path d="M2 9c6.667 6 13.333 0 20 6"/>',
    "activity": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "waves": '<path d="M2 6c.6.5 1.2 1 2.5 1C7 7 7 5 9.5 5c2.6 0 2.4 2 5 2 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1"/><path d="M2 12c.6.5 1.2 1 2.5 1 2.5 0 2.5-2 5-2 2.6 0 2.4 2 5 2 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1"/><path d="M2 18c.6.5 1.2 1 2.5 1 2.5 0 2.5-2 5-2 2.6 0 2.4 2 5 2 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1"/>',
    "egg": '<path d="M12 22c6.23-.05 7.87-5.57 7.5-10-.36-4.34-3.95-9.96-7.5-10-3.55.04-7.14 5.66-7.5 10-.37 4.43 1.27 9.95 7.5 10z"/>',
    "microscope": '<path d="M6 18h8"/><path d="M3 22h18"/><path d="M14 22a7 7 0 1 0 0-14h-1"/><path d="M9 14h2"/><path d="M9 12a2 2 0 0 1-2-2V6h6v4a2 2 0 0 1-2 2Z"/><path d="M12 6V3a1 1 0 0 0-1-1H9a1 1 0 0 0-1 1v3"/>',
    "timer": '<line x1="10" x2="14" y1="2" y2="2"/><line x1="12" x2="15" y1="14" y2="11"/><circle cx="12" cy="14" r="8"/>',
    "move": '<path d="M5 9l-3 3 3 3"/><path d="M9 5l3-3 3 3"/><path d="M15 19l-3 3-3-3"/><path d="M19 9l3 3-3 3"/><path d="M2 12h20"/><path d="M12 2v20"/>',
    "flask": '<path d="M9 3h6"/><path d="M10 9V3"/><path d="M14 9V3"/><path d="M10 9 4.5 19a2 2 0 0 0 1.8 3h11.4a2 2 0 0 0 1.8-3L14 9"/><path d="M7 15h10"/>',
    "sparkles": '<path d="M9.94 14.06 12 21l2.06-6.94L21 12l-6.94-2.06L12 3l-2.06 6.94L3 12z"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "x": '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/>',
    "info": '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
}


def icon(name: str, size: int = 18) -> str:
    return (
        f"<svg aria-hidden='true' width='{size}' height='{size}' viewBox='0 0 24 24' fill='none' "
        f"stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>{_IC[name]}</svg>"
    )


CSS = f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Fira+Code:wght@500;600;700&family=Fira+Sans:wght@400;500;600;700;800&display=swap');
:root {{
  --sg-primary: {PRIMARY}; --sg-primary-soft: {PRIMARY_SOFT}; --sg-secondary: {SECONDARY};
  --sg-cyan: #06B6D4; --sg-accent: {ACCENT};
  --sg-ink: {INK}; --sg-navy: {NAVY}; --sg-body: {BODY}; --sg-muted: {MUTED};
  --sg-border: {BORDER}; --sg-bg: #F6F8FC; --sg-card: #FFFFFF;
  --sg-grad: linear-gradient(110deg, #1E40AF 0%, #3B82F6 55%, #06B6D4 100%);
  --sg-r-sm: 10px; --sg-r-md: 14px; --sg-r-lg: 18px;
  --sg-shadow-sm: 0 1px 2px rgba(15,30,74,.05), 0 2px 8px rgba(15,30,74,.04);
  --sg-shadow-md: 0 2px 4px rgba(15,30,74,.04), 0 12px 28px rgba(15,30,74,.08);
  --sg-ease: cubic-bezier(.2,.8,.2,1);
  --sg-mono: 'Fira Code', ui-monospace, Menlo, monospace;
}}
html, body, [class*="css"], .stApp, .stMarkdown, button, input, textarea, select {{
  font-family: 'Fira Sans', system-ui, -apple-system, Segoe UI, Roboto, sans-serif !important;
}}
/* Magic UI "dot-pattern" ambient background + soft aurora at the top */
.stApp {{
  color: var(--sg-ink);
  background:
    radial-gradient(1200px 380px at 12% -120px, rgba(59,130,246,.16), transparent 70%),
    radial-gradient(900px 320px at 95% -140px, rgba(6,182,212,.14), transparent 70%),
    radial-gradient(rgba(30,64,175,.09) 1px, transparent 1px) 0 0 / 22px 22px,
    var(--sg-bg);
}}
.block-container {{ padding-top: 1.25rem; padding-bottom: 3rem; max-width: 1320px; }}
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
section[data-testid="stSidebar"] {{ display: none !important; }}
header[data-testid="stHeader"] {{ background: transparent; height: 0; min-height: 0; }}
#MainMenu, footer {{ visibility: hidden; }}
h1, h2, h3, h4 {{ color: var(--sg-navy); letter-spacing: -0.02em; }}
code {{ font-family: var(--sg-mono) !important; }}
a {{ color: var(--sg-primary); }}

/* ---------- Focus visibility (WCAG 2.4.7) ---------- */
button:focus-visible, [role="tab"]:focus-visible, input:focus-visible, a:focus-visible,
[data-baseweb="select"]:focus-within {{
  outline: 3px solid rgba(59,130,246,.55) !important; outline-offset: 2px !important;
}}
button {{ cursor: pointer; }}

/* ---------- Cards: white surface + React Bits spotlight-style gradient edge on hover ---------- */
div[class*="st-key-sgcard"] {{
  position: relative;
  border-radius: var(--sg-r-lg) !important;
  border: 1px solid var(--sg-border) !important;
  background: var(--sg-card);
  box-shadow: var(--sg-shadow-sm);
  transition: box-shadow 220ms var(--sg-ease), transform 220ms var(--sg-ease);
  animation: sg-blur-fade 520ms var(--sg-ease) both;
}}
div[class*="st-key-sgcard"]::before {{
  content: ""; position: absolute; inset: -1px; border-radius: inherit; padding: 1px;
  background: var(--sg-grad); opacity: 0; transition: opacity 220ms var(--sg-ease);
  -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  -webkit-mask-composite: xor; mask-composite: exclude; pointer-events: none;
}}
div[class*="st-key-sgcard"]:hover {{ box-shadow: var(--sg-shadow-md); }}
div[class*="st-key-sgcard"]:hover::before {{ opacity: .9; }}
.sg-card-title {{
  display: flex; align-items: center; gap: .5rem; font-weight: 700; font-size: .98rem;
  color: var(--sg-navy); margin: 0 0 .15rem 0;
}}
.sg-card-title svg {{ color: var(--sg-primary); }}
.sg-card-sub {{ color: var(--sg-muted); font-size: .8rem; margin: 0 0 .5rem 0; }}

/* ---------- Header / brand (React Bits GradientText) ---------- */
.sg-top-title {{ display: flex; align-items: center; gap: .8rem; }}
.sg-top-title h1 {{
  font-size: 1.7rem; font-weight: 800; margin: 0; line-height: 1.1; padding: 0;
  background: var(--sg-grad); background-size: 200% 100%;
  -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent;
  animation: sg-gradient-pan 8s linear infinite alternate;
}}
.sg-top-title p {{ margin: 3px 0 0 0; color: var(--sg-muted); font-size: .84rem; }}
.sg-ruo {{
  display: inline-flex; align-items: center; gap: .35rem; margin-left: .5rem; vertical-align: middle;
  font-size: .68rem; font-weight: 700; letter-spacing: .04em; text-transform: uppercase;
  color: #92400E; background: #FEF3C7; border: 1px solid #FDE68A; padding: .14rem .5rem; border-radius: 999px;
  -webkit-text-fill-color: #92400E;
}}

/* Top nav popovers: one consistent, calm style */
div[class*="st-key-nav_"] button {{
  min-height: 46px !important; border-radius: 12px !important; font-weight: 600 !important;
  background: rgba(255,255,255,.85) !important; color: var(--sg-navy) !important;
  border: 1px solid var(--sg-border) !important; box-shadow: var(--sg-shadow-sm) !important;
  backdrop-filter: blur(6px);
  transition: transform 180ms var(--sg-ease), box-shadow 180ms var(--sg-ease), border-color 180ms var(--sg-ease) !important;
}}
div[class*="st-key-nav_"] button:hover {{
  transform: translateY(-1px); border-color: #BFD0F5 !important; box-shadow: var(--sg-shadow-md) !important;
}}
div[class*="st-key-nav_"] button span[data-testid="stIconMaterial"] {{ color: var(--sg-primary); }}

/* ---------- Section eyebrow labels ---------- */
.sg-eyebrow {{
  display: flex; align-items: center; gap: .5rem; margin: 1.1rem 0 .45rem 0;
  font-size: .72rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--sg-muted);
}}
.sg-eyebrow .n {{
  width: 20px; height: 20px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center;
  background: var(--sg-primary); color: #fff; font-size: .68rem; letter-spacing: 0;
}}

/* ---------- Selector tiles (cell line + assay) ---------- */
div[class*="st-key-tile_"] button {{
  height: 96px !important; width: 100%;
  border-radius: var(--sg-r-md) !important;
  border: 1px solid var(--sg-border) !important;
  background: #FFFFFF !important;
  display: flex !important; flex-direction: column !important; align-items: center !important;
  justify-content: center !important; gap: .3rem !important; text-align: center !important;
  padding: .6rem .45rem !important; white-space: pre-line !important; line-height: 1.25 !important;
  position: relative !important;
  box-shadow: var(--sg-shadow-sm) !important;
  transition: transform 180ms var(--sg-ease), box-shadow 180ms var(--sg-ease), border-color 180ms var(--sg-ease) !important;
}}
div[class*="st-key-tile_"] button:hover {{
  transform: translateY(-2px); border-color: #BFD0F5 !important; box-shadow: var(--sg-shadow-md) !important;
}}
div[class*="st-key-tile_"] button p {{ font-size: .78rem !important; margin: 0 !important; color: var(--sg-muted) !important; }}
div[class*="st-key-tile_"] button p strong {{ color: var(--sg-navy) !important; font-size: .9rem; }}
div[class*="st-key-tile_"] button span[data-testid="stIconMaterial"] {{
  font-size: 1.35rem !important; color: var(--sg-primary);
  background: var(--sg-primary-soft); border-radius: 10px; padding: 6px; width: auto; height: auto;
}}
div[class*="st-key-tile_csc"] button span[data-testid="stIconMaterial"] {{ color: #BE123C; background: #FFF1F2; }}
div[class*="st-key-tile_pgclc"] button span[data-testid="stIconMaterial"] {{ color: #B45309; background: #FFFBEB; }}
div[class*="st-key-tile_msc"] button span[data-testid="stIconMaterial"] {{ color: {CYAN}; background: #ECFEFF; }}
div[class*="tile_active_"] button {{
  border: 1.5px solid var(--sg-primary) !important;
  background: linear-gradient(180deg, #F3F7FF, #FFFFFF) !important;
  box-shadow: 0 0 0 4px rgba(59,130,246,.14), var(--sg-shadow-md) !important;
}}
div[class*="tile_active_"] button::after {{
  content: "✓"; position: absolute; top: 8px; right: 10px; width: 18px; height: 18px; border-radius: 50%;
  background: var(--sg-primary); color: #fff; font-size: 11px; line-height: 18px; text-align: center; font-weight: 700;
}}

/* ---------- Verdict banner with Magic UI "border-beam" ---------- */
.sg-verdict {{
  position: relative; overflow: hidden; border-radius: var(--sg-r-lg); padding: 1.05rem 1.3rem;
  background: #FFFFFF; border: 1px solid var(--sg-border); box-shadow: var(--sg-shadow-md);
  display: grid; grid-template-columns: auto 1fr auto; gap: 1.1rem; align-items: center;
  animation: sg-blur-fade 520ms var(--sg-ease) both; margin: .35rem 0 1rem 0;
}}
.sg-verdict::before {{
  content: ""; position: absolute; inset: 0; border-radius: inherit; padding: 1.5px;
  background: conic-gradient(from var(--sg-beam, 0deg), transparent 0 70%, var(--beam-c) 82%, transparent 92%);
  -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  -webkit-mask-composite: xor; mask-composite: exclude;
  animation: sg-beam 5s linear infinite; pointer-events: none;
}}
@property --sg-beam {{ syntax: '<angle>'; inherits: false; initial-value: 0deg; }}
.sg-verdict .vi {{
  width: 52px; height: 52px; border-radius: 14px; display: flex; align-items: center; justify-content: center;
}}
.sg-verdict .vk {{ font-size: .72rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--sg-muted); }}
.sg-verdict .vt {{ font-size: 1.35rem; font-weight: 800; color: var(--sg-navy); line-height: 1.2; }}
.sg-verdict .vs {{ font-size: .86rem; color: var(--sg-body); margin-top: .15rem; }}
.sg-verdict .vm {{ display: flex; gap: 1.4rem; text-align: right; }}
.sg-verdict .vm div small {{ display: block; color: var(--sg-muted); font-size: .72rem; font-weight: 600; }}
.sg-verdict .vm div b {{ font-family: var(--sg-mono); font-size: 1.25rem; color: var(--sg-navy); }}
@media (max-width: 760px) {{
  .sg-verdict {{ grid-template-columns: auto 1fr; }}
  .sg-verdict .vm {{ grid-column: 1 / -1; justify-content: space-between; text-align: left; }}
}}

/* ---------- Tabs: segmented control ---------- */
div[data-testid="stTabs"] [role="tablist"], div[data-baseweb="tab-list"] {{
  gap: 6px; border-bottom: 0 !important; margin: 1.3rem 0 1.1rem 0; padding: 5px;
  background: rgba(255,255,255,.8); border: 1px solid var(--sg-border); border-radius: 14px;
  width: fit-content; max-width: 100%; overflow-x: auto; box-shadow: var(--sg-shadow-sm);
}}
div[data-testid="stTabs"] [role="tab"] {{
  min-height: 42px !important; border-radius: 10px !important; padding: 8px 18px !important;
  color: var(--sg-body) !important; background: transparent !important; border: 0 !important;
  transition: background 180ms var(--sg-ease), color 180ms var(--sg-ease) !important;
}}
div[data-testid="stTabs"] [role="tab"] p {{ font-weight: 600; font-size: .92rem; margin: 0; color: inherit !important; }}
div[data-testid="stTabs"] [role="tab"]:hover {{ background: var(--sg-primary-soft) !important; color: var(--sg-primary) !important; }}
div[data-testid="stTabs"] [role="tab"][aria-selected="true"] {{
  background: var(--sg-grad) !important; color: #FFFFFF !important; box-shadow: 0 6px 16px rgba(30,64,175,.28);
}}
div[data-testid="stTabs"] [role="tab"][aria-selected="true"] p {{ color: #FFFFFF !important; }}
div[data-testid="stTabs"] .react-aria-SelectionIndicator,
div[data-baseweb="tab-highlight"], div[data-baseweb="tab-border"] {{ display: none !important; }}
div[data-testid="stTabs"] [role="tabpanel"] > div {{ animation: sg-blur-fade 380ms var(--sg-ease) both; }}

/* ---------- Buttons ---------- */
.stButton > button, .stDownloadButton > button {{
  border-radius: var(--sg-r-sm); border: 1px solid var(--sg-border); font-weight: 600;
  color: var(--sg-navy); background: #FFFFFF; min-height: 42px;
  transition: transform 160ms var(--sg-ease), box-shadow 160ms var(--sg-ease), border-color 160ms var(--sg-ease);
}}
.stButton > button:hover, .stDownloadButton > button:hover {{
  border-color: #BFD0F5; color: var(--sg-primary); box-shadow: var(--sg-shadow-sm);
}}
/* Magic UI "shimmer-button" for primary actions */
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {{
  position: relative; overflow: hidden; border: none; color: #FFFFFF !important;
  background: var(--sg-grad); box-shadow: 0 6px 16px rgba(30,64,175,.25);
}}
.stButton > button[kind="primary"]::after, .stDownloadButton > button[kind="primary"]::after {{
  content: ""; position: absolute; top: 0; bottom: 0; width: 40%; left: -60%;
  background: linear-gradient(100deg, transparent, rgba(255,255,255,.38), transparent);
  animation: sg-shimmer 3.2s ease-in-out infinite; pointer-events: none;
}}
.stButton > button[kind="primary"]:hover, .stDownloadButton > button[kind="primary"]:hover {{
  transform: translateY(-1px); box-shadow: 0 10px 22px rgba(30,64,175,.32);
}}
.stButton > button[kind="primary"] p, .stDownloadButton > button[kind="primary"] p {{ color: #FFFFFF !important; }}

/* ---------- Chips ---------- */
.sg-chip {{
  display: inline-flex; align-items: center; gap: .4rem; padding: .3rem .75rem; border-radius: 999px;
  border: 1px solid var(--sg-border); background: rgba(255,255,255,.9);
  font-size: .76rem; color: var(--sg-navy); font-weight: 500; white-space: nowrap;
}}
.sg-chip code {{ background: transparent; color: var(--sg-primary); padding: 0; font-size: .74rem; }}
.sg-dot {{ width: 7px; height: 7px; border-radius: 50%; display: inline-block; box-shadow: 0 0 0 3px rgba(0,0,0,.04); }}

/* ---------- Stat tiles & KPI ---------- */
.sg-stat {{
  border: 1px solid var(--sg-border); border-radius: var(--sg-r-md); padding: .75rem 1rem;
  background: #FFFFFF; margin-bottom: .65rem; box-shadow: var(--sg-shadow-sm);
  animation: sg-blur-fade 520ms var(--sg-ease) both;
}}
.sg-stat small {{
  display: block; color: var(--sg-muted); font-size: .72rem; font-weight: 600; margin-bottom: .2rem;
  text-transform: uppercase; letter-spacing: .05em;
}}
.sg-stat .val {{
  color: var(--sg-navy); font-size: 1rem; font-weight: 700; line-height: 1.35;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}}
.sg-stat .val .m {{ font-size: .78rem; color: var(--sg-muted); font-weight: 500; }}
.sg-kpi-head {{ display: flex; justify-content: space-between; align-items: baseline; gap: .5rem; margin-bottom: .25rem; }}
.sg-kpi-title {{ font-weight: 700; font-size: .98rem; color: var(--sg-navy); }}
.sg-kpi-sub {{ font-size: .78rem; color: var(--sg-muted); }}
.sg-kpi-num {{
  font-family: var(--sg-mono); font-size: 2.1rem; font-weight: 700; color: var(--sg-navy);
  line-height: 1.1; letter-spacing: -0.03em; animation: sg-count 700ms var(--sg-ease) both;
}}
.sg-delta {{ display: inline-flex; align-items: center; gap: .28rem; font-size: .8rem; font-weight: 700; margin-top: .3rem; }}
.sg-meter {{ height: 8px; border-radius: 999px; background: #EEF2F8; overflow: hidden; margin-top: .55rem; }}
.sg-meter > span {{ display: block; height: 100%; border-radius: inherit; animation: sg-grow 900ms var(--sg-ease) both; transform-origin: left; }}

/* ---------- Badges & notices ---------- */
.sg-badge {{
  display: inline-flex; align-items: center; gap: .3rem; padding: .22rem .62rem;
  border-radius: 999px; font-size: .74rem; font-weight: 700; white-space: nowrap;
}}
.sg-warn, .sg-note {{
  display: flex; gap: .65rem; align-items: flex-start; border-radius: var(--sg-r-md); padding: .75rem 1rem;
  font-size: .86rem; margin: .35rem 0 .8rem 0; line-height: 1.5;
}}
.sg-warn {{ background: #FFFBEB; border: 1px solid #FDE68A; color: #78350F; }}
.sg-warn svg {{ color: #B45309; flex-shrink: 0; margin-top: 2px; }}
.sg-warn code {{ background: #FEF3C7; color: #78350F; border-radius: 6px; padding: .05rem .35rem; }}
.sg-note {{ background: #F1F6FF; border: 1px solid #D6E2FB; color: var(--sg-body); }}
.sg-note svg {{ color: var(--sg-primary); flex-shrink: 0; margin-top: 2px; }}

/* Empty state */
.sg-empty {{
  position: relative; overflow: hidden; border: 1px solid var(--sg-border); border-radius: 22px;
  padding: 2.4rem 2rem; margin: 1.2rem 0 1rem 0; background: #FFFFFF; text-align: center;
  box-shadow: var(--sg-shadow-md); animation: sg-blur-fade 520ms var(--sg-ease) both;
}}
.sg-empty .ei {{
  width: 64px; height: 64px; margin: 0 auto .9rem auto; border-radius: 18px; display: flex;
  align-items: center; justify-content: center; color: #fff; background: var(--sg-grad);
  box-shadow: 0 10px 26px rgba(30,64,175,.3);
}}
.sg-empty h3 {{ margin: 0 0 .35rem 0; }}
.sg-empty p {{ color: var(--sg-muted); margin: 0 auto; max-width: 520px; }}

/* ---------- Biomarker cards ---------- */
.sg-mk {{
  display: flex; align-items: center; gap: .8rem; padding: .75rem .9rem; border-radius: var(--sg-r-md);
  background: #FFFFFF; border: 1px solid var(--sg-border); margin-bottom: .55rem;
  border-left: 3px solid var(--mk-c, var(--sg-border));
  transition: box-shadow 180ms var(--sg-ease), transform 180ms var(--sg-ease);
  animation: sg-blur-fade 460ms var(--sg-ease) both;
}}
.sg-mk:hover {{ box-shadow: var(--sg-shadow-md); transform: translateY(-1px); }}
.sg-mk .ic {{ width: 38px; height: 38px; border-radius: 11px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }}
.sg-mk .body {{ flex: 1; min-width: 0; }}
.sg-mk .name {{ font-weight: 600; font-size: .94rem; color: var(--sg-navy); }}
.sg-mk .name span {{ font-weight: 400; font-size: .78rem; color: var(--sg-muted); margin-left: .25rem; }}
.sg-mk .desc {{ font-size: .78rem; color: var(--sg-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.sg-mk .val {{ font-size: .76rem; color: var(--sg-body); margin-top: .12rem; font-family: var(--sg-mono); }}
.sg-suite-head {{
  display: flex; justify-content: space-between; align-items: center; margin: .9rem 0 .5rem 0;
  color: var(--sg-navy);
}}
.sg-suite-head b {{ display: inline-flex; align-items: center; gap: .45rem; }}
.sg-suite-head b svg {{ color: var(--sg-primary); }}

/* ---------- Optimization ---------- */
.sg-big {{
  text-align: center; font-family: var(--sg-mono); font-size: 2.6rem; font-weight: 700; letter-spacing: -.03em;
  background: var(--sg-grad); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent;
}}
.sg-big-sub {{ text-align: center; color: var(--sg-muted); font-size: .86rem; margin-bottom: .4rem; }}
.sg-rec {{ display: flex; align-items: center; gap: .8rem; padding: .7rem .25rem; border-bottom: 1px solid #EEF2F8; }}
.sg-rec:last-child {{ border-bottom: none; }}
.sg-rec .ic {{
  width: 38px; height: 38px; border-radius: 11px; background: var(--sg-primary-soft); color: var(--sg-primary);
  display: flex; align-items: center; justify-content: center; font-family: var(--sg-mono); font-weight: 700; flex-shrink: 0;
}}
.sg-rec .t {{ font-weight: 600; color: var(--sg-navy); }}
.sg-rec .t em {{ color: var(--sg-primary); font-style: normal; font-size: .74rem; margin-left: .35rem; }}
.sg-rec .s {{ color: var(--sg-muted); font-size: .8rem; }}
.sg-rec .r {{ margin-left: auto; font-weight: 700; color: {GREEN_DARK}; white-space: nowrap; font-family: var(--sg-mono); }}

/* ---------- Report ---------- */
.sg-report {{ border: 1px solid var(--sg-border); border-radius: 16px; padding: 1.35rem 1.5rem; background: #FFFFFF; color: {INK}; }}
.sg-report h3 {{ margin: 0; font-size: 1.2rem; color: {NAVY}; }}
.sg-report .meta {{
  display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: .35rem 1.2rem; font-size: .84rem; margin: .8rem 0 1rem 0; padding: .8rem 0;
  border-top: 2px solid {PRIMARY}; border-bottom: 1px solid {BORDER};
}}
.sg-report table {{ width: 100%; border-collapse: collapse; font-size: .85rem; }}
.sg-report th {{ text-align: left; color: {MUTED}; font-weight: 600; border-bottom: 1px solid {BORDER}; padding: .45rem .3rem; }}
.sg-report td {{ padding: .42rem .3rem; border-bottom: 1px solid #F1F5F9; }}
.sg-report .sig {{ margin-top: 1rem; font-size: .76rem; color: {MUTED}; font-family: ui-monospace, Menlo, monospace; }}

/* ---------- Streamlit widgets polish ---------- */
[data-testid="stExpander"] details {{
  border-radius: var(--sg-r-md) !important; border: 1px solid var(--sg-border) !important; background: #FFFFFF;
  box-shadow: var(--sg-shadow-sm);
}}
[data-testid="stExpander"] summary:hover {{ color: var(--sg-primary); }}
[data-testid="stMetric"] {{
  background: #F8FAFF; border: 1px solid var(--sg-border); border-radius: var(--sg-r-md); padding: .7rem .9rem;
}}
[data-testid="stMetricValue"] {{ font-family: var(--sg-mono); color: var(--sg-navy); }}
[data-testid="stDataFrame"] {{ border-radius: var(--sg-r-sm); overflow: hidden; }}
[data-baseweb="select"] > div {{ border-radius: var(--sg-r-sm) !important; min-height: 42px; }}
div[data-testid="stPopoverBody"] {{ border-radius: var(--sg-r-lg) !important; box-shadow: 0 20px 48px rgba(15,30,74,.18) !important; }}

/* Footer */
.sg-footer {{
  margin-top: 2.2rem; padding-top: 1rem; border-top: 1px solid var(--sg-border);
  display: flex; flex-wrap: wrap; justify-content: space-between; gap: .5rem; color: var(--sg-muted); font-size: .78rem;
}}

/* ---------- Motion (Magic UI blur-fade, border-beam, shimmer) ---------- */
@keyframes sg-blur-fade {{ from {{ opacity: 0; filter: blur(6px); transform: translateY(8px); }} to {{ opacity: 1; filter: blur(0); transform: none; }} }}
@keyframes sg-beam {{ to {{ --sg-beam: 360deg; }} }}
@keyframes sg-shimmer {{ 0% {{ left: -60%; }} 55%, 100% {{ left: 130%; }} }}
@keyframes sg-gradient-pan {{ to {{ background-position: 100% 0; }} }}
@keyframes sg-grow {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
@keyframes sg-count {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation-duration: 0.01ms !important; animation-iteration-count: 1 !important; scroll-behavior: auto !important; transition-duration: 0.01ms !important; }}
}}
@media (max-width: 640px) {{
  .sg-top-title h1 {{ font-size: 1.4rem; }}
  .sg-top-title {{ margin-bottom: .6rem; }}
  div[class*="st-key-tile_"] button {{ height: 72px !important; }}
  div[data-testid="stHorizontalBlock"]:has(> div [class*="st-key-tile_"]),
  div[data-testid="stHorizontalBlock"]:has(> div [class*="st-key-nav_"]) {{
    flex-direction: row !important; flex-wrap: wrap !important; gap: .5rem !important;
  }}
  div[data-testid="stHorizontalBlock"]:has(> div [class*="st-key-tile_"]) > div {{
    flex: 1 1 calc(50% - .5rem) !important; min-width: calc(50% - .5rem) !important; width: auto !important;
  }}
  div[data-testid="stHorizontalBlock"]:has(> div [class*="st-key-nav_"]) > div {{
    flex: 1 1 calc(33% - .5rem) !important; min-width: 0 !important; width: auto !important;
  }}
  div[class*="st-key-nav_"] button {{ padding: .4rem .3rem !important; font-size: .8rem !important; }}
  .sg-eyebrow {{ margin-top: .7rem; }}
  /* outer rows (header, cell-line/assay groups) stay stacked */
  div[data-testid="stHorizontalBlock"]:has(> div .sg-eyebrow),
  div[data-testid="stHorizontalBlock"]:has(> div .sg-top-title) {{ flex-direction: column !important; flex-wrap: nowrap !important; }}
  div[data-testid="stHorizontalBlock"]:has(> div .sg-eyebrow) > div,
  div[data-testid="stHorizontalBlock"]:has(> div .sg-top-title) > div {{ min-width: 100% !important; flex: 1 1 100% !important; }}
}}
@media print {{
  header, div[data-baseweb="tab-list"], .stApp {{ background: #fff !important; }}
  div[data-baseweb="tab-list"] {{ display: none !important; }}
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
        font=dict(family="Fira Sans, sans-serif", color=BODY, size=11),
        hoverlabel=dict(bgcolor=NAVY, bordercolor=NAVY, font=dict(color="#FFFFFF", family="Fira Sans")),
        **kw,
    )
    return fig


_CARD_N = [0]


def card():
    _CARD_N[0] += 1
    return st.container(border=True, key=f"sgcard_{_CARD_N[0]}")


def card_title(text: str, ic: str = "sparkles", sub: str | None = None) -> None:
    sub_html = f"<div class='sg-card-sub'>{esc(sub)}</div>" if sub else ""
    st.markdown(f"<div class='sg-card-title'>{icon(ic)}{esc(text)}</div>{sub_html}", unsafe_allow_html=True)


def cell_sphere_svg(risk_score: float, risk_label: str) -> str:
    """3D-shaded glowing stem-cell / organoid sphere inspired by the reference focal graphic."""
    if risk_score < 35:
        c_hi, c_mid, c_deep, glow = "#93C5FD", "#3B82F6", "#1E3A8A", "rgba(59, 130, 246, 0.30)"
        accent = "#10B981"
    elif risk_score < 65:
        c_hi, c_mid, c_deep, glow = "#FCD34D", "#F59E0B", "#92400E", "rgba(217, 119, 6, 0.30)"
        accent = "#F59E0B"
    else:
        c_hi, c_mid, c_deep, glow = "#FDA4AF", "#E11D48", "#881337", "rgba(225, 29, 72, 0.30)"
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
      <stop offset="0%" stop-color="#FFFFFF"/>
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

h_left, h_right = st.columns([1.25, 1.75], vertical_alignment="center")
with h_left:
    st.markdown(
        f"<div class='sg-top-title'>{LOGO_SVG}"
        "<div><h1 style='display:inline'>Stemgerm</h1><span class='sg-ruo'>Research use only</span>"
        "<p>AI safety &amp; quality control for stem cell and IVG therapies</p></div></div>",
        unsafe_allow_html=True,
    )

with h_right:
    b1, b2, b3 = st.columns(3, gap="small")
    with b1, st.popover("Data & presets", icon=":material/upload_file:", width="stretch", key="nav_data"):
        st.markdown("<div class='sg-card-title'>Load a dataset</div><div class='sg-card-sub'>Upload your own matrix or start from a synthetic preset.</div>", unsafe_allow_html=True)
        st.file_uploader(
            "Upload CSV / TSV / TXT / GZ",
            type=["csv", "tsv", "txt", "gz"],
            key=f"uploader_{st.session_state.upload_v}",
            on_change=on_upload,
            help="RNA-seq expression matrix or live-cell tracking CSV.",
        )
        p1, p2 = st.columns(2)
        p1.button("Normal SC", icon=":material/eco:", width="stretch", on_click=load_preset, args=("pluripotent",))
        p2.button("Cancer SC", icon=":material/warning:", width="stretch", on_click=load_preset, args=("csc",))
        if st.session_state.cell_type not in ("pluripotent", "csc"):
            st.button(
                f"Load {P.CELL_TYPES[st.session_state.cell_type]['short']} demo",
                width="stretch",
                on_click=load_preset,
                args=(st.session_state.cell_type,),
                key="preset_current",
            )
        st.download_button(
            "Sample template (.csv)",
            P.template_csv(st.session_state.assay),
            icon=":material/download:",
            file_name=f"stemgerm_template_{st.session_state.assay}.csv",
            mime="text/csv",
            width="stretch",
        )
        if st.session_state.csv_bytes:
            st.button("Clear loaded data", icon=":material/delete:", width="stretch", on_click=clear_data)

    with b2, st.popover("NCBI GEO", icon=":material/public:", width="stretch", key="nav_geo"):
        st.markdown("<div class='sg-card-title'>Import from NCBI GEO</div><div class='sg-card-sub'>Marker genes are extracted and normalised to log2 CPM.</div>", unsafe_allow_html=True)
        st.text_input("GEO accession", key="geo_input", placeholder="GSE75748")
        if hasattr(st, "pills"):
            st.pills(
                "Suggested series",
                options=list(P.GEO_SUGGESTED),
                key="geo_pill",
                on_change=pick_accession,
                help="\n\n".join(f"**{k}**: {v}" for k, v in P.GEO_SUGGESTED.items()),
            )
        st.button("Fetch accession data", icon=":material/cloud_download:", type="primary", width="stretch", on_click=request_fetch, key="fetch_btn")
        st.caption("Cached locally after first download.")

    with b3, st.popover("Settings", icon=":material/tune:", width="stretch", key="nav_settings"):
        st.markdown("<div class='sg-card-title'>Analysis settings</div><div class='sg-card-sub'>Changes apply instantly to every view.</div>", unsafe_allow_html=True)
        st.slider("Current passage number", 1, 80, key="passage", help="Used to estimate molecular culture age.")
        st.slider("High/Low call threshold (|z|)", 0.5, 3.0, step=0.1, key="z_thr", help="Markers beyond this z-score are flagged High or Low.")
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
    ("ct", "pluripotent", ":material/genetics:", "hESC / iPSC", "Pluripotent"),
    ("ct", "msc", ":material/bubble_chart:", "MSC", "Stromal"),
    ("ct", "csc", ":material/coronavirus:", "CSCs", "Tumour risk"),
    ("ct", "pgclc", ":material/egg:", "PGCLCs", "IVG precursor"),
    ("assay", "bulk", ":material/bar_chart:", "Bulk RNA-seq", "Expression"),
    ("assay", "sc", ":material/scatter_plot:", "scRNA-seq", "Pseudobulk"),
    ("assay", "imaging", ":material/videocam:", "Live tracking", "Morphology"),
]


def eyebrow(n: int, text: str) -> str:
    return f"<div class='sg-eyebrow'><span class='n'>{n}</span>{esc(text)}</div>"


grp_ct, grp_assay = st.columns([4, 3], gap="large")
with grp_ct:
    st.markdown(eyebrow(1, "Choose cell line"), unsafe_allow_html=True)
    ct_cols = st.columns(4, gap="small")
with grp_assay:
    st.markdown(eyebrow(2, "Choose assay"), unsafe_allow_html=True)
    as_cols = st.columns(3, gap="small")
for col, (kind, key, ic, title, sub) in zip(list(ct_cols) + list(as_cols), TILE_SPECS):
    is_active = (cell_type == key) if kind == "ct" else (assay == key)
    wrap_cls = f"tile_{key}" + (f" tile_active_{key}" if is_active else "")
    with col, st.container(key=wrap_cls):
        st.button(
            f"**{title}**\n{sub}",
            icon=ic,
            key=f"btn_{kind}_{key}",
            width="stretch",
            on_click=select_cell_type if kind == "ct" else select_assay,
            args=(key,),
            help=f"{'Cell line' if kind == 'ct' else 'Assay'}: {title}" + (" (selected)" if is_active else ""),
        )

cell_line_label = P.CELL_TYPES[cell_type]["short"]
assay_label = P.ASSAYS[assay]["short"]

# --------------------------------------------------------------------------- #
# Empty state
# --------------------------------------------------------------------------- #
if not st.session_state.csv_bytes:
    st.markdown(
        f"""<div class="sg-empty"><div class="ei">{icon("flask", 30)}</div><h3>Load data to start the safety check</h3>
        <p>Upload a matrix from <b>Data &amp; presets</b>, import a series from <b>NCBI GEO</b>, or start instantly with a synthetic preset.</p></div>""",
        unsafe_allow_html=True,
    )
    _, e1, e2, e3, _ = st.columns([0.5, 1, 1, 1, 0.5])
    e1.button("Normal iPSC / hESC", icon=":material/eco:", on_click=load_preset, args=("pluripotent",), key="e_norm", type="primary", width="stretch")
    e2.button("Cancer stem cell", icon=":material/warning:", on_click=load_preset, args=("csc",), key="e_csc", width="stretch")
    e3.button("Fetch GSE75748", icon=":material/public:", on_click=request_fetch, args=("GSE75748",), key="e_geo", width="stretch")
    st.stop()

# --------------------------------------------------------------------------- #
# Analysis & guards
# --------------------------------------------------------------------------- #
data_kind = st.session_state.data_kind
geo = st.session_state.geo
score_assay = "bulk" if data_kind == "geo" else data_kind

if data_kind == "geo" and assay == "imaging":
    st.markdown(
        f"<div class='sg-note'>{icon('info')}<div>This GEO series is RNA-seq data. Select <b>Bulk RNA-seq</b> or "
        "<b>scRNA-seq</b> above, or upload a live-cell tracking CSV under <b>Data &amp; presets</b>.</div></div>",
        unsafe_allow_html=True,
    )
    st.stop()
if data_kind != "geo" and (data_kind == "imaging") != (assay == "imaging"):
    st.markdown(
        f"<div class='sg-note'>{icon('info')}<div>The loaded dataset is <b>{esc(P.ASSAYS[data_kind]['short'])}</b>. "
        f"Select that assay above or upload a <b>{esc(assay_label)}</b> CSV.</div></div>",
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
    st.markdown(eyebrow(3, "Review sample"), unsafe_allow_html=True)
    sample = st.selectbox(
        "Active sample / track",
        names,
        index=default_idx,
        label_visibility="collapsed",
        help="Defaults to the highest-risk sample in the dataset.",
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
        f"""<div style="display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end;align-items:center;margin-top:1.6rem">
          <span class="sg-chip"><span class="sg-dot" style="background:{src_color}"></span>{esc(st.session_state.source)}</span>
          <span class="sg-chip"><span class="sg-dot" style="background:{SECONDARY}"></span>{esc(res.runtime.split(' (')[0])}</span>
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
        f"<div class='sg-warn'>{icon('alert')}<div><b>Missing {'features' if is_img else 'markers'} ({len(missing)})</b> — {chips} "
        f"({present_count}/{len(core_list)} detected · confidence: <b>{confidence}</b>). Scoring continues with the rest.</div></div>",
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


def longevity_bar_chart() -> go.Figure:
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


# --------------------------------------------------------------------------- #
# Verdict banner (Magic UI border-beam) — the one-line answer first
# --------------------------------------------------------------------------- #
v_key = DECISION_KEY.get(decision, "neutral")
v_icon = {"safe": "check", "caution": "alert", "risk": "x"}.get(v_key, "info")
v_copy = {
    "Advance": "Low tumorigenicity signal. Candidate is suitable to advance to the next QC stage.",
    "Review": "Moderate risk signal. Review the flagged drivers below before advancing.",
    "Exclude": "High tumorigenicity signal. Exclude from transplant or further expansion.",
}.get(decision, "")
st.markdown(
    f"""<div class="sg-verdict" style="--beam-c:{STATUS[v_key]}" role="status" aria-live="polite">
      <div class="vi" style="background:{STATUS_BG[v_key]};color:{STATUS[v_key]}">{icon(v_icon, 26)}</div>
      <div><div class="vk">Transplant decision · {esc(sample)}</div>
        <div class="vt" style="color:{STATUS[v_key]}">{esc(decision)} <span style="font-size:.95rem;color:{MUTED};font-weight:600">· {esc(band)}</span></div>
        <div class="vs">{esc(v_copy)}</div></div>
      <div class="vm">
        <div><small>Tumorigenicity</small><b style="color:{band_color(tumor)}">{tumor:.1f}%</b></div>
        <div><small>Proliferation</small><b>{prolif:.1f}%</b></div>
        <div><small>Rank</small><b>{rank_no}/{n_items}</b></div>
      </div>
    </div>""",
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------- #
# Hero Overview Section (matches reference screenshot structure)
# --------------------------------------------------------------------------- #
m_left, m_mid, m_right = st.columns([1.05, 0.9, 1.95], gap="medium")

with m_left, card():
    st.markdown(cell_sphere_svg(tumor, band), unsafe_allow_html=True)
    st.markdown(
        f"<div class='sg-kpi-sub' style='text-align:center'>Visual risk state for <b>{esc(sample[:28])}</b></div>",
        unsafe_allow_html=True,
    )

with m_mid:
    delta_p = age["delta"]
    delta_txt = f"{'+' if delta_p > 0 else '−' if delta_p < 0 else '±'}{abs(delta_p):.1f}p"
    st.markdown(
        f"""<div class="sg-stat"><small>Active Sample</small><div class="val" title="{esc(sample)}">{esc(sample)}</div></div>
        <div class="sg-stat"><small>Molecular Culture Age</small><div class="val">P{age['molecular_passage']:.1f} <span class="m">(actual P{age['passage']:.0f} · {delta_txt})</span></div></div>
        <div class="sg-stat"><small>{'Feature' if is_img else 'Marker'} coverage</small><div class="val">{present_count}/{len(core_list)} detected <span class="m">· {len(missing)} missing</span></div></div>""",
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
                <div class="sg-delta" style="color:{risk_delta_color}">{esc(risk_delta_lbl)}</div>
                <div class="sg-meter" role="meter" aria-valuenow="{tumor:.0f}" aria-valuemin="0" aria-valuemax="100" aria-label="Tumorigenicity risk"><span style="width:{tumor:.0f}%;background:{band_color(tumor)}"></span></div>""",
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
            <div class="sg-delta" style="color:{lg_col}">{lg_arr} {abs(lg_diff):.0f}% vs 70% target</div>
            <div class="sg-meter" role="meter" aria-valuenow="{longevity:.0f}" aria-valuemin="0" aria-valuemax="100" aria-label="Longevity potential"><span style="width:{longevity:.0f}%;background:var(--sg-grad)"></span></div>""",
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
    ":material/leaderboard: Candidates & comparison",
    ":material/genetics: Biomarkers & pathways",
    ":material/insights: Optimisation & report",
])

with tab_rank:
    rc1, rc2 = st.columns([1.1, 1], gap="medium")
    with rc1, card():
        card_title("Candidate ranking", "activity", "Lowest risk first. Advance < 35%, review < 65%, exclude above.")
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
        card_title("Proliferation vs tumorigenicity", "flask", "Dotted lines mark the 35% and 65% risk bands.")
        frame = P.results_to_frame(results)
        fig_comp = go.Figure()
        fig_comp.add_trace(go.Bar(
            x=frame["sample"], y=frame["proliferation_score"], name="Proliferation",
            marker=dict(color=SECONDARY, cornerradius=4),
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
            card_title("Single-cell pseudobulk metrics", "microscope")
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
                marker=dict(color=PRIMARY, cornerradius=4),
            ))
            fig_sc.update_yaxes(range=[0, 100], title="% of cells expressing", gridcolor="#F3F4F6")
            st.plotly_chart(base_layout(fig_sc, height=250), width="stretch", config=PLOTLY_CONFIG)

with tab_bio:
    if is_img:
        suites: dict[str, list[str]] = {}
        for k in P.IMAGING_KEYS:
            suites.setdefault(P.IMAGING_FEATURES[k][2], []).append(k)
        suite_icons = {"Morphology": "microscope", "Kinetics": "timer", "Motility": "move"}
    else:
        suites = P.marker_groups_for(cell_type)
        suite_icons = {
            "Pluripotency": "dna",
            "Proliferation": "activity",
            "Oncogenes & suppressors": "shield",
            "Wnt & Notch signalling": "waves",
            "Germline identity": "egg",
        }

    suite_names = list(suites)
    for i in range(0, len(suite_names), 2):
        cols = st.columns(2, gap="medium")
        for col, sname in zip(cols, suite_names[i : i + 2]):
            keys = suites[sname]
            s_ic = suite_icons.get(sname, "dna")
            cards_html = [
                f"<div class='sg-suite-head'><b>{icon(s_ic)} {esc(sname)}</b>"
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
                    f"""<div class="sg-mk" style="--mk-c:{STATUS[level] if level != 'neutral' else BORDER}">
                      <div class="ic" style="background:{STATUS_BG[level]};color:{STATUS[level]}">{icon(s_ic)}</div>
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
        card_title("Features vs baseline" if is_img else "Expression vs control", "activity", "Bars: this sample · ticks: control median ± SD" if not is_img else "z-score per tracked feature")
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
                marker=dict(color=SECONDARY, cornerradius=4),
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
        card_title("Pathway radar", "waves", "50 = control level. Overlay up to three samples.")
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
            fillcolor="rgba(30, 64, 175, 0.14)", line=dict(color=PRIMARY, width=2.4),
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
                                          marker=dict(color="rgba(30,64,175,0.10)", line=dict(width=0))))
            fig_pet.add_trace(go.Barpolar(r=r_fg, theta=theta, width=w, showlegend=False,
                                          marker=dict(color=PRIMARY, line=dict(width=0))))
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
            card_title("Top recommendations", "sparkles")
            recs = []
            for rec_i, (_, rr) in enumerate(plan.head(4).iterrows(), start=1):
                share = (rr["risk_reduction"] / total_gain * 100) if total_gain > 0 else 0.0
                recs.append(
                    f"""<div class="sg-rec"><div class="ic">{rec_i}</div>
                      <div><div class="t">{esc(rr['lever'])}<em>{share:.0f}% of gain</em></div>
                      <div class="s">{esc(rr['action'])}</div></div>
                      <div class="r">−{rr['risk_reduction']:.1f} pts</div></div>"""
                )
            st.markdown("".join(recs) if recs else "<p style='color:#5B6478'>Already near the optimal profile.</p>", unsafe_allow_html=True)

        with card():
            card_title("Before vs after optimisation", "activity")
            fig_ba = go.Figure()
            cats_ba = ["Tumorigenicity", "Longevity"]
            fig_ba.add_trace(go.Bar(y=cats_ba, x=[tumor, longevity], name="Current", orientation="h",
                                    marker=dict(color="#E5E7EB", cornerradius=4), text=[f"{tumor:.0f}%", f"{longevity:.0f}%"], textposition="outside"))
            fig_ba.add_trace(go.Bar(y=cats_ba, x=[opt_tumor, opt_long], name="Optimized", orientation="h",
                                    marker=dict(color=PRIMARY, cornerradius=4), text=[f"{opt_tumor:.0f}%", f"{opt_long:.0f}%"], textposition="outside"))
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
        card_title("Dataset verification", "shield")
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
          <h3>Stemgerm Diagnostic Report</h3>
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

        with st.expander("Diagnostic report preview (print-ready)", icon=":material/description:", expanded=False):
            st.markdown(report_inner, unsafe_allow_html=True)

        printable = (
            f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Stemgerm Report · {esc(sample)}</title>"
            f"<style>body{{font-family:'Fira Sans',Arial,sans-serif;max-width:860px;margin:30px auto;color:#111827}}</style>"
            f"{CSS}</head><body onload='window.print()'>{report_inner}</body></html>"
        )
        full_json = P.full_report(results, signature, st.session_state.source or "", out["transform"], report_assay)
        if geo:
            full_json["geo"] = {k: geo[k] for k in ("accession", "title", "url", "files", "note")}

        d1, d2, d3, d4 = st.columns(4)
        d1.download_button("Results .csv", P.report_csv(results), f"stemgerm_{signature[:8]}.csv", "text/csv", icon=":material/table:", width="stretch")
        d2.download_button("Report .json", json.dumps(full_json, indent=2, default=str), f"stemgerm_{signature[:8]}.json", "application/json", icon=":material/data_object:", width="stretch")
        d3.download_button("QR .png", qr_bytes, f"{report_id}_qr.png", "image/png", icon=":material/qr_code_2:", width="stretch")
        d4.download_button("Print report", printable, f"{report_id}.html", "text/html", icon=":material/print:", width="stretch", type="primary")

# --------------------------------------------------------------------------- #
# Footer
# --------------------------------------------------------------------------- #
st.markdown(
    f"<div class='sg-footer'><span>Stemgerm · {esc(res.runtime.split(' (')[0])} · dataset MD5 <code>{signature[:12]}</code></span>"
    "<span>Research use only. Not a validated clinical diagnostic. Presets are synthetic.</span></div>",
    unsafe_allow_html=True,
)
