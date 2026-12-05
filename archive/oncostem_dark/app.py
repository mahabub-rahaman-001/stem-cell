"""OncoStem: RNA-seq Stem Cell Proliferation & Tumorigenicity Profiler (Streamlit UI).

Visual concept: a fluorescence micrograph. A deep emerald field where every marker
family glows in its own stain colour, so colour always encodes a gene category.
"""
from __future__ import annotations

import base64
import html
import io
import json
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import predictor as P

st.set_page_config(page_title="OncoStem", page_icon="🧬", layout="wide", initial_sidebar_state="expanded")

# --------------------------------------------------------------------------- #
# Design tokens
# --------------------------------------------------------------------------- #
FIELD = "#04241D"        # deep emerald field
GLOW = "#34D399"         # GFP green (primary)
INK = "#E8FFF6"          # text on field
MUTED = "#8DBFAE"
LINE = "rgba(110,231,183,0.18)"
UP, NORMAL, DOWN, IMPUTED = "#FB7185", "#34D399", "#38BDF8", "#64748B"
SAFE, MODERATE, HIGH = "#34D399", "#FBBF24", "#F43F5E"

CAT_COLORS = {  # fluorescent stain colours
    "Pluripotency": "#A78BFA", "Proliferation": "#34D399", "Oncogene": "#F43F5E",
    "Tumor Suppressor": "#38BDF8", "Wnt Signaling": "#FBBF24", "Notch Signaling": "#E879F9",
    "MYC Targets": "#FB923C",
}
STATUS_COLORS = {"Up": UP, "Normal": NORMAL, "Down": DOWN, "Imputed": IMPUTED}
FONT_HEAD = "'Bricolage Grotesque', 'IBM Plex Sans', system-ui, sans-serif"
FONT_BODY = "'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', sans-serif"
FONTS_URL = ("https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,700;"
             "12..96,800&family=IBM+Plex+Sans:ital,wght@0,400;0,500;0,600;1,500;1,600&display=swap")


def fill(template: str, **values) -> str:
    """Replace [[key]] tokens; keeps CSS/JS braces free of f-string escaping."""
    for k, v in values.items():
        template = template.replace(f"[[{k}]]", str(v))
    return template


def esc(x) -> str:
    return html.escape(str(x))


def risk_color(score: float) -> str:
    return SAFE if score < 35 else MODERATE if score < 65 else HIGH


def sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


# --------------------------------------------------------------------------- #
# Global CSS
# --------------------------------------------------------------------------- #
GLOBAL_CSS = """
<style>
@import url('[[fonts]]');
html, body, [data-testid="stAppViewContainer"], [data-testid="stSidebar"] { font-family: [[body]]; }
[data-testid="stAppViewContainer"] {
  background:
    radial-gradient(1200px 600px at 85% -10%, rgba(52,211,153,0.16), transparent 60%),
    radial-gradient(900px 500px at -10% 30%, rgba(56,189,248,0.10), transparent 60%),
    radial-gradient(700px 500px at 60% 110%, rgba(232,121,249,0.08), transparent 60%),
    linear-gradient(180deg, [[field]] 0%, #031A15 100%);
  color: [[ink]];
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebar"] { background: linear-gradient(180deg, #052E25, #031A15); border-right: 1px solid [[line]]; }
.block-container { padding-top: 1.2rem; max-width: 1380px; }
h1, h2, h3, h4 { font-family: [[head]]; letter-spacing: -0.02em; color: [[ink]]; }
h3 { font-weight: 800; margin-top: 1.1rem; }
.os-sub { color: [[muted]]; font-size: 0.95rem; max-width: 72ch; margin: -0.4rem 0 0.9rem 0; }

/* Glass surfaces: any st.container whose key starts with "glass" or "sel_" */
div[class*="st-key-glass"], div[class*="st-key-sel_"] {
  background: linear-gradient(160deg, rgba(16,185,129,0.10), rgba(4,36,29,0.55));
  border: 1px solid [[line]]; border-radius: 18px; padding: 1rem 1.1rem 1.05rem;
  backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.05);
}
/* Selector cards */
div[class*="st-key-sel_"] { transition: border-color .25s, box-shadow .25s, transform .25s; }
div[class*="st-key-sel_"]:hover { border-color: rgba(52,211,153,0.5); transform: translateY(-2px); }
div[class*="st-key-sel_"][class*="_on"] {
  border-color: [[glow]];
  box-shadow: 0 0 0 1px rgba(52,211,153,0.6), 0 0 32px rgba(52,211,153,0.28), inset 0 0 40px rgba(52,211,153,0.08);
}
.sel-head { display:flex; align-items:center; gap:.75rem; }
.sel-icon { font-size: 1.7rem; width: 3rem; height: 3rem; border-radius: 14px; display:grid; place-items:center; flex:none;
  background: radial-gradient(circle at 30% 30%, rgba(52,211,153,0.35), rgba(5,150,105,0.08)); border:1px solid [[line]]; }
.sel-title { font-family: [[head]]; font-weight: 700; font-size: 1.12rem; line-height: 1.15; }
.sel-detail { color: [[muted]]; font-size: .84rem; margin-top: .15rem; }
.sel-badge { display:inline-block; margin-top:.6rem; padding:.12rem .55rem; border-radius:999px; font-size:.72rem;
  font-weight:600; color:#A7F3D0; background: rgba(52,211,153,0.12); border:1px solid rgba(52,211,153,0.3); }
div[class*="st-key-sel_"][class*="_on"] .sel-badge { color:#04241D; background:[[glow]]; }

/* Buttons */
.stButton > button, .stDownloadButton > button {
  border-radius: 12px; border: 1px solid rgba(52,211,153,0.35); background: rgba(5,150,105,0.16);
  color: [[ink]]; font-weight: 600; transition: background .2s, box-shadow .2s, border-color .2s;
}
.stButton > button:hover, .stDownloadButton > button:hover {
  background: rgba(16,185,129,0.3); border-color: [[glow]]; box-shadow: 0 0 18px rgba(52,211,153,0.35); color: #fff;
}
.stButton > button:focus-visible, .stDownloadButton > button:focus-visible { outline: 2px solid #A7F3D0; outline-offset: 2px; }
.stButton > button:disabled { background: [[glow]]; color: #04241D; border-color: [[glow]]; opacity: 1; }
.stButton > button[kind="primary"] { background: linear-gradient(90deg, #059669, #10B981); border: none; color: #fff; }

/* Tabs */
.stTabs [data-baseweb="tab-list"] { gap: .4rem; border-bottom: 1px solid [[line]]; }
.stTabs [data-baseweb="tab"] { border-radius: 10px 10px 0 0; padding: .5rem 1rem; color: [[muted]]; }
.stTabs [aria-selected="true"] { color: [[ink]]; background: rgba(52,211,153,0.12); }
.stTabs [data-baseweb="tab-highlight"] { background: [[glow]]; }

[data-testid="stAlert"] { border-radius: 14px; }
[data-testid="stExpander"] details { border-radius: 14px; border-color: [[line]]; background: rgba(4,36,29,0.4); }

/* Gene biomarker cards */
.gene-grid { display:grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: .8rem; }
@media (max-width: 900px) { .gene-grid { grid-template-columns: 1fr; } }
.gene-group { border:1px solid [[line]]; border-radius:16px; padding:.75rem .85rem .5rem;
  background: linear-gradient(160deg, rgba(255,255,255,0.035), rgba(4,36,29,0.35)); position:relative; }
.gene-group::before { content:""; position:absolute; inset:12px auto 12px 0; width:3px; border-radius:3px;
  background: var(--c); box-shadow: 0 0 14px var(--c); }
.gg-title { font-family: [[head]]; font-weight:700; font-size:.98rem; margin-bottom:.4rem; color: var(--c); }
.gene-row { position:relative; display:grid; grid-template-columns: 14px 1fr auto; align-items:center; gap:.55rem;
  padding:.42rem .45rem; border-radius:10px; transition: background .2s; cursor: default; outline: none; }
.gene-row:hover, .gene-row:focus { background: rgba(255,255,255,0.06); }
.gene-row:focus-visible { box-shadow: 0 0 0 2px rgba(167,243,208,0.6); }
.dot { width:10px; height:10px; border-radius:50%; background: var(--s); box-shadow: 0 0 10px var(--s); display:inline-block; }
.dot.live { animation: beacon 1.8s ease-out infinite; }
@keyframes beacon { 0% { box-shadow: 0 0 0 0 var(--s); } 70% { box-shadow: 0 0 0 9px transparent; } 100% { box-shadow: 0 0 0 0 transparent; } }
.g-name { font-size:.92rem; line-height:1.15; }
.g-name i { font-weight:600; }
.g-alias { color:[[muted]]; font-size:.76rem; }
.g-comp { color:[[muted]]; font-size:.72rem; margin-top:.1rem; }
.heat { height:6px; border-radius:6px; background: rgba(255,255,255,0.07); margin-top:.3rem; position:relative; }
.heat > span { position:absolute; left:0; top:0; bottom:0; border-radius:6px;
  background: linear-gradient(90deg, rgba(56,189,248,0.9), var(--c)); box-shadow: 0 0 10px var(--c); }
.heat::after { content:""; position:absolute; left:50%; top:-3px; bottom:-3px; width:1px; background: rgba(232,255,246,0.45); }
.g-z { font-variant-numeric: tabular-nums; font-size:.8rem; color:[[muted]]; text-align:right; min-width:3.2rem; }
.g-z b { color: var(--s); font-weight:600; }
.tip { visibility:hidden; opacity:0; position:absolute; z-index:20; left:1.6rem; bottom: calc(100% + 6px); width: 270px;
  background:#052E25; border:1px solid rgba(52,211,153,0.45); border-radius:12px; padding:.6rem .7rem;
  font-size:.8rem; line-height:1.35; color:[[ink]]; box-shadow:0 12px 30px rgba(0,0,0,0.45); transition: opacity .15s; }
.gene-row:hover .tip, .gene-row:focus .tip { visibility:visible; opacity:1; }
.legend-row { display:flex; flex-wrap:wrap; gap:1rem; color:[[muted]]; font-size:.8rem; margin:.6rem 0 .2rem; }
.legend-row span::before { content:""; display:inline-block; width:9px; height:9px; border-radius:50%;
  background: var(--s); box-shadow: 0 0 8px var(--s); margin-right:.4rem; }

/* QR badge */
.qr-badge { text-align:center; }
.qr-frame { display:inline-block; padding:10px; border-radius:18px; background:#fff;
  box-shadow: 0 0 0 1px rgba(52,211,153,0.6), 0 0 36px rgba(52,211,153,0.35); }
.qr-frame img { display:block; }
.verified { display:inline-flex; align-items:center; gap:.5rem; margin:.4rem 0 .6rem; padding:.25rem .8rem;
  border-radius:999px; background: rgba(52,211,153,0.14); border:1px solid rgba(52,211,153,0.45); font-weight:600; font-size:.85rem; }
.hash { font-family: ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace; font-size:.78rem; color:#A7F3D0;
  word-break: break-all; background: rgba(0,0,0,0.25); border-radius:10px; padding:.45rem .6rem; margin-top:.35rem; }
.kv { display:flex; justify-content:space-between; gap:1rem; font-size:.85rem; padding:.4rem 0; border-bottom:1px solid [[line]]; }
.kv span:first-child { color:[[muted]]; }

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
</style>
"""
st.markdown(fill(GLOBAL_CSS, fonts=FONTS_URL, body=FONT_BODY, head=FONT_HEAD, field=FIELD, ink=INK,
                 muted=MUTED, line=LINE, glow=GLOW), unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# Plotly theme
# --------------------------------------------------------------------------- #
def themed(fig: go.Figure, height: int, legend_bottom: bool = False) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=36, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="IBM Plex Sans, system-ui, sans-serif", color="#D1FAE5", size=12),
        hoverlabel=dict(bgcolor="#052E25", bordercolor=GLOW, font=dict(color=INK)),
        legend=(dict(orientation="h", yanchor="top", y=-0.08, x=0.5, xanchor="center") if legend_bottom
                else dict(orientation="h", yanchor="bottom", y=1.02, x=0)),
    )
    fig.update_xaxes(gridcolor="rgba(167,243,208,0.08)", zerolinecolor="rgba(167,243,208,0.25)", linecolor=LINE)
    fig.update_yaxes(gridcolor="rgba(167,243,208,0.08)", zerolinecolor="rgba(167,243,208,0.25)", linecolor=LINE)
    return fig


