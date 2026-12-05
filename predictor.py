"""
Stemgerm predictor: data loading, NCBI GEO accession loader, missing-marker guard,
scoring, candidate prioritisation and model loading.

Runtimes
--------
* Mock Diagnostic Engine (validation mode): a transparent, knowledge-based scoring
  function built from z-scores against a cell-type reference. It is a heuristic for
  demonstration and validation, not a trained or clinically validated model.
* Trained model: a ``.pkl`` / ``.joblib`` estimator or a ``.json`` linear model.
  See ``load_trained_model`` for the expected contract.

Assays
------
* Bulk RNA-seq: raw counts / TPM (log2(x + 1) applied) or log2 CPM/TPM (used as-is).
* Single-cell RNA-seq: a genes x cells (or cells x genes) UMI count matrix, pooled
  into a pseudobulk profile with per-cell statistics.
* Live-cell image tracking: one row per cell track (or a per-frame track table) with
  area, intensity, shape, kinetics and motility features.

References
----------
* hESC / iPSC: log2 CPM of H1 and H9 bulk RNA-seq in GEO GSE75748 (Chu et al., 2016).
* MSC: approximated from the fibroblast (HFF) profile in GSE75748.
* PGCLC: pseudobulk log2 CPM of sorted day-3.5 hPGCLCs in GEO GSE157475.
* CSC: scored against the healthy pluripotent reference.
* Imaging baselines are indicative literature-range values, to be replaced with a lab's
  own validated baselines.
"""
from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

APP_NAME = "Stemgerm"

# --------------------------------------------------------------------------- #
# Marker panel
# --------------------------------------------------------------------------- #

GENE_CATEGORY: dict[str, str] = {
    "POU5F1": "Pluripotency", "SOX2": "Pluripotency", "NANOG": "Pluripotency",
    "LIN28A": "Pluripotency", "KLF4": "Pluripotency",
    "MKI67": "Proliferation", "CCND1": "Proliferation", "PCNA": "Proliferation",
    "TOP2A": "Proliferation",
    "MYC": "Oncogene", "BCL2": "Oncogene",
    "TP53": "Tumor Suppressor", "CDKN2A": "Tumor Suppressor", "PTEN": "Tumor Suppressor",
    "CTNNB1": "Wnt Signaling", "AXIN2": "Wnt Signaling", "LGR5": "Wnt Signaling",
    "LEF1": "Wnt Signaling",
    "NOTCH1": "Notch Signaling", "HES1": "Notch Signaling", "HEY1": "Notch Signaling",
    "JAG1": "Notch Signaling",
    "NPM1": "MYC Targets", "ODC1": "MYC Targets", "CDK4": "MYC Targets",
    "PRDM1": "Germline", "TFAP2C": "Germline", "SOX17": "Germline", "NANOS3": "Germline",
}

# Display alias, cell compartment, and a one-line explainer for each gene.
GENE_INFO: dict[str, tuple[str, str, str]] = {
    "POU5F1": ("OCT4", "Nucleus", "Core pluripotency transcription factor; keeps cells undifferentiated."),
    "SOX2": ("SOX2", "Nucleus", "Partners with OCT4 to drive self-renewal; switched off in human germ cells."),
    "NANOG": ("NANOG", "Nucleus", "Sustains the pluripotent state; re-expressed in many cancer stem cells."),
    "LIN28A": ("LIN28A", "Cytoplasm", "RNA-binding protein that blocks let-7 maturation and supports stemness."),
    "KLF4": ("KLF4", "Nucleus", "Reprogramming factor; context-dependent oncogene or suppressor."),
    "MKI67": ("Ki-67", "Nucleus", "Present in all actively cycling cells; the classic proliferation index."),
    "CCND1": ("Cyclin D1", "Cytoplasm", "Pushes cells through the G1/S checkpoint with CDK4/6."),
    "PCNA": ("PCNA", "Nucleus", "DNA polymerase clamp, rises during S phase."),
    "TOP2A": ("TOP2A", "Nucleus", "Untangles DNA during replication; a G2/M proliferation marker."),
    "MYC": ("c-MYC", "Nucleus", "Master growth regulator; overexpression is a strong transformation signal."),
    "BCL2": ("BCL2", "Mitochondria", "Blocks apoptosis at the mitochondrial membrane."),
    "TP53": ("p53", "Nucleus", "Genome guardian; loss removes the brake on damaged, dividing cells."),
    "CDKN2A": ("p16", "Nucleus", "CDK inhibitor that enforces senescence; often deleted in tumours."),
    "PTEN": ("PTEN", "Cytoplasm", "Restrains PI3K/AKT growth signalling."),
    "CTNNB1": ("β-catenin", "Cytoplasm", "Wnt effector that enters the nucleus to activate growth genes."),
    "AXIN2": ("AXIN2", "Cytoplasm", "Direct Wnt target gene; a readout of pathway activity."),
    "LGR5": ("LGR5", "Membrane", "Wnt-potentiating receptor marking adult and cancer stem cells."),
    "LEF1": ("LEF1", "Nucleus", "Transcription factor partner of β-catenin."),
    "NOTCH1": ("NOTCH1", "Membrane", "Cell-surface receptor for juxtacrine Notch signalling."),
    "HES1": ("HES1", "Nucleus", "Notch target that keeps progenitors undifferentiated."),
    "HEY1": ("HEY1", "Nucleus", "Notch target transcriptional repressor."),
    "JAG1": ("JAG1", "Membrane", "Notch ligand presented by neighbouring cells."),
    "NPM1": ("NPM1", "Nucleus", "Nucleolar MYC target that supports ribosome biogenesis."),
    "ODC1": ("ODC1", "Cytoplasm", "Polyamine synthesis enzyme, a canonical MYC target."),
    "CDK4": ("CDK4", "Cytoplasm", "Cyclin D partner kinase, MYC-induced."),
    "PRDM1": ("BLIMP1", "Nucleus", "Germline specifier that represses the somatic programme."),
    "TFAP2C": ("TFAP2C", "Nucleus", "Early human germ-cell transcription factor upstream of PRDM1."),
    "SOX17": ("SOX17", "Nucleus", "Key specifier of human primordial germ cells."),
    "NANOS3": ("NANOS3", "Cytoplasm", "Germ-cell RNA-binding protein that protects PGC identity."),
}

CORE_GENES: list[str] = [
    "POU5F1", "SOX2", "NANOG", "MKI67", "CCND1", "MYC", "TP53", "BCL2",
    "CTNNB1", "AXIN2", "NOTCH1", "HES1",
]
GERMLINE_GENES: list[str] = ["PRDM1", "TFAP2C", "SOX17", "NANOS3"]
PANEL_GENES: list[str] = list(GENE_CATEGORY)

# Marker grid groups shown in the UI.
MARKER_GROUPS: dict[str, list[str]] = {
    "Pluripotency": ["POU5F1", "SOX2", "NANOG"],
    "Proliferation": ["MKI67", "CCND1"],
    "Oncogenes & suppressors": ["MYC", "TP53", "BCL2"],
    "Wnt & Notch signalling": ["CTNNB1", "AXIN2", "NOTCH1", "HES1"],
}

PATHWAYS: dict[str, list[str]] = {
    "Wnt Signaling": ["CTNNB1", "AXIN2", "LGR5", "LEF1"],
    "Notch Signaling": ["NOTCH1", "HES1", "HEY1", "JAG1"],
    "MYC Targets": ["MYC", "NPM1", "ODC1", "CDK4", "CCND1"],
}

# Healthy hESC/iPSC reference: (median log2 CPM, spread). Medians are the mean of the
# H1 and H9 bulk profiles in GSE75748.
BASELINE: dict[str, tuple[float, float]] = {
    "POU5F1": (11.2, 1.0), "SOX2": (8.0, 1.0), "NANOG": (7.3, 1.0), "LIN28A": (11.0, 1.0),
    "KLF4": (1.8, 1.0), "MKI67": (8.1, 0.9), "CCND1": (7.6, 1.0), "PCNA": (8.3, 0.8),
    "TOP2A": (8.9, 0.9), "MYC": (6.9, 1.0), "BCL2": (2.1, 1.0), "TP53": (7.6, 0.8),
    "CDKN2A": (0.3, 1.0), "PTEN": (5.8, 0.8), "CTNNB1": (9.4, 0.7), "AXIN2": (5.2, 1.0),
    "LGR5": (0.3, 1.0), "LEF1": (1.3, 1.0), "NOTCH1": (6.5, 1.0), "HES1": (3.8, 1.0),
    "HEY1": (1.5, 1.0), "JAG1": (5.3, 1.0), "NPM1": (11.4, 0.7), "ODC1": (7.9, 0.9),
    "CDK4": (7.9, 0.7), "PRDM1": (0.3, 1.0), "TFAP2C": (1.8, 1.0), "SOX17": (0.1, 1.0),
    "NANOS3": (0.1, 1.0),
}

# Healthy MSCs barely express the pluripotency network and divide more slowly.
MSC_OVERRIDES: dict[str, tuple[float, float]] = {
    "POU5F1": (2.3, 1.0), "SOX2": (0.5, 0.8), "NANOG": (0.6, 0.8), "LIN28A": (2.0, 1.0),
    "KLF4": (5.2, 1.0), "MKI67": (6.4, 1.0), "TOP2A": (6.8, 1.0), "PCNA": (6.3, 0.8),
    "CDKN2A": (3.9, 1.0), "CCND1": (9.6, 0.8), "MYC": (5.3, 1.0), "AXIN2": (2.4, 1.0),
    "NOTCH1": (5.1, 1.0), "HES1": (2.3, 1.0), "LGR5": (0.1, 0.8), "TFAP2C": (4.6, 1.0),
    "PRDM1": (4.3, 1.0),
}

# Sorted day-3.5 hPGCLCs (GSE157475): OCT4/NANOG stay on, SOX2 is off, germline genes high.
PGCLC_OVERRIDES: dict[str, tuple[float, float]] = {
    "POU5F1": (12.1, 1.0), "SOX2": (0.1, 1.0), "NANOG": (8.4, 1.0), "LIN28A": (6.6, 1.0),
    "KLF4": (7.6, 1.0), "MKI67": (6.4, 0.9), "CCND1": (6.6, 1.0), "PCNA": (6.4, 0.8),
    "TOP2A": (7.4, 0.9), "MYC": (2.5, 1.0), "BCL2": (0.6, 1.0), "TP53": (4.7, 0.8),
    "CDKN2A": (0.1, 1.0), "PTEN": (4.8, 0.8), "CTNNB1": (5.9, 0.7), "AXIN2": (4.5, 1.0),
    "LGR5": (0.0, 1.0), "LEF1": (1.5, 1.0), "NOTCH1": (1.7, 1.0), "HES1": (2.3, 1.0),
    "HEY1": (3.2, 1.0), "JAG1": (2.3, 1.0), "NPM1": (10.9, 0.7), "ODC1": (4.2, 0.9),
    "CDK4": (7.3, 0.7), "PRDM1": (6.7, 1.0), "TFAP2C": (8.6, 1.0), "SOX17": (9.3, 1.0),
    "NANOS3": (10.8, 1.0),
}

