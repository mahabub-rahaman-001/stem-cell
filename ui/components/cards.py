"""Small HTML primitives shared by all components (plan §5, §6).

Every function returns an HTML string; callers render with
``st.markdown(html, unsafe_allow_html=True)``. All text arguments are escaped here.
"""
from __future__ import annotations

import html
import itertools

import streamlit as st

from ui.icons import TONE_ICON, icon
from ui.viewmodel import Band, Chip, MetricVM

_uid = itertools.count(1)


def esc(x: object) -> str:
    return html.escape(str(x))


def tone_cls(tone: Band | str) -> str:
    return f"sgc-tone-{tone if tone in ('safe', 'caution', 'risk', 'neutral', 'brand') else 'neutral'}"


def tip(trigger_html: str, text: str) -> str:
    """Wrap trusted ``trigger_html`` in a keyboard-focusable tooltip trigger."""
    if not text:
        return trigger_html
    tid = f"sgc-tip-{next(_uid)}"
    return (f'<span class="sgc-tip" tabindex="0" aria-describedby="{tid}">{trigger_html}'
            f'<span role="tooltip" id="{tid}">{esc(text)}</span></span>')


def eyebrow(text: str) -> str:
    return f'<div class="sgc-eyebrow">{esc(text)}</div>'


def badge(text: str, tone: Band, with_icon: bool = True) -> str:
    ic = icon(TONE_ICON.get(tone, "circle-dashed-sg"), 12) if with_icon else ""
    return f'<span class="sgc-badge {tone_cls(tone)}">{ic}{esc(text)}</span>'


def chip(c: Chip) -> str:
    mono = " sgc-mono" if c.mono else ""
    dot = '<span class="sgc-dot"></span>' if c.tone != "neutral" else ""
    label = f"{esc(c.label)} " if c.label else ""
    body = f'<span class="sgc-chip {tone_cls(c.tone)}">{dot}{label}<b class="{mono.strip()}">{esc(c.value)}</b></span>'
    return tip(body, c.tooltip)


def chip_row(chips: list[Chip]) -> str:
    return '<div class="sgc-chip-row">' + "".join(chip(c) for c in chips) + "</div>"


def callout(body_html: str, tone: Band = "caution", icon_name: str | None = None) -> str:
    """``body_html`` must be trusted (built from escaped parts)."""
    ic = icon(icon_name or TONE_ICON.get(tone, "info"), 18)
    return f'<div class="sgc-callout {tone_cls(tone)}" role="note">{ic}<div>{body_html}</div></div>'


def _fmt(value: float, fmt: str) -> str:
    try:
        return format(value, fmt)
    except (TypeError, ValueError):
        return esc(value)


def _clamp(v: float) -> float:
    return max(0.0, min(100.0, float(v)))


def metric_card_html(m: MetricVM) -> str:
    """Metric card (plan §5.5). The value carries ``data-sg-count`` for the Phase-3 counter.

    Conventions (agreed in AGENT_SYNC.md):
    * ``unit == "P"`` renders as a passage prefix ("P23.4"); any other unit is a suffix ("72.4 %").
    * The delta arrow follows the sign written in ``delta_text`` ("+", "−"/"-"); colour follows
      ``delta_tone``. Arrow and text always accompany colour.
    """
    first = (m.delta_text or " ")[0]
    arrow = "arrow-up" if first == "+" else "arrow-down" if first in "−-" else "minus"
    tag = tip(f'<span class="sgc-tag">{esc(m.tag)}</span>', m.tooltip) if m.tag else ""
    bullet = ""
    if m.bullet is not None:
        val, thresholds = m.bullet
        marks = "".join(f'<b style="left:{_clamp(t):.1f}%"></b>' for t in thresholds)
        bullet = (f'<div class="sgc-metric-bullet {tone_cls(m.delta_tone)}" aria-hidden="true">'
                  f'<i style="--v:{_clamp(val):.1f}%"></i>{marks}</div>')
    value = _fmt(m.value, m.fmt)
    if m.unit == "P":
        value, unit = f"P{value}", ""
    else:
        unit = f"<small>{esc(m.unit)}</small>" if m.unit else ""
    delta = (f'<span class="sgc-metric-delta {tone_cls(m.delta_tone)}">{icon(arrow, 14)}{esc(m.delta_text)}</span>'
             if m.delta_text else "")
    return (
        f'<div class="sgc-metric" data-metric="{esc(m.key)}">'
        f'<div class="sgc-metric-top"><span class="sgc-metric-label">{esc(m.label)}</span>{tag}</div>'
        f'<div class="sgc-metric-value sgc-num"><span data-sg-count="{m.value}" data-sg-fmt="{esc(m.fmt)}" '
        f'data-sg-key="{esc(m.key)}">{value}</span>{unit}</div>'
        f"{delta}{bullet}</div>"
    )


# --------------------------------------------------------------------------- #
# Legacy helpers still called by app.py (T-0.1 seed). Retire as render_* calls replace them.
# --------------------------------------------------------------------------- #
_CARD_N = [0]


def card():
    _CARD_N[0] += 1
    return st.container(border=True, key=f"sgcard_{_CARD_N[0]}")


def card_title(text: str, ic: str = "sparkles", sub: str | None = None) -> None:
    sub_html = f"<div class='sg-card-sub'>{esc(sub)}</div>" if sub else ""
    st.markdown(f"<div class='sg-card-title'>{icon(ic, 18)}{esc(text)}</div>{sub_html}", unsafe_allow_html=True)

