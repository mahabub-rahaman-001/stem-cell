"""Component gallery (plan §13.2). Run: streamlit run ui/components/_gallery.py  — not part of the app."""

from __future__ import annotations

import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st  # noqa: E402

from ui.components import _fixtures as F  # noqa: E402
from ui.icons import _IC, icon  # noqa: E402
from ui.theme_css import inject_css  # noqa: E402

st.set_page_config(page_title="Stemgerm component gallery", layout="wide")
inject_css()
st.title("Component gallery")

st.markdown("<span class='sgc-eyebrow'>Icons</span>", unsafe_allow_html=True)
st.markdown(
    "<div class='sgc-gallery-grid'>"
    + "".join(f"<figure>{icon(n, 22)}{html.escape(n)}</figure>" for n in sorted(_IC))
    + "</div>",
    unsafe_allow_html=True,
)

st.markdown("<span class='sgc-eyebrow'>Chips</span>", unsafe_allow_html=True)
st.markdown(
    " ".join(
        f"<span class='sgc-chip sgc-{c.tone}{' mono' if c.mono else ''}' title='{html.escape(c.tooltip)}'>"
        f"<span class='k'>{html.escape(c.label)}</span><span class='v'>{html.escape(c.value)}</span></span>"
        for c in F.HEADER.chips
    ),
    unsafe_allow_html=True,
)

st.markdown("<span class='sgc-eyebrow'>Badges</span>", unsafe_allow_html=True)
st.markdown(
    " ".join(f"<span class='sgc-badge sgc-{t}'>{icon(i, 14)}{html.escape(lbl)}</span>"
             for t, i, lbl in (("safe", "check", "Advance"), ("caution", "alert", "Review"), ("risk", "ban", "Exclude"), ("neutral", "info", "Info"))),
    unsafe_allow_html=True,
)

st.markdown("<span class='sgc-eyebrow'>Cards (hero fixtures)</span>", unsafe_allow_html=True)
cols = st.columns(3)
for col, (k, h) in zip(cols, F.HEROES.items()):
    col.markdown(
        f"<div class='sgc-card'><div class='sgc-eyebrow'>QC decision · research use</div>"
        f"<h3>{html.escape(h.decision)}</h3><span class='sgc-badge sgc-{h.band}'>{html.escape(h.band_label)}</span>"
        f"<p>{html.escape(h.sample)} ranks {h.rank} of {h.n} · {h.risk:.1f}%</p>"
        + " ".join(f"<span class='sgc-chip sgc-{d.tone}' title='{html.escape(d.tooltip)}'>{html.escape(d.label)}</span>" for d in h.drivers)
        + "</div>",
        unsafe_allow_html=True,
    )