CELL_TYPES: dict[str, dict] = {
    "pluripotent": {"label": "hESC / iPSC", "short": "hESC / iPSC",
                    "detail": "Embryonic and induced pluripotent lines",
                    "reference": "H1 and H9 bulk RNA-seq, GEO GSE75748"},
    "msc": {"label": "MSC", "short": "MSC",
            "detail": "Bone marrow, adipose and umbilical MSCs",
            "reference": "Fibroblast (HFF) profile in GSE75748, an MSC proxy"},
    "csc": {"label": "Cancer stem cells (CSCs)", "short": "CSCs",
            "detail": "Glioblastoma, breast and colon CSCs",
            "reference": "Healthy hESC/iPSC reference (GSE75748)"},
    "pgclc": {"label": "Primordial germ-cell precursors (PGCLCs)", "short": "PGCLCs",
              "detail": "hPSC-derived germ-cell-like cells for IVG",
              "reference": "Sorted day-3.5 hPGCLCs, GEO GSE157475"},
}
ASSAYS: dict[str, dict] = {
    "bulk": {"label": "Bulk RNA-seq", "short": "Bulk RNA-seq",
             "detail": "Log2 CPM/TPM or raw counts, one column per sample"},
    "sc": {"label": "scRNA-seq", "short": "scRNA-seq",
           "detail": "UMI count matrix, one column per cell"},
    "imaging": {"label": "Live-cell image tracking baseline (area & intensity metrics)",
                "short": "Live-cell tracking",
                "detail": "One row per tracked cell, or one row per track per frame"},
}

ALIASES: dict[str, str] = {
    "OCT4": "POU5F1", "OCT3": "POU5F1", "OCT34": "POU5F1", "OCT3/4": "POU5F1",
    "KI67": "MKI67", "MIB1": "MKI67", "CMYC": "MYC", "P53": "TP53", "TRP53": "TP53",
    "BETACATENIN": "CTNNB1", "CATNB": "CTNNB1", "CYCLIND1": "CCND1", "PRAD1": "CCND1",
    "BCL1": "CCND1", "P16": "CDKN2A", "P16INK4A": "CDKN2A", "INK4A": "CDKN2A",
    "LIN28": "LIN28A", "TAN1": "NOTCH1", "GPR49": "LGR5", "B23": "NPM1", "NPM": "NPM1",
    "BLIMP1": "PRDM1", "AP2GAMMA": "TFAP2C", "TFAP2G": "TFAP2C",
}

RISK_BANDS = [(35.0, "Safe Growth"), (65.0, "Moderate Risk"), (100.01, "High Risk")]
RUNTIME_MOCK = "Mock Diagnostic Engine (Validation Mode)"
RUNTIME_TRAINED = "Trained Model (.pkl / .json)"


def baseline_for(cell_type: str = "pluripotent") -> dict[str, tuple[float, float]]:
    base = dict(BASELINE)
    if cell_type == "msc":
        base.update(MSC_OVERRIDES)
    elif cell_type == "pgclc":
        base.update(PGCLC_OVERRIDES)
    return base


def core_genes_for(cell_type: str) -> list[str]:
    """Markers whose absence is reported: the core panel, plus germline genes for PGCLCs."""
    return CORE_GENES + (GERMLINE_GENES if cell_type == "pgclc" else [])


def marker_groups_for(cell_type: str) -> dict[str, list[str]]:
    groups = dict(MARKER_GROUPS)
    if cell_type == "pgclc":
        groups["Germline identity"] = GERMLINE_GENES
    return groups


# --------------------------------------------------------------------------- #
# Live-cell image tracking features
# --------------------------------------------------------------------------- #

# key -> (label, unit, category, risk direction, explainer)
# direction +1: higher than baseline adds risk; -1: lower than baseline adds risk.
IMAGING_FEATURES: dict[str, tuple[str, str, str, int, str]] = {
    "cell_area_um2": ("Cell area", "µm²", "Morphology", 1,
                      "Mean segmented cell area. Enlarged cells can signal polyploidy."),
    "area_growth_pct_h": ("Area growth", "%/h", "Kinetics", 1,
                          "Rate of total area expansion of the track over time."),
    "doubling_time_h": ("Doubling time", "h", "Kinetics", -1,
                        "Time between divisions. Unusually short cycles mean unchecked growth."),
    "nc_ratio": ("Nucleus : cytoplasm", "ratio", "Morphology", 1,
                 "Nuclear to cytoplasmic area. A high ratio is a classic atypia sign."),
    "nuclear_intensity": ("Nuclear intensity", "a.u.", "Morphology", 1,
                          "DNA stain intensity normalised to the plate median; tracks DNA content."),
    "intensity_cv": ("Intensity variation", "% CV", "Morphology", 1,
                     "Frame-to-frame variation in nuclear intensity; genomic instability proxy."),
    "migration_speed_um_h": ("Migration speed", "µm/h", "Motility", 1,
                             "Mean speed along the track. Invasive cells move faster."),
    "circularity": ("Circularity", "0–1", "Morphology", -1,
                    "4π·area/perimeter². Loss of regular shape adds risk."),
}
IMAGING_KEYS = list(IMAGING_FEATURES)

# Indicative healthy ranges (mean, sd) per cell type. Replace with your own lab baselines.
IMAGING_BASELINE: dict[str, dict[str, tuple[float, float]]] = {
    "pluripotent": {"cell_area_um2": (220, 60), "area_growth_pct_h": (3.4, 0.8), "doubling_time_h": (20, 4),
                    "nc_ratio": (0.55, 0.07), "nuclear_intensity": (1.0, 0.12), "intensity_cv": (12, 4),
                    "migration_speed_um_h": (12, 5), "circularity": (0.80, 0.07)},
    "msc": {"cell_area_um2": (2500, 700), "area_growth_pct_h": (1.8, 0.5), "doubling_time_h": (40, 9),
            "nc_ratio": (0.20, 0.05), "nuclear_intensity": (1.0, 0.12), "intensity_cv": (12, 4),
            "migration_speed_um_h": (25, 8), "circularity": (0.35, 0.10)},
    "pgclc": {"cell_area_um2": (130, 35), "area_growth_pct_h": (2.0, 0.6), "doubling_time_h": (34, 7),
              "nc_ratio": (0.60, 0.07), "nuclear_intensity": (1.0, 0.12), "intensity_cv": (12, 4),
              "migration_speed_um_h": (18, 7), "circularity": (0.85, 0.06)},
}
IMAGING_BASELINE["csc"] = IMAGING_BASELINE["pluripotent"]

IMAGING_ALIASES: dict[str, str] = {
    "area": "cell_area_um2", "cellarea": "cell_area_um2", "areaum2": "cell_area_um2",
    "meanarea": "cell_area_um2", "cellareaum2": "cell_area_um2",
    "growth": "area_growth_pct_h", "areagrowth": "area_growth_pct_h", "growthrate": "area_growth_pct_h",
    "areagrowthpcth": "area_growth_pct_h", "areagrowthrate": "area_growth_pct_h",
    "doubling": "doubling_time_h", "doublingtime": "doubling_time_h", "doublingtimeh": "doubling_time_h",
    "celldoublingtime": "doubling_time_h",
    "nc": "nc_ratio", "ncratio": "nc_ratio", "nuclearcytoplasmicratio": "nc_ratio",
    "nucleuscytoplasmratio": "nc_ratio",
    "intensity": "nuclear_intensity", "nuclearintensity": "nuclear_intensity",
    "meanintensity": "nuclear_intensity", "dnaintensity": "nuclear_intensity",
    "cv": "intensity_cv", "intensitycv": "intensity_cv", "heterogeneity": "intensity_cv",
    "speed": "migration_speed_um_h", "velocity": "migration_speed_um_h",
    "migrationspeed": "migration_speed_um_h", "migrationspeedumh": "migration_speed_um_h",
    "meanspeed": "migration_speed_um_h",
    "circularity": "circularity", "roundness": "circularity",
}


def normalize_feature(name: object) -> str | None:
    s = re.sub(r"[^a-z0-9]", "", str(name).lower())
    if s in IMAGING_ALIASES:
        return IMAGING_ALIASES[s]
    for key in IMAGING_KEYS:
        if s == re.sub(r"[^a-z0-9]", "", key):
            return key
    return None


# --------------------------------------------------------------------------- #
# Parsing
# --------------------------------------------------------------------------- #

def normalize_symbol(symbol: object) -> str:
    """Map a raw gene label (e.g. 'Oct-4', 'c-Myc', 'ENSG..|SOX2') to an HGNC symbol."""
    s = str(symbol).strip().strip('"').upper()
    if "|" in s:
        s = s.split("|")[-1]
    if s.startswith("ENSG"):
        s = s.split(".")[0]
    compact = re.sub(r"[\s\-_/]", "", s)
    if s in ALIASES:
        return ALIASES[s]
    if compact in ALIASES:
        return ALIASES[compact]
    if compact in GENE_CATEGORY:
        return compact
    return s


def _gene_hits(labels) -> int:
    return sum(normalize_symbol(x) in GENE_CATEGORY for x in labels)


def parse_expression_csv(source) -> pd.DataFrame:
    """Read an expression CSV into a genes x samples (or genes x cells) float matrix.

    Accepts genes as rows (first column = symbols) or genes as columns (an optional
    first text column holds sample/cell IDs). Duplicate symbols are averaged.
    Raises ValueError if no panel gene is found.
    """
    if isinstance(source, (bytes, bytearray)):
        raw_bytes = bytes(source)
        if raw_bytes[:2] == b"\x1f\x8b":
            raw_bytes = gzip.decompress(raw_bytes)
        source = io.BytesIO(raw_bytes)
    raw = pd.read_csv(source, sep=None, engine="python")
    if raw.empty:
        raise ValueError("The file has no rows. Add one row per gene (or per sample) and try again.")

    first_col = raw.columns[0]
    row_hits = _gene_hits(raw[first_col].astype(str))
    col_hits = _gene_hits(raw.columns)

    if row_hits >= col_hits and row_hits > 0:
        mat = raw.set_index(first_col)
    elif col_hits > 0:
        mat = raw
        if not pd.api.types.is_numeric_dtype(raw[first_col]) and normalize_symbol(first_col) not in GENE_CATEGORY:
            mat = raw.set_index(first_col)
        else:
            mat.index = [f"Sample_{i + 1}" for i in range(len(raw))]
        mat = mat.T
    else:
        raise ValueError(
            "None of the marker genes were found. Label rows or columns with gene symbols such as "
            "POU5F1 (OCT4), SOX2, NANOG, MKI67, MYC or TP53."
        )

    mat.index = [normalize_symbol(g) for g in mat.index]
    mat = mat.apply(pd.to_numeric, errors="coerce")
    mat = mat.dropna(axis=1, how="all")
    if mat.shape[1] == 0:
        raise ValueError("No numeric expression columns were found.")
    mat = mat.groupby(level=0).mean()
    mat.columns = [str(c) for c in mat.columns]
    return mat