PLOT_CFG = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]}

# --------------------------------------------------------------------------- #
# State & callbacks
# --------------------------------------------------------------------------- #
ss = st.session_state
for key, default in {"cell_type": "pluripotent", "assay": "bulk", "csv_bytes": None, "source": None,
                     "upload_name": None}.items():
    ss.setdefault(key, default)


def choose_cell_type(ct: str) -> None:
    ss.cell_type = ct


def choose_assay(a: str) -> None:
    ss.assay = a


def load_demo() -> None:
    df, src = P.demo_dataset(ss.cell_type, ss.assay)
    ss.csv_bytes, ss.source = df.to_csv().encode(), src


@st.cache_data(show_spinner="Scoring expression profile…")
def run_analysis(csv_bytes: bytes, assay: str, cell_type: str, runtime: str, model_path: str):
    model, note = None, None
    if runtime == P.RUNTIME_TRAINED:
        model = P.load_trained_model(model_path)
        if model is None:
            note = f"No usable model at “{model_path}”. Showing scores from the Mock Diagnostic Engine instead."
    try:
        out = P.analyse_csv(csv_bytes, assay, cell_type, model)
    except ValueError:
        if model is None:
            raise
        note = "The trained model could not score this data. Showing Mock Diagnostic Engine scores instead."
        out = P.analyse_csv(csv_bytes, assay, cell_type, None)
    except Exception as exc:
        note = f"The trained model could not score this data ({exc}). Showing Mock Diagnostic Engine scores instead."
        out = P.analyse_csv(csv_bytes, assay, cell_type, None)
    out["model_note"] = note
    return out


# --------------------------------------------------------------------------- #
# Sidebar
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.markdown(f"""
    <div style="display:flex;align-items:center;gap:.65rem;margin-bottom:.2rem">
      <svg width="38" height="38" viewBox="0 0 40 40" aria-hidden="true">
        <defs><radialGradient id="lg" cx="35%" cy="35%"><stop offset="0" stop-color="#A7F3D0"/><stop offset="1" stop-color="#059669"/></radialGradient></defs>
        <circle cx="20" cy="20" r="18" fill="url(#lg)"/><circle cx="17" cy="17" r="7" fill="#04241D" opacity=".85"/>
        <circle cx="15.5" cy="15.5" r="2.4" fill="#A78BFA"/>
      </svg>
      <div><div style="font-family:{FONT_HEAD};font-weight:800;font-size:1.35rem;line-height:1">OncoStem</div>
      <div style="color:{MUTED};font-size:.75rem;margin-top:.2rem">RNA-seq Stem Cell Proliferation &amp; Tumorigenicity Profiler</div></div>
    </div>""", unsafe_allow_html=True)
    st.divider()

    st.markdown("**Expression data**")
    up = st.file_uploader("Upload an RNA-seq CSV", type=["csv", "tsv", "txt"],
                          help="Gene symbols as rows or columns. Bulk: counts, TPM or log2 CPM/TPM. "
                               "Single-cell: a UMI count matrix with one column per cell.")
    if up is not None and ss.upload_name != (up.name, up.size):
        ss.csv_bytes, ss.source, ss.upload_name = up.getvalue(), f"Upload: {up.name}", (up.name, up.size)
    st.button("Load demo data", on_click=load_demo, width="stretch", type="primary", key="demo_side")
    st.caption(f"Demo data matches your selection: {P.CELL_TYPES[ss.cell_type]['label']}, "
               f"{P.ASSAYS[ss.assay]['label']}.")

    st.markdown("**Model runtime**")
    runtime = st.selectbox("Model runtime", [P.RUNTIME_TRAINED, P.RUNTIME_MOCK], index=1, label_visibility="collapsed")
    model_path = "oncostem_model.pkl"
    if runtime == P.RUNTIME_TRAINED:
        model_path = st.text_input("Model file", value="oncostem_model.pkl",
                                   help="A .pkl/.joblib estimator or a .json linear model.")

    st.markdown("**Input format**")
    template = P.template_csv()
    with st.expander("Preview the CSV template"):
        st.dataframe(pd.read_csv(io.StringIO(template)), hide_index=True, height=230)
        st.caption("One row per gene, one column per sample. OCT4, Ki-67 and other aliases are recognised.")
    st.download_button("Download CSV template", template, "oncostem_template.csv", "text/csv", width="stretch")
    st.divider()
    st.caption("Research use only. Not a clinical diagnostic. Mock-engine scores come from a transparent heuristic, "
               "not a trained model.")


# --------------------------------------------------------------------------- #
# Analysis (runs before the hero so the status cards are live)
# --------------------------------------------------------------------------- #
analysis, parse_error = None, None
if ss.csv_bytes is not None:
    try:
        analysis = run_analysis(ss.csv_bytes, ss.assay, ss.cell_type, runtime, model_path)
    except ValueError as exc:
        parse_error = str(exc)

signature = P.data_signature(ss.csv_bytes) if ss.csv_bytes else None


