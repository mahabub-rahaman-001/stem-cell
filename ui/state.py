"""Session state keys and callbacks. Owner: Terminal Agent (plan §12.6)."""

from __future__ import annotations

import streamlit as st

import predictor as P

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
    # New keys (plan §12.6). Not read by the UI until their Phase 2/3 tasks wire them.
    "active_sample": None,      # single source of truth for the selected sample (T-2.2)
    "section": "Candidates",    # active analysis tab (T-2.7)
    "prev_decision": None,      # last rendered decision, for the one-shot border (T-3.3)
    "rank_filter": "All",       # ranking table filter (T-2.8)
    "marker_query": "",         # biomarker search text (A-2.9 / T-2.9)
    "chart_view_map": "Map",    # candidates view: "Map" or "Bars" (T-2.8)
    "pathway_view": "Bullets",  # pathway view: "Bullets" or "Radar" (T-2.9)
    "compare_pair": None,       # (sample_a, sample_b) for the compare drawer (T-4.4)
}

NEW_KEYS = ("active_sample", "section", "prev_decision", "rank_filter", "marker_query",
            "chart_view_map", "pathway_view", "compare_pair")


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


def init_state() -> None:
    """Seed defaults and load the starting preset (was module-level code in app.py)."""
    for k, v in DEFAULTS.items():
        st.session_state.setdefault(k, v)
    if st.session_state.csv_bytes is None and st.session_state.source is None:
        load_preset("pluripotent")
