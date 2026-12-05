"""TEMPORARY local copy of the view-model contracts (plan §12.3).

Owned by the Antigravity Agent only until the Terminal Agent tags ``contracts-v1`` and
ships ``ui/viewmodel.py``. At that tag, delete this file and change imports in
``ui/components/*`` from ``ui.components._contracts_local`` to ``ui.viewmodel``.
Field names and types must stay identical to §12.3.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional

Band = Literal["safe", "caution", "risk", "neutral"]


@dataclass(frozen=True)
class Chip:
    label: str
    value: str
    tone: Band = "neutral"
    mono: bool = False
    tooltip: str = ""


@dataclass(frozen=True)
class HeaderVM:
    title: str
    subtitle: str
    chips: list[Chip]
    settings_modified: bool


@dataclass(frozen=True)
class Option:
    key: str
    title: str
    subtitle: str
    icon: str
    hue: str
    selected: bool
    badge: str = ""
    disabled_hint: str = ""


@dataclass(frozen=True)
class SetupVM:
    cell_lines: list[Option]
    assays: list[Option]


@dataclass(frozen=True)
class SampleOption:
    name: str
    rank: int
    decision: str
    risk: float
    band: Band


@dataclass(frozen=True)
class SampleBarVM:
    options: list[SampleOption]
    active: str
    show_strip: bool


@dataclass(frozen=True)
class MetricVM:
    key: str
    label: str
    value: float
    unit: str
    fmt: str
    delta_text: str
    delta_tone: Band
    tag: str = ""
    tooltip: str = ""
    bullet: Optional[tuple[float, list[float]]] = None  # (value, thresholds)


@dataclass(frozen=True)
class DriverChip:
    gene: str
    label: str
    z: float
    tone: Band
    tooltip: str


@dataclass(frozen=True)
class BandScaleVM:
    value: float
    others: list[float]
    thresholds: tuple[float, float] = (35.0, 65.0)


@dataclass(frozen=True)
class GlyphVM:
    band: Band
    pathways: dict[str, float]
    imaging: Optional[dict[str, float]] = None


@dataclass(frozen=True)
class HeroVM:
    sample: str
    decision: Literal["Advance", "Review", "Exclude"]
    band: Band
    band_label: str
    rank: int
    n: int
    risk: float
    band_scale: BandScaleVM
    metrics: list[MetricVM]
    drivers: list[DriverChip]
    reference_note: str
    glyph: GlyphVM
    decision_changed: bool


@dataclass(frozen=True)
class CoverageVM:
    present: int
    total: int
    level: str
    missing_labels: list[str]
    is_imaging: bool


@dataclass(frozen=True)
class MarkerRowVM:
    key: str
    title: str
    symbol: str
    desc: str
    value_text: str
    z: Optional[float]
    status: str
    tone: Band
    compartment: str
    baseline_text: str


@dataclass(frozen=True)
class SuiteVM:
    name: str
    icon: str
    baseline_label: str
    flagged: int
    rows: list[MarkerRowVM]


@dataclass(frozen=True)
class LeverVM:
    name: str
    icon: str
    genes: str
    action: str
    gain: float
    share: float


@dataclass(frozen=True)
class ReportVM:
    report_id: str
    sample: str
    cell_line: str
    assay: str
    source: str
    passage_text: str
    generated: str
    prolif: float
    risk: float
    band_label: str
    band: Band
    longevity: float
    marker_rows: list[MarkerRowVM]
    missing: list[str]
    runtime: str
    md5: str
    qr_b64: str
    barcode_uri: Optional[str]
    is_imaging: bool