# --------------------------------------------------------------------------- #
# Hero
# --------------------------------------------------------------------------- #
def helix_svg(n: int = 30) -> str:
    rungs = []
    for i in range(n):
        x = 30 + i * 17
        rungs.append(
            f'<g class="rung" style="animation-delay:{-i * 0.16:.2f}s">'
            f'<line x1="{x}" y1="62" x2="{x}" y2="158" stroke="url(#rungGrad)" stroke-width="2.2" opacity=".55"/>'
            f'<circle cx="{x}" cy="62" r="5.2" fill="#34D399"/><circle cx="{x}" cy="158" r="5.2" fill="#38BDF8"/></g>')
    return "".join(rungs)


def hero_html(status: list[tuple[str, str, str]]) -> str:
    chips = "".join(
        f'<div class="chip"><div class="k">{esc(k)}</div><div class="v" style="color:{c}">{esc(v)}</div></div>'
        for k, v, c in status)
    tpl = """<!doctype html><html><head><link href="[[fonts]]" rel="stylesheet"><style>
    * { box-sizing:border-box; margin:0; }
    body { font-family:[[body]]; color:#E8FFF6; background:transparent; overflow:hidden; }
    .wrap { position:relative; border-radius:24px; padding:2px; height:292px;
      background: linear-gradient(120deg, #34D399, #059669, #38BDF8, #A78BFA, #34D399); background-size:300% 300%;
      animation: border 12s linear infinite; }
    @keyframes border { 0%{background-position:0% 50%} 100%{background-position:300% 50%} }
    .hero { position:relative; height:100%; border-radius:22px; overflow:hidden; display:flex; align-items:stretch;
      background: radial-gradient(600px 300px at 80% 40%, rgba(52,211,153,.22), transparent 70%),
                  radial-gradient(400px 260px at 95% 100%, rgba(56,189,248,.16), transparent 70%),
                  linear-gradient(135deg, #063A2F 0%, #04241D 55%, #031A15 100%); }
    .copy { position:relative; z-index:2; padding:30px 34px 26px; flex: 1 1 52%; display:flex; flex-direction:column; }
    h1 { font-family:[[head]]; font-weight:800; font-size:60px; line-height:.95; letter-spacing:-.035em;
      background: linear-gradient(95deg, #ECFDF5 10%, #6EE7B7 55%, #38BDF8 100%); -webkit-background-clip:text;
      background-clip:text; color:transparent; padding-bottom:4px; }
    p { color:#A7D9C6; font-size:15.5px; line-height:1.5; max-width:44ch; margin-top:10px; }
    .chips { display:flex; flex-wrap:wrap; gap:10px; margin-top:auto; }
    .chip { background: rgba(4,36,29,.6); border:1px solid rgba(110,231,183,.22); border-radius:14px; padding:8px 12px;
      backdrop-filter: blur(8px); min-width:112px; }
    .chip .k { font-size:11.5px; color:#8DBFAE; }
    .chip .v { font-size:14px; font-weight:600; margin-top:2px; white-space:nowrap; }
    .art { position:absolute; right:0; top:0; bottom:0; width:50%; z-index:1; }
    .art svg { width:100%; height:100%; }
    .rung { transform-box: fill-box; transform-origin: center; animation: twist 4.8s ease-in-out infinite; }
    @keyframes twist { 0%{transform:scaleY(1)} 50%{transform:scaleY(-1)} 100%{transform:scaleY(1)} }
    .cell { animation: drift 14s ease-in-out infinite alternate; }
    .cell:nth-child(2){ animation-duration:18s } .cell:nth-child(3){ animation-duration:22s }
    @keyframes drift { from { transform: translate(0,0) } to { transform: translate(-26px, 18px) } }
    .fade { position:absolute; inset:0; background: linear-gradient(90deg, #04241D 0%, rgba(4,36,29,.92) 46%, rgba(4,36,29,.3) 60%, transparent 70%); z-index:1; }
    @media (max-width: 760px) { .art { opacity:.35; width:100% } h1 { font-size:44px } .chip { min-width:0 } }
    @media (prefers-reduced-motion: reduce) { .wrap, .rung, .cell { animation:none } }
    </style></head><body><div class="wrap"><div class="hero">
      <div class="art" aria-hidden="true"><svg viewBox="0 0 560 230" preserveAspectRatio="xMidYMid slice">
        <defs>
          <linearGradient id="rungGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#34D399"/><stop offset="1" stop-color="#38BDF8"/></linearGradient>
          <radialGradient id="cellA" cx="40%" cy="40%"><stop offset="0" stop-color="#A78BFA" stop-opacity=".55"/><stop offset=".55" stop-color="#34D399" stop-opacity=".18"/><stop offset="1" stop-color="#34D399" stop-opacity="0"/></radialGradient>
          <radialGradient id="cellB" cx="40%" cy="40%"><stop offset="0" stop-color="#F43F5E" stop-opacity=".45"/><stop offset="1" stop-color="#F43F5E" stop-opacity="0"/></radialGradient>
          <filter id="soft"><feGaussianBlur stdDeviation="1.2"/></filter>
        </defs>
        <g><circle class="cell" cx="470" cy="40" r="46" fill="url(#cellA)"/>
           <circle class="cell" cx="120" cy="200" r="38" fill="url(#cellB)"/>
           <circle class="cell" cx="530" cy="190" r="30" fill="url(#cellA)"/></g>
        <g filter="url(#soft)" opacity=".35" transform="translate(0,6)">[[helix]]</g>
        <g>[[helix]]</g>
      </svg></div>
      <div class="fade"></div>
      <div class="copy">
        <h1>OncoStem</h1>
        <p>Estimates how fast a stem cell population is growing and how likely it is to form tumours,
           from RNA-seq expression of 25 stemness, cell-cycle and oncogenic markers.</p>
        <div class="chips">[[chips]]</div>
      </div>
    </div></div></body></html>"""
    return fill(tpl, fonts=FONTS_URL, body=FONT_BODY, head=FONT_HEAD, helix=helix_svg(), chips=chips)


ct_info, assay_info = P.CELL_TYPES[ss.cell_type], P.ASSAYS[ss.assay]
if analysis:
    res0 = analysis["results"]
    worst = max(res0, key=lambda r: r.risk_score)
    sc0 = analysis["sc"]
    status = [
        ("Engine", "Trained model" if res0[0].runtime == P.RUNTIME_TRAINED else "Mock engine", "#A7F3D0"),
        ("Cell type", ct_info["label"], "#C4B5FD"),
        ("Assay", f"scRNA, {sc0.n_cells:,} cells" if sc0 else "Bulk RNA-seq", "#7DD3FC"),
        ("Markers found", f"{len(analysis['present'])} of {len(P.PANEL_GENES)}", "#FDE68A"),
        ("Highest risk", f"{worst.risk_score:.0f}% in {worst.sample}", risk_color(worst.risk_score)),
    ]
else:
    status = [("Engine", "Mock engine" if runtime == P.RUNTIME_MOCK else "Trained model", "#A7F3D0"),
              ("Cell type", ct_info["label"], "#C4B5FD"), ("Assay", assay_info["label"], "#7DD3FC"),
              ("Data", "Waiting for a sample", "#8DBFAE")]
st.iframe(hero_html(status), height=300)

# --------------------------------------------------------------------------- #
# Cell type & assay selectors
# --------------------------------------------------------------------------- #
st.markdown("### What are you profiling?")
st.markdown('<p class="os-sub">Pick the cell population and the kind of RNA-seq data. The cell type sets the '
            'healthy reference that every marker is compared against.</p>', unsafe_allow_html=True)

ct_cols = st.columns(3)
for col, (key, info) in zip(ct_cols, P.CELL_TYPES.items()):
    on = ss.cell_type == key
    with col, st.container(key=f"sel_ct_{key}_{'on' if on else 'off'}"):
        st.markdown(f"""<div class="sel-head"><div class="sel-icon">{info['icon']}</div>
            <div><div class="sel-title">{esc(info['label'])}</div><div class="sel-detail">{esc(info['detail'])}</div></div></div>
            <span class="sel-badge">{esc(info['badge'])}</span>""", unsafe_allow_html=True)
        st.button("Selected" if on else f"Profile {info['label']}", key=f"btn_ct_{key}", disabled=on,
                  on_click=choose_cell_type, args=(key,), width="stretch")

as_cols = st.columns(2)
for col, (key, info) in zip(as_cols, P.ASSAYS.items()):
    on = ss.assay == key
    with col, st.container(key=f"sel_as_{key}_{'on' if on else 'off'}"):
        st.markdown(f"""<div class="sel-head"><div class="sel-icon">{info['icon']}</div>
            <div><div class="sel-title">{esc(info['label'])}</div><div class="sel-detail">{esc(info['detail'])}</div></div></div>""",
                    unsafe_allow_html=True)
        st.button("Selected" if on else f"Use {info['label']}", key=f"btn_as_{key}", disabled=on,
                  on_click=choose_assay, args=(key,), width="stretch")

