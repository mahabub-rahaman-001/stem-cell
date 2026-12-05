"""Coverage meter, missing-marker callout, skeleton (plan §5.4, §5.15)."""
from __future__ import annotations

from ui.components._contracts_local import CoverageVM
from ui.components.cards import esc, tip, tone_cls
from ui.icons import icon

_LEVEL_TONE = {"High": "safe", "Moderate": "caution", "Low": "risk"}


def coverage_callout_html(vm: CoverageVM) -> str:
    """Missing-marker guard with a segmented coverage meter. Empty string when nothing is missing."""
    if not vm.missing_labels:
        return ""
    noun = "features" if vm.is_imaging else "markers"
    tone = _LEVEL_TONE.get(vm.level, "caution")
    segs = "".join('<span></span>' for _ in range(vm.present)) + "".join(
        '<span class="is-missing"></span>' for _ in range(max(vm.total - vm.present, 0)))
    chips = "".join(f'<span class="sgc-chip">{esc(m)}</span>' for m in vm.missing_labels)
    level = tip(
        f'<span class="sgc-badge {tone_cls(tone)}">Marker coverage: {esc(vm.level)}</span>',
        f"Share of the core panel present in the file ({vm.present} of {vm.total}). "
        "This is coverage, not a statistical confidence.",
    )
    return (
        f'<div class="sgc-callout sgc-tone-caution" role="note">{icon("triangle-alert", 18)}'
        f'<div class="sgc-coverage">'
        f'<div class="sgc-coverage-head"><b>Missing {noun} ({len(vm.missing_labels)})</b>'
        f'<span class="sgc-num">{vm.present}/{vm.total} detected</span>{level}</div>'
        f'<div class="sgc-coverage-meter" style="--n:{max(vm.total, 1)}" role="img" '
        f'aria-label="{vm.present} of {vm.total} core {noun} detected">{segs}</div>'
        f'<div class="sgc-chip-row">{chips}</div>'
        f'<div class="sgc-muted" style="font-size:13px">Scoring continues: each missing {noun[:-1]} is '
        f'imputed at its reference value (z = 0).</div>'
        f"</div></div>"
    )


def skeleton_html(rows: int = 3) -> str:
    """Hero-shaped loading skeleton. Appears only after 300 ms (CSS) to avoid flashing."""
    bars = "".join(f'<div class="sgc-skel" style="height:{h}px"></div>' for h in ([120] + [64] * rows))
    return f'<div class="sgc-skeleton" aria-busy="true" aria-label="Loading analysis">{bars}</div>'
