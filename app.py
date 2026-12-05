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
import io
import json
import os

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import predictor as P
from ui.charts import PLOTLY_CONFIG, band_color, base_layout, longevity_bar_chart, risk_spline_chart, trajectory_line_chart
from ui.components.cards import badge, card, card_title, esc
from ui.components.header import LOGO_SVG
from ui.components.hero import cell_sphere_svg
from ui.icons import icon
from ui.state import (
    clear_data, init_state, load_preset, on_upload, pick_accession, request_fetch, run_fetch, select_assay, select_cell_type,
)
from ui.theme_css import css_bundle, inject_css
import ui.viewmodel as VMB
from ui.state import DEFAULTS
from ui.tokens import *  # noqa: F401,F403  (colour names used by inline HTML; removed as components take over)

# --------------------------------------------------------------------------- #
# Page setup & design tokens
# --------------------------------------------------------------------------- #
st.set_page_config(
    page_title="Stemgerm · AI Safety & QC Workspace",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="collapsed",
)

CSS = css_bundle()
inject_css()
init_state()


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
            f"**{title}**\n{'✓ Selected' if is_active else sub}",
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
            st.plotly_chart(risk_spline_chart(res, prolif, tumor, is_img), width="stretch", config=PLOTLY_CONFIG, key="hero_risk_spline")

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
        st.plotly_chart(longevity_bar_chart(results, sample, res, prolif, tumor, coverage, longevity, n_items), width="stretch", config=PLOTLY_CONFIG, key="hero_longevity_bars")

with b_right, card():
    st.markdown(
        f"<div class='sg-kpi-head'><span class='sg-kpi-title'>Proliferation &amp; {'Feature' if is_img else 'Marker'} Profile</span>"
        f"<span class='sg-kpi-sub'>Growth {prolif:.1f}% · {esc(assay_label)}</span></div>",
        unsafe_allow_html=True,
    )
    st.plotly_chart(trajectory_line_chart(is_img, z_series, core_list, gm), width="stretch", config=PLOTLY_CONFIG, key="hero_traj_line")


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
# View models (plan §12.3, T-0.2). Built on every run so Phase 2 render_* calls can use them.
# --------------------------------------------------------------------------- #
VM = {
    "header": VMB.build_header_vm(
        source=str(st.session_state.source), runtime=res.runtime, passage=passage, z_thr=z_thr,
        signature=signature, is_demo=str(st.session_state.source).startswith("Demo"), defaults=DEFAULTS,
    ),
    "setup": VMB.build_setup_vm(cell_type=cell_type, assay=assay, data_kind=data_kind, geo=geo),
    "sample_bar": VMB.build_sample_bar_vm(results=results, rank_df=rank_df, active=res.sample),
    "hero": VMB.build_hero_vm(
        res=res, results=results, decision=decision, rank_no=rank_no, n_items=n_items, prolif=prolif,
        tumor=tumor, longevity=longevity, age=age, top_drivers=top_drivers, z_thr=z_thr, is_img=is_img,
        cell_type=cell_type, z_series=z_series, prev_decision=st.session_state.prev_decision,
    ),
    "coverage": VMB.build_coverage_vm(core_list=core_list, missing=missing, confidence=confidence, is_img=is_img),
    "suites": VMB.build_suites_vm(
        suites=suites, gm=gm, z_thr=z_thr, cell_type=cell_type, score_assay=score_assay, is_img=is_img,
        cell_line_label=cell_line_label,
    ),
    "levers": VMB.build_levers_vm(plan=plan, total_gain=total_gain),
}
VM["report"] = VMB.build_report_vm(
    report_id=report_id, sample=sample, cell_line_label=cell_line_label, payload=payload,
    source=str(st.session_state.source), age=age, prolif=prolif, tumor=tumor, band=band, longevity=longevity,
    marker_rows=[
        VMB.build_marker_row(k=k, gm=gm, z_thr=z_thr, cell_type=cell_type, score_assay=score_assay, is_img=is_img)
        for k in rows_src["gene"]
    ],
    missing=missing, runtime=res.runtime, signature=signature, qr64=qr64, bar_uri=bar_uri, is_img=is_img,
)

# --------------------------------------------------------------------------- #
# Footer
# --------------------------------------------------------------------------- #
st.markdown(
    f"<div class='sg-footer'><span>Stemgerm · {esc(res.runtime.split(' (')[0])} · dataset MD5 <code>{signature[:12]}</code></span>"
    "<span>Research use only. Not a validated clinical diagnostic. Presets are synthetic.</span></div>",
    unsafe_allow_html=True,
)
