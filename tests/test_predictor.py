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
    by = {r.sample: r for r in normal}
    # Two healthy lines, plus one late-passage line drifting toward transformation.
    assert by["iPSC_line_A"].risk_label == by["hESC_H9"].risk_label == "Safe Growth"
    assert by["iPSC_line_C_p42"].risk_score > 50
    assert all(r.risk_label == "High Risk" for r in cancer)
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
    assert res.risk_label == "High Risk"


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


@pytest.mark.parametrize("cell_type,label", [("pluripotent", "Safe Growth"), ("csc", "High Risk")])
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


# --- Stemgerm additions ----------------------------------------------------- #

def test_pgclc_residual_hpsc_raises_risk():
    df = P.pgclc_sample()
    res = {r.sample: r for r in P.score_samples(df, cell_type="pgclc")[0]}
    assert res["PGCLC_d4_sorted_A"].risk_score < 35
    assert res["PGCLC_d4_unsorted"].risk_score > 65


def test_pgclc_missing_germline_markers_reported():
    df = P.normal_stem_cell_sample().drop(index=["SOX17", "NANOS3"])
    _, missing, _ = P.score_samples(df, cell_type="pgclc")
    assert {"SOX17", "NANOS3"} <= set(missing)
    _, missing_pluri, _ = P.score_samples(df, cell_type="pluripotent")
    assert "SOX17" not in missing_pluri


def test_tracking_summary_flags_drifting_tracks():
    data, _ = P.demo_csv_bytes("pluripotent", "imaging")
    out = P.analyse_csv(data, "imaging", "pluripotent")
    ranked = P.prioritise(out["results"])
    assert set(ranked[ranked.decision == "Exclude"]["sample"]) == {"T004", "T009"}
    assert ranked.iloc[0]["decision"] == "Advance"


def test_tracking_per_frame_derives_kinetics():
    rows = []
    for tid, rate in (("A", 0.03), ("B", 0.09)):
        for t in range(0, 24, 2):
            rows.append({"track_id": tid, "time_h": t, "area": 200 * np.exp(rate * t),
                         "nuclear_intensity": 1.0, "x": t * 0.5, "y": 0})
    feats, note = P.parse_tracking_csv(pd.DataFrame(rows).to_csv(index=False).encode())
    assert feats.loc["doubling_time_h", "A"] == pytest.approx(np.log(2) / 0.03, rel=0.01)
    assert feats.loc["migration_speed_um_h", "A"] == pytest.approx(0.5, rel=0.05)
    res, missing, _ = P.score_tracks(feats)
    by = {r.sample: r for r in res}
    assert by["B"].proliferation_score > by["A"].proliferation_score
    assert "nc_ratio" in missing


def test_geo_table_reader_handles_layouts():
    genes = P.PANEL_GENES + [f"BG{i}" for i in range(50)]
    counts = pd.DataFrame(np.arange(len(genes) * 3).reshape(-1, 3) + 1, index=genes, columns=["c1", "c2", "c3"])
    # R-style header (one field short), tab separated
    text = "\t".join(counts.columns) + "\n" + "\n".join(
        g + "\t" + "\t".join(map(str, r)) for g, r in zip(counts.index, counts.values))
    parsed = P._read_panel_table(text.encode(), "x.txt")
    assert list(parsed["panel"].columns) == ["c1", "c2", "c3"]
    assert parsed["totals"]["c1"] == counts["c1"].sum()
    # single-sample profile with an rpkm column and space-separated header
    prof = "GeneID   reads   rpkm\n" + "\n".join(f"{g}\t5\t{i + 1}.5" for i, g in enumerate(genes))
    p2 = P._read_panel_table(prof.encode(), "s.expression.txt")
    assert p2["panel"].shape[1] == 1 and p2["unit"] == "normalized"


def test_geo_title_grouping_and_accession_validation():
    assert P._title_group("8-cell embryo#2 -Cell4") == "8-cell embryo"
    assert P._title_group("hESC passage#10 -Cell2") == "hESC passage#10"
    with pytest.raises(P.GeoFetchError):
        P.fetch_ncbi_accession_data("not-an-accession")


def test_culture_age_longevity_and_optimization_plan():
    csc = P.analyse_csv(P.cancer_stem_cell_sample().to_csv().encode(), "bulk", "csc")
    sample = csc["results"][0].sample
    z = csc["z"][sample]
    plan, cf = P.optimization_plan(z, cell_type="csc", assay="bulk")
    assert not plan.empty
    assert cf["total_gain"] > 5.0
    assert cf["opt_risk"] < cf["base_risk"]

    age_safe = P.estimate_culture_age(20, 45.0, 15.0, 0.2)
    age_risk = P.estimate_culture_age(20, 85.0, 85.0, -2.0)
    assert age_risk["molecular_passage"] > age_safe["molecular_passage"]
    assert P.longevity_potential(55.0, 10.0, 1.0) > P.longevity_potential(90.0, 80.0, 1.0)


def test_imaging_optimization_and_alerts():
    data, _ = P.demo_csv_bytes("pluripotent", "imaging")
    out = P.analyse_csv(data, "imaging", "pluripotent")
    z = out["z"]["T004"]
    plan, cf = P.optimization_plan(z, cell_type="pluripotent", assay="imaging")
    assert not plan.empty and cf["total_gain"] > 0
    contrib = P.driver_contributions(z, "pluripotent", "imaging")
    assert len(contrib) == len(P.IMAGING_KEYS)
    assert P.marker_alert_level("TP53", P.marker_status(-2.0), "pluripotent") == "risk"
    assert P.marker_alert_level("SOX2", P.marker_status(2.5), "pgclc") == "risk"


def test_uploaded_file_like_model_and_gzip_csv():
    import gzip
    import io

    spec = {"features": P.PANEL_GENES,
            "proliferation": {"intercept": 0.0, "coef": {g: 0.0 for g in P.PANEL_GENES}},
            "tumorigenicity": {"intercept": -1.0, "coef": {g: 0.0 for g in P.PANEL_GENES}}}
    buf = io.BytesIO(json.dumps(spec).encode("utf-8"))
    buf.name = "custom.json"
    model = P.load_trained_model(buf)
    assert model is not None

    gz_csv = gzip.compress(P.normal_stem_cell_sample().to_csv().encode("utf-8"))
    out = P.analyse_csv(gz_csv, "bulk", "pluripotent", model=model)
    assert all(r.runtime == P.RUNTIME_TRAINED for r in out["results"])

