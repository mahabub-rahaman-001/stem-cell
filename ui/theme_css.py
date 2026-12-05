"""CSS bundle and injection. Owner: Terminal Agent."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

_CSS_DIR = Path(__file__).parent / "css"
_FILES = ("base.css", "components.css")  # base = T (Streamlit internals), components = A (.sgc-*)


def css_bundle() -> str:
    """All stylesheet text wrapped in a <style> tag; also embedded in the printable report."""
    parts = [(_CSS_DIR / f).read_text(encoding="utf-8") for f in _FILES if (_CSS_DIR / f).is_file()]
    return "<style>\n" + "\n".join(parts) + "</style>"


def inject_css() -> None:
    st.markdown(css_bundle(), unsafe_allow_html=True)
