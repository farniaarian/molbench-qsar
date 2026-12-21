"""Unit and API tests for configurable AssayProtocol, Cheng-Prusoff, virtual OD plate, and raw OD QC."""

from __future__ import annotations

import io
import math

from app.services.assay_simulator import (
    analyze_raw_spectrophotometer_assay,
    compute_cheng_prusoff_factor,
    simulate_spectrophotometer_wells,
)
from tests.test_api import SYNTHETIC_MOLECULES


def test_cheng_prusoff_and_virtual_od_simulation():
    assert math.isclose(compute_cheng_prusoff_factor(500.0, 500.0), 2.0)
    assert math.isclose(compute_cheng_prusoff_factor(None, 500.0), 1.0)

    # pIC50 = 6.0 -> IC50 = 1 uM
    wells = simulate_spectrophotometer_wells(
        6.0,
        5.5,
        6.5,
        concentrations_um=[0.001, 1.0, 1000.0],
        blank_absorbance=0.05,
        control_absorbance=0.85,
    )
    assert len(wells) == 3
    # At 0.001 uM (0.1% of IC50): nearly uninhibited -> OD near 0.85
    assert wells[0]["expected_absorbance"] > 0.84
    # At 1.0 uM (== IC50): 50% inhibition -> OD == 0.05 + 0.5*(0.80) = 0.45
    assert math.isclose(wells[1]["expected_absorbance"], 0.45, abs_tol=0.01)
    # At 1000 uM (1000x IC50): ~100% inhibited -> OD near 0.05
    assert wells[2]["expected_absorbance"] < 0.06


def test_raw_assay_degraded_enzyme_and_healthy_hill_fit():
    # Case A: Degraded enzyme (flat control signal deltaA = 0.04 AU)
    degraded = analyze_raw_spectrophotometer_assay(
        blank_absorbance=0.06,
        control_absorbance=0.10,
        wavelength_nm=405,
        points=[
            {"conc_um": 1.0, "absorbance": 0.09},
            {"conc_um": 10.0, "absorbance": 0.09},
            {"conc_um": 100.0, "absorbance": 0.08},
            {"conc_um": 500.0, "absorbance": 0.08},
        ],
    )
    assert degraded["enzyme_health_status"] == "Degraded / Inactive Enzyme"
    assert degraded["fit_converged"] is False

    # Case B: Healthy enzyme with synthetic clean curve around true IC50 = 10 uM
    blank, ctrl = 0.05, 0.85
    pts = []
    for c in [0.1, 1.0, 3.0, 10.0, 30.0, 100.0, 500.0]:
        inh = 100.0 / (1.0 + (10.0 / c))
        od = blank + (ctrl - blank) * (1.0 - inh / 100.0)
        pts.append({"conc_um": c, "absorbance": od})

    healthy = analyze_raw_spectrophotometer_assay(
        blank_absorbance=blank,
        control_absorbance=ctrl,
        wavelength_nm=405,
        points=pts,
    )
    assert healthy["enzyme_health_status"] == "Healthy"
    assert healthy["fit_converged"] is True
    assert math.isclose(healthy["fitted_ic50_um"], 10.0, rel_tol=0.02)
    assert healthy["fit_r2"] > 0.99


