"""Hand-built view models for the component gallery (plan §13.2). Owner: Antigravity Agent."""

from __future__ import annotations

from ui.viewmodel import (
    BandScaleVM, Chip, CoverageVM, DriverChip, GlyphVM, HeaderVM, HeroVM, LeverVM, MarkerRowVM, MetricVM, SuiteVM,
)

HEADER = HeaderVM(
    title="Stemgerm", subtitle="Stem-cell & IVG safety QC", settings_modified=True,
    chips=[
        Chip("Source", "Demo: hESC / iPSC bulk", "caution"), Chip("Engine", "Mock Diagnostic Engine"),
        Chip("Passage", "P20", mono=True), Chip("Threshold", "|z| ≥ 1.0", mono=True), Chip("MD5", "6180add9", mono=True),
    ],
)


def _hero(decision: str, band: str, label: str, risk: float, prolif: float, longevity: float) -> HeroVM:
    return HeroVM(
        sample=f"demo_{band}", decision=decision, band=band, band_label=label, rank=2, n=3, risk=risk,
        band_scale=BandScaleVM(value=risk, others=[18.0, 71.5]),
        metrics=[
            MetricVM("risk", "Tumorigenicity", risk, "%", ".1f", f"{risk - 35:+.1f} pts vs 35 safe limit", band, tag=label, bullet=(risk, [35.0, 65.0])),
            MetricVM("prolif", "Proliferation / growth", prolif, "%", ".1f", "Informational", "neutral", bullet=(prolif, [])),
            MetricVM("longevity", "Longevity potential", longevity, "%", ".1f", f"{longevity - 70:+.0f} pts vs 70 % target",
                     "safe" if longevity >= 70 else "caution", tag="Heuristic", bullet=(longevity, [70.0])),
            MetricVM("age", "Molecular culture age", 24.3, "", ".1f", "Actual P20 · Δ +4.3p", "neutral", tag="Heuristic"),
        ],
        drivers=[DriverChip("MYC", "c-MYC ▲ +2.1σ", 2.1, "risk", "Oncogenic driver"),
                 DriverChip("TP53", "p53 ▼ −1.4σ", -1.4, "caution", "Tumour suppressor")],
        reference_note="Reference: hESC / iPSC · H1 and H9 bulk RNA-seq, GEO GSE75748",
        glyph=GlyphVM(band=band, pathways={"Wnt": 52.0, "Notch": 47.0, "MYC": risk}),
        decision_changed=False,
    )


HEROES = {
    "safe": _hero("Advance", "safe", "Safe Growth", 22.4, 41.0, 81.0),
    "caution": _hero("Review", "caution", "Moderate Risk", 48.9, 58.2, 63.0),
    "risk": _hero("Exclude", "risk", "High Risk", 72.4, 74.3, 44.7),
}

COVERAGE = CoverageVM(present=9, total=12, level="Moderate", missing_labels=["NANOG", "LIN28A", "HES1"], is_imaging=False)

SUITE = SuiteVM(
    name="Oncogenes & suppressors", icon="shield", baseline_label="vs hESC / iPSC baseline", flagged=2,
    rows=[
        MarkerRowVM("MYC", "c-MYC", "MYC", "Oncogenic transcription factor.", "log2 9.80 · z +2.10", 2.1, "High", "risk", "Nucleus", "baseline log2 8.10 ± 0.80"),
        MarkerRowVM("TP53", "p53", "TP53", "Guardian of the genome.", "log2 6.20 · z −1.40", -1.4, "Low", "caution", "Nucleus", "baseline log2 7.30 ± 0.80"),
        MarkerRowVM("BCL2", "BCL2", "", "Anti-apoptotic regulator.", "log2 5.10 · z +0.20", 0.2, "Normal", "neutral", "Mitochondria", "baseline log2 5.00 ± 0.60"),
    ],
)

LEVERS = [
    LeverVM("MYC Drive", "activity", "MYC, NPM1, ODC1, CDK4", "Use c-MYC-free reprogramming; re-derive clone", 17.7, 39.0),
    LeverVM("Anti-Apoptosis", "flask", "BCL2, BCL2L1", "Check 20q11.21 amplification; karyotype", 10.0, 22.0),
]
