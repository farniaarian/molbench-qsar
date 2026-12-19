"""In-silico IC50 recovery service with learned Adaptive Conformal 95% CI, docking calibration & Hill curves.

Combines:
1. Trained & scaffold-CV-tuned QSAR Champion model (TanimotoSVR / TanimotoGPR / Stacking / Trees)
2. Locally Adaptive Split-Conformal 95% prediction intervals scaled by Bayesian TanimotoGPR sigma(x)
3. Empirical Ridge pocket calibration for AutoDock Vina (when >=8 docked IC50 pairs exist) with
   Gibbs 298.15 K thermodynamic fallback
4. Boltz-2 co-folding affinity harmonization & Hill-Langmuir dose-response curve simulation
"""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np
from sklearn.linear_model import Ridge
from sqlalchemy.orm import Session

from app.models import AssayProtocol, Measurement, ModelRun
from app.services.assay_simulator import (
    compute_cheng_prusoff_factor,
    recommend_dilution_series_um,
    simulate_spectrophotometer_wells,
)
from app.services.boltz import convert_boltz_affinity
from app.services.chemistry import (
    FEATURE_SCHEMA_V1,
    canonicalize_smiles,
    classify_potency,
    compute_applicability_domain,
    featurize_smiles,
    pic50_to_ic50_nm,
    render_molecule_svg,
)
from app.services.ml_pipeline import load_model_bundle

GAS_CONSTANT_KCAL = 0.00198720425864083
STANDARD_TEMP_K = 298.15
RT_LN10_KCAL = GAS_CONSTANT_KCAL * STANDARD_TEMP_K * math.log(10.0)  # ~1.36426 kcal/mol
MIN_DOCKING_CALIBRATION_PAIRS = 8


def autodock_kcal_to_pic50(delta_g_kcal: float, *, temp_k: float = STANDARD_TEMP_K) -> float:
    """Convert AutoDock / Vina binding free energy (kcal/mol) to thermodynamic pKi / pIC50."""
    if not math.isfinite(delta_g_kcal):
        raise ValueError("AutoDock binding energy must be finite.")
    rt_ln10 = GAS_CONSTANT_KCAL * temp_k * math.log(10.0)
    return float(-delta_g_kcal / rt_ln10)


def fit_docking_pocket_calibration(db: Optional[Session], target_id: int) -> Optional[dict[str, Any]]:
    """Learn an empirical Ridge calibration pIC50 = a + b * deltaG when >=8 docked IC50 pairs exist."""
    if db is None:
        return None
    pairs = (
        db.query(Measurement.autodock_affinity_kcal, Measurement.pic50)
        .filter(
            Measurement.target_id == target_id,
            Measurement.autodock_affinity_kcal.is_not(None),
            Measurement.pic50.is_not(None),
        )
        .all()
    )
    if len(pairs) < MIN_DOCKING_CALIBRATION_PAIRS:
        return None

    x = np.array([[float(p[0])] for p in pairs], dtype=np.float64)
    y = np.array([float(p[1]) for p in pairs], dtype=np.float64)
    if float(np.std(x)) < 1e-6:
        return None

    reg = Ridge(alpha=1.0).fit(x, y)
    slope = float(reg.coef_[0])
    intercept = float(reg.intercept_)
    # Sanity check: physical binding means more negative deltaG -> higher pIC50 (negative slope)
    if slope >= 0:
        return None
    r2 = float(reg.score(x, y))
    return {
        "n_pairs": len(pairs),
        "slope": round(slope, 4),
        "intercept": round(intercept, 4),
        "r2": round(r2, 4),
    }


def simulate_hill_curve(
    pic50: float,
    pic50_low: float,
    pic50_high: float,
    *,
    hill_slope: float = 1.0,
    n_points: int = 41,
    log10_min_nm: float = -1.0,
    log10_max_nm: float = 7.0,
) -> list[dict[str, float]]:
    """Simulate a 4-parameter Hill-Langmuir inhibition curve (% inhibition vs concentration in nM)."""
    ic50_nm = pic50_to_ic50_nm(pic50)
    ic50_strong_nm = pic50_to_ic50_nm(pic50_high)
    ic50_weak_nm = pic50_to_ic50_nm(pic50_low)

    grid = np.linspace(log10_min_nm, log10_max_nm, n_points)
    points: list[dict[str, float]] = []
    for log_c in grid:
        conc = float(10.0 ** float(log_c))

        def _hill(ic50_val: float) -> float:
            ratio = ic50_val / max(conc, 1e-12)
            if ratio <= 0:
                return 100.0
            try:
                val = 100.0 / (1.0 + (ratio ** hill_slope))
            except OverflowError:
                val = 0.0
            return round(float(val), 2)

        points.append(
            {
                "log10_conc_nm": round(float(log_c), 3),
                "conc_nm": round(conc, 4),
                "inhibition_pct": _hill(ic50_nm),
                "ci_low_pct": _hill(ic50_weak_nm),
                "ci_high_pct": _hill(ic50_strong_nm),
            }
        )
    return points