# --------------------------------------------------------------------------- #
# Empty / error states
# --------------------------------------------------------------------------- #
if parse_error:
    st.error(f"This file could not be read. {parse_error}", icon="🧾")
if analysis is None:
    with st.container(key="glass_empty"):
        st.markdown(f"""<div style="display:flex;gap:1.2rem;align-items:center;flex-wrap:wrap">
          <div style="font-size:2.4rem">🧫</div>
          <div style="flex:1;min-width:260px"><div style="font-family:{FONT_HEAD};font-weight:700;font-size:1.2rem">
          No sample loaded yet</div><div style="color:{MUTED};margin-top:.2rem">Upload an RNA-seq CSV in the sidebar,
          or load demo data for {esc(ct_info['label'])} ({esc(assay_info['label'])}) to see the full dashboard.</div></div></div>""",
                    unsafe_allow_html=True)
        st.button("Load demo data", on_click=load_demo, type="primary", key="demo_main")
    st.stop()

results = analysis["results"]
names = [r.sample for r in results]

# --------------------------------------------------------------------------- #
# Scores
# --------------------------------------------------------------------------- #
st.markdown("### Growth and cancer risk")
h_l, h_r = st.columns([3, 1.2])
with h_l:
    st.markdown(f'<p class="os-sub">{esc(ss.source)}. {len(results)} sample{"s" if len(results) > 1 else ""} '
                f'scored against the healthy {esc(ct_info["label"])} reference. {esc(analysis["transform"])}.</p>',
                unsafe_allow_html=True)
with h_r:
    active = st.selectbox("Sample shown", names) if len(names) > 1 else names[0]
res = results[names.index(active)]

if analysis["model_note"]:
    st.warning(analysis["model_note"], icon="⚠️")
if analysis["missing"]:
    missing_txt = ", ".join(P.GENE_INFO[g][0] + (f" ({g})" if P.GENE_INFO[g][0] != g else "") for g in analysis["missing"])
    st.warning(f"**{len(analysis['missing'])} core markers are missing:** {missing_txt}. Scores use the markers that "
               "are present; each missing gene is set to its healthy reference level, so it neither raises nor "
               "lowers the score.", icon="🧪")
if ss.assay == "bulk" and analysis["shape"][1] > 40:
    st.info(f"This file has {analysis['shape'][1]} columns. If each column is a single cell, choose "
            "Single-cell RNA-seq above so the cells are pooled before scoring.", icon="🔬")


def gauges_html(p: float, r: float, label: str) -> str:
    cx, cy = 130, 128

    def ang(v):
        return -120 + 240 * v / 100

    def pt(a, rad):
        t = math.radians(a)
        return cx + rad * math.sin(t), cy - rad * math.cos(t)

    def arc(a0, a1, rad=96):
        (x0, y0), (x1, y1) = pt(a0, rad), pt(a1, rad)
        return f"M{x0:.2f},{y0:.2f} A{rad},{rad} 0 {1 if a1 - a0 > 180 else 0} 1 {x1:.2f},{y1:.2f}"

    def ticks():
        out = []
        for i in range(0, 101, 5):
            major = i % 25 == 0
            (x1, y1), (x2, y2) = pt(ang(i), 112 if major else 115), pt(ang(i), 122 if major else 120)
            out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                       f'stroke="rgba(167,243,208,{0.7 if major else 0.3})" stroke-width="{2 if major else 1}"/>')
        for v in (0, 50, 100):
            x, y = pt(ang(v), 136)
            out.append(f'<text x="{x:.1f}" y="{y + 4:.1f}" text-anchor="middle" class="tl">{v}</text>')
        return "".join(out)

    full = arc(-120, 120)
    bands = (f'<path d="{arc(-120, ang(35), 108)}" stroke="{SAFE}" class="band"/>'
             f'<path d="{arc(ang(35), ang(65), 108)}" stroke="{MODERATE}" class="band"/>'
             f'<path d="{arc(ang(65), 120, 108)}" stroke="{HIGH}" class="band"/>')

    def dial(gid, value, title, stroke, band_html, badge, badge_color, hint):
        return f"""
        <div class="g">
          <svg viewBox="-12 -16 284 222" role="img" aria-label="{title}: {value:.1f} percent">
            <defs>
              <linearGradient id="pg" x1="0" x2="1"><stop offset="0" stop-color="#38BDF8"/><stop offset="1" stop-color="#34D399"/></linearGradient>
              <filter id="glow{gid}" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4" result="b"/>
                <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
            </defs>
            <path d="{full}" class="track"/>
            {band_html}
            {ticks()}
            <path d="{full}" pathLength="100" class="val" stroke="{stroke}" filter="url(#glow{gid})" style="--off:{100 - value:.2f}"/>
            <g class="needle" style="--to:{ang(value):.2f}deg">
              <line x1="{cx}" y1="{cy}" x2="{cx}" y2="46" stroke="#E8FFF6" stroke-width="3" stroke-linecap="round"/>
              <circle cx="{cx}" cy="46" r="4.5" fill="{badge_color}" filter="url(#glow{gid})"/>
            </g>
            <circle cx="{cx}" cy="{cy}" r="11" fill="#04241D" stroke="{badge_color}" stroke-width="2.5"/>
            <text x="{cx}" y="174" text-anchor="middle" class="num" data-to="{value:.1f}">{value:.1f}%</text>
          </svg>
          <div class="title">{title}</div>
          <div class="badge" style="--b:{badge_color}"><i></i>{badge}</div>
          <div class="hint">{hint}</div>
        </div>"""

    p_badge = "Rapid expansion" if p >= 70 else "Active growth" if p >= 40 else "Slow growth"
    tpl = """<!doctype html><html><head><link href="[[fonts]]" rel="stylesheet"><style>
    * { box-sizing:border-box; margin:0 }
    body { font-family:[[body]]; color:#E8FFF6; background:transparent; }
    .row { display:grid; grid-template-columns: 1fr 1fr; gap:18px; }
    @media (max-width:700px) { .row { grid-template-columns:1fr } }
    .g { position:relative; text-align:center; padding:14px 12px 16px; border-radius:22px;
      background: radial-gradient(320px 200px at 50% 45%, rgba(52,211,153,.12), transparent 70%),
                  linear-gradient(160deg, rgba(16,185,129,.10), rgba(4,36,29,.6));
      border:1px solid rgba(110,231,183,.2); }
    svg { width:100%; max-width:320px; height:auto; display:block; margin:0 auto; overflow:visible }
    .track { fill:none; stroke:rgba(255,255,255,.07); stroke-width:16; stroke-linecap:round }
    .band { fill:none; stroke-width:3; opacity:.7 }
    .val { fill:none; stroke-width:16; stroke-linecap:round; stroke-dasharray:100; stroke-dashoffset:var(--off);
      animation: fillArc 1.9s cubic-bezier(.22,1,.36,1) both; }
    @keyframes fillArc { from { stroke-dashoffset:100 } to { stroke-dashoffset:var(--off) } }
    .needle { transform-origin:130px 128px; transform: rotate(var(--to));
      animation: sweep 2.1s cubic-bezier(.34,1.45,.64,1) both; }
    @keyframes sweep { 0% { transform: rotate(-120deg) } 55% { transform: rotate(120deg) } 100% { transform: rotate(var(--to)) } }
    .tl { fill:#8DBFAE; font-size:11px; font-family:[[body]] }
    .num { fill:#F0FFF8; font-family:[[head]]; font-weight:800; font-size:36px; letter-spacing:-.02em }
    .title { font-family:[[head]]; font-weight:700; font-size:17px; margin-top:2px }
    .badge { display:inline-flex; align-items:center; gap:8px; margin-top:10px; padding:5px 13px; border-radius:999px;
      font-weight:600; font-size:13.5px; color:var(--b); background: color-mix(in srgb, var(--b) 14%, transparent);
      border:1px solid color-mix(in srgb, var(--b) 50%, transparent); }
    .badge i { width:9px; height:9px; border-radius:50%; background:var(--b); animation: pulse 1.6s ease-out infinite; }
    @keyframes pulse { 0% { box-shadow:0 0 0 0 var(--b) } 75% { box-shadow:0 0 0 10px transparent } 100% { box-shadow:0 0 0 0 transparent } }
    .hint { color:#8DBFAE; font-size:12.5px; margin-top:8px }
    @media (prefers-reduced-motion: reduce) { .val, .needle, .badge i { animation:none } }
    </style></head><body><div class="row">[[g1]][[g2]]</div>
    <script>
      if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
        document.querySelectorAll('.num').forEach(el => {
          const to = parseFloat(el.dataset.to); const t0 = performance.now(); const dur = 1900;
          const step = now => { const k = Math.min(1, (now - t0) / dur); const e = 1 - Math.pow(1 - k, 3);
            el.textContent = (to * e).toFixed(1) + '%'; if (k < 1) requestAnimationFrame(step); };
          requestAnimationFrame(step);
        });
      }
    </script></body></html>"""
    return fill(tpl, fonts=FONTS_URL, body=FONT_BODY, head=FONT_HEAD,
                g1=dial("p", p, "Proliferation / Growth Score", "url(#pg)", "", p_badge, "#34D399",
                        "Cell-cycle markers with MYC and Wnt output"),
                g2=dial("r", r, "Tumorigenicity / Cancer Risk Score", risk_color(r), bands, label, risk_color(r),
                        "Safe below 35%, moderate 35–65%, high above 65%"))


