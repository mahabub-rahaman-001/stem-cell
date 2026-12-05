"""Design tokens. Owner: Terminal Agent. Raw hex values belong here only (plan §6.1)."""

from __future__ import annotations

NAVY = "#0F1E4A"
INK = "#0F172A"
BODY = "#334155"
MUTED = "#5B6478"
LIGHT_MUTED = "#8A93A6"
BORDER = "#E3E8F2"
PRIMARY = "#1E40AF"
PRIMARY_SOFT = "#EAF0FF"
SECONDARY = "#3B82F6"
CYAN = "#0891B2"
ACCENT = "#D97706"
ROSE = "#E11D48"
GREEN = "#10B981"
GREEN_DARK = "#059669"
TEAL = "#0E9F7E"
STATUS = {"safe": "#047857", "caution": "#B45309", "risk": "#BE123C", "neutral": "#5B6478"}
STATUS_BG = {"safe": "#ECFDF5", "caution": "#FFFBEB", "risk": "#FFF1F2", "neutral": "#F1F5F9"}
BAND_KEY = {"Safe Growth": "safe", "Moderate Risk": "caution", "High Risk": "risk"}
DECISION_KEY = {"Advance": "safe", "Review": "caution", "Exclude": "risk"}