def to_log2(mat: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """Return log2-scale values and a note describing the transform applied."""
    vals = mat.to_numpy(dtype=float)
    vals = vals[np.isfinite(vals)]
    if vals.size and np.nanmax(vals) > 25:
        return np.log2(mat.clip(lower=0) + 1.0), "Linear counts or TPM detected, converted with log2(x + 1)"
    return mat, "Log2 CPM/TPM values detected, used as provided"


@dataclass
class SingleCellSummary:
    n_cells: int
    n_genes: int
    pct_expressing: pd.Series          # panel gene -> % of cells with count > 0
    cycling_fraction: float            # % of cells expressing MKI67 or TOP2A
    median_umis: float
    note: str


def pseudobulk(counts: pd.DataFrame) -> tuple[pd.DataFrame, SingleCellSummary]:
    """Aggregate a genes x cells UMI matrix into one log2 CPM pseudobulk sample."""
    counts = counts.fillna(0).clip(lower=0)
    total = float(counts.to_numpy().sum())
    if total <= 0:
        raise ValueError("The count matrix is all zeros.")
    summed = counts.sum(axis=1)
    if counts.shape[0] >= 2000:
        cpm = summed / total * 1e6
        note = f"{counts.shape[1]:,} cells pooled into a pseudobulk profile, log2(CPM + 1)"
    else:
        # Too few genes for library-size CPM: scale to a typical per-cell depth.
        cpm = summed / counts.shape[1] * 300
        note = (f"Only {counts.shape[0]:,} genes in the matrix, so CPM could not use the full library. "
                "Pseudobulk scaled by cell count; scores are approximate.")
    log_mat = np.log2(cpm + 1.0).to_frame("scRNA_pseudobulk")
    panel = [g for g in PANEL_GENES if g in counts.index]
    pct = (counts.loc[panel] > 0).mean(axis=1) * 100
    cyc_genes = [g for g in ("MKI67", "TOP2A") if g in counts.index]
    cycling = float((counts.loc[cyc_genes] > 0).any(axis=0).mean() * 100) if cyc_genes else float("nan")
    summary = SingleCellSummary(
        n_cells=counts.shape[1], n_genes=counts.shape[0], pct_expressing=pct.round(1),
        cycling_fraction=round(cycling, 1), median_umis=float(counts.sum(axis=0).median()), note=note,
    )
    return log_mat, summary


def parse_tracking_csv(source) -> tuple[pd.DataFrame, str]:
    """Read live-cell tracking data into a features x tracks matrix.

    Two layouts are accepted:
    * one row per track with summary columns (area, doubling time, N:C ratio, ...);
    * one row per track per frame (a ``track_id`` column plus ``time_h``/``frame``), in which
      case area growth, doubling time, intensity variation and speed are derived per track.
    """
    if isinstance(source, (bytes, bytearray)):
        raw_bytes = bytes(source)
        if raw_bytes[:2] == b"\x1f\x8b":
            raw_bytes = gzip.decompress(raw_bytes)
        source = io.BytesIO(raw_bytes)
    raw = pd.read_csv(source, sep=None, engine="python")
    if raw.empty:
        raise ValueError("The tracking file has no rows.")
    cols = {c: re.sub(r"[^a-z0-9]", "", str(c).lower()) for c in raw.columns}
    id_col = next((c for c, s in cols.items() if s in ("trackid", "track", "cellid", "id", "trackname")), None)
    time_col = next((c for c, s in cols.items() if s in ("timeh", "time", "hours", "frame", "t")), None)
    if id_col is None:
        id_col = raw.columns[0] if not pd.api.types.is_numeric_dtype(raw[raw.columns[0]]) else None

    feature_cols = {c: normalize_feature(c) for c in raw.columns if c not in (id_col, time_col)}
    feature_cols = {c: k for c, k in feature_cols.items() if k}

    per_frame = id_col is not None and time_col is not None and raw[id_col].duplicated().any()
    if per_frame:
        hours = pd.to_numeric(raw[time_col], errors="coerce")
        if cols[time_col] == "frame":
            hours = hours * 0.25  # assume 15-minute frames when only a frame index is given
        raw = raw.assign(_t=hours)
        x_col = next((c for c, s in cols.items() if s in ("x", "posx", "positionx", "xum")), None)
        y_col = next((c for c, s in cols.items() if s in ("y", "posy", "positiony", "yum")), None)
        rows = {}
        for tid, g in raw.groupby(id_col, sort=False):
            g = g.sort_values("_t")
            row: dict[str, float] = {}
            for col, key in feature_cols.items():
                vals = pd.to_numeric(g[col], errors="coerce")
                row[key] = float(vals.mean())
                if key == "nuclear_intensity" and vals.mean() > 0:
                    row["intensity_cv"] = float(vals.std(ddof=0) / vals.mean() * 100)
            area_col = next((c for c, k in feature_cols.items() if k == "cell_area_um2"), None)
            span = float(g["_t"].max() - g["_t"].min())
            if area_col is not None and span > 0 and len(g) >= 3:
                area = pd.to_numeric(g[area_col], errors="coerce").clip(lower=1e-6)
                slope = float(np.polyfit(g["_t"], np.log(area), 1)[0])
                row["area_growth_pct_h"] = (np.exp(slope) - 1) * 100
                if "doubling_time_h" not in row and slope > 0:
                    row["doubling_time_h"] = float(np.log(2) / slope)
            if x_col and y_col and span > 0:
                step = np.hypot(np.diff(g[x_col].astype(float)), np.diff(g[y_col].astype(float)))
                row["migration_speed_um_h"] = float(step.sum() / span)
            rows[str(tid)] = row
        mat = pd.DataFrame(rows)
        note = f"{len(raw):,} frame measurements summarised into {mat.shape[1]} tracks"
    else:
        if not feature_cols:
            raise ValueError(
                "No tracking features were recognised. Use columns such as cell_area_um2, "
                "doubling_time_h, nc_ratio, nuclear_intensity, intensity_cv, migration_speed_um_h "
                "and circularity.")
        ids = raw[id_col].astype(str) if id_col else [f"Track_{i + 1}" for i in range(len(raw))]
        data = raw[list(feature_cols)].apply(pd.to_numeric, errors="coerce")
        data.columns = list(feature_cols.values())
        data.index = list(ids)
        mat = data.T.groupby(level=0).mean()
        note = f"{mat.shape[1]} tracks with per-track summary features"
    mat = mat.reindex([k for k in IMAGING_KEYS if k in mat.index])
    if mat.empty or mat.notna().sum().sum() == 0:
        raise ValueError("No usable tracking features were found.")
    return mat, note


# --------------------------------------------------------------------------- #
# Feature extraction & scoring
# --------------------------------------------------------------------------- #

@dataclass
class SampleResult:
    sample: str
    proliferation_score: float
    risk_score: float
    risk_label: str
    pathways: dict[str, float]
    gene_metrics: pd.DataFrame
    missing_genes: list[str] = field(default_factory=list)
    runtime: str = RUNTIME_MOCK
    cell_type: str = "pluripotent"
    assay: str = "bulk"


def build_features(log_mat: pd.DataFrame, cell_type: str = "pluripotent"):
    """Align to the panel and impute missing genes with baseline medians (neutral z = 0).

    Returns (panel_matrix genes x samples, missing_core_genes, missing_panel_genes).
    """
    base = baseline_for(cell_type)
    medians = pd.Series({g: base[g][0] for g in PANEL_GENES})
    panel = log_mat.reindex(PANEL_GENES)
    missing_panel = [g for g in PANEL_GENES if g not in log_mat.index or log_mat.loc[g].isna().all()]
    missing_core = [g for g in core_genes_for(cell_type) if g in missing_panel]
    panel = panel.apply(lambda col: col.fillna(medians))
    return panel, missing_core, missing_panel


def zscores(panel: pd.DataFrame, cell_type: str = "pluripotent") -> pd.DataFrame:
    base = baseline_for(cell_type)
    mu = pd.Series({g: base[g][0] for g in panel.index})
    sd = pd.Series({g: base[g][1] for g in panel.index})
    return panel.sub(mu, axis=0).div(sd, axis=0).clip(-4, 4)


def _sigmoid(x: float) -> float:
    return float(1.0 / (1.0 + np.exp(-x)))


def _group_mean(z: pd.Series, genes: list[str]) -> float:
    return float(z.reindex(genes).mean())


def pathway_activity(z: pd.Series) -> dict[str, float]:
    """Pathway activity index (0-100, 50 = reference baseline) from mean z-score."""
    return {name: round(100 * _sigmoid(1.2 * _group_mean(z, genes)), 1) for name, genes in PATHWAYS.items()}


def risk_label(score: float) -> str:
    for upper, label in RISK_BANDS:
        if score < upper:
            return label
    return RISK_BANDS[-1][1]


def mock_scores(z: pd.Series, cell_type: str = "pluripotent") -> tuple[float, float]:
    """Knowledge-based scores from marker z-scores (validation mode).

    Proliferation follows cell-cycle markers plus MYC/Wnt output. Tumorigenicity rises
    with oncogenes, proliferation, Wnt/Notch activity and tumour-suppressor loss.
    * MSC: re-activation of the pluripotency network counts as risk.
    * PGCLC: residual SOX2 (left-over primed hPSCs, the teratoma source) and weak germline
      identity count as risk. OCT4/NANOG are expected in PGCLCs and do not.
    """
    prolif = _group_mean(z, ["MKI67", "CCND1", "PCNA", "TOP2A"])
    onco = _group_mean(z, ["MYC", "BCL2"])
    ts = _group_mean(z, ["TP53", "CDKN2A", "PTEN"])
    wnt = _group_mean(z, PATHWAYS["Wnt Signaling"])
    notch = _group_mean(z, PATHWAYS["Notch Signaling"])
    myc_t = _group_mean(z, PATHWAYS["MYC Targets"])
    pluri = _group_mean(z, ["POU5F1", "SOX2", "NANOG", "LIN28A"])

    risk_x = -1.3 + 0.9 * onco + 0.55 * prolif + 0.6 * wnt + 0.5 * notch - 0.9 * ts
    if cell_type == "msc":
        risk_x += 0.45 * max(pluri, 0.0)
    if cell_type == "pgclc":
        germ = _group_mean(z, GERMLINE_GENES)
        risk_x += 0.6 * max(float(z.get("SOX2", 0.0)), 0.0) + 0.5 * max(-germ, 0.0)
    p = 100 * _sigmoid(0.2 + 1.1 * prolif + 0.45 * myc_t + 0.25 * wnt)
    return round(p, 1), round(100 * _sigmoid(risk_x), 1)


def gene_metrics_table(raw_log: pd.Series, z: pd.Series, missing: list[str], cell_type: str) -> pd.DataFrame:
    base = baseline_for(cell_type)
    rows = []
    for g in PANEL_GENES:
        zz = float(z[g])
        alias, compartment, _ = GENE_INFO[g]
        rows.append({
            "gene": g, "alias": alias, "category": GENE_CATEGORY[g], "compartment": compartment,
            "log2_expression": None if g in missing else round(float(raw_log.get(g, np.nan)), 3),
            "baseline_median": base[g][0],
            "z_score": round(zz, 2),
            "status": "Missing" if g in missing else ("Up" if zz >= 1 else "Down" if zz <= -1 else "Normal"),
        })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Model integration
# --------------------------------------------------------------------------- #

class JsonLinearModel:
    """Linear model stored as JSON.

    Schema::

        {"feature_order": ["POU5F1", ...],                 # z-scored features
         "proliferation": {"intercept": 0.1, "coef": [...]},
         "risk":          {"intercept": -1.2, "coef": [...]}}

    Also accepts dict-based ``coef`` maps and ``"tumorigenicity"`` as an alias for ``"risk"``.
    Each head is passed through a logistic function and scaled to 0-100.
    """

    def __init__(self, spec: dict):
        risk_key = "risk" if "risk" in spec else "tumorigenicity"
        if "proliferation" not in spec or risk_key not in spec:
            raise ValueError("JSON model must define 'proliferation' and 'risk' heads.")
        feats = spec.get("feature_order") or spec.get("features")
        if not feats and isinstance(spec["proliferation"].get("coef"), dict):
            feats = sorted(set(spec["proliferation"]["coef"]) | set(spec[risk_key].get("coef", {})))
        self.feature_order = [normalize_symbol(f) for f in feats]
        self.output = spec.get("output", "logit")
        self.heads = {}
        for out_k, src_k in (("proliferation", "proliferation"), ("risk", risk_key)):
            head = dict(spec[src_k])
            coef = head["coef"]
            if isinstance(coef, dict):
                norm_coef = {normalize_symbol(k): float(v) for k, v in coef.items()}
                head["coef"] = [norm_coef.get(f, 0.0) for f in self.feature_order]
            elif len(coef) != len(self.feature_order):
                raise ValueError(f"'{src_k}' coefficient count does not match feature_order.")
            self.heads[out_k] = head

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        X_arr = X[self.feature_order].to_numpy(dtype=float)
        outs = []
        for h in self.heads.values():
            z = X_arr @ np.asarray(h["coef"], dtype=float) + float(h.get("intercept", 0.0))
            if self.output == "probability":
                outs.append(np.clip(z, 0, 1) * 100)
            elif self.output == "percent":
                outs.append(np.clip(z, 0, 100))
            else:
                outs.append(100 / (1 + np.exp(-z)))
        return np.column_stack(outs)


def _finalize_loaded_model(obj):
    if isinstance(obj, dict) and "model" in obj:
        est = obj["model"]
        feats = obj.get("feature_order") or obj.get("features")
        if feats:
            est.stemgerm_feature_order = list(feats)
        return est
    return obj if hasattr(obj, "predict") else None


def load_trained_model(model_path: object = "stemgerm_model.pkl"):
    """Load a trained model from a filesystem path or uploaded file-like object.

    Returns None when the path is missing or invalid so callers fall back to the mock engine.

    * ``.pkl`` / ``.joblib``: an estimator with ``predict(X) -> (n, 2)`` giving
      [proliferation, risk] on a 0-100 or 0-1 scale. ``X`` is a DataFrame of z-scores with
      columns ``PANEL_GENES`` (RNA-seq) or ``IMAGING_KEYS`` (tracking), or the estimator's
      ``feature_names_in_``. A dict ``{"model": est, "feature_order": [...]}`` is accepted too.
    * ``.json``: see ``JsonLinearModel``.

    Only load pickle files you trust: unpickling can run arbitrary code.
    """
    if not model_path:
        return None
    if hasattr(model_path, "read") or hasattr(model_path, "getvalue"):
        name = getattr(model_path, "name", "") or "uploaded_model.pkl"
        raw = model_path.getvalue() if hasattr(model_path, "getvalue") else model_path.read()
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        try:
            if name.lower().endswith(".json"):
                return JsonLinearModel(json.loads(raw.decode("utf-8")))
            try:
                import joblib
                obj = joblib.load(io.BytesIO(raw))
            except Exception:
                import pickle
                obj = pickle.loads(raw)
            return _finalize_loaded_model(obj)
        except Exception as exc:
            print(f"[Stemgerm] Could not load uploaded model '{name}': {exc}. Using mock engine.")
            return None

    path_str = os.fspath(model_path)
    if not os.path.isfile(path_str):
        return None
    try:
        if path_str.lower().endswith(".json"):
            with open(path_str, encoding="utf-8") as fh:
                return JsonLinearModel(json.load(fh))
        try:
            import joblib
            obj = joblib.load(path_str)
        except ImportError:
            import pickle
            with open(path_str, "rb") as fh:
                obj = pickle.load(fh)
        return _finalize_loaded_model(obj)
    except Exception as exc:
        print(f"[Stemgerm] Could not load model '{path_str}': {exc}. Using mock engine.")
        return None


def _model_scores(model, z: pd.DataFrame, default_order: list[str]) -> np.ndarray:
    """z: samples x features. Returns an (n, 2) array of 0-100 scores."""
    order = (getattr(model, "stemgerm_feature_order", None)
             or getattr(model, "feature_order", None)
             or list(getattr(model, "feature_names_in_", default_order)))
    if not set(order) & set(z.columns):
        raise ValueError("The model's features do not match this assay.")
    X = z.reindex(columns=order).fillna(0.0)
    pred = np.asarray(model.predict(X), dtype=float)
    if pred.ndim != 2 or pred.shape[1] < 2:
        raise ValueError("The model must return two outputs per sample: [proliferation, risk].")
    pred = pred[:, :2]
    if np.nanmax(pred) <= 1.0:
        pred = pred * 100
    return np.clip(pred, 0, 100)


def _try_model(model, z_t: pd.DataFrame, default_order: list[str]):
    """Run the model; on any failure return (None, reason) so scoring falls back."""
    if model is None:
        return None, None
    try:
        return _model_scores(model, z_t, default_order), None
    except Exception as exc:
        return None, f"The trained model could not score this data ({exc}). The mock engine was used."


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #

def score_samples(log_mat: pd.DataFrame, model=None, cell_type: str = "pluripotent", assay: str = "bulk"):
    """Score every sample in a genes x samples log2 matrix.

    Returns (results, missing_core_genes, z_matrix genes x samples).
    """
    panel, missing_core, missing_panel = build_features(log_mat, cell_type)
    z = zscores(panel, cell_type)
    model_pred, _ = _try_model(model, z.T, PANEL_GENES)

    results = []
    for i, sample in enumerate(z.columns):
        zs = z[sample]
        if model_pred is not None:
            p, r, runtime = round(float(model_pred[i, 0]), 1), round(float(model_pred[i, 1]), 1), RUNTIME_TRAINED
        else:
            (p, r), runtime = mock_scores(zs, cell_type), RUNTIME_MOCK
        results.append(SampleResult(
            sample=sample, proliferation_score=p, risk_score=r, risk_label=risk_label(r),
            pathways=pathway_activity(zs),
            gene_metrics=gene_metrics_table(panel[sample], zs, missing_panel, cell_type),
            missing_genes=missing_core, runtime=runtime, cell_type=cell_type, assay=assay,
        ))
    return results, missing_core, z


def predict_stem_cell_scores(df: pd.DataFrame, model=None, cell_type: str = "pluripotent"):
    """Score one sample (the first column of a genes x samples matrix).

    Returns ``(proliferation_score, risk_score, pathway_dict, gene_metrics)``. Works before
    any trained model exists: with ``model=None`` the mock engine is used.
    """
    log_mat, _ = to_log2(df.iloc[:, [0]])
    res = score_samples(log_mat, model, cell_type)[0][0]
    return res.proliferation_score, res.risk_score, res.pathways, res.gene_metrics


def score_tracks(features: pd.DataFrame, model=None, cell_type: str = "pluripotent"):
    """Score live-cell tracks (features x tracks). Returns (results, missing_features, z)."""
    base = IMAGING_BASELINE.get(cell_type, IMAGING_BASELINE["pluripotent"])
    mat = features.reindex(IMAGING_KEYS)
    missing = [k for k in IMAGING_KEYS if k not in features.index or features.loc[k].isna().all()]
    mu = pd.Series({k: base[k][0] for k in IMAGING_KEYS})
    sd = pd.Series({k: base[k][1] for k in IMAGING_KEYS})
    filled = mat.apply(lambda col: col.fillna(mu))
    z = filled.sub(mu, axis=0).div(sd, axis=0).clip(-4, 4)
    model_pred, _ = _try_model(model, z.T, IMAGING_KEYS)

    results = []
    for i, track in enumerate(z.columns):
        zs = z[track]
        kin = float(np.mean([-zs["doubling_time_h"], zs["area_growth_pct_h"]]))
        morph = float(np.mean([zs["nc_ratio"], zs["nuclear_intensity"], zs["intensity_cv"],
                               -zs["circularity"], 0.5 * zs["cell_area_um2"]]))
        motility = float(zs["migration_speed_um_h"])
        if model_pred is not None:
            p, r, runtime = round(float(model_pred[i, 0]), 1), round(float(model_pred[i, 1]), 1), RUNTIME_TRAINED
        else:
            p = round(100 * _sigmoid(0.1 + 1.2 * kin), 1)
            r = round(100 * _sigmoid(-1.4 + 0.9 * morph + 0.5 * kin + 0.35 * motility), 1)
            runtime = RUNTIME_MOCK
        rows = []
        for k in IMAGING_KEYS:
            label, unit, cat, direction, _ = IMAGING_FEATURES[k]
            zz = float(zs[k])
            rows.append({
                "gene": k, "alias": label, "category": cat, "compartment": unit,
                "log2_expression": None if k in missing else round(float(filled.loc[k, track]), 3),
                "baseline_median": base[k][0], "z_score": round(zz, 2),
                "status": "Missing" if k in missing else ("Up" if zz >= 1 else "Down" if zz <= -1 else "Normal"),
            })
        results.append(SampleResult(
            sample=str(track), proliferation_score=p, risk_score=r, risk_label=risk_label(r),
            pathways={"Growth kinetics": round(100 * _sigmoid(1.2 * kin), 1),
                      "Nuclear morphology": round(100 * _sigmoid(1.2 * morph), 1),
                      "Motility": round(100 * _sigmoid(1.2 * motility), 1)},
            gene_metrics=pd.DataFrame(rows), missing_genes=missing, runtime=runtime,
            cell_type=cell_type, assay="imaging",
        ))
    return results, missing, z


def analyse_csv(csv_bytes: bytes, assay: str = "bulk", cell_type: str = "pluripotent", model=None) -> dict:
    """One-call pipeline used by the UI: parse, normalise, score."""
    if assay == "imaging":
        feats, note = parse_tracking_csv(csv_bytes)
        results, missing, z = score_tracks(feats, model, cell_type)
        return {"results": results, "missing": missing, "z": z, "transform": note,
                "present": [k for k in IMAGING_KEYS if k not in missing], "shape": feats.shape,
                "sc": None, "model_note": _try_model(model, z.T, IMAGING_KEYS)[1]}
    mat = parse_expression_csv(csv_bytes)
    sc_summary = None
    if assay == "sc":
        log_mat, sc_summary = pseudobulk(mat)
        transform = sc_summary.note
    else:
        log_mat, transform = to_log2(mat)
    results, missing, z = score_samples(log_mat, model, cell_type, assay)
    present = [g for g in PANEL_GENES if g in mat.index]
    return {"results": results, "missing": missing, "z": z, "transform": transform,
            "present": present, "shape": mat.shape, "sc": sc_summary,
            "model_note": _try_model(model, z.T, PANEL_GENES)[1]}


def prioritise(results: list[SampleResult]) -> pd.DataFrame:
    """Rank candidate samples or tracks for transplantation: lowest risk first.

    Advance: Safe Growth band. Review: Moderate Risk. Exclude: High Risk.
    """
    rows = [{"sample": r.sample, "risk_score": r.risk_score, "proliferation_score": r.proliferation_score,
             "risk_label": r.risk_label} for r in results]
    df = pd.DataFrame(rows).sort_values(["risk_score", "proliferation_score"], ascending=[True, False])
    df["decision"] = df["risk_score"].map(lambda s: "Advance" if s < 35 else "Review" if s < 65 else "Exclude")
    df.insert(0, "rank", range(1, len(df) + 1))
    return df.reset_index(drop=True)


# --------------------------------------------------------------------------- #
# Culture age, longevity potential, alert classification & optimisation levers
# --------------------------------------------------------------------------- #

APP_VERSION = "1.0.0"


def estimate_culture_age(passage: int, prolif: float, risk: float, tp53_z: float = 0.0) -> dict[str, float]:
    """Heuristic 'molecular culture age' (in passages).

    Healthy, balanced cultures track their chronological passage; aberrant proliferation,
    TP53 loss and transformation-like signatures inflate molecular passage (culture adaptation).
    """
    drift = (risk - 35.0) / 100.0 * 0.9 + abs(prolif - 55.0) / 100.0 * 0.35
    if pd.notna(tp53_z) and tp53_z < 0:
        drift += min(float(-tp53_z), 3.0) * 0.08
    bio = max(1.0, float(passage) * (1.0 + drift))
    return {"passage": float(passage), "molecular_passage": round(bio, 1),
            "delta": round(bio - float(passage), 1)}


def longevity_potential(prolif: float, risk: float, coverage: float = 1.0) -> float:
    """Composite 0-100 safe-expansion / longevity potential of the cell track."""
    prolif_fit = 1.0 - min(abs(prolif - 55.0) / 55.0, 1.0)
    score = 0.65 * (100.0 - risk) + 0.35 * prolif_fit * 100.0
    return float(np.clip(score * (0.75 + 0.25 * coverage), 0.0, 100.0))


def marker_status(z: float, threshold: float = 1.0) -> str:
    if pd.isna(z):
        return "Missing"
    if z >= threshold:
        return "High"
    if z <= -threshold:
        return "Low"
    return "Normal"


def marker_alert_level(key: str, status: str, cell_type: str, assay: str = "bulk") -> str:
    """Translate expression/feature status into a safety alert colour key: safe / caution / risk / neutral."""
    if status == "Missing":
        return "neutral"
    if status == "Normal":
        return "safe"
    if assay == "imaging":
        direction = IMAGING_FEATURES[key][3]
        if (direction == 1 and status == "High") or (direction == -1 and status == "Low"):
            return "risk" if key in ("nc_ratio", "intensity_cv", "doubling_time_h") else "caution"
        return "safe"
    if key in ("TP53", "CDKN2A", "PTEN"):
        return "risk" if status == "Low" else "safe"
    if key in ("MYC", "BCL2"):
        return "risk" if status == "High" else "safe"
    if key in ("POU5F1", "SOX2", "NANOG", "LIN28A"):
        if cell_type == "pgclc" and key == "SOX2":
            return "risk" if status == "High" else "safe"
        if status == "High":
            return "risk" if cell_type in ("msc", "csc") else "caution"
        if status == "Low":
            return "caution" if cell_type in ("pluripotent", "pgclc") and key != "SOX2" else "safe"
        return "safe"
    if key in GERMLINE_GENES:
        return "risk" if cell_type == "pgclc" and status == "Low" else "safe"
    return "caution" if status == "High" else "safe"


def driver_contributions(z: pd.Series, cell_type: str = "pluripotent", assay: str = "bulk") -> pd.Series:
    """Per-marker signed logit contribution to tumorigenicity risk."""
    if assay == "imaging":
        contrib = {
            "nc_ratio": 0.9 / 5.0 * float(z.get("nc_ratio", 0.0)),
            "nuclear_intensity": 0.9 / 5.0 * float(z.get("nuclear_intensity", 0.0)),
            "intensity_cv": 0.9 / 5.0 * float(z.get("intensity_cv", 0.0)),
            "circularity": -0.9 / 5.0 * float(z.get("circularity", 0.0)),
            "cell_area_um2": 0.9 / 5.0 * 0.5 * float(z.get("cell_area_um2", 0.0)),
            "doubling_time_h": -0.5 / 2.0 * float(z.get("doubling_time_h", 0.0)),
            "area_growth_pct_h": 0.5 / 2.0 * float(z.get("area_growth_pct_h", 0.0)),
            "migration_speed_um_h": 0.35 * float(z.get("migration_speed_um_h", 0.0)),
        }
        return pd.Series(contrib, name="logit contribution").sort_values(ascending=False)

    contrib: dict[str, float] = {g: 0.0 for g in PANEL_GENES}
    for g in ("MYC", "BCL2"):
        contrib[g] += (0.9 / 2.0) * float(z.get(g, 0.0))
    for g in ("MKI67", "CCND1", "PCNA", "TOP2A"):
        contrib[g] += (0.55 / 4.0) * float(z.get(g, 0.0))
    for g in PATHWAYS["Wnt Signaling"]:
        contrib[g] += (0.6 / len(PATHWAYS["Wnt Signaling"])) * float(z.get(g, 0.0))
    for g in PATHWAYS["Notch Signaling"]:
        contrib[g] += (0.5 / len(PATHWAYS["Notch Signaling"])) * float(z.get(g, 0.0))
    for g in ("TP53", "CDKN2A", "PTEN"):
        contrib[g] += (-0.9 / 3.0) * float(z.get(g, 0.0))
    if cell_type == "msc":
        pluri = _group_mean(z, ["POU5F1", "SOX2", "NANOG", "LIN28A"])
        if pluri > 0:
            for g in ("POU5F1", "SOX2", "NANOG", "LIN28A"):
                contrib[g] += (0.45 / 4.0) * max(float(z.get(g, 0.0)), 0.0)
    if cell_type == "pgclc":
        sox2 = float(z.get("SOX2", 0.0))
        if sox2 > 0:
            contrib["SOX2"] += 0.6 * sox2
        germ = _group_mean(z, GERMLINE_GENES)
        if germ < 0:
            for g in GERMLINE_GENES:
                contrib[g] += (0.5 / len(GERMLINE_GENES)) * max(-float(z.get(g, 0.0)), 0.0)
    return pd.Series(contrib, name="logit contribution").sort_values(ascending=False)


OPTIMIZATION_LEVERS: dict[str, dict] = {
    "MYC Drive": {"genes": ["MYC", "NPM1", "ODC1", "CDK4"], "icon": "⚡",
                  "action": "Use non-integrating, c-MYC-free reprogramming (or L-MYC); re-derive clone"},
    "Suppressor Guard": {"genes": ["TP53", "CDKN2A", "PTEN"], "icon": "🛡️",
                         "action": "Screen for TP53/CDKN2A/PTEN loss or mutations; discard affected sublines"},
    "Residual Pluripotency": {"genes": ["POU5F1", "NANOG", "SOX2", "LIN28A"], "icon": "🧬",
                              "action": "Extend differentiation or deplete residual OCT4+/SOX2+ hPSCs by sorting"},
    "Anti-Apoptosis": {"genes": ["BCL2"], "icon": "🔒",
                       "action": "Check for 20q11.21 / BCL2L1 amplification; run karyotype & CNV screen"},
    "Wnt Balance": {"genes": ["CTNNB1", "AXIN2", "LGR5", "LEF1"], "icon": "🌀",
                    "action": "Titrate GSK3 inhibitor / Wnt agonist dosing in culture medium"},
    "Notch Tone": {"genes": ["NOTCH1", "HES1", "HEY1", "JAG1"], "icon": "🔗",
                   "action": "Assess γ-secretase-inhibitor window; reduce feeder/density-driven Notch"},
    "Cycle Velocity": {"genes": ["MKI67", "CCND1", "PCNA", "TOP2A"], "icon": "⏱️",
                       "action": "Lower passage density; avoid prolonged high-growth-factor exposure"},
    "Germline Identity": {"genes": ["PRDM1", "TFAP2C", "SOX17", "NANOS3"], "icon": "🧫",
                          "action": "Re-sort EpCAM+/ITGA6+ hPGCLCs to enrich committed germline identity"},
}

IMAGING_OPTIMIZATION_LEVERS: dict[str, dict] = {
    "Nuclear Atypia": {"genes": ["nc_ratio", "nuclear_intensity", "intensity_cv"], "icon": "🔬",
                       "action": "Gate out tracks with elevated N:C ratio or nuclear intensity CV; run karyotype check"},
    "Growth Kinetics": {"genes": ["area_growth_pct_h", "doubling_time_h"], "icon": "⏱️",
                        "action": "Subculture earlier or reduce mitogen concentration to restore target doubling time"},
    "Cell Morphology": {"genes": ["cell_area_um2", "circularity"], "icon": "📐",
                        "action": "Exclude enlarged or irregular-shaped tracks indicating polyploidy or EMT"},
    "Motility Drift": {"genes": ["migration_speed_um_h"], "icon": "🏃",
                       "action": "Filter hyper-motile clones and verify ECM coating uniformity"},
}


def _imaging_risk_from_z(z: pd.Series) -> tuple[float, float]:
    kin = float(np.mean([-z["doubling_time_h"], z["area_growth_pct_h"]]))
    morph = float(np.mean([z["nc_ratio"], z["nuclear_intensity"], z["intensity_cv"],
                           -z["circularity"], 0.5 * z["cell_area_um2"]]))
    motility = float(z["migration_speed_um_h"])
    p = round(100 * _sigmoid(0.1 + 1.2 * kin), 1)
    r = round(100 * _sigmoid(-1.4 + 0.9 * morph + 0.5 * kin + 0.35 * motility), 1)
    return p, r


def optimization_plan(zrow: pd.Series, cell_type: str = "pluripotent", assay: str = "bulk",
                      missing: list[str] | None = None) -> tuple[pd.DataFrame, dict[str, float]]:
    """Estimate counterfactual tumorigenicity reduction if each lever returns to baseline (z -> 0)."""
    missing_set = set(missing or [])
    if assay == "imaging":
        levers = IMAGING_OPTIMIZATION_LEVERS
        base_p, base_r = _imaging_risk_from_z(zrow)
    else:
        levers = {k: v for k, v in OPTIMIZATION_LEVERS.items()
                  if k != "Germline Identity" or cell_type == "pgclc"}
        base_p, base_r = mock_scores(zrow, cell_type)

    rows = []
    cf_all = zrow.copy()
    for lever, info in levers.items():
        keys = [k for k in info["genes"] if k not in missing_set and pd.notna(zrow.get(k, np.nan))]
        if not keys:
            continue
        cf = zrow.copy()
        for k in keys:
            cf[k] = 0.0
        _, new_r = _imaging_risk_from_z(cf) if assay == "imaging" else mock_scores(cf, cell_type)
        gain = max(round(base_r - new_r, 1), 0.0)
        if gain > 0.05:
            for k in keys:
                cf_all[k] = 0.0
        labels = [IMAGING_FEATURES[k][0] if assay == "imaging" else (
            f"{GENE_INFO[k][0]} ({k})" if GENE_INFO[k][0] != k else k) for k in keys]
        rows.append({"lever": lever, "icon": info["icon"], "genes": ", ".join(labels),
                     "risk_reduction": gain, "action": info["action"]})

    opt_p, opt_r = _imaging_risk_from_z(cf_all) if assay == "imaging" else mock_scores(cf_all, cell_type)
    plan = pd.DataFrame(rows)
    if not plan.empty:
        plan = plan.sort_values("risk_reduction", ascending=False).reset_index(drop=True)
    return plan, {"base_prolif": base_p, "base_risk": base_r,
                  "opt_prolif": opt_p, "opt_risk": opt_r,
                  "total_gain": round(max(base_r - opt_r, 0.0), 1)}


# --------------------------------------------------------------------------- #
# NCBI GEO accession loader
# --------------------------------------------------------------------------- #

GEO_FTP = "https://ftp.ncbi.nlm.nih.gov/geo"
GEO_QUERY = "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi"
GEO_USER_AGENT = "Stemgerm/1.0 (stem-cell QC research tool)"
MB = 1024 * 1024

# Accessions with notes on what Stemgerm can read from each.
GEO_SUGGESTED: dict[str, str] = {
    "GSE75748": "hESC (H1, H9) and five derived lineages; bulk and single-cell tables",
    "GSE36552": "Human pre-implantation embryos and hESCs; one RPKM file per cell",
    "GSE157475": "hPSC to hPGCLC time course, 10x scRNA-seq (downsampled count table)",
    "GSE140021": "hPGCLC specification, per-sample raw count matrices",
    "GSE205611": "hPGCLC biomimetic culture; R .rds objects only",
}

_TABLE_RE = re.compile(r"\.(csv|tsv|txt|tab)(\.gz)?$", re.I)
_SKIP_RE = re.compile(r"readme|filelist|barcode|genes\.tsv|features\.tsv|metadata|annotation|_meta|"
                      r"cluster|umap|tsne|coldata|phenodata|sample_?info", re.I)


class GeoFetchError(RuntimeError):
    """Raised with a user-facing message when an accession cannot be loaded."""


@dataclass
class GeoDataset:
    accession: str
    title: str
    summary: str
    url: str
    matrix: pd.DataFrame                 # panel genes x samples/groups, linear CPM/RPKM/TPM
    kind: str                            # "bulk" or "sc"
    files: list[str]
    note: str
    sc_stats: pd.DataFrame | None = None  # per group: n_cells, cycling_pct, pct_<gene>

    def to_csv_bytes(self) -> bytes:
        m = self.matrix.copy()
        m.index.name = "gene_symbol"
        return m.to_csv(float_format="%.4f").encode()


def _series_dir(acc: str) -> str:
    num = acc[3:]
    return f"{GEO_FTP}/series/{acc[:3]}{num[:-3]}nnn/{acc}"


def _sample_dir(gsm: str) -> str:
    num = gsm[3:]
    return f"{GEO_FTP}/samples/GSM{num[:-3]}nnn/{gsm}"


def _http_get(url: str, max_bytes: int, timeout: float = 45.0) -> bytes:
    import requests
    try:
        with requests.get(url, headers={"User-Agent": GEO_USER_AGENT}, stream=True, timeout=timeout) as resp:
            if resp.status_code == 404:
                raise GeoFetchError(f"Not found on NCBI: {url}")
            resp.raise_for_status()
            size = int(resp.headers.get("Content-Length") or 0)
            if size > max_bytes:
                raise GeoFetchError(f"{url.rsplit('/', 1)[-1]} is {size / MB:.0f} MB, above the "
                                    f"{max_bytes / MB:.0f} MB download limit.")
            buf = bytearray()
            for chunk in resp.iter_content(1 << 16):
                buf.extend(chunk)
                if len(buf) > max_bytes:
                    raise GeoFetchError(f"{url.rsplit('/', 1)[-1]} exceeds the {max_bytes / MB:.0f} MB limit.")
            return bytes(buf)
    except GeoFetchError:
        raise
    except Exception as exc:
        raise GeoFetchError(f"Could not reach NCBI GEO ({type(exc).__name__}). Check the connection "
                            "and try again.") from exc


def _parse_size(text: str) -> int:
    m = re.match(r"([\d.]+)\s*([KMG]?)", text.strip())
    if not m:
        return 0
    return int(float(m.group(1)) * {"": 1, "K": 1024, "M": MB, "G": 1024 * MB}[m.group(2)])


def _series_meta(acc: str) -> dict:
    text = _http_get(f"{GEO_QUERY}?acc={acc}&targ=self&form=text&view=brief", 4 * MB).decode("utf-8", "replace")
    if "!Series_title" not in text:
        raise GeoFetchError(f"GEO has no public series called {acc}.")
    meta: dict = {"title": "", "summary": "", "type": [], "samples": []}
    for line in text.splitlines():
        key, _, val = line.partition(" = ")
        if key == "!Series_title":
            meta["title"] = val.strip()
        elif key == "!Series_summary" and not meta["summary"]:
            meta["summary"] = val.strip()
        elif key == "!Series_type":
            meta["type"].append(val.strip())
        elif key == "!Series_sample_id":
            meta["samples"].append(val.strip())
    return meta


def _sample_titles(acc: str) -> dict[str, str]:
    try:
        text = _http_get(f"{GEO_QUERY}?acc={acc}&targ=gsm&form=text&view=brief", 16 * MB).decode("utf-8", "replace")
    except GeoFetchError:
        return {}
    titles, current = {}, None
    for line in text.splitlines():
        if line.startswith("^SAMPLE = "):
            current = line.split(" = ", 1)[1].strip()
        elif line.startswith("!Sample_title = ") and current:
            titles[current] = line.split(" = ", 1)[1].strip()
    return titles


def _series_files(acc: str) -> list[tuple[str, int]]:
    try:
        html = _http_get(_series_dir(acc) + "/suppl/", 2 * MB).decode("utf-8", "replace")
    except GeoFetchError:
        return []
    out = []
    for name, size in re.findall(r'<a href="([^"/?]+)">[^<]*</a>\s+\S+\s+\S+\s+([\d.]+[KMG]?)', html):
        out.append((name, _parse_size(size)))
    return out


def _sample_files(acc: str) -> list[tuple[str, int]]:
    """Files inside the series RAW.tar, listed in filelist.txt (downloadable per GSM)."""
    try:
        text = _http_get(_series_dir(acc) + "/suppl/filelist.txt", 4 * MB).decode("utf-8", "replace")
    except GeoFetchError:
        return []
    out = []
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) >= 4 and parts[0] == "File":
            try:
                out.append((parts[1], int(parts[3])))
            except ValueError:
                continue
    return out


