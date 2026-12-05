# OncoStem

RNA-seq Stem Cell Proliferation & Tumorigenicity Profiler (Streamlit).

> Research use only. Not a clinical diagnostic. The Mock Diagnostic Engine is a transparent,
> knowledge-based heuristic, not a trained or validated model. Demo datasets are synthetic.

## Run

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run app.py
```

Tests: `.venv/bin/pip install pytest && .venv/bin/python -m pytest -q tests`

## What's on the page

| Section | What it shows |
|---|---|
| Header | Animated DNA helix with live status: engine, cell type, assay, markers found, highest risk |
| Cell type and assay cards | hESC/iPSC, MSC or CSC (sets the healthy reference), and bulk or single-cell RNA-seq |
| Gauges | Animated dials for the Proliferation and Tumorigenicity scores, with risk bands and status badges |
| Cell map | Core markers placed in their cell compartment, coloured by level, with hover explanations |
| Biomarker cards | Pluripotency, proliferation, oncogene/suppressor and Wnt/Notch groups with heat bars |
| Analytics tabs | Biomarker spectrum, pathway radar, multi-sample bars + heatmap, single-cell view, gene table |
| Verification | QR badge, MD5 signature, printable certificate with barcode and signature lines, CSV/JSON/HTML/PNG export |

## Files

| File | Purpose |
|---|---|
| `app.py` | Streamlit UI: theme, hero, selectors, gauges, cell map, Plotly charts, verification hub |
| `predictor.py` | Parsing (either orientation, aliases), log2 detection, single-cell pseudobulk, cell-type references, missing-gene imputation, scoring, model loader |
| `tests/test_predictor.py` | Unit tests for parsing, scoring, cell types, single-cell, model loading, hashing |
| `.streamlit/config.toml` | Dark emerald theme |

## Input

**Bulk:** gene symbols as rows (first column) and one column per sample, or the transpose.
Raw counts/TPM (log2(x+1) is applied automatically) or log2 CPM/TPM.

**Single-cell:** a UMI count matrix, genes x cells or cells x genes. Cells are pooled into a
pseudobulk log2(CPM+1) profile. Include the full transcriptome (2,000+ genes) for proper CPM;
with fewer genes the app scales by cell count and says the scores are approximate.

Aliases such as `OCT4`, `Ki-67`, `c-Myc` and `p53` are recognised. Download the template from the sidebar.

## Cell type references

Scores are z-scores against a healthy reference for the chosen cell type. MSCs use a lower
pluripotency and proliferation baseline, and re-expression of OCT4/SOX2/NANOG/LIN28A in MSCs
counts towards risk. For pluripotent cells that expression is expected and does not.

## Plugging in a trained model

Choose **Trained Model (.pkl / .json)** in the sidebar and point to the file.

* `.pkl` / `.joblib`: an estimator whose `predict(X)` returns shape `(n, 2)` =
  `[proliferation, risk]` on a 0–100 or 0–1 scale. `X` is a DataFrame of panel z-scores
  (columns `predictor.PANEL_GENES`, or the estimator's `feature_names_in_`).
  `{"model": est, "feature_order": [...]}` dicts are accepted too. Only load pickles you trust.
* `.json`: `{"feature_order": [...], "proliferation": {"intercept": b, "coef": [...]}, "risk": {...}}`
  (logistic output scaled to 0–100).

If the file is missing or incompatible, the app falls back to the mock engine and says so.
