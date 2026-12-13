"""Unit and integration tests for In-Silico IC50 recovery, Gibbs docking conversion, and Hill curves."""

from __future__ import annotations

import io
import math

from app.services.ic50_estimator import (
    RT_LN10_KCAL,
    autodock_kcal_to_pic50,
    simulate_hill_curve,
)
from tests.test_api import SYNTHETIC_MOLECULES


def test_autodock_gibbs_conversion():
    # deltaG = -6 * RT*ln(10) (~ -8.1856 kcal/mol) -> pKi = 6.0 (1 uM)
    pic50 = autodock_kcal_to_pic50(-6.0 * RT_LN10_KCAL)
    assert math.isclose(pic50, 6.0, rel_tol=1e-5)

    # Stronger negative binding energy -> higher pIC50
    assert autodock_kcal_to_pic50(-9.5) > autodock_kcal_to_pic50(-6.0)


def test_hill_curve_midpoint_and_ci_ordering():
    # pIC50 = 6.0 -> IC50 = 1000 nM -> log10_conc_nm = 3.0 must give exactly 50% inhibition
    curve = simulate_hill_curve(6.0, 5.2, 6.8, hill_slope=1.0, n_points=81, log10_min_nm=-1.0, log10_max_nm=7.0)
    mid = next(p for p in curve if math.isclose(p["log10_conc_nm"], 3.0, abs_tol=1e-6))
    assert math.isclose(mid["inhibition_pct"], 50.0, abs_tol=0.1)

    for pt in curve:
        assert 0.0 <= pt["ci_low_pct"] <= pt["inhibition_pct"] <= pt["ci_high_pct"] <= 100.0


def test_panel_ic50_recovery_endpoint(client):
    # Create target & train model on synthetic training corpus
    t_resp = client.post(
        "/api/targets",
        json={"name": "Lipase Test Target", "organism": "Homo sapiens", "auto_retrain_threshold": 0},
    )
    assert t_resp.status_code == 201
    target_id = t_resp.json()["id"]

    csv_lines = ["compound_name,smiles,ic50_nm,source"]
    for name, smi, ic50 in SYNTHETIC_MOLECULES:
        csv_lines.append(f"{name},{smi},{ic50},wet_lab")
    imp = client.post(
        f"/api/targets/{target_id}/measurements/import-csv",
        files={"file": ("train.csv", io.BytesIO("\n".join(csv_lines).encode()), "text/csv")},
    )
    assert imp.status_code == 200

    from app.database import SessionLocal
    from app.services.ml_pipeline import train_qsar_models_for_target

    db = SessionLocal()
    try:
        train_qsar_models_for_target(db, target_id, tune_hyperparameters=False, auto_promote=True)
    finally:
        db.close()

    # Recover IC50 for a 3-compound panel WITHOUT any wet-lab IC50 inputs
    resp = client.post(
        f"/api/targets/{target_id}/estimate-ic50/panel",
        json={
            "compounds": [
                {
                    "compound_name": "Reference Gold Standard",
                    "smiles": "CCCCCCCCCCCCCCCC(=O)O",
                    "autodock_affinity_kcal": -9.2,
                    "is_reference": True,
                },
                {
                    "compound_name": "Candidate With Docking",
                    "smiles": "O=C/C=C/c1ccccc1",
                    "autodock_affinity_kcal": -5.8,
                },
                {
                    "compound_name": "Candidate With Boltz2",
                    "smiles": "CCOC(=O)/C=C/c1ccccc1",
                    "autodock_affinity_kcal": -6.1,
                    "boltz_affinity_pred_value": 1.2,
                    "boltz_probability": 0.42,
                },
            ]
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["reference_compound"] == "Reference Gold Standard"
    assert len(data["results"]) == 3

    ref, cand1, cand2 = data["results"]
    assert ref["relative_potency_vs_reference"] == 1.0
    assert len(ref["modalities"]) == 2  # QSAR + AutoDock
    assert len(cand2["modalities"]) == 3  # QSAR + AutoDock + Boltz-2
    assert sum(m["weight"] for m in cand2["modalities"]) > 0.99

    for r in data["results"]:
        assert r["pic50_ci_low"] < r["consensus_pic50"] < r["pic50_ci_high"]
        assert r["ic50_nm_ci_low"] < r["consensus_ic50_nm"] < r["ic50_nm_ci_high"]
        assert "Adaptive Conformal 95% CI" in r["ci_method"]
        assert len(r["dose_response_curve"]) == 41
        assert "<svg" in r["structure_svg"]