def _file_score(name: str, size: int, assay: str) -> float:
    n = name.lower()
    s = 0.0
    if re.search(r"count|expr|tpm|fpkm|rpkm|cpm|_ec\.|matrix|umi", n):
        s += 2
    single = bool(re.search(r"(^|[_.\-])sc[_.\-]|single|10x|umi|cells", n))
    if assay == "bulk":
        s += 3 if "bulk" in n else 0
        s -= 3 if single and "bulk" not in n else 0
    elif assay == "sc":
        s += 3 if single else 0
        s -= 3 if "bulk" in n else 0
    if "downsampl" in n:
        s += 2.5
    if "time_course" in n or "timecourse" in n:
        s -= 0.5
    return s - size / (25 * MB)


def _read_panel_table(raw: bytes, name: str) -> dict:
    """Stream a gene table, keeping panel genes and per-column library totals.

    Returns {"panel": genes x columns, "totals": Series, "n_genes": int, "unit": str}.
    """
    if name.lower().endswith(".gz") or raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    first_nl = raw.find(b"\n")
    second_nl = raw.find(b"\n", first_nl + 1) if first_nl >= 0 else -1
    head = raw[:second_nl if second_nl > 0 else len(raw)].decode("utf-8", "replace").splitlines()
    if len(head) < 2:
        raise GeoFetchError(f"{name} is empty or not a table.")
    sep = "\t" if head[0].count("\t") >= head[0].count(",") else ","
    header = [h.strip().strip('"') for h in head[0].split(sep)]
    second = head[1].split(sep)
    wanted = set(PANEL_GENES)
    unit_hint = name.lower() + " " + " ".join(header).lower()
    unit = "normalized" if re.search(r"tpm|fpkm|rpkm|cpm", unit_hint) else "counts"

    if sum(normalize_symbol(h) in wanted for h in header) >= 3:   # genes as columns
        df = pd.read_csv(io.BytesIO(raw), sep=sep, index_col=0)
        df = df.apply(pd.to_numeric, errors="coerce")
        totals = df.sum(axis=1)
        keep = [c for c in df.columns if normalize_symbol(c) in wanted]
        panel = df[keep].T
        panel.index = [normalize_symbol(g) for g in panel.index]
        return {"panel": panel.groupby(level=0).sum(), "totals": totals, "n_genes": df.shape[1], "unit": unit}

    kwargs: dict = {"sep": sep, "index_col": 0, "chunksize": 20000, "low_memory": False}
    if len(header) == len(second) - 1:            # R-style header without a row-name field
        kwargs.update(header=None, skiprows=1, names=["__gene__"] + header)
    elif len(header) != len(second):
        alt = head[0].split()                     # header separated by spaces, rows by tabs
        if len(alt) == len(second):
            header = alt
            kwargs.update(header=None, skiprows=1, names=alt)
    value_col = next((c for c in header[1:] if re.search(r"rpkm|fpkm|tpm|cpm", c, re.I)), None)
    if value_col is None and len(header) <= 6:
        value_col = next((c for c in header[1:] if re.search(r"count|reads|expr|value", c, re.I)), None)

    parts, totals, n_genes = [], None, 0
    for chunk in pd.read_csv(io.BytesIO(raw), **kwargs):
        num = chunk.select_dtypes("number")
        if num.shape[1] < chunk.shape[1]:
            num = chunk.apply(pd.to_numeric, errors="coerce")
        if value_col is not None and value_col in num.columns:
            num = num[[value_col]].rename(columns={value_col: "value"})
        else:
            num = num.dropna(axis=1, how="all")
        totals = num.sum() if totals is None else totals.add(num.sum(), fill_value=0)
        n_genes += len(num)
        idx = [normalize_symbol(g) for g in num.index]
        mask = [g in wanted for g in idx]
        if any(mask):
            sub = num[mask]
            sub.index = [g for g, m in zip(idx, mask) if m]
            parts.append(sub)
    if not parts:
        raise GeoFetchError(f"{name} has no recognisable gene symbols for the marker panel.")
    panel = pd.concat(parts).groupby(level=0).sum()
    return {"panel": panel, "totals": totals, "n_genes": n_genes, "unit": unit}


