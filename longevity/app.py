"""
Longevity: Understand How You Age.

A three-screen health dashboard (age analysis, genetic risk, improvement potential) with a
floating bottom navigation bar. All values are a demo profile, not a real assessment.

Run:  streamlit run app.py   (from this folder)
"""
from __future__ import annotations

import html
import json
import math

import streamlit as st

st.set_page_config(page_title="Longevity", page_icon="🧬", layout="wide", initial_sidebar_state="collapsed")

# --------------------------------------------------------------------------- #
# Design tokens
# --------------------------------------------------------------------------- #
BG = "#F9FAFB"
CARD = "#FFFFFF"
LINE = "#E5E7EB"
INK = "#111827"
BODY = "#374151"
MUTED = "#6B7280"
EMERALD = "#10B981"
EMERALD_D = "#059669"
TINT = "#ECFDF5"
AMBER = "#D97706"
AMBER_T = "#FEF3C7"
FONT = "Manrope, 'Helvetica Neue', Arial, sans-serif"
FONT_URL = "https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap"

# --------------------------------------------------------------------------- #
# Demo profile
# --------------------------------------------------------------------------- #
PROFILE = {"name": "Alex Morgan", "initials": "AM", "actual_age": 41, "bio_age": 32,
           "energy": 92, "stress": 13, "potential": 82, "boost": 31, "updated": "2 December 2026"}

PLAN_PILLS = [
    ("22:30", "Sleep", "🌙", "Lights out by 22:30 to protect a 7.5-hour sleep window."),
    ("13:00", "Nutrition", "🥗", "Protein-forward lunch: aim for 35 g to reach today's target."),
    ("18:00", "Activity", "🏃", "40-minute zone 2 session; keep heart rate at 120–135 bpm."),
]

GENETICS = [
    {"icon": "🫀", "title": "Cardiovascular Health", "finding": "Heart-protective genes detected",
     "level": "Protective", "tone": "good",
     "detail": "APOE ε3/ε3 and a typical LPA profile point to average-or-better lipid handling.",
     "action": "Keep LDL in range with fibre-rich meals and two cardio sessions a week."},
    {"icon": "💧", "title": "Metabolic Health", "finding": "Moderate insulin resistance risk",
     "level": "Moderate", "tone": "watch",
     "detail": "One copy of a TCF7L2 variant linked to higher post-meal glucose.",
     "action": "Walk 10 minutes after main meals and pair carbohydrates with protein."},
    {"icon": "🧠", "title": "Cognitive Longevity", "finding": "Strong cognitive genetics",
     "level": "Strong", "tone": "good",
     "detail": "No APOE ε4 allele. BDNF Val/Val supports activity-driven neuroplasticity.",
     "action": "Protect deep sleep and keep learning new motor skills."},
    {"icon": "🌿", "title": "Inflammation & Recovery", "finding": "Mild inflammation tendency",
     "level": "Mild", "tone": "watch",
     "detail": "IL6 and CRP variants associated with a slightly higher inflammatory response.",
     "action": "Omega-3 rich foods twice a week and a full rest day after hard training."},
    {"icon": "🧪", "title": "Detox & Cellular Health", "finding": "Healthy repair markers",
     "level": "Healthy", "tone": "good",
     "detail": "GSTM1 present and typical SOD2 activity support antioxidant defence.",
     "action": "Cruciferous vegetables most days help these pathways."},
]

PETALS = [("Sleep", "🌙", 2.8), ("Exercise", "🏃", 2.3), ("Stress", "🧘", 1.8),
          ("Nutrition", "🥗", 1.5), ("Recovery", "⚡", 0.7)]

RECOMMENDATIONS = [
    ("🌙", "Sleep", "+15% consistency", "Same bedtime within 30 minutes, 6 nights a week", 2.8),
    ("🏃", "Exercise", "+12%, 3 workouts a week", "Two zone 2 sessions and one strength session", 2.1),
    ("🥗", "Nutrition", "+8% protein target", "1.4 g of protein per kg of body weight each day", 0.6),
]

SCREENS = {
    "home": ("Home", ":material/home:"),
    "activity": ("Activity", ":material/directions_run:"),
    "analytics": ("Analytics", ":material/insights:"),
    "profile": ("Profile", ":material/person:"),
}


