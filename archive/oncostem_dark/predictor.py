"""
OncoStem predictor: RNA-seq parsing, missing-gene handling, scoring and model loading.

Runtimes
--------
* Mock Diagnostic Engine (validation mode): a transparent, knowledge-based scoring
  function built from z-scores of curated marker genes against a cell-type-specific
  reference baseline. It is a heuristic for demonstration and validation, not a
  trained or clinically validated model.
* Trained model: a ``.pkl`` / ``.joblib`` estimator or a ``.json`` linear model.
  See ``load_trained_model`` for the expected contract.

Assays
------
* Bulk RNA-seq: raw counts / TPM (log2(x + 1) applied) or log2 CPM/TPM (used as-is).
* Single-cell RNA-seq: a genes x cells (or cells x genes) UMI count matrix. Cells are
  aggregated into a pseudobulk profile (log2 CPM) and per-cell statistics are kept.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

import numpy as np
import pandas as pd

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
}

# Display alias, cell compartment, and a one-line explainer for each gene.
GENE_INFO: dict[str, tuple[str, str, str]] = {
    "POU5F1": ("OCT4", "Nucleus", "Core pluripotency transcription factor; keeps cells undifferentiated."),
    "SOX2": ("SOX2", "Nucleus", "Partners with OCT4 to drive self-renewal; amplified in several cancers."),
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
}

CORE_GENES: list[str] = [
    "POU5F1", "SOX2", "NANOG", "MKI67", "CCND1", "MYC", "TP53", "BCL2",
    "CTNNB1", "AXIN2", "NOTCH1", "HES1",
]
PANEL_GENES: list[str] = list(GENE_CATEGORY)

PATHWAYS: dict[str, list[str]] = {
    "Wnt Signaling": ["CTNNB1", "AXIN2", "LGR5", "LEF1"],
    "Notch Signaling": ["NOTCH1", "HES1", "HEY1", "JAG1"],
    "MYC Targets": ["MYC", "NPM1", "ODC1", "CDK4", "CCND1"],
}

# Reference baseline for a healthy pluripotent stem cell: (median log2(TPM+1), spread).
BASELINE: dict[str, tuple[float, float]] = {
    "POU5F1": (6.0, 1.5), "SOX2": (5.0, 1.5), "NANOG": (4.0, 1.5), "LIN28A": (5.0, 1.5),
    "KLF4": (4.0, 1.2), "MKI67": (5.0, 1.0), "CCND1": (6.0, 1.0), "PCNA": (7.0, 0.8),
    "TOP2A": (5.5, 1.0), "MYC": (5.5, 1.0), "BCL2": (3.5, 1.0), "TP53": (6.0, 0.8),
    "CDKN2A": (2.5, 1.2), "PTEN": (6.0, 0.8), "CTNNB1": (8.0, 0.7), "AXIN2": (3.5, 1.0),
    "LGR5": (2.0, 1.2), "LEF1": (3.0, 1.0), "NOTCH1": (4.5, 1.0), "HES1": (5.0, 1.0),
    "HEY1": (3.0, 1.0), "JAG1": (4.5, 1.0), "NPM1": (9.0, 0.7), "ODC1": (6.0, 0.9),
    "CDK4": (7.0, 0.8),
}

# Healthy MSCs barely express the pluripotency network and divide more slowly.
MSC_OVERRIDES: dict[str, tuple[float, float]] = {
    "POU5F1": (1.5, 1.0), "SOX2": (1.5, 1.0), "NANOG": (1.0, 1.0), "LIN28A": (0.5, 0.8),
    "KLF4": (5.0, 1.2), "MKI67": (3.8, 1.0), "TOP2A": (4.2, 1.0), "CDKN2A": (3.5, 1.2),
}

CELL_TYPES: dict[str, dict] = {
    "pluripotent": {"label": "hESC / iPSC", "group": "Pluripotent stem cells", "icon": "🧬",
                    "detail": "Embryonic and induced pluripotent lines", "badge": "Pluripotent"},
    "msc": {"label": "MSC", "group": "Mesenchymal stem cells", "icon": "🧫",
            "detail": "Bone marrow, adipose and umbilical MSCs", "badge": "Multipotent"},
    "csc": {"label": "Cancer stem cells", "group": "CSCs", "icon": "🧫",
            "detail": "Glioblastoma, breast and colon CSCs", "badge": "Tumour-derived"},
}
ASSAYS: dict[str, dict] = {
    "bulk": {"label": "Bulk RNA-seq", "detail": "Log2 CPM/TPM or raw counts, one column per sample", "icon": "📊"},
    "sc": {"label": "Single-cell RNA-seq", "detail": "UMI count matrix, one column per cell", "icon": "🔬"},
}

ALIASES: dict[str, str] = {
    "OCT4": "POU5F1", "OCT3": "POU5F1", "OCT34": "POU5F1", "OCT3/4": "POU5F1",
    "KI67": "MKI67", "MIB1": "MKI67", "CMYC": "MYC", "P53": "TP53", "TRP53": "TP53",
    "BETACATENIN": "CTNNB1", "CATNB": "CTNNB1", "CYCLIND1": "CCND1", "PRAD1": "CCND1",
    "BCL1": "CCND1", "P16": "CDKN2A", "P16INK4A": "CDKN2A", "INK4A": "CDKN2A",
    "LIN28": "LIN28A", "TAN1": "NOTCH1", "GPR49": "LGR5", "B23": "NPM1", "NPM": "NPM1",
}

RISK_BANDS = [(35.0, "Safe Growth"), (65.0, "Moderate Risk"), (100.01, "High Cancer Risk")]
RUNTIME_MOCK = "Mock Diagnostic Engine (Validation Mode)"
RUNTIME_TRAINED = "Trained Model (.pkl / .json)"


def baseline_for(cell_type: str = "pluripotent") -> dict[str, tuple[float, float]]:
    base = dict(BASELINE)
    if cell_type == "msc":
        base.update(MSC_OVERRIDES)
    return base


# --------------------------------------------------------------------------- #
# Parsing
# --------------------------------------------------------------------------- #

def normalize_symbol(symbol: object) -> str:
    """Map a raw gene label (e.g. 'Oct-4', 'c-Myc', 'ENSG..|SOX2') to an HGNC symbol."""
    s = str(symbol).strip().upper()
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
        source = io.BytesIO(source)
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
        # Too few genes for library-size CPM: scale to a typical 1,500-gene-per-UMI depth.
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


def build_features(log_mat: pd.DataFrame, cell_type: str = "pluripotent"):
    """Align to the panel and impute missing genes with baseline medians (neutral z = 0).

    Returns (panel_matrix genes x samples, missing_core_genes, missing_panel_genes).
    """
    base = baseline_for(cell_type)
    medians = pd.Series({g: base[g][0] for g in PANEL_GENES})
    panel = log_mat.reindex(PANEL_GENES)
    missing_panel = [g for g in PANEL_GENES if g not in log_mat.index or log_mat.loc[g].isna().all()]
    missing_core = [g for g in CORE_GENES if g in missing_panel]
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
    with oncogenes, proliferation, Wnt/Notch activity and tumour-suppressor loss. In MSCs,
    reactivation of the pluripotency network also counts as risk; in pluripotent cells it
    is expected and does not.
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
            "status": "Imputed" if g in missing else ("Up" if zz >= 1 else "Down" if zz <= -1 else "Normal"),
        })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Model integration
# --------------------------------------------------------------------------- #

class JsonLinearModel:
    """Linear model stored as JSON.

    Schema::

        {"feature_order": ["POU5F1", ...],                 # z-scored panel genes
         "proliferation": {"intercept": 0.1, "coef": [...]},
         "risk":          {"intercept": -1.2, "coef": [...]}}

    Each head is passed through a logistic function and scaled to 0-100.
    """

    def __init__(self, spec: dict):
        self.feature_order = spec["feature_order"]
        self.heads = {k: spec[k] for k in ("proliferation", "risk")}
        for k, head in self.heads.items():
            if len(head["coef"]) != len(self.feature_order):
                raise ValueError(f"'{k}' coefficient count does not match feature_order.")

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        X = X[self.feature_order].to_numpy(dtype=float)
        out = [100 / (1 + np.exp(-(X @ np.asarray(h["coef"]) + h["intercept"]))) for h in self.heads.values()]
        return np.column_stack(out)


def load_trained_model(model_path: str = "oncostem_model.pkl"):
    """Load a trained model, or return None so callers fall back to the mock engine.

    * ``.pkl`` / ``.joblib``: an estimator with ``predict(X) -> (n, 2)`` giving
      [proliferation, risk] on a 0-100 or 0-1 scale. ``X`` is a DataFrame of panel
      z-scores with columns ``PANEL_GENES`` (or the estimator's ``feature_names_in_``).
      A dict ``{"model": est, "feature_order": [...]}`` is also accepted.
    * ``.json``: see ``JsonLinearModel``.

    Only load pickle files you trust: unpickling can run arbitrary code.
    """
    if not model_path or not os.path.isfile(model_path):
        return None
    try:
        if model_path.lower().endswith(".json"):
            with open(model_path, encoding="utf-8") as fh:
                return JsonLinearModel(json.load(fh))
        try:
            import joblib
            obj = joblib.load(model_path)
        except ImportError:
            import pickle
            with open(model_path, "rb") as fh:
                obj = pickle.load(fh)
        if isinstance(obj, dict) and "model" in obj:
            est = obj["model"]
            if "feature_order" in obj:
                est.oncostem_feature_order = list(obj["feature_order"])
            return est
        return obj if hasattr(obj, "predict") else None
    except Exception as exc:
        print(f"[OncoStem] Could not load model '{model_path}': {exc}. Using mock engine.")
        return None


def _model_scores(model, z: pd.DataFrame) -> np.ndarray:
    """z: samples x genes. Returns an (n, 2) array of 0-100 scores."""
    order = (getattr(model, "oncostem_feature_order", None)
             or getattr(model, "feature_order", None)
             or list(getattr(model, "feature_names_in_", PANEL_GENES)))
    X = z.reindex(columns=order).fillna(0.0)
    pred = np.asarray(model.predict(X), dtype=float)
    if pred.ndim != 2 or pred.shape[1] < 2:
        raise ValueError("The model must return two outputs per sample: [proliferation, risk].")
    pred = pred[:, :2]
    if np.nanmax(pred) <= 1.0:
        pred = pred * 100
    return np.clip(pred, 0, 100)


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #

def score_samples(log_mat: pd.DataFrame, model=None, cell_type: str = "pluripotent"):
    """Score every sample in a genes x samples log2 matrix.

    Returns (results, missing_core_genes, z_matrix genes x samples).
    """
    panel, missing_core, missing_panel = build_features(log_mat, cell_type)
    z = zscores(panel, cell_type)
    model_pred = _model_scores(model, z.T) if model is not None else None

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
            missing_genes=missing_core, runtime=runtime, cell_type=cell_type,
        ))
    return results, missing_core, z


def predict_stem_cell_scores(df: pd.DataFrame, model=None, cell_type: str = "pluripotent"):
    """Score one sample (the first column of a genes x samples matrix).

    Returns ``(proliferation_score, risk_score, pathway_dict, gene_metrics)``.
    """
    log_mat, _ = to_log2(df.iloc[:, [0]])
    res = score_samples(log_mat, model, cell_type)[0][0]
    return res.proliferation_score, res.risk_score, res.pathways, res.gene_metrics


def analyse_csv(csv_bytes: bytes, assay: str = "bulk", cell_type: str = "pluripotent", model=None) -> dict:
    """One-call pipeline used by the UI: parse, normalise, score."""
    mat = parse_expression_csv(csv_bytes)
    sc_summary = None
    if assay == "sc":
        log_mat, sc_summary = pseudobulk(mat)
        transform = sc_summary.note
    else:
        log_mat, transform = to_log2(mat)
    results, missing, z = score_samples(log_mat, model, cell_type)
    present = [g for g in PANEL_GENES if g in mat.index]
    return {"results": results, "missing": missing, "z": z, "transform": transform,
            "present": present, "shape": mat.shape, "sc": sc_summary}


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
        "app": "OncoStem", "sample": res.sample, "source": source, "md5": signature,
        "cell_type": CELL_TYPES[res.cell_type]["label"], "assay": ASSAYS[assay]["label"],
        "proliferation_score": res.proliferation_score, "risk_score": res.risk_score,
        "risk_label": res.risk_label, "runtime": res.runtime,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def qr_png(payload: dict, fill: str = "#064E3B") -> bytes:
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
        row.update({f"pathway_{k.split()[0].lower()}": v for k, v in r.pathways.items()})
        rows.append(row)
    return pd.DataFrame(rows)


def full_report(results: list[SampleResult], signature: str, source: str, transform: str,
                assay: str = "bulk") -> dict:
    return {
        "app": "OncoStem",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": source, "md5": signature, "assay": ASSAYS[assay]["label"],
        "cell_type": CELL_TYPES[results[0].cell_type]["label"] if results else None,
        "normalisation": transform,
        "missing_core_genes": results[0].missing_genes if results else [],
        "disclaimer": "Research use only. Not a clinical diagnostic.",
        "samples": [{
            "sample": r.sample, "proliferation_score": r.proliferation_score,
            "risk_score": r.risk_score, "risk_label": r.risk_label, "runtime": r.runtime,
            "pathways": r.pathways, "gene_metrics": r.gene_metrics.to_dict(orient="records"),
        } for r in results],
    }


def report_csv(results: list[SampleResult]) -> str:
    frames = []
    for r in results:
        gm = r.gene_metrics.copy()
        gm.insert(0, "sample", r.sample)
        gm["proliferation_score"] = r.proliferation_score
        gm["risk_score"] = r.risk_score
        gm["risk_label"] = r.risk_label
        frames.append(gm)
    return pd.concat(frames, ignore_index=True).to_csv(index=False)


# --------------------------------------------------------------------------- #
# Demo datasets & template
# --------------------------------------------------------------------------- #

PROFILES: dict[str, dict[str, float]] = {
    "pluripotent": {"POU5F1": 1.2, "SOX2": 1.0, "NANOG": 1.1, "LIN28A": 1.0, "MKI67": 0.2, "CCND1": -0.2,
                    "MYC": -0.2, "BCL2": -0.5, "TP53": 0.4, "CDKN2A": 0.3, "PTEN": 0.3,
                    "AXIN2": -0.2, "LGR5": -0.3, "NOTCH1": -0.2, "HES1": -0.2},
    "msc": {"POU5F1": -0.3, "SOX2": -0.2, "NANOG": -0.3, "MKI67": -0.2, "TP53": 0.4, "CDKN2A": 0.2,
            "PTEN": 0.3, "MYC": -0.4, "BCL2": -0.2, "NOTCH1": 0.2, "HES1": 0.2, "JAG1": 0.4},
    "csc": {"POU5F1": 0.3, "SOX2": 1.4, "NANOG": 0.6, "KLF4": 0.5, "MKI67": 1.8, "CCND1": 1.6,
            "PCNA": 1.4, "TOP2A": 1.7, "MYC": 2.2, "BCL2": 1.8, "TP53": -1.4, "CDKN2A": -1.8,
            "PTEN": -1.3, "CTNNB1": 1.3, "AXIN2": 1.9, "LGR5": 1.8, "LEF1": 1.5, "NOTCH1": 1.6,
            "HES1": 1.7, "HEY1": 1.4, "JAG1": 1.2, "NPM1": 1.3, "ODC1": 1.5, "CDK4": 1.3},
}
DEMO_SAMPLES = {
    "pluripotent": ["iPSC_line_A", "hESC_H9"],
    "msc": ["BM_MSC_p4", "AD_MSC_p6"],
    "csc": ["GBM_CSC_01", "BRCA_CSC_01", "COAD_CSC_01"],
}


def _bulk_preset(cell_type: str, seed: int) -> pd.DataFrame:
    base = baseline_for(cell_type)
    profile = PROFILES[cell_type]
    rng = np.random.default_rng(seed)
    data = {s: {g: round(base[g][0] + profile.get(g, 0.0) * base[g][1] + rng.normal(0, 0.25), 3)
                for g in PANEL_GENES} for s in DEMO_SAMPLES[cell_type]}
    df = pd.DataFrame(data)
    df.index.name = "gene_symbol"
    return df


def normal_stem_cell_sample() -> pd.DataFrame:
    """Healthy iPSC/hESC profile (log2 TPM)."""
    return _bulk_preset("pluripotent", seed=7)


def msc_sample() -> pd.DataFrame:
    """Healthy mesenchymal stem cell profile (log2 TPM)."""
    return _bulk_preset("msc", seed=5)


def cancer_stem_cell_sample() -> pd.DataFrame:
    """Glioblastoma, breast and colon CSC profiles (log2 TPM)."""
    return _bulk_preset("csc", seed=11)


def single_cell_sample(cell_type: str = "pluripotent", n_cells: int = 300, n_background: int = 2000,
                       seed: int = 3) -> pd.DataFrame:
    """Synthetic UMI count matrix (genes x cells) with panel genes plus background genes."""
    rng = np.random.default_rng(seed)
    base = baseline_for(cell_type)
    profile = PROFILES[cell_type]
    panel_tpm = np.array([2 ** (base[g][0] + profile.get(g, 0.0) * base[g][1]) - 1 for g in PANEL_GENES])
    bg = rng.lognormal(mean=3.0, sigma=1.4, size=n_background)
    bg = bg / bg.sum() * (1e6 - panel_tpm.sum())
    frac = np.concatenate([panel_tpm, bg]) / 1e6
    lib = rng.lognormal(np.log(6000), 0.35, size=n_cells)
    cell_noise = rng.lognormal(0, 0.45, size=(frac.size, n_cells))
    lam = frac[:, None] * lib[None, :] * cell_noise
    counts = rng.poisson(lam)
    genes = PANEL_GENES + [f"BG{i:05d}" for i in range(n_background)]
    df = pd.DataFrame(counts, index=genes, columns=[f"cell_{i:04d}" for i in range(n_cells)])
    df.index.name = "gene_symbol"
    return df


def demo_dataset(cell_type: str, assay: str) -> tuple[pd.DataFrame, str]:
    if assay == "sc":
        return single_cell_sample(cell_type), f"Demo: {CELL_TYPES[cell_type]['label']} single-cell matrix"
    frames = {"pluripotent": normal_stem_cell_sample, "msc": msc_sample, "csc": cancer_stem_cell_sample}
    return frames[cell_type](), f"Demo: {CELL_TYPES[cell_type]['label']} bulk samples"


def template_csv() -> str:
    """Sample schema: genes as rows (gene_symbol), one column per sample."""
    return normal_stem_cell_sample().iloc[:, :1].rename(columns={"iPSC_line_A": "Sample_1"}).to_csv()