def _cell_group(col: str) -> str:
    return re.split(r"[_.\-]", str(col))[0] or "cells"


def _title_group(title: str) -> str:
    """Group single-cell sample titles: 'Oocyte #2' -> 'Oocyte', '8-cell embryo#1 -Cell3' -> '8-cell embryo'."""
    t = title.strip()
    t = re.sub(r"\s*-\s*cell\s*\d*$", "", t, flags=re.I)
    t = re.sub(r"(embryo)\s*#\s*\d+", r"\1", t, flags=re.I)
    if re.search(r"passage\s*#?\s*\d+$", t, re.I):
        return t
    t = re.sub(r"\s*#\s*\d+$", "", t)
    t = re.sub(r"[\s_\-]*(rep|replicate|sample|cell)[\s_\-]*\d+$", "", t, flags=re.I)
    return t.strip(" _-") or title


def _sc_group_stats(panel: pd.DataFrame, cols: list[str]) -> dict:
    sub = panel[cols]
    stats = {"n_cells": len(cols)}
    cyc = [g for g in ("MKI67", "TOP2A") if g in sub.index]
    stats["cycling_pct"] = round(float((sub.loc[cyc] > 0).any(axis=0).mean() * 100), 1) if cyc else np.nan
    for g in CORE_GENES + GERMLINE_GENES:
        if g in sub.index:
            stats[f"pct_{g}"] = round(float((sub.loc[g] > 0).mean() * 100), 1)
    return stats