st.iframe(gauges_html(res.proliferation_score, res.risk_score, res.risk_label), height=372)

# --------------------------------------------------------------------------- #
# Cell map & biomarker cards
# --------------------------------------------------------------------------- #
st.markdown("### Where the markers act in the cell")
st.markdown('<p class="os-sub">Each core marker sits in the compartment where its protein works. Colour shows its '
            'level against the healthy reference, and hovering a marker explains what it does. The flow lines '
            'brighten as Wnt and Notch signalling into the nucleus gets stronger.</p>', unsafe_allow_html=True)

CELL_POS = {  # (x, y) in the 600 x 440 cell drawing
    "POU5F1": (205, 168), "SOX2": (285, 132), "NANOG": (360, 178), "MKI67": (222, 248), "MYC": (318, 238),
    "TP53": (268, 300), "HES1": (372, 268), "CCND1": (102, 300), "CTNNB1": (120, 150), "AXIN2": (200, 382),
    "BCL2": (476, 318), "NOTCH1": (520, 92),
}


def cell_map_html(r: P.SampleResult) -> str:
    gm = r.gene_metrics.set_index("gene")
    nodes, tips = [], {}
    for g, (x, y) in CELL_POS.items():
        row = gm.loc[g]
        status, z = row["status"], float(row["z_score"])
        color = STATUS_COLORS[status]
        mag = min(abs(z), 3) / 3
        rad = 9 + 7 * mag
        alias = P.GENE_INFO[g][0]
        dash = ' stroke-dasharray="3 3"' if status == "Imputed" else ""
        nodes.append(f"""<g class="node" tabindex="0" data-g="{g}" transform="translate({x},{y})">
          <circle class="halo" r="{rad:.1f}" fill="{color}" style="animation-duration:{3.2 - 1.8 * mag:.2f}s"/>
          <circle r="{rad:.1f}" fill="{color}" fill-opacity=".9" stroke="#E8FFF6" stroke-opacity=".7" stroke-width="1.4"{dash} filter="url(#ng)"/>
          <text y="{-rad - 7:.0f}" text-anchor="middle" class="lbl">{esc(alias)}</text></g>""")
        tips[g] = {"name": g, "alias": alias, "comp": P.GENE_INFO[g][1], "desc": P.GENE_INFO[g][2],
                   "z": z, "status": status, "color": color, "cat": P.GENE_CATEGORY[g]}
    tpl = """<!doctype html><html><head><link href="[[fonts]]" rel="stylesheet"><style>
    * { box-sizing:border-box; margin:0 } body { font-family:[[body]]; color:#E8FFF6; background:transparent; }
    .frame { position:relative; border-radius:22px; overflow:hidden; border:1px solid rgba(110,231,183,.2);
      background: radial-gradient(500px 360px at 50% 50%, #063A2F, #021410 80%); }
    svg { width:100%; height:auto; display:block }
    .lbl { font-family:[[body]]; font-style:italic; font-weight:600; font-size:13px; fill:#F0FFF8;
      paint-order:stroke; stroke:#021410; stroke-width:4px; }
    .comp { font-family:[[head]]; font-size:12px; fill:rgba(167,243,208,.6); }
    .node { cursor:pointer; outline:none } .node:focus .lbl, .node:hover .lbl { fill:#fff; font-size:14px }
    .halo { opacity:0; transform-box:fill-box; transform-origin:center; animation: halo 2.4s ease-out infinite; }
    @keyframes halo { 0% { opacity:.55; transform:scale(1) } 100% { opacity:0; transform:scale(2.6) } }
    .flow { fill:none; stroke-width:2.4; stroke-dasharray:6 8; animation: flow 1.6s linear infinite; }
    @keyframes flow { to { stroke-dashoffset:-28 } }
    .membrane { animation: breathe 7s ease-in-out infinite; transform-origin:300px 220px; }
    @keyframes breathe { 50% { transform: scale(1.012) } }
    #tip { position:absolute; pointer-events:none; opacity:0; transition:opacity .15s; width:260px; z-index:5;
      background:rgba(5,46,37,.96); border:1px solid rgba(52,211,153,.5); border-radius:14px; padding:10px 12px;
      font-size:12.5px; line-height:1.4; box-shadow:0 14px 30px rgba(0,0,0,.5) }
    #tip h4 { font-family:[[head]]; font-size:15px; margin-bottom:2px } #tip h4 i { font-weight:700 }
    #tip .m { color:#8DBFAE; font-size:11.5px; margin-bottom:6px }
    #tip .s { display:inline-block; margin-top:6px; padding:2px 8px; border-radius:999px; font-weight:600; font-size:11.5px }
    .legend { position:absolute; left:14px; bottom:10px; display:flex; gap:12px; flex-wrap:wrap; font-size:11.5px; color:#A7D9C6 }
    .legend span::before { content:""; display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:5px;
      background:var(--c); box-shadow:0 0 8px var(--c) }
    @media (prefers-reduced-motion: reduce) { .halo, .flow, .membrane { animation:none } }
    </style></head><body><div class="frame">
    <svg viewBox="0 0 600 450" role="img" aria-label="Cell diagram with marker genes placed by compartment">
      <defs>
        <radialGradient id="cyto" cx="45%" cy="45%"><stop offset="0" stop-color="#0B4D3E"/><stop offset=".8" stop-color="#06342A"/><stop offset="1" stop-color="#0A5A47"/></radialGradient>
        <radialGradient id="nuc" cx="45%" cy="40%"><stop offset="0" stop-color="#6D5BD0" stop-opacity=".55"/><stop offset=".7" stop-color="#3B3590" stop-opacity=".35"/><stop offset="1" stop-color="#7C6FF0" stop-opacity=".25"/></radialGradient>
        <filter id="mglow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
        <filter id="ng" x="-80%" y="-80%" width="260%" height="260%"><feGaussianBlur stdDeviation="3.5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
        <pattern id="speck" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="4" cy="6" r="1" fill="#6EE7B7" opacity=".18"/><circle cx="15" cy="16" r=".8" fill="#A7F3D0" opacity=".14"/></pattern>
      </defs>
      <g class="membrane">
        <ellipse cx="300" cy="220" rx="282" ry="202" fill="url(#cyto)" stroke="#34D399" stroke-width="3" filter="url(#mglow)" opacity=".95"/>
        <ellipse cx="300" cy="220" rx="282" ry="202" fill="url(#speck)"/>
        <ellipse cx="300" cy="220" rx="272" ry="192" fill="none" stroke="#6EE7B7" stroke-opacity=".25" stroke-dasharray="2 6"/>
      </g>
      <path d="M90 230 C 130 200, 160 260, 200 235 S 260 330, 230 360" stroke="#34D399" stroke-opacity=".14" stroke-width="7" fill="none"/>
      <path d="M430 380 C 400 350, 440 330, 410 300" stroke="#34D399" stroke-opacity=".14" stroke-width="7" fill="none"/>
      <g transform="translate(476,318) rotate(-20)"><ellipse rx="40" ry="20" fill="#7C2D12" fill-opacity=".55" stroke="#FB923C" stroke-width="2"/>
        <path d="M-28 0 q7 -14 14 0 t14 0 t14 0 t14 0" stroke="#FDBA74" stroke-opacity=".7" fill="none" stroke-width="1.6"/></g>
      <g transform="translate(470,170) rotate(25)"><ellipse rx="30" ry="15" fill="#7C2D12" fill-opacity=".4" stroke="#FB923C" stroke-opacity=".7" stroke-width="1.6"/>
        <path d="M-20 0 q5 -10 10 0 t10 0 t10 0 t10 0" stroke="#FDBA74" stroke-opacity=".5" fill="none" stroke-width="1.3"/></g>
      <ellipse cx="285" cy="215" rx="132" ry="112" fill="url(#nuc)" stroke="#A5B4FC" stroke-width="2.2" filter="url(#mglow)"/>
      <ellipse cx="285" cy="215" rx="132" ry="112" fill="none" stroke="#C7D2FE" stroke-opacity=".35" stroke-dasharray="1 7" stroke-width="3"/>
      <circle cx="318" cy="186" r="20" fill="#A78BFA" fill-opacity=".22"/>
      <path class="flow" d="M120 150 C 150 140, 160 160, 190 172" stroke="#FBBF24" stroke-opacity="[[wnt]]"/>
      <path class="flow" d="M512 104 C 470 150, 430 220, 384 260" stroke="#E879F9" stroke-opacity="[[notch]]"/>
      <g transform="translate(520,92) rotate(35)"><rect x="-6" y="-26" width="12" height="40" rx="5" fill="#E879F9" fill-opacity=".35" stroke="#E879F9" stroke-width="1.4"/></g>
      <text x="285" y="112" text-anchor="middle" class="comp">Nucleus</text>
      <text x="56" y="236" class="comp">Cytoplasm</text>
      <text x="436" y="366" class="comp">Mitochondrion</text>
      <text x="440" y="44" class="comp">Plasma membrane</text>
      [[nodes]]
    </svg>
    <div class="legend"><span style="--c:[[up]]">Above reference</span><span style="--c:[[normal]]">Within reference</span>
      <span style="--c:[[down]]">Below reference</span><span style="--c:[[imp]]">Missing, imputed</span></div>
    <div id="tip"></div></div>
    <script>
      const T = [[tips]]; const tip = document.getElementById('tip'); const frame = document.querySelector('.frame');
      const words = {Up:'Above reference', Down:'Below reference', Normal:'Within reference', Imputed:'Missing, imputed'};
      function show(node) {
        const d = T[node.dataset.g]; const fr = frame.getBoundingClientRect(); const b = node.getBoundingClientRect();
        tip.innerHTML = `<h4><i>${d.name}</i>${d.alias !== d.name ? ', ' + d.alias : ''}</h4>
          <div class="m">${d.cat}, ${d.comp.toLowerCase()}</div>${d.desc}<br>
          <span class="s" style="color:${d.color};border:1px solid ${d.color}">${words[d.status]}, z = ${d.z.toFixed(2)}</span>`;
        let x = b.left - fr.left + b.width / 2 + 14, y = b.top - fr.top - 10;
        if (x + 270 > fr.width) x = b.left - fr.left - 274; if (y + 150 > fr.height) y = fr.height - 160;
        tip.style.left = Math.max(6, x) + 'px'; tip.style.top = Math.max(6, y) + 'px'; tip.style.opacity = 1;
      }
      document.querySelectorAll('.node').forEach(n => {
        n.addEventListener('mouseenter', () => show(n)); n.addEventListener('focus', () => show(n));
        n.addEventListener('mouseleave', () => tip.style.opacity = 0); n.addEventListener('blur', () => tip.style.opacity = 0);
      });
    </script></body></html>"""
    return fill(tpl, fonts=FONTS_URL, body=FONT_BODY, head=FONT_HEAD, nodes="".join(nodes),
                tips=json.dumps(tips), wnt=f"{0.15 + 0.85 * r.pathways['Wnt Signaling'] / 100:.2f}",
                notch=f"{0.15 + 0.85 * r.pathways['Notch Signaling'] / 100:.2f}",
                up=UP, normal=NORMAL, down=DOWN, imp=IMPUTED)