def esc(x) -> str:
    return html.escape(str(x))


def compact(markup: str) -> str:
    """Drop blank lines: Streamlit's markdown ends an HTML block at the first empty line."""
    return "\n".join(line for line in markup.splitlines() if line.strip())


def show(markup: str) -> None:
    st.markdown(compact(markup), unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# Global CSS
# --------------------------------------------------------------------------- #
show(f"""
<link rel="stylesheet" href="{FONT_URL}">
<style>
.stApp {{ background: {BG}; }}
.stApp, .stApp p, .stApp button, .stApp label, .stApp h1, .stApp h2, .stApp h3, .lg, .lg * {{
  font-family: {FONT}; font-feature-settings: "tnum" 1; }}
header[data-testid="stHeader"], [data-testid="stSidebarCollapsedControl"] {{ display: none; }}
.block-container {{ max-width: 1080px; padding-top: 2rem; padding-bottom: 140px; }}
.lg-top {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 18px; }}
.lg-top h1 {{ font-size: 2.1rem; font-weight: 800; letter-spacing: -0.04em; margin: 0; padding: 0; color: {INK}; line-height: 1.05; }}
.lg-top p {{ margin: 4px 0 0; color: {MUTED}; font-size: 1rem; }}
.lg-actions {{ display: flex; gap: 10px; align-items: center; }}
.lg-bell {{ width: 44px; height: 44px; border-radius: 50%; border: 1px solid {LINE}; background: {CARD};
  display: grid; place-items: center; position: relative; }}
.lg-bell i {{ position: absolute; top: 10px; right: 11px; width: 8px; height: 8px; border-radius: 50%;
  background: {EMERALD}; border: 2px solid {CARD}; }}
.lg-avatar {{ width: 44px; height: 44px; border-radius: 50%; background: {INK}; color: #fff; font-weight: 700;
  display: grid; place-items: center; font-size: 0.9rem; letter-spacing: 0.02em; }}
.lg-card {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 24px; padding: 22px; position: relative; overflow: hidden; }}
.lg-hero {{ padding: 26px; background:
  radial-gradient(520px 260px at 92% 0%, rgba(16,185,129,0.20), transparent 70%),
  radial-gradient(300px 200px at 0% 100%, rgba(16,185,129,0.08), transparent 70%), {CARD}; }}
.lg-helix {{ position: absolute; right: -10px; top: -6px; width: 300px; height: 260px; opacity: 0.55;
  animation: lg-float 9s ease-in-out infinite; pointer-events: none; }}
@keyframes lg-float {{ 0%,100% {{ transform: translateY(0) rotate(-12deg); }} 50% {{ transform: translateY(-10px) rotate(-9deg); }} }}
.lg-pill {{ display: inline-flex; align-items: center; gap: 6px; border-radius: 999px; padding: 6px 12px;
  font-weight: 700; font-size: 0.9rem; }}
.lg-pill.green {{ background: {TINT}; color: #047857; }}
.lg-pill.amber {{ background: {AMBER_T}; color: #92400E; }}
.lg-pill.dark {{ background: {INK}; color: #fff; }}
.lg-ages {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-top: 18px; max-width: 620px; position: relative; }}
.lg-age {{ border-radius: 20px; padding: 18px 20px; }}
.lg-age.actual {{ background: {INK}; color: #fff; }}
.lg-age.bio {{ background: {CARD}; border: 2px solid {EMERALD}; }}
.lg-age .k {{ font-size: 0.88rem; opacity: 0.75; font-weight: 600; }}
.lg-age .v {{ font-size: 3.4rem; font-weight: 800; letter-spacing: -0.05em; line-height: 1; margin-top: 10px; }}
.lg-age .v small {{ font-size: 1rem; font-weight: 600; letter-spacing: 0; margin-left: 6px; opacity: 0.7; }}
.lg-age.bio .v {{ color: {EMERALD_D}; }}
.lg-note {{ color: {MUTED}; font-size: 0.85rem; margin-top: 14px; position: relative; }}
.lg-grid3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 14px; }}
.lg-metric h3 {{ font-size: 0.95rem; font-weight: 700; margin: 0; padding: 0; color: {INK}; }}
.lg-metric .s {{ color: {MUTED}; font-size: 0.84rem; margin-top: 2px; }}
.lg-metric .viz {{ display: grid; place-items: center; height: 150px; margin-top: 8px; position: relative; }}
.lg-metric .num {{ position: absolute; inset: 0; display: grid; place-items: center; text-align: center; }}
.lg-metric .num b {{ display: block; font-size: 2rem; font-weight: 800; letter-spacing: -0.04em; color: {INK}; line-height: 1; }}
.lg-metric .num span {{ font-size: 0.8rem; color: {EMERALD_D}; font-weight: 700; }}
.ring {{ transform: rotate(-90deg); }}
.ring .fg {{ stroke-dasharray: var(--c); stroke-dashoffset: var(--to); animation: lg-ring 1.4s cubic-bezier(.2,.8,.2,1) both; }}
@keyframes lg-ring {{ from {{ stroke-dashoffset: var(--c); }} }}
.dots circle.on {{ animation: lg-dot .4s ease-out both; }}
@keyframes lg-dot {{ from {{ opacity: 0; transform: scale(.2); }} }}
.lg-bar {{ height: 14px; border-radius: 999px; background: #F3F4F6; position: relative; width: 100%; margin-top: 46px; }}
.lg-bar i {{ position: absolute; left: 0; top: 0; bottom: 0; border-radius: 999px;
  background: linear-gradient(90deg, {EMERALD}, #34D399); animation: lg-grow 1.2s cubic-bezier(.2,.8,.2,1) both; }}
@keyframes lg-grow {{ from {{ width: 0; }} }}
.lg-scale {{ display: flex; justify-content: space-between; font-size: 0.75rem; color: {MUTED}; margin-top: 8px; }}
.lg-big {{ font-size: 2.6rem; font-weight: 800; letter-spacing: -0.05em; color: {INK}; line-height: 1; }}
.lg-opt {{ display: grid; grid-template-columns: 220px 1fr; gap: 22px; align-items: center; }}
.lg-boost {{ display: flex; align-items: baseline; gap: 8px; }}
.lg-boost .lg-big {{ color: {EMERALD_D}; }}
.lg-tags {{ display: flex; flex-wrap: wrap; gap: 10px; }}
.lg-tag {{ display: inline-flex; align-items: center; gap: 10px; border: 1px solid {LINE}; border-radius: 999px;
  padding: 8px 16px 8px 8px; background: {CARD}; font-weight: 600; color: {INK}; cursor: default; }}
.lg-tag:hover {{ border-color: {EMERALD}; }}
.lg-tag time {{ background: {INK}; color: #fff; border-radius: 999px; padding: 4px 10px; font-size: 0.82rem; }}
.lg-h2 {{ font-size: 1.25rem; font-weight: 800; letter-spacing: -0.02em; color: {INK}; margin: 26px 0 10px; }}
.lg-gene {{ display: block; background: {CARD}; border: 1px solid {LINE}; border-radius: 20px; margin-bottom: 10px; }}
.lg-gene summary {{ list-style: none; display: grid; grid-template-columns: 52px 1fr auto 20px; gap: 14px;
  align-items: center; padding: 14px 18px; cursor: pointer; }}
.lg-gene summary::-webkit-details-marker {{ display: none; }}
.lg-gene .ico {{ width: 52px; height: 52px; border-radius: 16px; background: {TINT}; display: grid; place-items: center; font-size: 1.5rem; }}
.lg-gene.watch .ico {{ background: {AMBER_T}; }}
.lg-gene .t {{ font-weight: 700; color: {INK}; font-size: 1rem; }}
.lg-gene .f {{ color: {MUTED}; font-size: 0.9rem; margin-top: 2px; }}
.lg-gene .chev {{ color: {MUTED}; transition: transform .2s; }}
.lg-gene[open] .chev {{ transform: rotate(90deg); }}
.lg-gene[open] {{ border-color: {EMERALD}; }}
.lg-gene .body {{ padding: 0 18px 16px 84px; color: {BODY}; font-size: 0.93rem; line-height: 1.55; }}
.lg-gene .body b {{ color: {INK}; }}
.st-key-banner {{ border-radius: 26px; padding: 30px 30px 26px; position: relative; overflow: hidden;
  background: radial-gradient(400px 240px at 85% 20%, rgba(255,255,255,0.18), transparent 70%),
  linear-gradient(135deg, {EMERALD_D}, {EMERALD}); }}
.st-key-banner h2 {{ color: #fff; font-size: 1.8rem; font-weight: 800; letter-spacing: -0.03em; margin: 0; padding: 0; max-width: 24ch; line-height: 1.15; }}
.st-key-banner p {{ color: rgba(255,255,255,0.88); max-width: 46ch; margin: 8px 0 4px; }}
.st-key-banner .stButton button {{ background: #fff; color: {EMERALD_D}; border: 0; border-radius: 999px;
  font-weight: 700; padding: 10px 20px; }}
.st-key-banner .stButton button:hover {{ background: {INK}; color: #fff; }}
.st-key-banner .stButton button p {{ color: inherit; margin: 0; }}
.lg-strand {{ position: absolute; right: 24px; top: 6px; width: 220px; height: 200px; opacity: 0.5;
  animation: lg-float 8s ease-in-out infinite; pointer-events: none; }}
.lg-center {{ text-align: center; margin: 8px 0 0; }}
.lg-center .lg-big {{ font-size: 4.2rem; color: {EMERALD_D}; }}
.lg-center p {{ color: {MUTED}; margin: 6px 0 0; font-weight: 600; }}
.lg-rec {{ display: grid; grid-template-columns: 46px 1fr auto; gap: 14px; align-items: center; padding: 14px 0;
  border-top: 1px solid {LINE}; }}
.lg-rec:first-of-type {{ border-top: 0; }}
.lg-rec .ico {{ width: 46px; height: 46px; border-radius: 14px; background: {TINT}; display: grid; place-items: center; font-size: 1.3rem; }}
.lg-rec .t {{ font-weight: 700; color: {INK}; }} .lg-rec .t span {{ color: {EMERALD_D}; font-weight: 700; margin-left: 6px; }}
.lg-rec .d {{ color: {MUTED}; font-size: 0.88rem; margin-top: 2px; }}
.lg-rec .y {{ font-weight: 800; font-size: 1.2rem; color: {INK}; letter-spacing: -0.02em; }}
.st-key-cta .stButton button {{ background: {INK}; color: #fff; border-radius: 999px; padding: 14px 28px; font-weight: 700;
  border: 0; font-size: 1rem; }}
.st-key-cta .stButton button:hover {{ background: {EMERALD_D}; color: #fff; }}
.st-key-navbar {{ position: fixed; bottom: 22px; left: 50%; transform: translateX(-50%); z-index: 999990;
  width: auto !important; background: {INK}; border-radius: 999px; padding: 8px; gap: 4px;
  box-shadow: 0 12px 30px rgba(17,24,39,0.28); }}
.st-key-navbar .stButton button {{ background: transparent; color: #9CA3AF; border: 0; border-radius: 999px;
  padding: 10px 18px; font-weight: 600; min-height: 0; }}
.st-key-navbar .stButton button:hover {{ color: #fff; }}
.st-key-navbar div[class*="_on"] .stButton button {{ background: {EMERALD}; color: #fff; }}
.st-key-navbar button:focus-visible {{ outline: 2px solid #fff !important; outline-offset: 2px; }}
div[class*="st-key-screen_"] {{ animation: lg-slide .45s cubic-bezier(.2,.8,.2,1) both; }}
@keyframes lg-slide {{ from {{ opacity: 0; transform: translateX(28px); }} to {{ opacity: 1; transform: none; }} }}
@media (max-width: 760px) {{
  .lg-grid3 {{ grid-template-columns: 1fr; }} .lg-opt {{ grid-template-columns: 1fr; }}
  .lg-age .v {{ font-size: 2.6rem; }} .lg-helix {{ opacity: 0.25; }}
  .st-key-navbar .stButton button {{ padding: 10px 14px; }}
  .st-key-navbar .stButton button p {{ display: none; }} }}
@media (prefers-reduced-motion: reduce) {{ *, *::before, *::after {{ animation: none !important; transition: none !important; }} }}
</style>
""")


# --------------------------------------------------------------------------- #
# Graphics
# --------------------------------------------------------------------------- #
def helix_svg(cls: str, color: str = EMERALD, rungs: int = 14) -> str:
    """Double helix drawn from two phase-shifted sine strands and connecting rungs."""
    w, h, amp = 300, 260, 34
    pts_a, pts_b, lines = [], [], []
    for i in range(61):
        y = i * h / 60
        x_a = w / 2 + amp * math.sin(i / 60 * 4 * math.pi)
        x_b = w / 2 - amp * math.sin(i / 60 * 4 * math.pi)
        pts_a.append(f"{x_a:.1f},{y:.1f}")
        pts_b.append(f"{x_b:.1f},{y:.1f}")
    for j in range(rungs):
        t = (j + 0.5) / rungs
        y = t * h
        xa = w / 2 + amp * math.sin(t * 4 * math.pi)
        xb = w / 2 - amp * math.sin(t * 4 * math.pi)
        lines.append(f'<line x1="{xa:.1f}" y1="{y:.1f}" x2="{xb:.1f}" y2="{y:.1f}" stroke="{color}" '
                     f'stroke-width="2" stroke-linecap="round" opacity="0.45"/>')
        lines.append(f'<circle cx="{xa:.1f}" cy="{y:.1f}" r="3.4" fill="{color}"/>'
                     f'<circle cx="{xb:.1f}" cy="{y:.1f}" r="3.4" fill="{color}" opacity="0.6"/>')
    return (f'<svg class="{cls}" viewBox="0 0 {w} {h}" aria-hidden="true">'
            f'<polyline points="{" ".join(pts_a)}" fill="none" stroke="{color}" stroke-width="3" stroke-linecap="round"/>'
            f'<polyline points="{" ".join(pts_b)}" fill="none" stroke="{color}" stroke-width="3" stroke-linecap="round" opacity="0.6"/>'
            f'{"".join(lines)}</svg>')


def ring_svg(pct: float, size: int = 140, stroke: int = 12) -> str:
    r = (size - stroke) / 2
    c = 2 * math.pi * r
    to = c * (1 - pct / 100)
    return (f'<svg class="ring" width="{size}" height="{size}" viewBox="0 0 {size} {size}" aria-hidden="true">'
            f'<circle cx="{size / 2}" cy="{size / 2}" r="{r}" fill="none" stroke="#F3F4F6" stroke-width="{stroke}"/>'
            f'<circle class="fg" cx="{size / 2}" cy="{size / 2}" r="{r}" fill="none" stroke="{EMERALD}" '
            f'stroke-width="{stroke}" stroke-linecap="round" style="--c:{c:.1f};--to:{to:.1f}"/></svg>')


def dots_svg(pct: float, size: int = 140, n: int = 44) -> str:
    r = size / 2 - 8
    on = round(pct / 100 * n)
    dots = []
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * i / n
        x, y = size / 2 + r * math.cos(a), size / 2 + r * math.sin(a)
        if i < on:
            dots.append(f'<circle class="on" cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{EMERALD}" '
                        f'style="animation-delay:{i * 22}ms;transform-origin:{x:.1f}px {y:.1f}px"/>')
        else:
            dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{LINE}"/>')
    return f'<svg class="dots" width="{size}" height="{size}" viewBox="0 0 {size} {size}" aria-hidden="true">{"".join(dots)}</svg>'


def flower_html() -> str:
    """Interactive petal chart: petal length is the years gained; hover or tap a petal for detail."""
    max_y = max(p[2] for p in PETALS)
    petals, legend = [], []
    for i, (name, icon, years) in enumerate(PETALS):
        angle = -90 + i * 360 / len(PETALS)
        length = 70 + 110 * years / max_y
        width = 36 + 18 * years / max_y
        shade = 0.45 + 0.55 * years / max_y
        petals.append(
            f'<g class="petal" data-i="{i}" tabindex="0" role="button" aria-label="{name}: minus {years} years" '
            f'transform="rotate({angle:.1f} 210 210)">'
            f'<path d="M210,210 C{210 + length * 0.35:.1f},{210 - width:.1f} {210 + length * 0.85:.1f},{210 - width:.1f} '
            f'{210 + length:.1f},210 C{210 + length * 0.85:.1f},{210 + width:.1f} {210 + length * 0.35:.1f},{210 + width:.1f} 210,210Z" '
            f'fill="rgba(16,185,129,{shade:.2f})" stroke="#fff" stroke-width="2"/>'
            f'<text x="{210 + length + 16:.1f}" y="210" transform="rotate({-angle:.1f} {210 + length + 16:.1f} 210)" '
            f'text-anchor="middle" dominant-baseline="central" font-size="20">{icon}</text></g>')
        legend.append(f'<button class="lg-leg" data-i="{i}"><span>{icon}</span>{name}<b>−{years}y</b></button>')
    data = [{"name": n, "icon": ic, "years": y} for n, ic, y in PETALS]
    return compact(f"""<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="{FONT_URL}">
<style>
body{{margin:0;font-family:{FONT};color:{INK};background:transparent}}
.wrap{{display:grid;grid-template-columns:420px 1fr;gap:18px;align-items:center}}
svg{{width:420px;height:420px;overflow:visible}}
.petal{{cursor:pointer;transform-box:view-box;transition:opacity .2s}}
.petal path{{transition:fill .2s, transform .25s}}
.petal:hover path,.petal.on path{{fill:{EMERALD_D}}}
.petal:focus{{outline:none}} .petal:focus-visible path{{stroke:{INK};stroke-width:3}}
.dim .petal:not(.on){{opacity:.45}}
.grow{{animation:grow 1s cubic-bezier(.2,.8,.2,1) both}}
@keyframes grow{{from{{transform:scale(.2);opacity:0}}}}
.legs{{display:flex;flex-direction:column;gap:8px}}
.lg-leg{{display:grid;grid-template-columns:28px 1fr auto;align-items:center;gap:8px;border:1px solid {LINE};
border-radius:14px;background:#fff;padding:10px 14px;font:600 15px {FONT};color:{INK};cursor:pointer;text-align:left}}
.lg-leg b{{font-weight:800}} .lg-leg.on{{border-color:{EMERALD};background:{TINT}}}
.lg-leg:focus-visible{{outline:2px solid {EMERALD};outline-offset:2px}}
@media (max-width:700px){{.wrap{{grid-template-columns:1fr}} svg{{width:320px;height:320px}}}}
@media (prefers-reduced-motion:reduce){{.grow{{animation:none}}}}
</style></head><body><div class="wrap">
<svg viewBox="0 0 420 420" id="fl" role="img" aria-label="Longevity impact by area">
<g class="grow" style="transform-origin:210px 210px">{"".join(petals)}</g>
<circle cx="210" cy="210" r="62" fill="#fff" stroke="{LINE}"/>
<text id="c1" x="210" y="202" text-anchor="middle" font-size="30" font-weight="800" fill="{EMERALD_D}">5 areas</text>
<text id="c2" x="210" y="230" text-anchor="middle" font-size="13" font-weight="600" fill="{MUTED}">Tap a petal</text>
</svg>
<div class="legs">{"".join(legend)}</div></div>
<script>
const D={json.dumps(data)};
const fl=document.getElementById('fl'),c1=document.getElementById('c1'),c2=document.getElementById('c2');
let cur=-1;
function pick(i){{
  cur=(cur===i)?-1:i;
  document.querySelectorAll('[data-i]').forEach(e=>e.classList.toggle('on',+e.dataset.i===cur));
  fl.classList.toggle('dim',cur>=0);
  if(cur<0){{c1.textContent='5 areas';c2.textContent='Tap a petal';return;}}
  c1.textContent='−'+D[cur].years+'y';c2.textContent=D[cur].name;
}}
document.querySelectorAll('[data-i]').forEach(e=>{{
  e.addEventListener('click',()=>pick(+e.dataset.i));
  e.addEventListener('keydown',ev=>{{if(ev.key==='Enter'||ev.key===' '){{ev.preventDefault();pick(+e.dataset.i);}}}});
}});
</script></body></html>""")


# --------------------------------------------------------------------------- #
# Navigation
# --------------------------------------------------------------------------- #
st.session_state.setdefault("screen", "home")


def go(screen: str) -> None:
    st.session_state.screen = screen


def top_bar(title: str, subtitle: str) -> None:
    show(f"""<div class="lg lg-top"><div><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>
<div class="lg-actions">
<div class="lg-bell" title="2 new insights" aria-label="Notifications, 2 new"><svg width="20" height="20" viewBox="0 0 24 24" fill="none"
 stroke="{INK}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/>
 <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/></svg><i></i></div>
<div class="lg-avatar" title="{esc(PROFILE['name'])}">{esc(PROFILE['initials'])}</div></div></div>""")


# --------------------------------------------------------------------------- #
# Screens
# --------------------------------------------------------------------------- #
def screen_home() -> None:
    top_bar("Longevity", "Understand How You Age")
    p = PROFILE
    diff = p["actual_age"] - p["bio_age"]
    show(f"""<div class="lg lg-card lg-hero">{helix_svg("lg-helix")}
<span class="lg-pill green">−{diff} Years</span>
<span style="color:{MUTED};font-weight:600;margin-left:8px">younger than your calendar age</span>
<div class="lg-ages">
 <div class="lg-age actual"><div class="k">Actual Age</div><div class="v">{p['actual_age']}<small>Years</small></div></div>
 <div class="lg-age bio"><div class="k" style="color:{EMERALD_D}">Biological Age</div><div class="v">{p['bio_age']}<small>Years</small></div></div>
</div>
<div class="lg-note">From your blood panel, DNA markers and 30 days of wearable data. Updated {esc(p['updated'])}.</div>
</div>""")
    show(f"""<div class="lg lg-grid3">
<div class="lg-card lg-metric"><h3>Energy Status</h3><div class="s">Cell health</div>
 <div class="viz">{ring_svg(p['energy'])}<div class="num"><div><b>{p['energy']}%</b><span>Optimal</span></div></div></div></div>
<div class="lg-card lg-metric"><h3>Stress Level</h3><div class="s">7-day average from heart-rate variability</div>
 <div style="display:flex;align-items:baseline;gap:8px;margin-top:22px"><span class="lg-big">{p['stress']}%</span>
 <span class="lg-pill green" style="padding:3px 10px;font-size:0.8rem">Low</span></div>
 <div class="lg-bar" style="margin-top:20px" role="img" aria-label="Stress {p['stress']} percent"><i style="width:{p['stress']}%"></i></div>
 <div class="lg-scale"><span>Low</span><span>Moderate</span><span>High</span></div></div>
<div class="lg-card lg-metric"><h3>Longevity Potential</h3><div class="s">How much room your habits leave</div>
 <div class="viz">{dots_svg(p['potential'])}<div class="num"><div><b>{p['potential']}%</b><span>Optimal</span></div></div></div></div>
</div>""")
    tags = "".join(f'<span class="lg-tag" title="{esc(tip)}"><time>{t}</time>{icon} {esc(name)}</span>'
                   for t, name, icon, tip in PLAN_PILLS)
    show(f"""<div class="lg lg-h2">Age Optimization</div>
<div class="lg lg-card lg-opt">
 <div><div class="lg-boost"><span class="lg-big">+{p['boost']}%</span>
 <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="{EMERALD_D}" stroke-width="2.5" stroke-linecap="round"
 stroke-linejoin="round" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg></div>
 <div style="color:{MUTED};font-weight:600;margin-top:4px">Score boost if you follow today's plan</div></div>
 <div><div style="font-weight:700;margin-bottom:10px;color:{INK}">Today</div><div class="lg-tags">{tags}</div></div>
</div>""")


def screen_genetics() -> None:
    top_bar("Genetics", "Your genetic risk overview")
    with st.container(key="banner"):
        show(f"""<div class="lg">{helix_svg("lg-strand", "#FFFFFF", 12)}
<h2>Your genes set the starting line, not the finish.</h2>
<p>Five areas analysed from your DNA kit. Most risks here respond strongly to sleep, training and food.</p></div>""")
        st.button("Discover Your Potential", on_click=go, args=("activity",), key="discover")
    show('<div class="lg lg-h2">Genetic markers</div>')
    cards = []
    for g in GENETICS:
        tone = "green" if g["tone"] == "good" else "amber"
        cards.append(f"""<details class="lg lg-gene {g['tone']}"><summary>
<span class="ico" aria-hidden="true">{g['icon']}</span>
<span><div class="t">{esc(g['title'])}</div><div class="f">{esc(g['finding'])}</div></span>
<span class="lg-pill {tone}" style="font-size:0.8rem;padding:4px 12px">{esc(g['level'])}</span>
<span class="chev" aria-hidden="true">›</span></summary>
<div class="body">{esc(g['detail'])}<br><b>What helps:</b> {esc(g['action'])}</div></details>""")
    show("".join(cards))
    st.caption("Demo profile. Genetic findings describe tendencies, not diagnoses.")


@st.dialog("Your full longevity plan")
def full_plan() -> None:
    st.markdown("A 12-week plan built around your three highest-impact areas.")
    for weeks, focus, items in [
        ("Weeks 1–4", "Sleep consistency", "Fixed 22:30 lights-out, morning daylight within an hour of waking, no caffeine after 14:00."),
        ("Weeks 5–8", "Training base", "Two zone 2 sessions of 40 minutes and one full-body strength session each week."),
        ("Weeks 9–12", "Nutrition and recovery", "Protein at 1.4 g/kg, a walk after main meals, one full rest day after hard sessions."),
    ]:
        st.markdown(f"**{weeks}: {focus}**  \n{items}")
    st.caption("Expected change: up to −9 years of biological age if all steps are kept. Retest at week 12.")
    if st.button("Start week 1", type="primary", width="stretch"):
        st.session_state.plan_started = True
        st.rerun()


def screen_potential() -> None:
    top_bar("Your Potential", "Where your next years of health come from")
    show(f"""<div class="lg lg-center"><div class="lg-big">−9 years</div><p>Potential Improvement</p></div>""")
    st.iframe(flower_html(), height=440)
    recs = "".join(f"""<div class="lg-rec"><span class="ico" aria-hidden="true">{icon}</span>
<div><div class="t">{esc(name)}<span>({esc(gain)})</span></div><div class="d">{esc(how)}</div></div>
<div class="y">−{years} years</div></div>""" for icon, name, gain, how, years in RECOMMENDATIONS)
    show(f"""<div class="lg lg-h2">Top Recommendations</div><div class="lg lg-card" style="padding:8px 22px">{recs}</div>""")
    st.write("")
    with st.container(key="cta", horizontal=True, horizontal_alignment="center"):
        if st.session_state.get("plan_started"):
            st.success("Week 1 started. Tonight's target: lights out by 22:30.")
        else:
            if st.button("Unlock Full Plan", key="unlock"):
                full_plan()


def screen_profile() -> None:
    top_bar("Profile", "Your data and settings")
    p = PROFILE
    show(f"""<div class="lg lg-card" style="display:flex;gap:18px;align-items:center">
<div class="lg-avatar" style="width:64px;height:64px;font-size:1.2rem">{esc(p['initials'])}</div>
<div><div style="font-weight:800;font-size:1.3rem;color:{INK}">{esc(p['name'])}</div>
<div style="color:{MUTED}">{p['actual_age']} years. Biological age {p['bio_age']}.</div></div></div>""")
    show('<div class="lg lg-h2">Connected data</div>')
    rows = [("🩸", "Blood panel", "42 biomarkers, tested 28 November 2026"),
            ("🧬", "DNA kit", "Genotyped, 5 longevity areas reported"),
            ("⌚", "Wearable", "Sleep, heart-rate variability and activity, synced daily")]
    show('<div class="lg lg-card" style="padding:8px 22px">' + "".join(
        f'<div class="lg-rec"><span class="ico">{i}</span><div><div class="t">{esc(t)}</div><div class="d">{esc(d)}</div></div>'
        f'<span class="lg-pill green" style="font-size:0.8rem;padding:4px 12px">Connected</span></div>' for i, t, d in rows)
         + "</div>")
    show('<div class="lg lg-h2">Notifications</div>')
    st.toggle("Daily plan reminders", value=True)
    st.toggle("Weekly progress summary", value=True)
    st.caption("Demo profile. Not medical advice.")


RENDER = {"home": screen_home, "activity": screen_potential, "analytics": screen_genetics, "profile": screen_profile}
current = st.session_state.screen
with st.container(key=f"screen_{current}"):
    RENDER[current]()

with st.container(key="navbar", horizontal=True, width="content", wrap=False):
    for key, (label, icon) in SCREENS.items():
        with st.container(key=f"nav_{key}_{'on' if key == current else 'off'}", width="content"):
            st.button(label, icon=icon, key=f"navbtn_{key}", on_click=go, args=(key,), type="tertiary")
