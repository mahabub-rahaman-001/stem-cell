"""View-model contracts (plan §12.3). Owner: Terminal Agent.

View models hold display-ready values only. Every number is computed here from the
expressions that already exist in app.py (moved, not changed). Components never import
predictor; they receive these dataclasses.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional

import numpy as np
import pandas as pd

import predictor as P

Band = Literal["safe", "caution", "risk", "neutral"]


# --------------------------------------------------------------------------- #
# Contracts (frozen in contracts-v1; change only through a CR in AGENT_SYNC.md)
# --------------------------------------------------------------------------- #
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
class ReportVM:  # all fields interpolated by the report markup in app.py, as plain values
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


# --------------------------------------------------------------------------- #
# Lookups (names only; icon names resolve in ui/icons.py, hues in ui/tokens.py)
# --------------------------------------------------------------------------- #
BAND_KEY: dict[str, Band] = {"Safe Growth": "safe", "Moderate Risk": "caution", "High Risk": "risk"}
DECISION_KEY: dict[str, Band] = {"Advance": "safe", "Review": "caution", "Exclude": "risk"}

# (kind, key, material icon, title, identity hue) — same specs as app.py TILE_SPECS
SETUP_SPECS = [
    ("ct", "pluripotent", ":material/genetics:", "hESC / iPSC", "green"),
    ("ct", "msc", ":material/bubble_chart:", "MSC", "sky"),
    ("ct", "csc", ":material/coronavirus:", "CSCs", "violet"),
    ("ct", "pgclc", ":material/egg:", "PGCLCs", "orange"),
    ("assay", "bulk", ":material/bar_chart:", "Bulk RNA-seq", "amber"),
    ("assay", "sc", ":material/scatter_plot:", "scRNA-seq", "blue"),
    ("assay", "imaging", ":material/videocam:", "Live tracking", "pink"),
]

SUITE_ICONS = {
    "Pluripotency": "dna",
    "Proliferation": "activity",
    "Oncogenes & suppressors": "shield",
    "Wnt & Notch signalling": "waves",
    "Germline identity": "egg",
    "Morphology": "microscope",
    "Kinetics": "timer",
    "Motility": "move",
}

LEVER_ICONS = {
    "MYC Drive": "activity",
    "Suppressor Guard": "shield",
    "Residual Pluripotency": "dna",
    "Anti-Apoptosis": "flask",
    "Wnt Balance": "waves",
    "Notch Tone": "waves",
    "Cycle Velocity": "timer",
}


def tone_for_score(score: float) -> Band:
    """Same thresholds as band_color(): <35 safe, <65 caution, else risk."""
    return "safe" if score < 35 else "caution" if score < 65 else "risk"


def _signed(x: float, digits: int = 1) -> str:
    return f"{'+' if x > 0 else '−' if x < 0 else '±'}{abs(x):.{digits}f}"


# --------------------------------------------------------------------------- #
# Builders
# --------------------------------------------------------------------------- #
def build_header_vm(
    *, source: str, runtime: str, passage: int, z_thr: float, signature: str, is_demo: bool,
    defaults: dict,
) -> HeaderVM:
    settings_modified = (
        passage != defaults["passage"]
        or float(z_thr) != float(defaults["z_thr"])
        or not runtime.startswith(str(defaults["runtime_choice"]).split(" (")[0])
    )
    chips = [
        Chip("Source", source, "caution" if is_demo else "safe", tooltip="Demo presets are synthetic" if is_demo else ""),
        Chip("Engine", runtime.split(" (")[0], "neutral"),
        Chip("Passage", f"P{passage}", "neutral", mono=True),
        Chip("Threshold", f"|z| ≥ {z_thr:.1f}", "neutral", mono=True),
        Chip("MD5", signature[:8], "neutral", mono=True, tooltip=signature),
    ]
    return HeaderVM(
        title="Stemgerm",
        subtitle="Stem-cell & IVG safety QC",
        chips=chips,
        settings_modified=settings_modified,
    )


def build_setup_vm(*, cell_type: str, assay: str, data_kind: Optional[str], geo: Optional[dict]) -> SetupVM:
    loaded_assay = (geo or {}).get("kind") if data_kind == "geo" else data_kind
    rna_loaded = data_kind == "geo" or data_kind in ("bulk", "sc")
    cell_lines, assays = [], []
    for kind, key, ic, title, hue in SETUP_SPECS:
        if kind == "ct":
            cell_lines.append(Option(
                key=key, title=title, subtitle=P.CELL_TYPES[key]["detail"], icon=ic, hue=hue,
                selected=(cell_type == key),
            ))
        else:
            hint = ""
            if data_kind and rna_loaded and key == "imaging":
                hint = "Loaded file is RNA-seq"
            elif data_kind == "imaging" and key in ("bulk", "sc"):
                hint = "Loaded file is live-cell tracking"
            assays.append(Option(
                key=key, title=title, subtitle=P.ASSAYS[key]["detail"], icon=ic, hue=hue,
                selected=(assay == key), badge="Loaded data" if loaded_assay == key else "",
                disabled_hint=hint,
            ))
    return SetupVM(cell_lines=cell_lines, assays=assays)


def build_sample_bar_vm(*, results: list, rank_df: pd.DataFrame, active: str) -> SampleBarVM:
    by_name = {r.sample: r for r in results}
    options = [
        SampleOption(
            name=str(row["sample"]),
            rank=int(row["rank"]),
            decision=str(row["decision"]),
            risk=float(by_name[row["sample"]].risk_score),
            band=BAND_KEY.get(by_name[row["sample"]].risk_label, "neutral"),
        )
        for _, row in rank_df.sort_values("rank").iterrows()
    ]
    return SampleBarVM(options=options, active=active, show_strip=len(options) <= 12)


def build_hero_vm(
    *, res, results: list, decision: str, rank_no: int, n_items: int, prolif: float, tumor: float,
    longevity: float, age: dict, top_drivers: pd.Series, z_thr: float, is_img: bool, cell_type: str,
    z_series: pd.Series, prev_decision: Optional[str] = None,
) -> HeroVM:
    band = res.risk_label
    risk_diff = tumor - 35.0
    lg_diff = longevity - 70.0
    delta_p = age["delta"]
    metrics = [
        MetricVM(
            key="risk", label="Tumorigenicity", value=tumor, unit="%", fmt=".1f",
            delta_text=f"{_signed(risk_diff)} pts {'above' if risk_diff > 0 else 'below'} 35 safe limit",
            delta_tone=tone_for_score(tumor), tag=band, bullet=(tumor, [35.0, 65.0]),
        ),
        MetricVM(
            key="prolif", label="Proliferation / growth", value=prolif, unit="%", fmt=".1f",
            delta_text="Informational", delta_tone="neutral", bullet=(prolif, []),
        ),
        MetricVM(
            key="longevity", label="Longevity potential", value=longevity, unit="%", fmt=".1f",
            delta_text=f"{_signed(lg_diff, 0)} pts vs 70 % target",
            delta_tone="safe" if lg_diff >= 0 else "caution", tag="Heuristic",
            tooltip="Heuristic: safety, proliferation fit and marker coverage combined (predictor.longevity_potential)",
            bullet=(longevity, [70.0]),
        ),
        MetricVM(
            key="age", label="Molecular culture age", value=float(age["molecular_passage"]), unit="", fmt=".1f",
            delta_text=f"Actual P{age['passage']:.0f} · Δ {_signed(delta_p)}p", delta_tone="neutral",
            tag="Heuristic", tooltip="Heuristic estimate from passage, proliferation, risk and TP53 (predictor.estimate_culture_age)",
        ),
    ]
    drivers = []
    for k, v in top_drivers.items():
        if abs(v) >= z_thr:
            if is_img:
                lbl, desc = P.IMAGING_FEATURES[k][0], P.IMAGING_FEATURES[k][4]
            else:
                lbl, desc = P.GENE_INFO[k][0], P.GENE_INFO[k][2]
            status = P.marker_status(float(v), z_thr)
            drivers.append(DriverChip(
                gene=str(k), label=f"{lbl} {'▲' if v > 0 else '▼'} {_signed(float(v))}σ", z=float(v),
                tone=_level(P.marker_alert_level(k, status, cell_type, "imaging" if is_img else "bulk")),
                tooltip=desc,
            ))
    imaging = {k: float(z_series.get(k, 0.0)) for k in P.IMAGING_KEYS} if is_img else None
    return HeroVM(
        sample=res.sample,
        decision=decision,
        band=BAND_KEY.get(band, "neutral"),
        band_label=band,
        rank=rank_no,
        n=n_items,
        risk=tumor,
        band_scale=BandScaleVM(value=tumor, others=[float(r.risk_score) for r in results if r.sample != res.sample]),
        metrics=metrics,
        drivers=drivers,
        reference_note=f"Reference: {P.CELL_TYPES[cell_type]['short']} · {P.CELL_TYPES[cell_type]['reference']}",
        glyph=GlyphVM(band=BAND_KEY.get(band, "neutral"), pathways={k: float(v) for k, v in res.pathways.items()}, imaging=imaging),
        decision_changed=prev_decision is not None and prev_decision != decision,
    )


def build_coverage_vm(*, core_list: list, missing: list, confidence: str, is_img: bool) -> CoverageVM:
    labels = [
        P.IMAGING_FEATURES[m][0] if is_img else (P.GENE_INFO[m][0] if P.GENE_INFO[m][0] != m else m)
        for m in missing
    ]
    return CoverageVM(
        present=len(core_list) - len(missing), total=len(core_list), level=confidence,
        missing_labels=labels, is_imaging=is_img,
    )


def _level(level: str) -> Band:
    return level if level in ("safe", "caution", "risk", "neutral") else "neutral"


def build_marker_row(*, k: str, gm: pd.DataFrame, z_thr: float, cell_type: str, score_assay: str, is_img: bool) -> MarkerRowVM:
    """One biomarker / tracking-feature row; same expressions as the Biomarkers tab loop."""
    row_m = gm.loc[k]
    is_missing = row_m["status"] == "Missing"
    zval = np.nan if is_missing else float(row_m["z_score"])
    status = P.marker_status(zval, z_thr)
    level = P.marker_alert_level(k, status, cell_type, score_assay)
    val = row_m["log2_expression"]
    if is_img:
        title, symbol, desc = P.IMAGING_FEATURES[k][0], "", P.IMAGING_FEATURES[k][4]
        vtxt = "Not detected — baseline imputed" if is_missing else f"{val:.3g} {P.IMAGING_FEATURES[k][1]} · z {zval:+.2f}"
        base_txt = f"baseline {row_m['baseline_median']:.3g} {P.IMAGING_FEATURES[k][1]}"
        compartment = P.IMAGING_FEATURES[k][2]
    else:
        alias, compartment, desc = P.GENE_INFO[k]
        title, symbol = alias, (k if alias != k else "")
        vtxt = "Not detected — baseline imputed" if is_missing else f"log2 {val:.2f} · z {zval:+.2f}"
        med, sd = P.baseline_for(cell_type).get(k, (float(row_m["baseline_median"]), float("nan")))
        base_txt = f"baseline log2 {med:.2f} ± {sd:.2f}"
    return MarkerRowVM(
        key=k, title=title, symbol=symbol, desc=desc, value_text=vtxt,
        z=None if is_missing else zval, status=status, tone=_level(level),
        compartment=compartment, baseline_text=base_txt,
    )


def build_suites_vm(
    *, suites: dict[str, list[str]], gm: pd.DataFrame, z_thr: float, cell_type: str, score_assay: str,
    is_img: bool, cell_line_label: str,
) -> list[SuiteVM]:
    out = []
    for sname, keys in suites.items():
        rows = [build_marker_row(k=k, gm=gm, z_thr=z_thr, cell_type=cell_type, score_assay=score_assay, is_img=is_img) for k in keys]
        out.append(SuiteVM(
            name=sname,
            icon=SUITE_ICONS.get(sname, "dna"),
            baseline_label=f"vs {cell_line_label} baseline",
            flagged=sum(1 for r in rows if r.status in ("High", "Low")),
            rows=rows,
        ))
    return out


def build_levers_vm(*, plan: pd.DataFrame, total_gain: float, top: int = 4) -> list[LeverVM]:
    return [
        LeverVM(
            name=str(rr["lever"]),
            icon=LEVER_ICONS.get(str(rr["lever"]), "sparkles"),
            genes=", ".join(rr["genes"]) if isinstance(rr["genes"], (list, tuple)) else str(rr["genes"]),
            action=str(rr["action"]),
            gain=float(rr["risk_reduction"]),
            share=(float(rr["risk_reduction"]) / total_gain * 100) if total_gain > 0 else 0.0,
        )
        for _, rr in plan.head(top).iterrows()
    ]


def build_report_vm(
    *, report_id: str, sample: str, cell_line_label: str, payload: dict, source: str, age: dict,
    prolif: float, tumor: float, band: str, longevity: float, marker_rows: list[MarkerRowVM],
    missing: list, runtime: str, signature: str, qr64: str, bar_uri: Optional[str], is_img: bool,
) -> ReportVM:
    return ReportVM(
        report_id=report_id,
        sample=sample,
        cell_line=cell_line_label,
        assay=str(payload["assay"]),
        source=source,
        passage_text=f"P{age['passage']:.0f} (molecular P{age['molecular_passage']:.1f})",
        generated=str(payload["timestamp_utc"]),
        prolif=prolif,
        risk=tumor,
        band_label=band,
        band=BAND_KEY.get(band, "neutral"),
        longevity=longevity,
        marker_rows=marker_rows,
        missing=list(missing),
        runtime=runtime,
        md5=signature,
        qr_b64=qr64,
        barcode_uri=bar_uri,
        is_imaging=is_img,
    )


