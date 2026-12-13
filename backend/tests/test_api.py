"""End-to-end API, training, real-time prediction, Boltz-2, and benchmark tests."""

from __future__ import annotations

import io
import zipfile

# Synthetic diverse organic molecules used purely as test fixtures
SYNTHETIC_MOLECULES = [
    ("Mol-01", "c1ccccc1C(=O)O", 5000.0),
    ("Mol-02", "c1ccc(cc1)C(=O)OC", 3200.0),
    ("Mol-03", "c1ccc(cc1)C(=O)OCC", 2100.0),
    ("Mol-04", "c1ccc(cc1)C=CC=O", 18000.0),
    ("Mol-05", "CCOC(=O)C=Cc1ccccc1", 12000.0),
    ("Mol-06", "CC(=O)Oc1ccccc1C(=O)O", 9500.0),
    ("Mol-07", "CC(C)Cc1ccc(cc1)C(C)C(=O)O", 4100.0),
    ("Mol-08", "COc1ccc2cc(ccc2c1)C(C)C(=O)O", 850.0),
    ("Mol-09", "CC(=O)Nc1ccc(O)cc1", 25000.0),
    ("Mol-10", "CN1C=NC2=C1C(=O)N(C(=O)N2C)C", 40000.0),
    ("Mol-11", "CCCCCCCC(=O)O", 1500.0),
    ("Mol-12", "CCCCCCCCCC(=O)O", 620.0),
    ("Mol-13", "CCCCCCCCCCCC(=O)O", 340.0),
    ("Mol-14", "CCCCCCCCCCCCCC(=O)O", 210.0),
    ("Mol-15", "CCCCCCCCCCCCCCCC(=O)O", 150.0),
    ("Mol-16", "CCCCOC(=O)c1ccccc1", 1100.0),
    ("Mol-17", "CCCCCOC(=O)c1ccccc1", 900.0),
    ("Mol-18", "CCCCCCOC(=O)c1ccccc1", 650.0),
    ("Mol-19", "Cc1ccc(cc1)C(=O)NCCC", 2800.0),
    ("Mol-20", "Clc1ccc(cc1)C(=O)NCCCC", 740.0),
    ("Mol-21", "Fc1ccc(cc1)C(=O)NCCCCC", 510.0),
    ("Mol-22", "Brc1ccc(cc1)C(=O)NCCCCCC", 390.0),
    ("Mol-23", "COc1ccc(cc1)C=CC(=O)O", 7200.0),
    ("Mol-24", "O=C(O)c1ccncc1", 31000.0),
    ("Mol-25", "O=C(OCC)c1ccncc1", 14000.0),
]