GENE_GROUPS = [
    ("Pluripotency suite", "Pluripotency", ["POU5F1", "SOX2", "NANOG"]),
    ("Proliferation and cycle", "Proliferation", ["MKI67", "CCND1"]),
    ("Oncogenes and suppressors", "Oncogene", ["MYC", "BCL2", "TP53"]),
    ("Wnt and Notch signalling", "Notch Signaling", ["CTNNB1", "AXIN2", "NOTCH1", "HES1"]),
]
COMP_ICON = {"Nucleus": "◉", "Cytoplasm": "◌", "Membrane": "⊂", "Mitochondria": "⬭"}


def gene_cards_html(r: P.SampleResult) -> str:
    gm = r.gene_metrics.set_index("gene")
    groups = []
    for title, cat, genes in GENE_GROUPS:
        rows = []
        for g in genes:
            row = gm.loc[g]
            status, z = row["status"], float(row["z_score"])
            alias, comp, desc = P.GENE_INFO[g]
            c = CAT_COLORS[P.GENE_CATEGORY[g]]
            name = f"<i>{g}</i>" + (f" <span class='g-alias'>{esc(alias)}</span>" if alias != g else "")
            expr = ("Not in the file, imputed at the reference level" if status == "Imputed"
                    else f"log2 {row['log2_expression']:.2f} against a reference of {row['baseline_median']:.1f}")
            rows.append(
                f'<div class="gene-row" tabindex="0" style="--c:{c};--s:{STATUS_COLORS[status]}">'
                f'<div class="dot{" live" if status in ("Up", "Down") else ""}"></div>'
                f'<div><div class="g-name">{name}</div><div class="g-comp">{COMP_ICON[comp]} {comp}</div>'
                f'<div class="heat"><span style="width:{100 * sigmoid(0.9 * z):.0f}%"></span></div></div>'
                f'<div class="g-z"><b>{"+" if z > 0 else ""}{z:.1f}</b> z</div>'
                f'<div class="tip"><b><i>{g}</i></b>{(", " + esc(alias)) if alias != g else ""}<br>'
                f'<span style="color:{MUTED}">{P.GENE_CATEGORY[g]}, {comp.lower()}</span><br>{esc(desc)}<br>'
                f'<span style="color:{STATUS_COLORS[status]}">{expr}</span></div></div>')
        groups.append(f'<div class="gene-group" style="--c:{CAT_COLORS[cat]}"><div class="gg-title">{title}</div>'
                      f'{"".join(rows)}</div>')
    legend = (f'<div class="legend-row"><span style="--s:{UP}">Above reference</span><span style="--s:{NORMAL}">'
              f'Within reference</span><span style="--s:{DOWN}">Below reference</span><span style="--s:{IMPUTED}">'
              f'Missing, imputed</span></div>')
    return f'<div class="gene-grid">{"".join(groups)}</div>{legend}'


m_l, m_r = st.columns([1.08, 1])
with m_l:
    st.iframe(cell_map_html(res), height=478)
with m_r:
    st.markdown(gene_cards_html(res), unsafe_allow_html=True)

# --------------------------------------------------------------------------- #
# Analytics tabs
# --------------------------------------------------------------------------- #
st.markdown("### Expression analytics")
tab_names = ["Biomarker spectrum", "Pathway radar", "Sample comparison"]
if analysis["sc"] is not None:
    tab_names.append("Single-cell view")
tab_names.append("Gene table")
tabs = st.tabs(tab_names)

with tabs[0]:
    gm = res.gene_metrics[res.gene_metrics["status"] != "Imputed"].sort_values("z_score")
    fig = go.Figure(go.Bar(
        x=gm["z_score"], y=[f"<i>{g}</i>" for g in gm["gene"]], orientation="h",
        marker=dict(color=gm["z_score"], cmin=-3, cmax=3, line=dict(width=0),
                    colorscale=[[0, "#0EA5E9"], [0.35, "#38BDF8"], [0.5, "#6EE7B7"], [0.7, "#FBBF24"], [1, "#F43F5E"]],
                    colorbar=dict(title=dict(text="z-score", side="right"), thickness=10, len=0.8, outlinewidth=0)),
        customdata=np.stack([gm["category"], gm["log2_expression"], gm["baseline_median"], gm["alias"]], axis=1),
        hovertemplate="<b>%{y}</b> (%{customdata[3]})<br>%{customdata[0]}<br>z-score %{x:.2f}<br>"
                      "log2 expression %{customdata[1]:.2f}, reference %{customdata[2]:.1f}<extra></extra>",
    ))
    fig.add_vrect(x0=-1, x1=1, fillcolor="rgba(52,211,153,0.07)", line_width=0)
    fig.add_vline(x=0, line_color="rgba(232,255,246,0.6)", line_width=1)
    fig.update_xaxes(title="Change against the healthy reference (z-score)", range=[-4.2, 4.2])
    st.markdown('<p class="os-sub">Bars to the right are higher than in healthy cells of the same type, bars to the '
                'left are lower. The shaded band is the normal range.</p>', unsafe_allow_html=True)
    st.plotly_chart(themed(fig, max(420, 24 * len(gm))), width="stretch", config=PLOT_CFG)