def _estimate_qsar_with_conformal_interval(
    bundle: dict[str, Any],
    active_run: ModelRun,
    X_row: np.ndarray,
    max_tanimoto: float,
) -> tuple[float, float, float, str]:
    """Return (qsar_pic50, sigma_equiv, ci95_half_width, ci_method_label)."""
    primary_model = bundle["primary_model"]
    pred_pic50 = float(primary_model.predict(X_row)[0])

    # Preferred path: learned Scaffold-OOF Locally Adaptive Conformal Prediction via TanimotoGPR sigma(x)
    gpr_model = bundle.get("gpr_uncertainty_model")
    conformal = bundle.get("conformal_calibration")
    if gpr_model is not None and isinstance(conformal, dict) and "q95" in conformal:
        _, gpr_std = gpr_model.predict(X_row, return_std=True)
        local_sigma = max(float(gpr_std[0]), 0.08)
        q95 = float(conformal["q95"])
        half_width = q95 * local_sigma
        cov_pct = round(float(conformal.get("empirical_95_coverage", 0.95)) * 100.0, 1)
        label = (
            f"Learned Adaptive Conformal 95% CI (TanimotoGPR σ={local_sigma:.3f} × q95={q95:.2f}, "
            f"OOF coverage {cov_pct}% on n={conformal.get('oof_n', '?')})"
        )
        return pred_pic50, local_sigma, float(half_width), label

    # Backward-compatible fallback for older v1 model bundles
    ensemble_models: dict[str, Any] = bundle.get("ensemble_models") or {}
    ens_std = float(np.std([float(m.predict(X_row)[0]) for m in ensemble_models.values()])) if len(ensemble_models) >= 2 else 0.0
    domain_mult = 0.55 if max_tanimoto >= 0.55 else (0.80 if max_tanimoto >= 0.30 else 1.15)
    fallback_std = max(float(active_run.scaffold_rmse) * domain_mult, ens_std, 0.18)
    return pred_pic50, fallback_std, 1.96 * fallback_std, "Legacy Ensemble / Scaffold RMSE Heuristic (retrain for Conformal CI)"


def _compute_modality_weights(
    *,
    max_tanimoto: float,
    has_autodock: bool,
    has_boltz: bool,
    dock_is_calibrated: bool,
) -> dict[str, float]:
    """Applicability-domain-aware fusion weights across QSAR ML, AutoDock Vina, and Boltz-2."""
    if max_tanimoto >= 0.55:
        w_qsar = 0.70
    elif max_tanimoto >= 0.30:
        w_qsar = 0.55
    else:
        w_qsar = 0.35

    raw: dict[str, float] = {"QSAR ML": w_qsar}
    if has_autodock:
        base_dock = 0.45 if dock_is_calibrated else 0.30
        raw["AutoDock Vina"] = base_dock if max_tanimoto >= 0.30 else (base_dock + 0.15)
    if has_boltz:
        raw["Boltz-2 Co-Folding"] = 0.65

    total = sum(raw.values())
    return {k: round(v / total, 4) for k, v in raw.items()}


