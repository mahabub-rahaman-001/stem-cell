"""Hero visuals. Seeded by T-0.1 (moved from app.py); owner: Antigravity Agent."""

from __future__ import annotations

import numpy as np

from ui.components.cards import badge
from ui.tokens import BAND_KEY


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