def program_index(r: P.SampleResult, genes: list[str]) -> float:
    z = r.gene_metrics.set_index("gene")["z_score"]
    return round(100 * sigmoid(1.2 * float(z.reindex(genes).mean())), 1)


RADAR_AXES = ["Wnt pathway", "Notch pathway", "MYC targets", "Proliferation", "Pluripotency", "Oncogene drive",
              "Tumour suppression"]


def radar_values(r: P.SampleResult) -> list[float]:
    return [r.pathways["Wnt Signaling"], r.pathways["Notch Signaling"], r.pathways["MYC Targets"],
            program_index(r, ["MKI67", "CCND1", "PCNA", "TOP2A"]),
            program_index(r, ["POU5F1", "SOX2", "NANOG", "LIN28A"]),
            program_index(r, ["MYC", "BCL2"]), program_index(r, ["TP53", "CDKN2A", "PTEN"])]


with tabs[1]:
    radar = go.Figure()
    radar.add_trace(go.Scatterpolar(r=[50] * 8, theta=RADAR_AXES + RADAR_AXES[:1], name="Healthy reference",
                                    line=dict(color="rgba(232,255,246,0.55)", dash="dot", width=1.5)))
    palette = ["#34D399", "#F43F5E", "#38BDF8", "#FBBF24", "#E879F9", "#A78BFA"]
    shown = results if len(results) <= 6 else [res]
    for i, rr in enumerate(shown):
        vals = radar_values(rr)
        color = risk_color(rr.risk_score) if len(shown) == 1 else palette[i % len(palette)]
        radar.add_trace(go.Scatterpolar(
            r=vals + vals[:1], theta=RADAR_AXES + RADAR_AXES[:1], name=rr.sample, fill="toself",
            line=dict(color=color, width=2.5), opacity=0.9 if rr.sample == active else 0.55,
            hovertemplate="%{theta}: %{r:.0f}<extra>" + esc(rr.sample) + "</extra>"))
    radar.update_layout(polar=dict(
        bgcolor="rgba(4,36,29,0.35)",
        radialaxis=dict(range=[0, 100], gridcolor="rgba(167,243,208,0.12)", tickfont=dict(size=9, color=MUTED),
                        tickvals=[25, 50, 75], showline=False, angle=90, tickangle=90),
        angularaxis=dict(gridcolor="rgba(167,243,208,0.15)", linecolor=LINE, rotation=90, direction="clockwise",
                         tickfont=dict(size=12.5, color="#D1FAE5"))))
    c1, c2 = st.columns([1.5, 1])
    with c1:
        st.plotly_chart(themed(radar, 470, legend_bottom=True).update_layout(margin=dict(l=60, r=60, t=40, b=40)),
                        width="stretch", config=PLOT_CFG)
    with c2:
        st.markdown('<p class="os-sub" style="margin-top:1rem">Each axis is an activity index where 50 equals the '
                    'healthy reference. The three signalling axes, Wnt, Notch and MYC targets, feed the growth and '
                    'risk scores directly.</p>', unsafe_allow_html=True)
        for k, v in res.pathways.items():
            c = CAT_COLORS[k]
            st.markdown(f"""<div style="margin:.7rem 0"><div style="display:flex;justify-content:space-between">
              <span style="font-weight:600">{k}</span><span style="color:{c};font-weight:700">{v:.0f}</span></div>
              <div class="heat" style="--c:{c};height:9px"><span style="width:{v:.0f}%"></span></div></div>""",
                        unsafe_allow_html=True)

with tabs[2]:
    if len(results) < 2:
        st.markdown('<p class="os-sub">Comparison needs two or more samples. Upload a CSV with one column per sample, '
                    'or load bulk demo data.</p>', unsafe_allow_html=True)
    else:
        comp = P.results_to_frame(results)
        gb = go.Figure()
        gb.add_bar(x=comp["sample"], y=comp["proliferation_score"], name="Proliferation",
                   marker=dict(color="#38BDF8", line=dict(width=0)), texttemplate="%{y:.0f}", textposition="outside")
        gb.add_bar(x=comp["sample"], y=comp["risk_score"], name="Tumorigenicity",
                   marker=dict(color=[risk_color(v) for v in comp["risk_score"]], line=dict(width=0)),
                   texttemplate="%{y:.0f}", textposition="outside")
        gb.add_hrect(y0=65, y1=100, fillcolor="rgba(244,63,94,0.06)", line_width=0)
        gb.add_hrect(y0=35, y1=65, fillcolor="rgba(251,191,36,0.05)", line_width=0)
        gb.update_layout(barmode="group", bargap=0.3)
        gb.update_yaxes(range=[0, 112], title="Score (%)")
        zmat = analysis["z"]
        zshow = zmat.loc[[g for g in P.PANEL_GENES if g in analysis["present"]] or P.PANEL_GENES]
        hm = go.Figure(go.Heatmap(
            z=zshow.values, x=list(zshow.columns), y=[f"<i>{g}</i>" for g in zshow.index], zmin=-3, zmax=3,
            colorscale=[[0, "#0369A1"], [0.3, "#38BDF8"], [0.5, "#052E25"], [0.7, "#FBBF24"], [1, "#F43F5E"]],
            colorbar=dict(title=dict(text="z", side="right"), thickness=10, outlinewidth=0), xgap=2, ygap=2,
            hovertemplate="%{y} in %{x}<br>z-score %{z:.2f}<extra></extra>"))
        hm.update_yaxes(autorange="reversed")
        c1, c2 = st.columns([1, 1])
        with c1:
            st.markdown("**Growth against risk**")
            st.plotly_chart(themed(gb, 400), width="stretch", config=PLOT_CFG)
            st.dataframe(comp[["sample", "proliferation_score", "risk_score", "risk_label"]], hide_index=True,
                         width="stretch", column_config={
                             "sample": "Sample",
                             "proliferation_score": st.column_config.ProgressColumn("Proliferation", min_value=0, max_value=100, format="%.1f%%"),
                             "risk_score": st.column_config.ProgressColumn("Risk", min_value=0, max_value=100, format="%.1f%%"),
                             "risk_label": "Classification"})
        with c2:
            st.markdown("**Expression heatmap**")
            st.plotly_chart(themed(hm, max(560, 22 * len(zshow))), width="stretch", config=PLOT_CFG)

ti = 3
if analysis["sc"] is not None:
    with tabs[ti]:
        sc = analysis["sc"]
        cols = st.columns(3)
        stats = [("Cells pooled", f"{sc.n_cells:,}"), ("Cycling cells, MKI67 or TOP2A detected", f"{sc.cycling_fraction:.0f}%"),
                 ("Median UMIs per cell", f"{sc.median_umis:,.0f}")]
        for i, (col, (k, v)) in enumerate(zip(cols, stats)):
            with col, st.container(key=f"glass_sc_{i}"):
                st.markdown(f'<div style="color:{MUTED};font-size:.85rem">{k}</div>'
                            f'<div style="font-family:{FONT_HEAD};font-weight:800;font-size:2rem">{v}</div>',
                            unsafe_allow_html=True)
        pct = sc.pct_expressing.sort_values()
        sfig = go.Figure(go.Bar(x=pct.values, y=[f"<i>{g}</i>" for g in pct.index], orientation="h",
                                marker=dict(color=[CAT_COLORS[P.GENE_CATEGORY[g]] for g in pct.index], line=dict(width=0)),
                                hovertemplate="%{y}: detected in %{x:.1f}% of cells<extra></extra>"))
        sfig.update_xaxes(title="Cells with at least one UMI (%)", range=[0, 100])
        st.markdown(f'<p class="os-sub" style="margin-top:.8rem">{esc(sc.note)}. Detection rates show whether a marker '
                    'is expressed broadly or only by a small subpopulation. Bar colour is the marker family.</p>',
                    unsafe_allow_html=True)
        st.plotly_chart(themed(sfig, max(420, 22 * len(pct))), width="stretch", config=PLOT_CFG)
    ti += 1

with tabs[ti]:
    st.dataframe(res.gene_metrics, hide_index=True, width="stretch", column_config={
        "z_score": st.column_config.NumberColumn("z-score", format="%.2f"),
        "log2_expression": st.column_config.NumberColumn("log2 expression", format="%.2f")})

# --------------------------------------------------------------------------- #
# Verification hub
# --------------------------------------------------------------------------- #
st.markdown("### Verification")
st.markdown('<p class="os-sub">The MD5 signature identifies the exact input file: recomputing it confirms a certificate '
            'refers to the same data. The QR code carries the signature, scores and timestamp.</p>',
            unsafe_allow_html=True)

payload = P.verification_payload(res, signature, ss.source, ss.assay)
qr_bytes = P.qr_png(payload)
qr_b64 = base64.b64encode(qr_bytes).decode()
barcode_uri = P.barcode_svg_data_uri(f"OS-{res.sample[:18]}-{signature[:8]}")


