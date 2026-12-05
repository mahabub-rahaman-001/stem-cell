import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import predictor as P  # noqa: E402


def score(df):
    log_mat, _ = P.to_log2(P.parse_expression_csv(df.to_csv().encode()))
    return P.score_samples(log_mat)[:2]


def test_presets_separate_normal_from_cancer():
    normal, _ = score(P.normal_stem_cell_sample())
    cancer, _ = score(P.cancer_stem_cell_sample())
    assert all(r.risk_label == "Safe Growth" for r in normal)
    assert all(r.risk_label == "High Cancer Risk" for r in cancer)
    assert min(r.proliferation_score for r in cancer) > max(r.proliferation_score for r in normal)


def test_genes_as_columns_with_aliases_and_missing_genes():
    csv = b"sample_id,OCT4,Sox2,c-Myc,Ki-67,TP53\nS1,120,300,900,1500,200\n"
    mat = P.parse_expression_csv(csv)
    assert set(mat.index) == {"POU5F1", "SOX2", "MYC", "MKI67", "TP53"}
    assert list(mat.columns) == ["S1"]
    log_mat, transform = P.to_log2(mat)
    assert "log2" in transform
    results, missing, _ = P.score_samples(log_mat)
    assert "NANOG" in missing and "POU5F1" not in missing
    assert 0 <= results[0].risk_score <= 100


def test_all_baseline_is_neutral():
    df = pd.DataFrame({"S": {g: P.BASELINE[g][0] for g in P.PANEL_GENES}})
    res = P.score_samples(df)[0][0]
    assert all(v == 50.0 for v in res.pathways.values())


def test_no_marker_genes_raises():
    with pytest.raises(ValueError):
        P.parse_expression_csv(b"gene,S1\nFOO,1\nBAR,2\n")


def test_predict_stem_cell_scores_contract():
    p, r, pathways, gm = P.predict_stem_cell_scores(P.normal_stem_cell_sample())
    assert 0 <= p <= 100 and 0 <= r <= 100
    assert set(pathways) == set(P.PATHWAYS)
    assert len(gm) == len(P.PANEL_GENES)


def test_json_model_and_missing_file_fallback(tmp_path):
    assert P.load_trained_model(str(tmp_path / "nope.pkl")) is None
    spec = {"feature_order": P.PANEL_GENES,
            "proliferation": {"intercept": 0.0, "coef": [0.0] * len(P.PANEL_GENES)},
            "risk": {"intercept": 0.0, "coef": [0.0] * len(P.PANEL_GENES)}}
    path = tmp_path / "m.json"
    path.write_text(json.dumps(spec))
    model = P.load_trained_model(str(path))
    res = P.score_samples(P.normal_stem_cell_sample(), model)[0][0]
    assert res.proliferation_score == 50.0 and res.runtime == P.RUNTIME_TRAINED


def test_pkl_model(tmp_path):
    joblib = pytest.importorskip("joblib")
    from sklearn.linear_model import LinearRegression
    X = pd.DataFrame(np.random.default_rng(0).normal(size=(20, len(P.PANEL_GENES))), columns=P.PANEL_GENES)
    y = np.column_stack([np.full(20, 40.0), np.full(20, 70.0)])
    path = tmp_path / "m.pkl"
    joblib.dump(LinearRegression().fit(X, y), path)
    res = P.score_samples(P.normal_stem_cell_sample(), P.load_trained_model(str(path)))[0][0]
    assert res.proliferation_score == pytest.approx(40, abs=0.5)
    assert res.risk_label == "High Cancer Risk"


def test_signature_and_qr():
    sig = P.data_signature(b"abc")
    assert sig == "900150983cd24fb0d6963f7d28e17f72"
    assert P.qr_png({"md5": sig}).startswith(b"\x89PNG")


def test_msc_reference_flags_pluripotency_reactivation():
    # iPSC-like expression is normal for pluripotent cells but abnormal for MSCs.
    csv = P.normal_stem_cell_sample().to_csv().encode()
    as_ipsc = P.analyse_csv(csv, "bulk", "pluripotent")["results"]
    as_msc = P.analyse_csv(csv, "bulk", "msc")["results"]
    assert all(m.risk_score > i.risk_score + 20 for m, i in zip(as_msc, as_ipsc))
    msc = P.analyse_csv(P.msc_sample().to_csv().encode(), "bulk", "msc")["results"]
    assert all(r.risk_label == "Safe Growth" for r in msc)


@pytest.mark.parametrize("cell_type,label", [("pluripotent", "Safe Growth"), ("csc", "High Cancer Risk")])
def test_single_cell_pseudobulk(cell_type, label):
    counts = P.single_cell_sample(cell_type, n_cells=120, n_background=2000)
    out = P.analyse_csv(counts.to_csv().encode(), "sc", cell_type)
    assert out["sc"].n_cells == 120
    assert len(out["results"]) == 1 and out["results"][0].risk_label == label
    assert 0 <= out["sc"].cycling_fraction <= 100


def test_single_cell_small_matrix_warns_in_note():
    counts = P.single_cell_sample("pluripotent", n_cells=50, n_background=10)
    out = P.analyse_csv(counts.to_csv().encode(), "sc", "pluripotent")
    assert "approximate" in out["sc"].note


def test_barcode_and_escaping_inputs():
    uri = P.barcode_svg_data_uri("OS-test-12345678")
    assert uri is None or uri.startswith("data:image/svg+xml;base64,")
