"""In-silico IC50 recovery service (QSAR + 95% CI + AutoDock Gibbs + Boltz-2 fusion + Hill curves).

Designed for experimental scenarios where wet-lab IC50 could not be measured (e.g., degraded or
inactive enzyme batch, inconclusive spectrophotometric readout, or pre-assay screening).
"""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np

from app.models import ModelRun
from app.services.boltz import convert_boltz_affinity
from app.services.chemistry import (
    canonicalize_smiles,
    classify_potency,
    compute_applicability_domain,
    featurize_smiles,
    pic50_to_ic50_nm,
    render_molecule_svg,
)
from app.services.ml_pipeline import load_model_bundle

# Gas constant in kcal / (mol * K) and standard assay temperature (298.15 K = 25 C)
GAS_CONSTANT_KCAL = 0.00198720425864083
STANDARD_TEMP_K = 298.15
RT_LN10_KCAL = GAS_CONSTANT_KCAL * STANDARD_TEMP_K * math.log(10.0)  # ~1.36426 kcal/mol


def autodock_kcal_to_pic50(delta_g_kcal: float, *, temp_k: float = STANDARD_TEMP_K) -> float:
    """Convert AutoDock / Vina binding free energy (kcal/mol) to thermodynamic pKi / pIC50.

    Uses Gibbs relation: deltaG = R * T * ln(Ki) => pKi = -deltaG / (R * T * ln(10)).
    Under Cheng-Prusoff conditions ([S] << Km), IC50 ~= Ki.
    """
    if not math.isfinite(delta_g_kcal):
        raise ValueError("AutoDock binding energy must be finite.")
    rt_ln10 = GAS_CONSTANT_KCAL * temp_k * math.log(10.0)
    return float(-delta_g_kcal / rt_ln10)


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
    """Simulate a 4-parameter Hill-Langmuir inhibition curve (% inhibition vs concentration in nM).

    Higher pIC50 shifts the curve left (more potent, lower IC50).
    For CI shading at any concentration C:
      - Upper inhibition bound corresponds to pic50_high (stronger inhibition / lower IC50).
      - Lower inhibition bound corresponds to pic50_low (weaker inhibition / higher IC50).
    """
    ic50_nm = pic50_to_ic50_nm(pic50)
    ic50_strong_nm = pic50_to_ic50_nm(pic50_high)  # smaller IC50 -> higher % inhibition
    ic50_weak_nm = pic50_to_ic50_nm(pic50_low)     # larger IC50 -> lower % inhibition

    grid = np.linspace(log10_min_nm, log10_max_nm, n_points)
    points: list[dict[str, float]] = []
    for log_c in grid:
        conc = float(10.0 ** float(log_c))

        def _hill(ic50_val: float) -> float:
            ratio = ic50_val / max(conc, 1e-12)
            # Clamp exponent safely to avoid overflow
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


def _estimate_qsar_uncertainty(
    bundle: dict[str, Any],
    active_run: ModelRun,
    X_row: np.ndarray,
    max_tanimoto: float,
) -> tuple[float, float]:
    """Return (qsar_pic50, calibrated_std) using tree variance, cross-model SD, and scaffold RMSE."""
    primary_model = bundle["primary_model"]
    ensemble_models: dict[str, Any] = bundle.get("ensemble_models") or {}

    pred_pic50 = float(primary_model.predict(X_row)[0])

    # 1. Cross-family disagreement (RF vs XGBoost vs LightGBM)
    ens_std = 0.0
    if len(ensemble_models) >= 2:
        ens_preds = [float(m.predict(X_row)[0]) for m in ensemble_models.values()]
        ens_std = float(np.std(ens_preds))

    # 2. Internal RandomForest tree spread when available
    tree_std = 0.0
    rf_model = ensemble_models.get("RandomForest") or (
        primary_model if hasattr(primary_model, "estimators_") else None
    )
    if rf_model is not None and hasattr(rf_model, "estimators_"):
        tree_preds = [float(est.predict(X_row)[0]) for est in rf_model.estimators_]
        tree_std = float(np.std(tree_preds))

    # 3. Domain-aware calibration floor tied to observed Murcko scaffold RMSE
    # Extrapolated compounds (low Tanimoto) receive wider honest uncertainty bands
    domain_multiplier = 0.55 if max_tanimoto >= 0.55 else (0.80 if max_tanimoto >= 0.30 else 1.15)
    rmse_floor = float(active_run.scaffold_rmse) * domain_multiplier

    calibrated_std = max(rmse_floor, ens_std, tree_std * 0.65, 0.18)
    return pred_pic50, float(calibrated_std)