def estimate_single_ic50(
    active_run: ModelRun,
    *,
    smiles: str,
    compound_name: Optional[str] = None,
    autodock_affinity_kcal: Optional[float] = None,
    boltz_affinity_pred_value: Optional[float] = None,
    boltz_probability: Optional[float] = None,
    is_reference: bool = False,
    hill_slope: float = 1.0,
    include_svg: bool = True,
    dock_calibration: Optional[dict[str, Any]] = None,
    assay_protocol: Optional[AssayProtocol] = None,
) -> dict[str, Any]:
    """Recover IC50, learned 95% CI, Hill curve, and virtual spectrophotometer plate readout."""
    canon = canonicalize_smiles(smiles)
    bundle = load_model_bundle(active_run.artifact_path)
    schema = bundle.get("feature_schema", FEATURE_SCHEMA_V1)

    features, fp, desc = featurize_smiles(canon, schema=schema)
    X_row = features.reshape(1, -1)

    max_sim, nearest_smi, in_domain, domain_status = compute_applicability_domain(
        fp,
        bundle.get("train_fps", []),
        bundle.get("train_smiles", []),
    )

    qsar_pic50, qsar_sigma, qsar_half_width, ci_method = _estimate_qsar_with_conformal_interval(
        bundle, active_run, X_row, max_sim
    )
    qsar_ic50_nm = pic50_to_ic50_nm(qsar_pic50)

    weights = _compute_modality_weights(
        max_tanimoto=max_sim,
        has_autodock=autodock_affinity_kcal is not None,
        has_boltz=boltz_affinity_pred_value is not None,
        dock_is_calibrated=dock_calibration is not None,
    )

    modalities: list[dict[str, Any]] = [
        {
            "method": "QSAR ML",
            "pic50": round(qsar_pic50, 4),
            "ic50_nm": round(qsar_ic50_nm, 3),
            "ic50_um": round(qsar_ic50_nm / 1000.0, 5),
            "weight": weights["QSAR ML"],
            "note": f"{active_run.best_algorithm} ({active_run.version_tag}) · Tanimoto {max_sim:.2f} ({domain_status})",
        }
    ]

    weighted_sum = qsar_pic50 * weights["QSAR ML"]
    modality_pic50s = [qsar_pic50]

    temp_k = (assay_protocol.temperature_c + 273.15) if assay_protocol is not None else STANDARD_TEMP_K
    cp_factor = (
        compute_cheng_prusoff_factor(assay_protocol.substrate_conc_um, assay_protocol.km_um)
        if assay_protocol is not None
        else 1.0
    )

    if autodock_affinity_kcal is not None:
        if dock_calibration is not None:
            dock_pic50 = dock_calibration["intercept"] + dock_calibration["slope"] * autodock_affinity_kcal
            dock_note = (
                f"Learned Ridge pocket calibration (n={dock_calibration['n_pairs']}, R²={dock_calibration['r2']:.2f}) "
                f"from ΔG={autodock_affinity_kcal:.2f} kcal/mol"
            )
        else:
            pki = autodock_kcal_to_pic50(autodock_affinity_kcal, temp_k=temp_k)
            cp_shift = math.log10(cp_factor)
            dock_pic50 = pki - cp_shift
            temp_c_val = temp_k - 273.15
            if cp_factor > 1.0001:
                dock_note = (
                    f"Gibbs ({temp_c_val:.1f}°C) + Cheng-Prusoff (1+[S]/Km={cp_factor:.2f}): "
                    f"ΔG={autodock_affinity_kcal:.2f} kcal/mol -> pKi={pki:.2f}, pIC50={dock_pic50:.2f}"
                )
            else:
                dock_note = (
                    f"Thermodynamic Gibbs ({temp_c_val:.1f}°C, ΔG={autodock_affinity_kcal:.2f} kcal/mol -> "
                    f"pKi={pki:.2f}; set [S] & Km in Assay Protocol for Cheng-Prusoff shift)"
                )
        dock_ic50_nm = pic50_to_ic50_nm(dock_pic50)
        w_dock = weights["AutoDock Vina"]
        weighted_sum += dock_pic50 * w_dock
        modality_pic50s.append(dock_pic50)
        modalities.append(
            {
                "method": "AutoDock Vina",
                "pic50": round(dock_pic50, 4),
                "ic50_nm": round(dock_ic50_nm, 3),
                "ic50_um": round(dock_ic50_nm / 1000.0, 5),
                "weight": w_dock,
                "note": dock_note,
            }
        )

    if boltz_affinity_pred_value is not None:
        conv = convert_boltz_affinity(boltz_affinity_pred_value)
        boltz_pic50 = conv["predicted_pic50"]
        w_boltz = weights["Boltz-2 Co-Folding"]
        weighted_sum += boltz_pic50 * w_boltz
        modality_pic50s.append(boltz_pic50)
        prob_txt = f" · P(bind)={boltz_probability:.2f}" if boltz_probability is not None else ""
        modalities.append(
            {
                "method": "Boltz-2 Co-Folding",
                "pic50": round(boltz_pic50, 4),
                "ic50_nm": conv["predicted_ic50_nm"],
                "ic50_um": conv["predicted_ic50_um"],
                "weight": w_boltz,
                "note": f"log10(IC50 µM) = {boltz_affinity_pred_value:.3f}{prob_txt}",
            }
        )

    consensus_pic50 = float(weighted_sum)
    inter_modality_std = float(np.std(modality_pic50s)) if len(modality_pic50s) >= 2 else 0.0
    half_width = max(qsar_half_width, 1.96 * inter_modality_std)
    combined_std = half_width / 1.96

    pic50_ci_low = consensus_pic50 - half_width
    pic50_ci_high = consensus_pic50 + half_width

    consensus_ic50_nm = pic50_to_ic50_nm(consensus_pic50)
    ic50_nm_ci_low = pic50_to_ic50_nm(pic50_ci_high)
    ic50_nm_ci_high = pic50_to_ic50_nm(pic50_ci_low)

    curve = simulate_hill_curve(
        consensus_pic50,
        pic50_ci_low,
        pic50_ci_high,
        hill_slope=hill_slope,
    )

    concs_um = (
        [float(x) for x in assay_protocol.default_concentrations_um]
        if (assay_protocol is not None and assay_protocol.default_concentrations_um)
        else [0.01, 0.1, 1.0, 10.0, 50.0, 100.0, 500.0]
    )
    blank_abs = assay_protocol.blank_absorbance if assay_protocol is not None else 0.05
    ctrl_abs = assay_protocol.control_absorbance if assay_protocol is not None else 0.85

    readout_table = simulate_spectrophotometer_wells(
        consensus_pic50,
        pic50_ci_low,
        pic50_ci_high,
        concentrations_um=concs_um,
        blank_absorbance=blank_abs,
        control_absorbance=ctrl_abs,
        hill_slope=hill_slope,
    )
    rec_dilutions = recommend_dilution_series_um(consensus_ic50_nm)
    svg = render_molecule_svg(canon) if include_svg else ""

    return {
        "compound_name": compound_name,
        "input_smiles": smiles.strip(),
        "canonical_smiles": canon,
        "is_reference": is_reference,
        "model_version": active_run.version_tag,
        "model_algorithm": active_run.best_algorithm,
        "consensus_pic50": round(consensus_pic50, 4),
        "consensus_ic50_nm": round(consensus_ic50_nm, 3),
        "consensus_ic50_um": round(consensus_ic50_nm / 1000.0, 5),
        "pic50_ci_low": round(pic50_ci_low, 4),
        "pic50_ci_high": round(pic50_ci_high, 4),
        "ic50_nm_ci_low": round(ic50_nm_ci_low, 3),
        "ic50_nm_ci_high": round(ic50_nm_ci_high, 3),
        "uncertainty_std": round(combined_std, 4),
        "ci_method": ci_method,
        "potency_tier": classify_potency(consensus_pic50),
        "relative_potency_vs_reference": None,
        "max_tanimoto_similarity": max_sim,
        "nearest_training_smiles": nearest_smi,
        "in_applicability_domain": in_domain,
        "domain_status": domain_status,
        "modalities": modalities,
        "descriptors": desc.to_dict(),
        "structure_svg": svg,
        "dose_response_curve": curve,
        "assay_readout_table": readout_table,
        "recommended_dilution_um": rec_dilutions,
    }