def certificate_html(r: P.SampleResult, pl: dict, qr64: str, bar_uri: str | None) -> str:
    rows = [("Sample ID", r.sample), ("Data source", pl["source"]), ("Cell type", pl["cell_type"]),
            ("Assay", pl["assay"]), ("Model runtime", r.runtime), ("Issued (UTC)", pl["timestamp_utc"])]
    rows_html = "".join(f"<tr><td>{esc(k)}</td><td>{esc(v)}</td></tr>" for k, v in rows)
    path = ", ".join(f"{k.split()[0]} {v:.0f}" for k, v in r.pathways.items())
    bar = (f'<img src="{bar_uri}" alt="Barcode for {esc(r.sample)}" class="bar">'
           f'<div class="barcap">OS-{esc(r.sample[:18])}-{pl["md5"][:8]}</div>') if bar_uri else ""
    tpl = """<!doctype html><html><head><meta charset="utf-8"><title>OncoStem certificate [[sample]]</title>
    <link href="[[fonts]]" rel="stylesheet"><style>
    * { box-sizing:border-box; margin:0 } body { font-family:[[body]]; background:transparent; color:#0F2A22; padding:4px }
    .paper { position:relative; background:#FBFFFD; border-radius:14px; padding:12px;
      box-shadow:0 0 0 1px rgba(52,211,153,.5), 0 0 40px rgba(52,211,153,.25) }
    .inner { border:2px solid #065F46; border-radius:8px; padding:22px 28px; position:relative;
      background: repeating-linear-gradient(45deg, rgba(5,150,105,.025) 0 6px, transparent 6px 12px), #FBFFFD; }
    .inner::before { content:""; position:absolute; inset:5px; border:1px solid rgba(6,95,70,.35); border-radius:5px; pointer-events:none }
    header { display:flex; justify-content:space-between; align-items:flex-start; gap:16px }
    .org { color:#047857; font-weight:600; font-size:13px }
    h1 { font-family:[[head]]; font-weight:800; font-size:27px; letter-spacing:-.02em; margin-top:2px }
    .ruo { color:#64748B; font-size:12px; margin-top:4px }
    .seal { width:84px; height:84px; flex:none }
    .scores { display:grid; grid-template-columns:1fr 1fr; gap:12px; margin:16px 0 }
    .score { border:1px solid #CDEFE2; border-radius:10px; padding:10px 14px; background:#fff }
    .score .k { font-size:12px; color:#475569 } .score .v { font-family:[[head]]; font-size:30px; font-weight:800 }
    .pill { display:inline-block; padding:2px 10px; border-radius:999px; font-size:12px; font-weight:700; color:#fff }
    .body { display:grid; grid-template-columns: 1fr 150px; gap:20px; align-items:start }
    table { width:100%; border-collapse:collapse; font-size:13px }
    td { padding:6px 2px; border-bottom:1px solid #E2F3EC; vertical-align:top } td:first-child { color:#64748B; width:36% }
    .hash { font-family: ui-monospace, Menlo, Consolas, monospace; font-size:12px; word-break:break-all }
    .qr { text-align:center; font-size:11px; color:#64748B } .qr img { width:150px; height:150px; display:block; margin-bottom:4px }
    .bar { height:46px; width:100%; max-width:320px; display:block; margin-top:14px }
    .barcap { font-family: ui-monospace, Menlo, Consolas, monospace; font-size:10.5px; color:#475569; margin-top:2px }
    .sign { display:grid; grid-template-columns:1fr 1fr; gap:30px; margin-top:26px }
    .sign div { border-top:1px solid #0F2A22; padding-top:5px; font-size:12px; color:#475569 }
    .actions { text-align:right; margin-top:10px }
    button { font: 600 13px [[body]]; color:#fff; background:linear-gradient(90deg,#059669,#10B981); border:0; border-radius:10px;
      padding:9px 16px; cursor:pointer } button:focus-visible { outline:2px solid #A7F3D0; outline-offset:2px }
    @media (max-width:640px) { .body { grid-template-columns:1fr } .scores { grid-template-columns:1fr } }
    @media print { body { padding:0 } .paper { box-shadow:none; padding:0 } .actions { display:none }
      @page { size: A4; margin: 14mm } }
    </style></head><body><div class="paper"><div class="inner">
      <header><div><div class="org">OncoStem RNA-seq stem cell profiler</div>
        <h1>Diagnostic Verification Record</h1>
        <div class="ruo">Research use only. Not a clinical diagnostic.</div></div>
        <svg class="seal" viewBox="0 0 100 100" aria-hidden="true"><defs><path id="c" d="M50,50 m-38,0 a38,38 0 1,1 76,0 a38,38 0 1,1 -76,0"/></defs>
          <circle cx="50" cy="50" r="47" fill="#ECFDF5" stroke="#065F46" stroke-width="2"/><circle cx="50" cy="50" r="30" fill="none" stroke="#059669" stroke-width="1.2" stroke-dasharray="2 3"/>
          <text font-size="8.6" font-weight="700" fill="#065F46" letter-spacing="1.4"><textPath href="#c">OncoStem verified  MD5 signed  </textPath></text>
          <path d="M38 51 l8 8 l16 -18" fill="none" stroke="#059669" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>
      </header>
      <div class="scores">
        <div class="score"><div class="k">Proliferation / Growth</div><div class="v" style="color:#047857">[[p]]%</div></div>
        <div class="score"><div class="k">Tumorigenicity / Cancer Risk</div><div class="v" style="color:[[rc]]">[[r]]%</div>
          <span class="pill" style="background:[[rc]]">[[label]]</span></div>
      </div>
      <div class="body"><div><table>[[rows]]
          <tr><td>Pathway indices</td><td>[[path]]</td></tr>
          <tr><td>Missing core markers</td><td>[[missing]]</td></tr>
          <tr><td>Input MD5 signature</td><td class="hash">[[md5]]</td></tr></table>[[bar]]</div>
        <div class="qr"><img src="data:image/png;base64,[[qr]]" alt="Verification QR code">Scan for signature and scores</div></div>
      <div class="sign"><div>Analyst signature and date</div><div>Reviewed by</div></div>
    </div></div>
    <div class="actions"><button onclick="window.print()">Print certificate</button></div>
    </body></html>"""
    return fill(tpl, fonts=FONTS_URL, body=FONT_BODY, head=FONT_HEAD, sample=esc(r.sample),
                p=f"{r.proliferation_score:.1f}", r=f"{r.risk_score:.1f}", rc=risk_color(r.risk_score).replace(
                    SAFE, "#059669").replace(MODERATE, "#D97706").replace(HIGH, "#E11D48"),
                label=esc(r.risk_label), rows=rows_html, path=esc(path),
                missing=esc(", ".join(r.missing_genes) or "None"), md5=pl["md5"], bar=bar, qr=qr64)


cert_html = certificate_html(res, payload, qr_b64, barcode_uri)
v_l, v_r = st.columns([1, 2.1])
with v_l, st.container(key="glass_qr"):
    st.markdown(f"""<div class="qr-badge">
      <div class="qr-frame"><img src="data:image/png;base64,{qr_b64}" width="176" alt="Verification QR code"></div>
      <div><span class="verified"><span class="dot live" style="--s:{GLOW}"></span>Signature computed</span></div></div>
      <div class="kv"><span>Sample</span><span><b>{esc(res.sample)}</b></span></div>
      <div class="kv"><span>Issued</span><span>{payload['timestamp_utc'].replace('T', ' ').replace('Z', ' UTC')}</span></div>
      <div class="kv"><span>Risk</span><span style="color:{risk_color(res.risk_score)};font-weight:600">{res.risk_score:.1f}%, {esc(res.risk_label)}</span></div>
      <div style="color:{MUTED};font-size:.8rem;margin-top:.7rem">MD5 signature</div>
      <div class="hash">{signature}</div>""", unsafe_allow_html=True)
with v_r:
    st.iframe(cert_html, height=800)

report = P.full_report(results, signature, ss.source, analysis["transform"], ss.assay)
d1, d2, d3, d4 = st.columns(4)
d1.download_button("Download report (CSV)", P.report_csv(results), f"oncostem_report_{signature[:8]}.csv",
                   "text/csv", width="stretch")
d2.download_button("Download report (JSON)", json.dumps(report, indent=2), f"oncostem_report_{signature[:8]}.json",
                   "application/json", width="stretch")
d3.download_button("Download certificate (HTML)", cert_html, f"oncostem_certificate_{res.sample}.html",
                   "text/html", width="stretch")
d4.download_button("Download QR code (PNG)", qr_bytes, f"oncostem_qr_{res.sample}.png", "image/png", width="stretch")