def test_assay_protocol_api_and_panel_integration(client):
    t_resp = client.post(
        "/api/targets",
        json={"name": "Lipase Assay Target", "organism": "Homo sapiens", "auto_retrain_threshold": 0},
    )
    assert t_resp.status_code == 201
    tid = t_resp.json()["id"]

    # Initially null protocol
    assert client.get(f"/api/targets/{tid}/assay-protocol").json() is None

    # Save pNPP @ 405 nm protocol via PUT
    put_resp = client.put(
        f"/api/targets/{tid}/assay-protocol",
        json={
            "protocol_name": "pNPP Colorimetric Lipase Inhibition Assay",
            "substrate_name": "p-Nitrophenyl palmitate (pNPP)",
            "substrate_smiles": "CCCCCCCCCCCCCCCC(=O)Oc1ccc([N+](=O)[O-])cc1",
            "substrate_conc_um": 500.0,
            "km_um": 500.0,
            "readout_type": "spectrophotometric",
            "wavelength_nm": 405,
            "chromophore_product": "p-Nitrophenol (pNP)",
            "buffer_name": "Tris-HCl + Triton X-100",
            "buffer_ph": 7.4,
            "temperature_c": 37.0,
            "incubation_min": 30.0,
            "gold_standard_name": "Orlistat",
            "gold_standard_smiles": "CCCCCCCCCCC[C@@H](C[C@@H]1OC(=O)[C@H]1CCCCCC)OC(=O)[C@H](CC(C)C)NC=O",
            "blank_absorbance": 0.05,
            "control_absorbance": 0.85,
            "default_concentrations_um": [0.05, 1.0, 10.0, 100.0, 500.0],
        },
    )
    assert put_resp.status_code == 200
    proto = put_resp.json()
    assert proto["wavelength_nm"] == 405
    assert proto["cheng_prusoff_factor"] == 2.0

    # Train quick model & verify panel estimation uses assay protocol
    csv_lines = ["compound_name,smiles,ic50_nm,source"]
    for name, smi, ic50 in SYNTHETIC_MOLECULES:
        csv_lines.append(f"{name},{smi},{ic50},wet_lab")
    client.post(
        f"/api/targets/{tid}/measurements/import-csv",
        files={"file": ("train.csv", io.BytesIO("\n".join(csv_lines).encode()), "text/csv")},
    )
    from app.database import SessionLocal
    from app.services.ml_pipeline import train_qsar_models_for_target

    db = SessionLocal()
    try:
        train_qsar_models_for_target(db, tid, tune_hyperparameters=False, auto_promote=True)
    finally:
        db.close()

    panel = client.post(
        f"/api/targets/{tid}/estimate-ic50/panel",
        json={
            "compounds": [
                {
                    "compound_name": "Orlistat",
                    "smiles": "CCCCCCCCCCC[C@@H](C[C@@H]1OC(=O)[C@H]1CCCCCC)OC(=O)[C@H](CC(C)C)NC=O",
                    "autodock_affinity_kcal": -9.0,
                    "is_reference": True,
                }
            ]
        },
    )
    assert panel.status_code == 200
    pdata = panel.json()
    assert pdata["cheng_prusoff_factor"] == 2.0
    assert pdata["assay_protocol"]["wavelength_nm"] == 405
    assert len(pdata["results"][0]["assay_readout_table"]) == 5
    assert len(pdata["results"][0]["recommended_dilution_um"]) == 7
    # Confirm Cheng-Prusoff applied in AutoDock modality note
    dock_mod = next(m for m in pdata["results"][0]["modalities"] if m["method"] == "AutoDock Vina")
    assert "Cheng-Prusoff" in dock_mod["note"]

    # Confirm RDKit PAINS/Brenk alerts & InChIKey are present in descriptors
    desc = pdata["results"][0]["descriptors"]
    assert len(desc["inchikey"]) == 27

    # Test Dynamic 8-concentration × 4-replicate = 32-absorbance plate simulation for Ethyl cinnamate
    sim_8x4 = client.post(
        f"/api/targets/{tid}/assay/simulate-plate",
        json={
            "compound_name": "Ethyl cinnamate",
            "smiles": "CCOC(=O)/C=C/c1ccccc1",
            "concentrations_um": [1.0, 5.0, 15.0, 50.0, 150.0, 300.0, 600.0, 1200.0],
            "plate_mode": "replicates",
            "replicates": 4,
            "enzyme_concentration_factor": 1.0,
            "enzyme_activity_pct": 100.0,
            "substrate_conc_um": 500.0,
            "km_um": 250.0,
            "inhibition_mode": "competitive",
            "incubation_min": 30.0,
            "noise_cv_pct": 1.5,
        },
    )
    assert sim_8x4.status_code == 200
    sdata = sim_8x4.json()
    assert sdata["total_sample_absorbances"] == 32
    assert len(sdata["rows"]) == 8
    assert all(len(r["absorbances"]) == 4 for r in sdata["rows"])
    assert sdata["enzyme_health_status"] == "Healthy"
    assert sdata["z_prime_factor"] is not None and sdata["z_prime_factor"] >= 0.5
    assert sdata["wavelength_nm"] == 405

    # Changing [S] upward in competitive mode increases dynamic apparent IC50 (Cheng-Prusoff shift)
    sim_high_s = client.post(
        f"/api/targets/{tid}/assay/simulate-plate",
        json={
            "compound_name": "Ethyl cinnamate",
            "smiles": "CCOC(=O)/C=C/c1ccccc1",
            "concentrations_um": [1.0, 10.0, 50.0, 150.0, 500.0, 1500.0],
            "plate_mode": "replicates",
            "replicates": 4,
            "substrate_conc_um": 1500.0,
            "km_um": 250.0,
            "inhibition_mode": "competitive",
        },
    ).json()
    assert sim_high_s["total_sample_absorbances"] == 24
    assert sim_high_s["dynamic_apparent_ic50_um"] > sdata["dynamic_apparent_ic50_um"]

    # Dropping enzyme catalytic health to 8% triggers Degraded / Inactive Enzyme diagnostic
    sim_bad_enz = client.post(
        f"/api/targets/{tid}/assay/simulate-plate",
        json={
            "compound_name": "Ethyl cinnamate",
            "smiles": "CCOC(=O)/C=C/c1ccccc1",
            "concentrations_um": [1.0, 5.0, 15.0, 50.0, 150.0, 300.0, 600.0, 1200.0],
            "enzyme_activity_pct": 8.0,
        },
    ).json()
    assert sim_bad_enz["enzyme_health_status"] == "Degraded / Inactive Enzyme"
    assert sim_bad_enz["net_control_signal_au"] < 0.12

    # Kinetic time-course mode: 8 concentrations × 4 time points = 32 kinetic absorbances
    sim_kin = client.post(
        f"/api/targets/{tid}/assay/simulate-plate",
        json={
            "compound_name": "Ethyl cinnamate",
            "smiles": "CCOC(=O)/C=C/c1ccccc1",
            "concentrations_um": [1.0, 5.0, 15.0, 50.0, 150.0, 300.0, 600.0, 1200.0],
            "plate_mode": "time_course",
            "time_points_min": [5.0, 10.0, 20.0, 30.0],
            "noise_cv_pct": 0.0,
        },
    ).json()
    assert sim_kin["total_sample_absorbances"] == 32
    assert sim_kin["column_labels"] == ["5 min", "10 min", "20 min", "30 min"]
    # At lowest concentration, OD increases over time as pNP accumulates
    first_row = sim_kin["rows"][0]["absorbances"]
    assert first_row[0] < first_row[-1]

    # Round-trip: feed the simulated 32 absorbances back into Raw OD Analyzer with SMILES comparison
    raw_resp = client.post(
        f"/api/targets/{tid}/assay/analyze-raw",
        json={
            "compound_name": "Ethyl cinnamate",
            "smiles": "CCOC(=O)/C=C/c1ccccc1",
            "blank_absorbance": sdata["blank_mean_au"],
            "control_absorbance": sdata["control_mean_au"],
            "blank_replicates": sdata["blank_absorbances"],
            "control_replicates": sdata["control_absorbances"],
            "points": [{"conc_um": r["conc_um"], "absorbances": r["absorbances"]} for r in sdata["rows"]],
        },
    )
    assert raw_resp.status_code == 200
    rdata = raw_resp.json()
    assert rdata["total_readings"] == 32
    assert rdata["z_prime_factor"] is not None and rdata["z_prime_factor"] >= 0.5
    assert rdata["ml_predicted_ic50_um"] is not None


def test_rdkit_standardization_and_structural_alerts():
    from app.services.chemistry import canonicalize_smiles, compute_descriptors, parse_mol

    # Salt stripping + charge neutralization: sodium cinnamate -> neutral cinnamic acid
    salt_canon = canonicalize_smiles("[Na+].[O-]C(=O)/C=C/c1ccccc1")
    acid_canon = canonicalize_smiles("OC(=O)/C=C/c1ccccc1")
    assert salt_canon == acid_canon

    # Cinnamaldehyde (alpha,beta-unsaturated aldehyde) triggers Brenk Michael-acceptor alert
    cinn_desc = compute_descriptors(parse_mol("O=C/C=C/c1ccccc1")).to_dict()
    assert cinn_desc["has_assay_interference"] is True
    assert len(cinn_desc["brenk_alerts"]) > 0
    assert len(cinn_desc["inchikey"]) == 27