def _pseudobulk_groups(parsed: dict, groups: dict[str, list[str]]):
    panel, totals = parsed["panel"], parsed["totals"]
    out, stats = {}, {}
    for label, cols in groups.items():
        lib = float(totals[cols].sum())
        if lib <= 0:
            continue
        out[label] = panel[cols].sum(axis=1) / lib * 1e6
        stats[label] = _sc_group_stats(panel, cols)
    return pd.DataFrame(out), pd.DataFrame(stats).T


def _geo_cache_dir() -> Path:
    d = Path(os.environ.get("STEMGERM_CACHE", Path.home() / ".cache" / "stemgerm" / "geo"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def fetch_ncbi_accession_data(accession_id: str, assay: str = "bulk", max_mb: int = 150,
                              max_files: int = 160, use_cache: bool = True, progress=None) -> GeoDataset:
    """Download an NCBI GEO series and return marker-panel expression per sample or cell group.

    Strategy:
    1. Series-level supplementary tables (CSV/TSV/TXT, optionally gzipped), choosing the one
       that best matches ``assay`` ("bulk" or "sc").
    2. Otherwise, per-sample tables listed in the series RAW.tar file list, downloaded one GSM
       at a time within ``max_mb`` and ``max_files``.
    Single-cell matrices are pooled into pseudobulk CPM per cell group (column prefix or
    sample title). Bulk counts become CPM; TPM/FPKM/RPKM are kept. Results are cached on disk.

    Raises GeoFetchError with a readable message when nothing usable is found.
    """
    acc = str(accession_id).strip().upper()
    if not re.fullmatch(r"GSE\d{1,8}", acc):
        raise GeoFetchError("Enter a GEO series accession such as GSE75748.")
    report = progress or (lambda frac, msg: None)
    cache = _geo_cache_dir() / f"{acc}_{assay}"
    if use_cache and cache.with_suffix(".json").exists():
        meta = json.loads(cache.with_suffix(".json").read_text())
        matrix = pd.read_csv(cache.with_suffix(".csv"), index_col=0)
        stats_path = cache.with_name(cache.name + "_sc.csv")
        sc_stats = pd.read_csv(stats_path, index_col=0) if stats_path.exists() else None
        report(1.0, "Loaded from local cache")
        return GeoDataset(matrix=matrix, sc_stats=sc_stats, **meta)

    report(0.05, "Reading series record")
    meta = _series_meta(acc)
    url = f"{GEO_QUERY}?acc={acc}"
    series_files = _series_files(acc)
    candidates = [(n, s) for n, s in series_files
                  if _TABLE_RE.search(n) and not _SKIP_RE.search(n) and 0 < s <= max_mb * MB]

    matrix, sc_stats, used, note, kind = None, None, [], "", "bulk"
    if candidates:
        name, size = max(candidates, key=lambda c: _file_score(c[0], c[1], assay))
        report(0.15, f"Downloading {name} ({size / MB:.1f} MB)")
        raw = _http_get(f"{_series_dir(acc)}/suppl/{name}", max_mb * MB, timeout=180)
        report(0.6, f"Parsing {name}")
        parsed = _read_panel_table(raw, name)
        used = [name]
        n_cols = parsed["panel"].shape[1]
        looks_sc = n_cols > 100 and (parsed["panel"] == 0).mean().mean() > 0.3
        if looks_sc or (assay == "sc" and n_cols > 30):
            kind = "sc"
            groups: dict[str, list[str]] = {}
            for c in parsed["panel"].columns:
                groups.setdefault(_cell_group(c), []).append(c)
            if not (2 <= len(groups) <= 60) or min(len(v) for v in groups.values()) < 5:
                groups = {"All cells": list(parsed["panel"].columns)}
            matrix, sc_stats = _pseudobulk_groups(parsed, groups)
            note = (f"{n_cols:,} cells pooled into {matrix.shape[1]} pseudobulk groups by cell-name prefix "
                    f"(CPM from {parsed['n_genes']:,} genes)")
        elif parsed["unit"] == "counts":
            matrix = parsed["panel"] / parsed["totals"][parsed["panel"].columns] * 1e6
            note = f"Bulk counts converted to CPM using {parsed['n_genes']:,} genes"
        else:
            matrix = parsed["panel"]
            note = "Normalised values (TPM/FPKM/RPKM) used as provided"
    else:
        sample_files = _sample_files(acc)
        tables = [(n, s) for n, s in sample_files
                  if _TABLE_RE.search(n) and not _SKIP_RE.search(n) and n.upper().startswith("GSM")]
        if not tables:
            kinds = {Path(n.lower().removesuffix(".gz")).suffix for n, _ in sample_files + series_files}
            hint = ""
            if ".rds" in kinds:
                hint = " It only provides R .rds objects: export a gene x cell count CSV from R and upload it."
            elif ".mtx" in kinds:
                hint = " It only provides 10x .mtx matrices: export a gene x cell count CSV and upload it."
            elif ".tar" in kinds or ".bed" in kinds:
                hint = " It only provides raw archives or alignments."
            raise GeoFetchError(f"{acc} has no ready-to-read expression table.{hint}")
        chosen, total = [], 0
        for n, s in tables:
            if len(chosen) >= max_files or total + s > max_mb * MB:
                break
            chosen.append((n, s))
            total += s
        titles = _sample_titles(acc)
        report(0.15, f"Downloading {len(chosen)} of {len(tables)} sample files ({total / MB:.0f} MB)")

        def fetch(entry):
            n, _ = entry
            gsm = re.match(r"(GSM\d+)", n, re.I).group(1).upper()
            for attempt in range(3):
                try:
                    return gsm, n, _http_get(f"{_sample_dir(gsm)}/suppl/{n}", max_mb * MB, timeout=120)
                except GeoFetchError:
                    time.sleep(1.5 * (attempt + 1))
            return gsm, n, None

        parsed_samples, done = [], 0
        failed = 0
        with ThreadPoolExecutor(max_workers=4) as pool:
            for gsm, n, raw in pool.map(fetch, chosen):
                done += 1
                report(0.15 + 0.75 * done / len(chosen), f"Read {done} of {len(chosen)} sample files")
                if raw is None:
                    failed += 1
                    continue
                try:
                    parsed_samples.append((gsm, n, _read_panel_table(raw, n)))
                except GeoFetchError:
                    continue
        if not parsed_samples:
            raise GeoFetchError(f"None of the {acc} sample files contained the marker genes.")
        used = [n for _, n, _ in parsed_samples]
        single_profile = all(p["panel"].shape[1] == 1 for _, _, p in parsed_samples)
        if single_profile:
            cols = {}
            for gsm, _, p in parsed_samples:
                col = p["panel"].iloc[:, 0]
                if p["unit"] == "counts":
                    col = col / float(p["totals"].iloc[0]) * 1e6
                cols[gsm] = col
            per_sample = pd.DataFrame(cols).fillna(0)
            groups = {}
            for gsm in per_sample.columns:
                groups.setdefault(_title_group(titles.get(gsm, gsm)), []).append(gsm)
            if len(groups) < len(per_sample.columns):
                kind = "sc"
                matrix = pd.DataFrame({g: per_sample[c].mean(axis=1) for g, c in groups.items()})
                sc_stats = pd.DataFrame({g: _sc_group_stats(per_sample, c) for g, c in groups.items()}).T
                note = (f"{per_sample.shape[1]} single-cell profiles averaged into {len(groups)} groups by "
                        "sample title")
            else:
                matrix = per_sample.rename(columns=lambda g: titles.get(g, g))
                note = f"{per_sample.shape[1]} per-sample profiles"
        else:
            kind = "sc"
            cols, stats = {}, {}
            for gsm, _, p in parsed_samples:
                label = titles.get(gsm, gsm)
                pb, st = _pseudobulk_groups(p, {label: list(p["panel"].columns)})
                cols.update({c: pb[c] for c in pb.columns})
                stats.update({i: st.loc[i] for i in st.index})
            matrix = pd.DataFrame(cols).fillna(0)
            sc_stats = pd.DataFrame(stats).T
            note = f"{len(parsed_samples)} per-sample count matrices pooled into pseudobulk CPM"
        if failed:
            note += f". {failed} sample files could not be downloaded and were skipped"
        if len(chosen) < len(tables):
            note += f". First {len(chosen)} of {len(tables)} samples used (download limit {max_mb} MB)"

    matrix = matrix.reindex([g for g in PANEL_GENES if g in matrix.index])
    matrix.columns = [str(c) for c in matrix.columns]
    if sc_stats is not None:
        sc_stats.index = [str(i) for i in sc_stats.index]
    ds = GeoDataset(accession=acc, title=meta["title"], summary=meta["summary"], url=url,
                    matrix=matrix, kind=kind, files=used, note=note, sc_stats=sc_stats)
    try:
        matrix.to_csv(cache.with_suffix(".csv"))
        if sc_stats is not None:
            sc_stats.to_csv(cache.with_name(cache.name + "_sc.csv"))
        cache.with_suffix(".json").write_text(json.dumps({
            "accession": acc, "title": ds.title, "summary": ds.summary, "url": url,
            "kind": kind, "files": used, "note": note}))
    except OSError:
        pass
    report(1.0, "Done")
    return ds


# --------------------------------------------------------------------------- #
# Verification & export helpers
# --------------------------------------------------------------------------- #

def data_signature(data: bytes | pd.DataFrame) -> str:
    """MD5 hash of the input (raw bytes, or a canonical CSV of a DataFrame)."""
    if isinstance(data, pd.DataFrame):
        data = data.sort_index().to_csv(float_format="%.6g").encode()
    return hashlib.md5(data).hexdigest()


def verification_payload(res: SampleResult, signature: str, source: str, assay: str = "bulk") -> dict:
    return {
        "app": APP_NAME, "sample": res.sample, "source": source, "md5": signature,
        "cell_type": CELL_TYPES[res.cell_type]["short"], "assay": ASSAYS[assay]["short"],
        "proliferation_score": res.proliferation_score, "risk_score": res.risk_score,
        "risk_label": res.risk_label, "runtime": res.runtime,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def qr_png(payload: dict, fill: str = "#111827") -> bytes:
    import qrcode
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=6, border=2)
    qr.add_data(json.dumps(payload, separators=(",", ":")))
    qr.make(fit=True)
    buf = io.BytesIO()
    qr.make_image(fill_color=fill, back_color="white").save(buf, format="PNG")
    return buf.getvalue()


def barcode_svg_data_uri(text: str) -> str | None:
    """Code 128 barcode as an SVG data URI, or None if python-barcode is unavailable."""
    try:
        from barcode import Code128
        from barcode.writer import SVGWriter
    except ImportError:
        return None
    svg = Code128(text, writer=SVGWriter()).render(
        {"module_height": 11, "module_width": 0.28, "quiet_zone": 1, "write_text": False, "background": "white"})
    return "data:image/svg+xml;base64," + base64.b64encode(svg).decode()


def results_to_frame(results: list[SampleResult]) -> pd.DataFrame:
    rows = []
    for r in results:
        row = {"sample": r.sample, "proliferation_score": r.proliferation_score,
               "risk_score": r.risk_score, "risk_label": r.risk_label, "runtime": r.runtime}
        row.update({f"index_{re.sub(r'[^a-z]+', '_', k.lower()).strip('_')}": v for k, v in r.pathways.items()})
        rows.append(row)
    return pd.DataFrame(rows)


def full_report(results: list[SampleResult], signature: str, source: str, transform: str,
                assay: str = "bulk") -> dict:
    return {
        "app": APP_NAME,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": source, "md5": signature, "assay": ASSAYS[assay]["short"],
        "cell_type": CELL_TYPES[results[0].cell_type]["short"] if results else None,
        "reference": CELL_TYPES[results[0].cell_type]["reference"] if results else None,
        "normalisation": transform,
        "missing_markers": results[0].missing_genes if results else [],
        "disclaimer": "Research use only. Not a clinical diagnostic.",
        "prioritisation": prioritise(results).to_dict(orient="records") if results else [],
        "samples": [{
            "sample": r.sample, "proliferation_score": r.proliferation_score,
            "risk_score": r.risk_score, "risk_label": r.risk_label, "runtime": r.runtime,
            "indices": r.pathways, "metrics": r.gene_metrics.to_dict(orient="records"),
        } for r in results],
    }


def report_csv(results: list[SampleResult]) -> str:
    frames = []
    for r in results:
        gm = r.gene_metrics.copy()
        if r.assay == "imaging":
            gm = gm.rename(columns={"gene": "feature", "alias": "label", "compartment": "unit",
                                    "log2_expression": "value", "baseline_median": "baseline_mean"})
        gm.insert(0, "sample", r.sample)
        gm["proliferation_score"] = r.proliferation_score
        gm["risk_score"] = r.risk_score
        gm["risk_label"] = r.risk_label
        frames.append(gm)
    return pd.concat(frames, ignore_index=True).to_csv(index=False)


# --------------------------------------------------------------------------- #
# Demo datasets & templates (synthetic)
# --------------------------------------------------------------------------- #

PROFILES: dict[str, dict[str, float]] = {
    "pluripotent": {"POU5F1": 0.3, "SOX2": 0.2, "NANOG": 0.3, "MKI67": 0.1, "MYC": -0.2, "BCL2": -0.3,
                    "TP53": 0.3, "CDKN2A": 0.2, "PTEN": 0.3, "AXIN2": -0.2, "NOTCH1": -0.2, "HES1": -0.2},
    "msc": {"POU5F1": -0.3, "SOX2": -0.2, "NANOG": -0.3, "MKI67": -0.2, "TP53": 0.4, "CDKN2A": 0.2,
            "PTEN": 0.3, "MYC": -0.4, "BCL2": -0.2, "NOTCH1": 0.2, "HES1": 0.2, "JAG1": 0.4},
    "csc": {"POU5F1": -1.0, "SOX2": 1.4, "NANOG": -0.3, "KLF4": 0.5, "MKI67": 1.8, "CCND1": 1.6,
            "PCNA": 1.4, "TOP2A": 1.7, "MYC": 2.2, "BCL2": 1.8, "TP53": -1.4, "CDKN2A": -1.8,
            "PTEN": -1.3, "CTNNB1": 1.3, "AXIN2": 1.9, "LGR5": 1.8, "LEF1": 1.5, "NOTCH1": 1.6,
            "HES1": 1.7, "HEY1": 1.4, "JAG1": 1.2, "NPM1": 1.3, "ODC1": 1.5, "CDK4": 1.3},
    "pgclc": {"SOX2": -0.1, "PRDM1": 0.2, "TFAP2C": 0.2, "SOX17": 0.3, "NANOS3": 0.2, "MKI67": -0.1,
              "TP53": 0.2, "MYC": -0.2},
}
# Sample name -> extra z-shifts on top of the cell-type profile.
DEMO_SAMPLES: dict[str, dict[str, dict[str, float]]] = {
    "pluripotent": {"iPSC_line_A": {}, "hESC_H9": {"MKI67": 0.2},
                    "iPSC_line_C_p42": {"MYC": 1.6, "BCL2": 1.5, "TP53": -1.2, "MKI67": 1.0, "CCND1": 1.0,
                                        "AXIN2": 1.0, "LEF1": 1.0}},
    "msc": {"BM_MSC_p4": {}, "AD_MSC_p6": {"MKI67": 0.2}},
    "csc": {"GBM_CSC_01": {}, "BRCA_CSC_01": {"MYC": -0.4}, "COAD_CSC_01": {"AXIN2": 0.6, "LGR5": 0.6}},
    "pgclc": {"PGCLC_d4_sorted_A": {}, "PGCLC_d4_sorted_B": {"NANOS3": -0.2},
              "PGCLC_d4_unsorted": {"SOX2": 3.0, "PRDM1": -1.6, "TFAP2C": -1.5, "SOX17": -1.8,
                                    "NANOS3": -1.8, "MKI67": 0.6}},
}
PRESET_NAMES = {"pluripotent": "Normal iPSC/hESC sample", "csc": "Cancer stem cell sample"}


def _bulk_preset(cell_type: str, seed: int) -> pd.DataFrame:
    base = baseline_for(cell_type)
    profile = PROFILES[cell_type]
    rng = np.random.default_rng(seed)
    data = {}
    for s, extra in DEMO_SAMPLES[cell_type].items():
        data[s] = {g: round(base[g][0] + (profile.get(g, 0.0) + extra.get(g, 0.0)) * base[g][1]
                            + rng.normal(0, 0.2), 3) for g in PANEL_GENES}
    df = pd.DataFrame(data)
    df.index.name = "gene_symbol"
    return df


def normal_stem_cell_sample() -> pd.DataFrame:
    """Healthy iPSC/hESC profiles (log2 CPM), including one drifting late-passage line."""
    return _bulk_preset("pluripotent", seed=7)


def msc_sample() -> pd.DataFrame:
    return _bulk_preset("msc", seed=5)


def cancer_stem_cell_sample() -> pd.DataFrame:
    """Glioblastoma, breast and colon CSC profiles (log2 CPM)."""
    return _bulk_preset("csc", seed=11)


def pgclc_sample() -> pd.DataFrame:
    """Two sorted hPGCLC batches and one unsorted culture with residual hPSCs (log2 CPM)."""
    return _bulk_preset("pgclc", seed=13)


def single_cell_sample(cell_type: str = "pluripotent", n_cells: int = 300, n_background: int = 2000,
                       seed: int = 3) -> pd.DataFrame:
    """Synthetic UMI count matrix (genes x cells) with panel genes plus background genes."""
    rng = np.random.default_rng(seed)
    base = baseline_for(cell_type)
    profile = PROFILES[cell_type]
    panel_cpm = np.array([max(2 ** (base[g][0] + profile.get(g, 0.0) * base[g][1]) - 1, 0.0) for g in PANEL_GENES])
    bg = rng.lognormal(mean=3.0, sigma=1.4, size=n_background)
    bg = bg / bg.sum() * (1e6 - panel_cpm.sum())
    frac = np.concatenate([panel_cpm, bg]) / 1e6
    lib = rng.lognormal(np.log(6000), 0.35, size=n_cells)
    cell_noise = rng.lognormal(0, 0.45, size=(frac.size, n_cells))
    lam = frac[:, None] * lib[None, :] * cell_noise
    counts = rng.poisson(lam)
    genes = PANEL_GENES + [f"BG{i:05d}" for i in range(n_background)]
    df = pd.DataFrame(counts, index=genes, columns=[f"cell_{i:04d}" for i in range(n_cells)])
    df.index.name = "gene_symbol"
    return df


def tracking_sample(cell_type: str = "pluripotent", n_tracks: int = 12, seed: int = 21) -> pd.DataFrame:
    """Synthetic per-track summary table. A few tracks drift toward a transformed phenotype."""
    rng = np.random.default_rng(seed)
    base = IMAGING_BASELINE.get(cell_type, IMAGING_BASELINE["pluripotent"])
    shift = {"csc": 1.8}.get(cell_type, 0.0)
    rows = []
    for i in range(n_tracks):
        drift = shift + (2.2 if cell_type != "csc" and i in (3, 8) else 0.0) + rng.normal(0, 0.15)
        row = {"track_id": f"T{i + 1:03d}"}
        for k in IMAGING_KEYS:
            mu, sd = base[k]
            direction = IMAGING_FEATURES[k][3]
            val = mu + (direction * drift * 0.8 + rng.normal(0, 0.45)) * sd
            lo = 0.05 if k == "circularity" else 0.0
            val = min(max(val, lo), 0.99) if k == "circularity" else max(val, lo + 1e-3)
            row[k] = round(float(val), 3)
        rows.append(row)
    return pd.DataFrame(rows)


def demo_dataset(cell_type: str, assay: str) -> tuple[pd.DataFrame, str]:
    label = CELL_TYPES[cell_type]["short"]
    if assay == "sc":
        return single_cell_sample(cell_type), f"Demo: {label} single-cell matrix (synthetic)"
    if assay == "imaging":
        return tracking_sample(cell_type), f"Demo: {label} live-cell tracks (synthetic)"
    frames = {"pluripotent": normal_stem_cell_sample, "msc": msc_sample,
              "csc": cancer_stem_cell_sample, "pgclc": pgclc_sample}
    return frames[cell_type](), f"Demo: {label} bulk samples (synthetic)"


def demo_csv_bytes(cell_type: str, assay: str) -> tuple[bytes, str]:
    df, label = demo_dataset(cell_type, assay)
    return df.to_csv(index=assay != "imaging").encode(), label


def template_csv(assay: str = "bulk") -> str:
    """Input schema example for the chosen assay."""
    if assay == "imaging":
        return tracking_sample("pluripotent", n_tracks=3).to_csv(index=False)
    return normal_stem_cell_sample().iloc[:, :1].rename(columns={"iPSC_line_A": "Sample_1"}).to_csv()
