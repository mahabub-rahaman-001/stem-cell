"""Hand-built fixture view models for the component gallery (dev only, never imported by app.py).

Values are plausible placeholders shaped like the demo presets, NOT outputs of the predictor.
They exist so components can be built and reviewed before the Terminal Agent's view-model
builders are wired.
"""
from __future__ import annotations

from ui.components._contracts_local import (
    BandScaleVM, CoverageVM, DriverChip, GlyphVM, HeroVM, MetricVM,
)

LONGEVITY_TIP = ("Heuristic: 0.65 × (100 − risk) + 0.35 × proliferation fit, scaled by marker "
                 "coverage. Not a validated measure.")
AGE_TIP = "Heuristic culture-adaptation estimate in passages. Not a validated measure."
REF_NOTE = "Reference: hESC / iPSC · H1 and H9 bulk RNA-seq, GEO GSE75748 · Mock Diagnostic Engine (validation mode)"


def _metrics(risk: float, prolif: float, longevity: float, mol_p: float, passage: int, tone: str) -> list[MetricVM]:
    diff = risk - 35.0
    lg = longevity - 70.0
    dp = mol_p - passage
    return [
        MetricVM("tumorigenicity", "Tumorigenicity", risk, "%", ".1f",
                 f"{'+' if diff > 0 else '−'}{abs(diff):.1f} pts {'above' if diff > 0 else 'below'} 35 safe limit",
                 tone, bullet=(risk, [35.0, 65.0])),
        MetricVM("proliferation", "Proliferation / growth", prolif, "%", ".1f", "Informational", "neutral",
                 bullet=(prolif, [])),
        MetricVM("longevity", "Longevity potential", longevity, "%", ".1f",
                 f"{'+' if lg >= 0 else '−'}{abs(lg):.0f} pts vs 70 target", "safe" if lg >= 0 else "caution",
                 tag="Heuristic", tooltip=LONGEVITY_TIP, bullet=(longevity, [70.0])),
        MetricVM("culture_age", "Molecular culture age", mol_p, "P", ".1f",
                 f"{'+' if dp > 0 else '−' if dp < 0 else '±'}{abs(dp):.1f}p vs actual P{passage}",
                 "caution" if dp > 2 else "neutral", tag="Heuristic", tooltip=AGE_TIP),
    ]


def hero(case: str = "risk", changed: bool = False) -> HeroVM:
    if case == "safe":
        return HeroVM(
            sample="iPSC_line_A", decision="Advance", band="safe", band_label="Safe Growth", rank=1, n=3,
            risk=18.6, band_scale=BandScaleVM(18.6, [21.3, 72.4]),
            metrics=_metrics(18.6, 51.2, 84.9, 20.4, 20, "safe"),
            drivers=[], reference_note=REF_NOTE,
            glyph=GlyphVM("safe", {"Wnt Signaling": 44.0, "Notch Signaling": 47.5, "MYC Targets": 46.1}),
            decision_changed=changed,
        )
    if case == "caution":
        return HeroVM(
            sample="PGCLC_d4_sorted_B", decision="Review", band="caution", band_label="Moderate Risk", rank=2, n=3,
            risk=47.9, band_scale=BandScaleVM(47.9, [14.2, 81.0]),
            metrics=_metrics(47.9, 58.4, 64.0, 24.8, 20, "caution"),
            drivers=[DriverChip("NANOS3", "NANOS3", -1.4, "caution", "Germ-cell RNA-binding protein that protects PGC identity."),
                     DriverChip("SOX2", "SOX2", 1.1, "risk", "Partners with OCT4 to drive self-renewal; switched off in human germ cells.")],
            reference_note=REF_NOTE.replace("hESC / iPSC · H1 and H9 bulk RNA-seq, GEO GSE75748",
                                            "PGCLCs · Sorted day-3.5 hPGCLCs, GEO GSE157475"),
            glyph=GlyphVM("caution", {"Wnt Signaling": 52.0, "Notch Signaling": 58.2, "MYC Targets": 49.0}),
            decision_changed=changed,
        )
    return HeroVM(
        sample="iPSC_line_C_p42", decision="Exclude", band="risk", band_label="High Risk", rank=3, n=3,
        risk=72.4, band_scale=BandScaleVM(72.4, [18.6, 21.3]),
        metrics=_metrics(72.4, 81.7, 31.5, 33.9, 20, "risk"),
        drivers=[DriverChip("MYC", "c-MYC", 2.1, "risk", "Master growth regulator; overexpression is a strong transformation signal."),
                 DriverChip("BCL2", "BCL2", 1.9, "risk", "Blocks apoptosis at the mitochondrial membrane."),
                 DriverChip("TP53", "p53", -1.4, "risk", "Genome guardian; loss removes the brake on damaged, dividing cells.")],
        reference_note=REF_NOTE,
        glyph=GlyphVM("risk", {"Wnt Signaling": 71.0, "Notch Signaling": 56.3, "MYC Targets": 78.8}),
        decision_changed=changed,
    )


def coverage(missing: int = 3) -> CoverageVM:
    labels = ["BCL2", "AXIN2", "HES1", "NOTCH1", "CCND1"][:missing]
    present = 12 - missing
    level = "High" if present / 12 >= 0.9 else "Moderate" if present / 12 >= 0.6 else "Low"
    return CoverageVM(present=present, total=12, level=level, missing_labels=labels, is_imaging=False)