def estimate_ic50_panel(
    active_run: ModelRun,
    items: list[dict[str, Any]],
    *,
    db: Optional[Session] = None,
) -> dict[str, Any]:
    """Recover IC50 for a panel of compounds using target's AssayProtocol if configured."""
    dock_cal = fit_docking_pocket_calibration(db, active_run.target_id)
    proto: Optional[AssayProtocol] = None
    if db is not None:
        proto = db.query(AssayProtocol).filter(AssayProtocol.target_id == active_run.target_id).first()

    results = [
        estimate_single_ic50(
            active_run,
            smiles=item["smiles"],
            compound_name=item.get("compound_name"),
            autodock_affinity_kcal=item.get("autodock_affinity_kcal"),
            boltz_affinity_pred_value=item.get("boltz_affinity_pred_value"),
            boltz_probability=item.get("boltz_probability"),
            is_reference=bool(item.get("is_reference", False)),
            hill_slope=float(item.get("hill_slope", 1.0)),
            include_svg=True,
            dock_calibration=dock_cal,
            assay_protocol=proto,
        )
        for item in items
    ]

    ref = next((r for r in results if r["is_reference"]), None)
    if ref is not None and ref["consensus_ic50_nm"] > 0:
        ref_ic50 = ref["consensus_ic50_nm"]
        for r in results:
            r["relative_potency_vs_reference"] = round(r["consensus_ic50_nm"] / ref_ic50, 3)

    cp_factor = (
        compute_cheng_prusoff_factor(proto.substrate_conc_um, proto.km_um)
        if proto is not None
        else 1.0
    )

    proto_out = None
    if proto is not None:
        from app.routers.assay_router import _serialize_protocol

        proto_out = _serialize_protocol(proto).model_dump()

    return {
        "model_version": active_run.version_tag,
        "model_algorithm": active_run.best_algorithm,
        "reference_compound": ref["compound_name"] if ref else None,
        "assay_protocol": proto_out,
        "cheng_prusoff_factor": round(cp_factor, 4),
        "results": results,
    }
