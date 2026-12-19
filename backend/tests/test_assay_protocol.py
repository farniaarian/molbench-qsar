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
