"""Component gallery (dev only).  Run:  streamlit run ui/components/_gallery.py

Query params:  ?case=safe|caution|risk   &changed=1   &section=all|hero|tiles|primitives
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from ui.components import _fixtures as F  # noqa: E402
from ui.components._contracts_local import Chip  # noqa: E402
from ui.components.cards import badge, callout, chip_row, eyebrow  # noqa: E402
from ui.components.hero import render_hero  # noqa: E402
from ui.components.states import coverage_callout_html, skeleton_html  # noqa: E402
from ui.icons import IDENTITY_ICON, icon, names  # noqa: E402

st.set_page_config(page_title="Stemgerm · component gallery", layout="wide")

# TEMPORARY token block mirroring plan §6.2–§6.4 and §7.2, until ui/tokens.py (Terminal Agent)
# emits the real :root. Names requested in AGENT_SYNC.md CR-1.
TEMP_TOKENS = """
:root{
--sg-ink:#1B2149;--sg-on-ink:#FFFFFF;--sg-text:#111827;--sg-text-2:#374151;--sg-text-muted:#5B6475;--sg-text-faint:#9CA3AF;
--sg-bg:#F7F8FB;--sg-surface:#FFFFFF;--sg-surface-2:#F3F5F9;--sg-surface-3:#E9EDF4;--sg-border:#E4E8EF;--sg-border-strong:#CBD3DF;
--sg-brand:#7C3AED;--sg-brand-700:#6D28D9;--sg-brand-50:#F5F1FF;--sg-focus:#4F46E5;
--sg-safe-600:#059669;--sg-safe-700:#047857;--sg-safe-50:#ECFDF5;
--sg-caution-600:#D97706;--sg-caution-700:#B45309;--sg-caution-50:#FFFBEB;
--sg-risk-600:#E11D48;--sg-risk-700:#BE123C;--sg-risk-50:#FFF1F2;
--sg-neutral-700:#4B5563;--sg-neutral-50:#F3F4F6;
--sg-hue-pluripotent:#10B981;--sg-hue-msc:#0EA5E9;--sg-hue-csc:#8B5CF6;--sg-hue-pgclc:#F97316;
--sg-hue-bulk:#F59E0B;--sg-hue-sc:#3B82F6;--sg-hue-imaging:#EC4899;
--sg-font-sans:'Inter',system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
--sg-font-mono:'JetBrains Mono',ui-monospace,'SF Mono',Menlo,Consolas,monospace;
--sg-space-1:4px;--sg-space-2:8px;--sg-space-3:12px;--sg-space-4:16px;--sg-space-5:20px;--sg-space-6:24px;--sg-space-7:32px;--sg-space-8:48px;
--sg-radius-chip:6px;--sg-radius-control:10px;--sg-radius-card:14px;
--sg-elev-1:0 1px 2px rgba(27,33,73,.06),0 1px 1px rgba(27,33,73,.04);
--sg-elev-2:0 8px 24px rgba(27,33,73,.08),0 2px 6px rgba(27,33,73,.04);
--sg-elev-3:0 16px 48px rgba(27,33,73,.12);
--sg-dur-1:120ms;--sg-dur-2:180ms;--sg-dur-3:240ms;--sg-dur-4:600ms;--sg-dur-5:1200ms;
--sg-ease-standard:cubic-bezier(.2,0,0,1);--sg-ease-emphasized:cubic-bezier(.2,.8,.2,1);--sg-ease-out-quart:cubic-bezier(.16,1,.3,1);
}
.stApp{background:var(--sg-bg);font-family:var(--sg-font-sans);}
.block-container{max-width:1360px;padding-top:1.5rem;}
"""
CSS = (Path(__file__).resolve().parents[1] / "css" / "components.css").read_text(encoding="utf-8")
st.markdown(f"<style>{TEMP_TOKENS}\n{CSS}</style>", unsafe_allow_html=True)

qp = st.query_params
case = qp.get("case", "risk")
changed = qp.get("changed", "0") == "1"
section = qp.get("section", "all")

st.markdown("### Stemgerm component gallery")
st.caption("Fixture data only (ui/components/_fixtures.py). Not predictor output.")

if section in ("all", "primitives"):
    st.markdown(eyebrow("Primitives"), unsafe_allow_html=True)
    st.markdown(
        " ".join(badge(t, k) for t, k in [("Normal", "safe"), ("▲ High", "caution"), ("▼ Low", "risk"), ("Missing", "neutral")])
        + "<div style='height:10px'></div>"
        + chip_row([Chip("", "Demo: Normal iPSC/hESC sample", "caution"), Chip("Engine", "Mock heuristic"),
                    Chip("", "P20", mono=True), Chip("|z| ≥", "1.0", mono=True, tooltip="High/Low call threshold"),
                    Chip("MD5", "3f9a1c2e", mono=True)])
        + "<div style='height:10px'></div>"
        + callout("<b>Model note.</b> The trained model could not score this data; the mock engine was used.", "caution"),
        unsafe_allow_html=True,
    )
    st.markdown(
        "<div class='sgc-card' style='margin-top:12px'>" + eyebrow(f"Icons ({len(names())})")
        + "<div style='display:flex;flex-wrap:wrap;gap:14px;margin-top:10px;color:var(--sg-ink)'>"
        + "".join(f"<span title='{n}'>{icon(n, 22)}</span>" for n in names()) + "</div></div>",
        unsafe_allow_html=True,
    )

if section in ("all", "tiles"):
    st.markdown("<div style='height:16px'></div>" + eyebrow("Setup tiles (A-1.1 bridge on st.button)"), unsafe_allow_html=True)
    specs = [("pluripotent", ":material/genetics:", "hESC / iPSC", "Pluripotent"),
             ("msc", ":material/skeleton:", "MSC", "Stromal"),
             ("csc", ":material/warning:", "CSCs", "Tumor risk"),
             ("pgclc", ":material/labs:", "PGCLCs", "IVG precursor"),
             ("bulk", ":material/bar_chart:", "Bulk RNA-seq", "Expression"),
             ("sc", ":material/biotech:", "scRNA-seq", "Pseudobulk"),
             ("imaging", ":material/videocam:", "Live tracking", "Morphology")]
    active = {"pluripotent", "bulk"}
    cols = st.columns(7, gap="small")
    for col, (key, mi, title, sub) in zip(cols, specs):
        is_active = key in active
        wrap = f"tile_{key}" + (f" tile_active_{key}" if is_active else "")
        with col, st.container(key=wrap):
            st.button(f"**{title}**\n{sub}" + ("\n✓ Selected" if is_active else ""), key=f"g_btn_{key}",
                      icon=mi, width="stretch")

if section in ("all", "hero"):
    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)
    st.markdown(coverage_callout_html(F.coverage(3)), unsafe_allow_html=True)
    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
    render_hero(F.hero(case, changed))

if section == "all":
    st.markdown("<div style='height:16px'></div>" + eyebrow("Skeleton (appears after 300 ms)"), unsafe_allow_html=True)
    st.markdown(skeleton_html(2), unsafe_allow_html=True)
