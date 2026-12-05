"""Decision Hero (plan §5.5): verdict, risk band scale, driver chips and four metric cards.

Rendered as ONE HTML block so the layout is a true CSS grid (responsive without Streamlit
column stacking). Phase-3 motion (counter, glyph) attaches to ``data-sg-*`` hooks from a
separate components-v2 module, so this markup does not change when motion is added.
"""
from __future__ import annotations

import streamlit as st

from ui.components._contracts_local import BandScaleVM, DriverChip, HeroVM
from ui.components.cards import esc, metric_card_html, tip, tone_cls
from ui.icons import DECISION_ICON, icon


def band_scale_html(b: BandScaleVM, tone: str) -> str:
    t1, t2 = b.thresholds
    ghosts = "".join(f'<span class="sgc-bandscale-ghost" style="left:{max(0, min(100, v)):.1f}%"></span>'
                     for v in b.others)
    label = (f"Tumorigenicity {b.value:.1f} percent. Bands: safe growth below {t1:.0f}, "
             f"moderate {t1:.0f} to {t2:.0f}, high risk {t2:.0f} and above.")
    return (
        f'<div class="sgc-bandscale" style="--t1:{t1}%;--t2:{t2}%">'
        f'<div class="sgc-bandscale-track" role="img" aria-label="{esc(label)}">{ghosts}'
        f'<span class="sgc-bandscale-marker {tone_cls(tone)}" style="left:{max(0, min(100, b.value)):.1f}%"></span></div>'
        f'<div class="sgc-bandscale-labels" aria-hidden="true">'
        f"<span>Safe &lt;{t1:.0f}</span><span>Moderate {t1:.0f}–{t2:.0f}</span><span>High ≥{t2:.0f}</span></div>"
        f"</div>"
    )


def driver_chip_html(d: DriverChip) -> str:
    arrow = "▲" if d.z > 0 else "▼" if d.z < 0 else "•"
    z_txt = f"{d.z:+.1f}".replace("-", "−")  # typographic minus for the number only
    body = (f'<span class="sgc-chip {tone_cls(d.tone)}" data-sg-jump="biomarkers" data-gene="{esc(d.gene)}">'
            f'<span class="sgc-dot"></span><b>{esc(d.label)}</b> {arrow} {z_txt}σ</span>')
    return tip(body, d.tooltip)


def hero_html(vm: HeroVM) -> str:
    tone = vm.band
    word_icon = icon(DECISION_ICON.get(vm.decision, "info"), 28)
    sentence = (
        f'<span class="sgc-mono">{esc(vm.sample)}</span> ranks <b>{vm.rank} of {vm.n}</b> · '
        f'Tumorigenicity <b class="sgc-num">{vm.risk:.1f}%</b> ({esc(vm.band_label)} band)'
    )
    drivers = ""
    if vm.drivers:
        drivers = ('<div class="sgc-drivers"><span class="sgc-eyebrow">Key drivers</span>'
                   + "".join(driver_chip_html(d) for d in vm.drivers) + "</div>")
    changed = " is-changed" if vm.decision_changed else ""
    return (
        f'<section class="sgc-hero {tone_cls(tone)}{changed}" aria-labelledby="sgc-verdict-word">'
        f'<div class="sgc-verdict">'
        f'<div class="sgc-eyebrow">QC decision · research use</div>'
        f'<div class="sgc-verdict-word" id="sgc-verdict-word">{word_icon}{esc(vm.decision)}</div>'
        f'<div class="sgc-verdict-sentence">{sentence}</div>'
        f"{band_scale_html(vm.band_scale, tone)}"
        f"{drivers}"
        f"</div>"
        f'<div class="sgc-metrics">{"".join(metric_card_html(m) for m in vm.metrics)}</div>'
        f'<div class="sgc-hero-foot">{esc(vm.reference_note)}</div>'
        f"</section>"
    )


def render_hero(vm: HeroVM) -> None:
    """Render the hero inside the agreed keyed container ``sg_hero`` (plan §12.5)."""
    with st.container(key="sg_hero"):
        st.markdown(hero_html(vm), unsafe_allow_html=True)
