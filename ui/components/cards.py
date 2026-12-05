"""Card, badge and text helpers. Seeded by T-0.1 (moved from app.py); owner: Antigravity Agent."""

from __future__ import annotations

import html

import streamlit as st

from ui.icons import icon
from ui.tokens import STATUS, STATUS_BG


def esc(x) -> str:
    return html.escape(str(x))


def badge(text: str, key: str) -> str:
    dot = "●" if key != "neutral" else "○"
    return (
        f"<span class='sg-badge' style='background:{STATUS_BG[key]};color:{STATUS[key]}'>"
        f"{dot} {esc(text)}</span>"
    )


_CARD_N = [0]


def card():
    _CARD_N[0] += 1
    return st.container(border=True, key=f"sgcard_{_CARD_N[0]}")


def card_title(text: str, ic: str = "sparkles", sub: str | None = None) -> None:
    sub_html = f"<div class='sg-card-sub'>{esc(sub)}</div>" if sub else ""
    st.markdown(f"<div class='sg-card-title'>{icon(ic)}{esc(text)}</div>{sub_html}", unsafe_allow_html=True)