def test_full_platform_workflow(client):
    # 1. Health check & security headers
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.headers["X-Content-Type-Options"] == "nosniff"
    assert health.headers["X-Frame-Options"] == "DENY"

    # 2. Starts completely empty (zero hardcoded data)
    assert client.get("/api/targets").json() == []

    # 3. Create a target dynamically
    t_resp = client.post(
        "/api/targets",
        json={
            "name": "Test Lipase Target",
            "organism": "Homo sapiens",
            "uniprot_id": "P16233",
            "chembl_target_id": "CHEMBL1812",
            "protein_sequence": "MKTLLLTLVVVTIVCLDLGYTKEVCYERLGCFSDDSPWSGITERPLHILPWSPKDVNTRFLLYTNENPNNFQEVAADSSSISGSNFKTNRKTRFIIHGFIDKGEENWLANVCKNLFKVESVNCICVDWKGGSRTGYTQASQNIRIVGAEVAYFVEFLQSAFGYSPSNVHVIGHSLGAHAAGEAGRRTNGTIGRITGLDPAEPCFQGTPELVRLDPSDAKFVDVIHTDGAPIVPNLGFGMSQVVGHLDFFPNGGVEMPGCKKNILSQIVDIDGIWEGTRDFAACNHLRSYKYYTDSIVNPDGFAGFPCASYNVFTANKCFPCPSGGCPQMGHYADRYPGKTNDVGQKFYLDTGDASNFARWRYKVSVTLSGKKVTGHILVSLFGNKGNSKQYEIFKGTLKPDSTHSNEFDSDVDVGDLQMVKFIWYNNVINPTLPRVGASKIIVETNVGKQFNFCSPETVREEVLLTLTPC",
            "auto_retrain_threshold": 0,
        },
    )
    assert t_resp.status_code == 201
    target_id = t_resp.json()["id"]

    # 4. Ingest labeled molecules via CSV import
    csv_lines = ["compound_name,smiles,ic50_nm,source"]
    for name, smi, ic50 in SYNTHETIC_MOLECULES:
        csv_lines.append(f"{name},{smi},{ic50},wet_lab")
    csv_bytes = "\n".join(csv_lines).encode("utf-8")

    imp = client.post(
        f"/api/targets/{target_id}/measurements/import-csv",
        files={"file": ("training.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert imp.status_code == 200
    assert imp.json()["inserted"] == len(SYNTHETIC_MOLECULES)

    # 5. Register a held-out benchmark compound with AutoDock score & wet-lab IC50
    bench = client.post(
        f"/api/targets/{target_id}/measurements",
        json={
            "compound_name": "Benchmark Candidate A",
            "smiles": "CCCCCCCOC(=O)c1ccccc1",
            "source": "wet_lab",
            "is_benchmark_compound": True,
            "include_in_training": False,
            "ic50_nm": 450.0,
            "autodock_affinity_kcal": -7.8,
        },
    )
    assert bench.status_code == 201

    # 6. Train QSAR models synchronously via service (bypassing thread timing flakiness in unit test)
    from app.database import SessionLocal
    from app.services.ml_pipeline import train_qsar_models_for_target

    db = SessionLocal()
    try:
        run = train_qsar_models_for_target(
            db,
            target_id,
            tune_hyperparameters=False,
            exclude_benchmark_from_training=True,
            auto_promote=True,
        )
        assert run.is_active is True
        assert run.n_total_molecules == len(SYNTHETIC_MOLECULES)
        assert set(run.leaderboard.keys()) == {
            "RandomForest",
            "ExtraTrees",
            "XGBoost",
            "LightGBM",
            "TanimotoSVR",
            "TanimotoGPR",
            "StackingEnsemble",
        }
        assert "conformal_calibration" in run.best_params
    finally:
        db.close()

    # 7. Real-time prediction on a new molecule
    pred = client.post(
        f"/api/targets/{target_id}/predict",
        json={"smiles": "CCCCCCCOC(=O)c1ccccc1", "compound_name": "Benchmark Candidate A"},
    )
    assert pred.status_code == 200
    pred_data = pred.json()
    assert pred_data["predicted_pic50"] > 0
    assert pred_data["predicted_ic50_nm"] > 0
    assert 0.0 <= pred_data["max_tanimoto_similarity"] <= 1.0
    assert "<svg" in pred_data["structure_svg"]

    # 8. Export Boltz-2 Colab ZIP pack
    bundle = client.get(f"/api/targets/{target_id}/boltz/colab-bundle?benchmark_only=true")
    assert bundle.status_code == 200
    with zipfile.ZipFile(io.BytesIO(bundle.content), "r") as zf:
        names = set(zf.namelist())
        assert "run_boltz2_colab.ipynb" in names
        assert "boltz_manifest.json" in names
        assert any(n.startswith("boltz_inputs/") and n.endswith(".yaml") for n in names)

    # 9. Upload Boltz-2 affinity JSON output
    boltz_up = client.post(
        f"/api/targets/{target_id}/boltz/upload-json",
        data={
            "smiles": "CCCCCCCOC(=O)c1ccccc1",
            "compound_name": "Benchmark Candidate A",
        },
        files={
            "file": (
                "affinity_benchmark_candidate_a.json",
                io.BytesIO(b'{"affinity_pred_value": -0.35, "affinity_probability_binary": 0.87}'),
                "application/json",
            )
        },
    )
    assert boltz_up.status_code == 201
    assert boltz_up.json()["predicted_pic50"] == 6.35

    # 10. Unified Benchmark endpoint combines Wet-lab, QSAR, Boltz-2, and AutoDock
    bm = client.get(f"/api/targets/{target_id}/benchmark?benchmark_only=true")
    assert bm.status_code == 200
    bm_data = bm.json()
    assert len(bm_data["rows"]) == 1
    row = bm_data["rows"][0]
    assert row["wet_lab_ic50_nm"] == 450.0
    assert row["autodock_affinity_kcal"] == -7.8
    assert row["qsar_pic50"] is not None
    assert row["boltz_pic50"] == 6.35
    assert bm_data["qsar_mae_vs_wet_lab"] is not None
    assert bm_data["boltz_mae_vs_wet_lab"] is not None