def _compute_modality_weights(
    *,
    max_tanimoto: float,
    has_autodock: bool,
    has_boltz: bool,
) -> dict[str, float]:
    """Applicability-domain-aware fusion weights across QSAR ML, AutoDock Vina, and Boltz-2."""
    # Base QSAR reliability weight adapts to structural proximity to training corpus
    if max_tanimoto >= 0.55:
        w_qsar = 0.70
    elif max_tanimoto >= 0.30:
        w_qsar = 0.55
    else:
        w_qsar = 0.35

    raw: dict[str, float] = {"QSAR ML": w_qsar}
    if has_autodock:
        raw["AutoDock Vina (Thermodynamic)"] = 0.35 if max_tanimoto >= 0.30 else 0.50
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
) -> dict[str, Any]:
    """Recover IC50 & 95% confidence interval without requiring wet-lab IC50."""
    canon = canonicalize_smiles(smiles)
    features, fp, desc = featurize_smiles(canon)
    X_row = features.reshape(1, -1)

    bundle = load_model_bundle(active_run.artifact_path)
    max_sim, nearest_smi, in_domain, domain_status = compute_applicability_domain(
        fp,
        bundle.get("train_fps", []),
        bundle.get("train_smiles", []),
    )

    qsar_pic50, qsar_std = _estimate_qsar_uncertainty(bundle, active_run, X_row, max_sim)
    qsar_ic50_nm = pic50_to_ic50_nm(qsar_pic50)

    weights = _compute_modality_weights(
        max_tanimoto=max_sim,
        has_autodock=autodock_affinity_kcal is not None,
        has_boltz=boltz_affinity_pred_value is not None,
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

    dock_pic50: Optional[float] = None
    if autodock_affinity_kcal is not None:
        dock_pic50 = autodock_kcal_to_pic50(autodock_affinity_kcal)
        dock_ic50_nm = pic50_to_ic50_nm(dock_pic50)
        w_dock = weights["AutoDock Vina (Thermodynamic)"]
        weighted_sum += dock_pic50 * w_dock
        modality_pic50s.append(dock_pic50)
        modalities.append(
            {
                "method": "AutoDock Vina (Thermodynamic)",
                "pic50": round(dock_pic50, 4),
                "ic50_nm": round(dock_ic50_nm, 3),
                "ic50_um": round(dock_ic50_nm / 1000.0, 5),
                "weight": w_dock,
                "note": f"ΔG = {autodock_affinity_kcal:.2f} kcal/mol -> pKi = -ΔG / 1.364 (298 K, Cheng-Prusoff)",
            }
        )

    boltz_pic50: Optional[float] = None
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
    # Combine QSAR uncertainty with inter-modality spread when multiple methods are fused
    inter_modality_std = float(np.std(modality_pic50s)) if len(modality_pic50s) >= 2 else 0.0
    combined_std = max(qsar_std * (0.85 if len(modality_pic50s) >= 2 else 1.0), inter_modality_std)
    half_width = 1.96 * combined_std

    pic50_ci_low = consensus_pic50 - half_width
    pic50_ci_high = consensus_pic50 + half_width

    consensus_ic50_nm = pic50_to_ic50_nm(consensus_pic50)
    # Remember: higher pIC50 = smaller IC50 (stronger inhibition)
    ic50_nm_ci_low = pic50_to_ic50_nm(pic50_ci_high)
    ic50_nm_ci_high = pic50_to_ic50_nm(pic50_ci_low)

    curve = simulate_hill_curve(
        consensus_pic50,
        pic50_ci_low,
        pic50_ci_high,
        hill_slope=hill_slope,
    )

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
    }


def estimate_ic50_panel(
    active_run: ModelRun,
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    """Recover IC50 for a panel of compounds and compute relative potency vs. Gold Standard."""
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
        )
        for item in items
    ]

    ref = next((r for r in results if r["is_reference"]), None)
    if ref is not None and ref["consensus_ic50_nm"] > 0:
        ref_ic50 = ref["consensus_ic50_nm"]
        for r in results:
            # Fold ratio: IC50_compound / IC50_reference (1.0 = equal; >1 = weaker; <1 = more potent)
            r["relative_potency_vs_reference"] = round(r["consensus_ic50_nm"] / ref_ic50, 3)

    return {
        "model_version": active_run.version_tag,
        "model_algorithm": active_run.best_algorithm,
        "reference_compound": ref["compound_name"] if ref else None,
        "results": results,
    }
