"""QSAR ML training, Scaffold-Grouped CV tuning, Tanimoto kernels, Stacking & Conformal CI."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.base import clone
from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import GroupKFold, KFold, RandomizedSearchCV, train_test_split
from sqlalchemy.orm import Session
from xgboost import XGBRegressor

from app.config import get_settings
from app.models import Measurement, ModelRun
from app.services.chemistry import (
    FEATURE_SCHEMA_V1,
    FEATURE_SCHEMA_V2,
    canonicalize_smiles,
    classify_potency,
    compute_applicability_domain,
    featurize_smiles,
    featurize_smiles_batch,
    murcko_scaffold_smiles,
    pic50_to_ic50_nm,
    render_molecule_svg,
)
from app.services.kernels import LearnedStackingRegressor, TanimotoGPR, TanimotoSVR

MIN_MOLECULES_TO_TRAIN = 15

_MODEL_CACHE: dict[str, dict[str, Any]] = {}


class InsufficientDataError(ValueError):
    """Raised when a target lacks enough labeled IC50 records to train QSAR models."""


def murcko_scaffold_groups(smiles_list: list[str]) -> np.ndarray:
    """Assign an integer Bemis-Murcko scaffold group ID to each canonical SMILES."""
    scaf_to_id: dict[str, int] = {}
    groups: list[int] = []
    for smi in smiles_list:
        scaf = murcko_scaffold_smiles(smi)
        if scaf not in scaf_to_id:
            scaf_to_id[scaf] = len(scaf_to_id)
        groups.append(scaf_to_id[scaf])
    return np.array(groups, dtype=int)


def murcko_scaffold_split_indices(
    smiles_list: list[str],
    test_size: float = 0.2,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray]:
    """Group molecules by Bemis-Murcko scaffold so test scaffolds never appear in training."""
    scaffold_to_indices: dict[str, list[int]] = defaultdict(list)
    for idx, smi in enumerate(smiles_list):
        scaf = murcko_scaffold_smiles(smi)
        scaffold_to_indices[scaf].append(idx)

    scaffold_groups = sorted(
        scaffold_to_indices.values(),
        key=lambda grp: (len(grp), grp[0]),
        reverse=True,
    )

    n_total = len(smiles_list)
    target_train = int(round(n_total * (1.0 - test_size)))
    train_idx: list[int] = []
    test_idx: list[int] = []

    for group in scaffold_groups:
        if len(train_idx) + len(group) <= target_train:
            train_idx.extend(group)
        else:
            test_idx.extend(group)

    if len(train_idx) < 5 or len(test_idx) < 3:
        indices = np.arange(n_total)
        tr, te = train_test_split(indices, test_size=test_size, random_state=seed)
        return np.array(tr, dtype=int), np.array(te, dtype=int)

    return np.array(train_idx, dtype=int), np.array(test_idx, dtype=int)


def _evaluate_predictions(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "r2": round(float(r2_score(y_true, y_pred)), 4),
        "rmse": round(float(root_mean_squared_error(y_true, y_pred)), 4),
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 4),
    }


def _candidate_specs() -> dict[str, tuple[Any, dict[str, list[Any]]]]:
    """Six diverse cheminformatics regression families and CPU-friendly hyperparameter grids."""
    return {
        "RandomForest": (
            RandomForestRegressor(random_state=42, n_jobs=-1),
            {
                "n_estimators": [200, 350, 500],
                "max_depth": [None, 12, 20, 30],
                "min_samples_split": [2, 4, 8],
                "min_samples_leaf": [1, 2, 4],
                "max_features": ["sqrt", 0.25, 0.45],
            },
        ),
        "ExtraTrees": (
            ExtraTreesRegressor(random_state=42, n_jobs=-1),
            {
                "n_estimators": [200, 350, 500],
                "max_depth": [None, 14, 24],
                "min_samples_split": [2, 4, 8],
                "min_samples_leaf": [1, 2, 4],
                "max_features": ["sqrt", 0.3, 0.5],
            },
        ),
        "XGBoost": (
            XGBRegressor(
                random_state=42,
                n_jobs=-1,
                objective="reg:squarederror",
                tree_method="hist",
                verbosity=0,
            ),
            {
                "n_estimators": [150, 250, 400],
                "max_depth": [3, 5, 7],
                "learning_rate": [0.02, 0.05, 0.08],
                "subsample": [0.7, 0.85, 1.0],
                "colsample_bytree": [0.25, 0.45, 0.7],
                "reg_alpha": [0.0, 0.2, 1.0],
                "reg_lambda": [2.0, 5.0, 15.0],
            },
        ),
        "LightGBM": (
            LGBMRegressor(
                random_state=42,
                n_jobs=-1,
                verbosity=-1,
                force_col_wise=True,
            ),
            {
                "n_estimators": [150, 250, 400],
                "num_leaves": [15, 31, 48],
                "learning_rate": [0.02, 0.05, 0.08],
                "subsample": [0.75, 0.9, 1.0],
                "colsample_bytree": [0.25, 0.45, 0.7],
                "min_child_samples": [5, 10, 18],
                "reg_lambda": [1.0, 5.0, 15.0],
            },
        ),
        "TanimotoSVR": (
            TanimotoSVR(),
            {
                "C": [0.5, 1.5, 3.0, 6.0, 12.0, 25.0],
                "epsilon": [0.02, 0.05, 0.1, 0.2],
                "fp_weight": [0.65, 0.8, 0.9, 1.0],
                "desc_length_scale": [2.0, 3.5, 5.0],
            },
        ),
        "TanimotoGPR": (
            TanimotoGPR(),
            {
                "alpha": [0.03, 0.08, 0.15, 0.3, 0.5, 0.8],
                "signal_variance": [0.5, 1.0, 2.0],
                "fp_weight": [0.65, 0.8, 0.9, 1.0],
                "desc_length_scale": [2.0, 3.5, 5.0],
            },
        ),
    }


def _make_scaffold_cv_splits(groups: np.ndarray, max_splits: int = 5) -> list[tuple[np.ndarray, np.ndarray]]:
    """Build deterministic Bemis-Murcko scaffold-grouped CV splits (falls back to KFold if too few scaffolds)."""
    unique_groups = np.unique(groups)
    n_samples = len(groups)
    n_splits = min(max_splits, len(unique_groups), max(2, n_samples // 6))
    if len(unique_groups) >= 3 and n_splits >= 2:
        gkf = GroupKFold(n_splits=n_splits)
        return list(gkf.split(np.zeros(n_samples), groups=groups))
    kf = KFold(n_splits=min(3, max(2, n_samples // 5)), shuffle=True, random_state=42)
    return list(kf.split(np.zeros(n_samples)))


def _fit_and_tune_model(
    estimator: Any,
    param_grid: dict[str, list[Any]],
    X_train: np.ndarray,
    y_train: np.ndarray,
    groups_train: np.ndarray,
    *,
    tune: bool,
    n_iter: int,
) -> tuple[Any, dict[str, Any]]:
    """Tune hyperparameters strictly using Scaffold-Grouped CV to optimize unseen-scaffold generalization."""
    if not tune or len(y_train) < 20:
        model = clone(estimator).fit(X_train, y_train)
        return model, {}

    cv_splits = _make_scaffold_cv_splits(groups_train, max_splits=4)
    grid_size = 1
    for vals in param_grid.values():
        grid_size *= len(vals)

    search = RandomizedSearchCV(
        estimator=clone(estimator),
        param_distributions=param_grid,
        n_iter=min(n_iter, grid_size, 18),
        scoring="neg_root_mean_squared_error",
        cv=cv_splits,
        random_state=42,
        n_jobs=1,
        refit=True,
    )
    search.fit(X_train, y_train)
    best_params = {
        k: (v.item() if isinstance(v, np.generic) else v)
        for k, v in search.best_params_.items()
    }
    return search.best_estimator_, best_params


def _fit_stacking_on_split(
    base_names: list[str],
    specs: dict[str, tuple[Any, dict[str, list[Any]]]],
    tuned_params: dict[str, dict[str, Any]],
    X_train: np.ndarray,
    y_train: np.ndarray,
    groups_train: np.ndarray,
) -> LearnedStackingRegressor:
    """Fit a leak-free RidgeCV(positive=True) meta-learner on Scaffold-Grouped OOF predictions."""
    cv_splits = _make_scaffold_cv_splits(groups_train, max_splits=5)
    oof_matrix = np.zeros((len(y_train), len(base_names)), dtype=np.float64)

    for col_idx, algo_name in enumerate(base_names):
        base_est = specs[algo_name][0]
        params = {**base_est.get_params(), **tuned_params[algo_name]}
        for tr_idx, va_idx in cv_splits:
            fold_model = base_est.__class__(**params)
            fold_model.fit(X_train[tr_idx], y_train[tr_idx])
            oof_matrix[va_idx, col_idx] = fold_model.predict(X_train[va_idx])

    # Select Ridge(positive=True) alpha strictly via Scaffold-Grouped CV on OOF predictions
    best_alpha = 1.0
    best_rmse = float("inf")
    for alpha_cand in (0.05, 0.2, 1.0, 5.0, 20.0, 100.0):
        fold_preds = np.zeros(len(y_train), dtype=np.float64)
        for tr_idx, va_idx in cv_splits:
            m_cv = Ridge(alpha=alpha_cand, positive=True)
            m_cv.fit(oof_matrix[tr_idx], y_train[tr_idx])
            fold_preds[va_idx] = m_cv.predict(oof_matrix[va_idx])
        rmse = float(root_mean_squared_error(y_train, fold_preds))
        if rmse < best_rmse:
            best_rmse = rmse
            best_alpha = alpha_cand

    meta = Ridge(alpha=best_alpha, positive=True)
    meta.fit(oof_matrix, y_train)
    meta.alpha_ = best_alpha

    fitted_bases: dict[str, Any] = {}
    for algo_name in base_names:
        base_est = specs[algo_name][0]
        params = {**base_est.get_params(), **tuned_params[algo_name]}
        m = base_est.__class__(**params)
        m.fit(X_train, y_train)
        fitted_bases[algo_name] = m

    return LearnedStackingRegressor(base_names=base_names, base_models=fitted_bases, meta_model=meta)


def _calibrate_adaptive_conformal(
    champion_algo: str,
    base_names: list[str],
    specs: dict[str, tuple[Any, dict[str, list[Any]]]],
    tuned_params: dict[str, dict[str, Any]],
    X: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
) -> dict[str, Any]:
    """Compute Scaffold-OOF Locally Adaptive Conformal quantiles scaled by Bayesian TanimotoGPR sigma."""
    cv_splits = _make_scaffold_cv_splits(groups, max_splits=5)
    n = len(y)
    oof_pred = np.zeros(n, dtype=np.float64)
    oof_sigma = np.zeros(n, dtype=np.float64)

    gpr_base = specs["TanimotoGPR"][0]
    gpr_params = {**gpr_base.get_params(), **tuned_params["TanimotoGPR"]}

    for tr_idx, va_idx in cv_splits:
        # 1. Fit Bayesian TanimotoGPR on fold train to obtain honest out-of-fold predictive sigma(x)
        fold_gpr = gpr_base.__class__(**gpr_params)
        fold_gpr.fit(X[tr_idx], y[tr_idx])
        gpr_mean, gpr_std = fold_gpr.predict(X[va_idx], return_std=True)
        oof_sigma[va_idx] = np.maximum(gpr_std, 0.08)

        # 2. Fit Champion on fold train to obtain out-of-fold predictions
        if champion_algo == "TanimotoGPR":
            oof_pred[va_idx] = gpr_mean
        elif champion_algo == "StackingEnsemble":
            fold_stack = _fit_stacking_on_split(
                base_names, specs, tuned_params, X[tr_idx], y[tr_idx], groups[tr_idx]
            )
            oof_pred[va_idx] = fold_stack.predict(X[va_idx])
        else:
            est_cls = specs[champion_algo][0].__class__
            params = {**specs[champion_algo][0].get_params(), **tuned_params[champion_algo]}
            fold_model = est_cls(**params)
            fold_model.fit(X[tr_idx], y[tr_idx])
            oof_pred[va_idx] = fold_model.predict(X[va_idx])

    residuals = np.abs(y - oof_pred)
    norm_scores = residuals / oof_sigma

    def _conformal_quantile(scores: np.ndarray, alpha_err: float) -> float:
        level = min(1.0, math.ceil((len(scores) + 1) * (1.0 - alpha_err)) / len(scores))
        return float(np.quantile(scores, level, method="higher"))

    q95 = _conformal_quantile(norm_scores, 0.05)
    q90 = _conformal_quantile(norm_scores, 0.10)
    emp_cov_95 = float(np.mean(residuals <= q95 * oof_sigma))
    median_half_width = float(np.median(q95 * oof_sigma))

    return {
        "method": "Scaffold-OOF Locally Adaptive Conformal (TanimotoGPR sigma)",
        "q95": round(q95, 4),
        "q90": round(q90, 4),
        "oof_n": int(n),
        "oof_r2": round(float(r2_score(y, oof_pred)), 4),
        "oof_rmse": round(float(root_mean_squared_error(y, oof_pred)), 4),
        "oof_mae": round(float(mean_absolute_error(y, oof_pred)), 4),
        "empirical_95_coverage": round(emp_cov_95, 4),
        "median_95_half_width_pic50": round(median_half_width, 4),
    }


def build_training_dataframe(
    db: Session,
    target_id: int,
    *,
    exclude_benchmark: bool = True,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Aggregate deduplicated canonical molecules with valid pIC50 for training."""
    rows = (
        db.query(Measurement)
        .filter(
            Measurement.target_id == target_id,
            Measurement.include_in_training.is_(True),
            Measurement.pic50.is_not(None),
        )
        .all()
    )

    benchmark_smiles: set[str] = set()
    if exclude_benchmark:
        bench_rows = (
            db.query(Measurement.canonical_smiles)
            .filter(
                Measurement.target_id == target_id,
                Measurement.is_benchmark_compound.is_(True),
            )
            .all()
        )
        benchmark_smiles = {r[0] for r in bench_rows}

    records: list[dict[str, Any]] = []
    excluded_count = 0
    n_chembl = 0
    n_lab = 0

    for m in rows:
        if exclude_benchmark and m.canonical_smiles in benchmark_smiles:
            excluded_count += 1
            continue
        if m.source == "chembl":
            n_chembl += 1
        else:
            n_lab += 1
        records.append(
            {
                "canonical_smiles": m.canonical_smiles,
                "pic50": float(m.pic50),
                "is_lab": m.source != "chembl",
            }
        )

    if not records:
        return pd.DataFrame(columns=["canonical_smiles", "pic50"]), {
            "n_chembl_records": 0,
            "n_lab_records": 0,
            "n_excluded_benchmark": excluded_count,
        }

    df = pd.DataFrame(records)
    grouped_rows = []
    for smi, grp in df.groupby("canonical_smiles", sort=True):
        lab_grp = grp[grp["is_lab"]]
        chosen = lab_grp if len(lab_grp) > 0 else grp
        grouped_rows.append(
            {
                "canonical_smiles": smi,
                "pic50": float(chosen["pic50"].median()),
                "has_lab": len(lab_grp) > 0,
            }
        )

    agg_df = pd.DataFrame(grouped_rows)
    stats = {
        "n_chembl_records": n_chembl,
        "n_lab_records": n_lab,
        "n_excluded_benchmark": excluded_count,
    }
    return agg_df, stats


def train_qsar_models_for_target(
    db: Session,
    target_id: int,
    *,
    tune_hyperparameters: bool = True,
    n_iter_search: int = 12,
    exclude_benchmark_from_training: bool = True,
    auto_promote: bool = True,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> ModelRun:
    """Train, scaffold-CV tune, stack, conformal-calibrate, persist, and optionally promote a ModelRun."""
    if progress_cb:
        progress_cb("Aggregating deduplicated bioactivity dataset...")

    df, stats = build_training_dataframe(
        db,
        target_id,
        exclude_benchmark=exclude_benchmark_from_training,
    )
    if len(df) < MIN_MOLECULES_TO_TRAIN:
        raise InsufficientDataError(
            f"Need at least {MIN_MOLECULES_TO_TRAIN} unique labeled molecules to train (found {len(df)}). "
            "Sync ChEMBL data or add more IC50 measurements first."
        )

    smiles_list = df["canonical_smiles"].tolist()
    y = df["pic50"].to_numpy(dtype=np.float32)

    if progress_cb:
        progress_cb(f"Extracting ECFP4 + MACCS + 12 physicochemical descriptors for {len(smiles_list)} molecules...")
    X, fps = featurize_smiles_batch(smiles_list, schema=FEATURE_SCHEMA_V2)
    all_groups = murcko_scaffold_groups(smiles_list)

    idx_all = np.arange(len(smiles_list))
    rand_train, rand_test = train_test_split(idx_all, test_size=0.2, random_state=42)
    scaf_train, scaf_test = murcko_scaffold_split_indices(smiles_list, test_size=0.2, seed=42)

    specs = _candidate_specs()
    base_names = list(specs.keys())
    leaderboard: dict[str, dict[str, Any]] = {}
    tuned_params_by_algo: dict[str, dict[str, Any]] = {}

    for algo_name, (base_estimator, grid) in specs.items():
        if progress_cb:
            mode = "Scaffold-CV tuning" if tune_hyperparameters else "Training"
            progress_cb(f"{mode} {algo_name} on ECFP4+MACCS+descriptors...")

        scaf_model, best_params = _fit_and_tune_model(
            base_estimator,
            grid,
            X[scaf_train],
            y[scaf_train],
            all_groups[scaf_train],
            tune=tune_hyperparameters,
            n_iter=n_iter_search,
        )
        scaf_pred = scaf_model.predict(X[scaf_test])
        scaf_metrics = _evaluate_predictions(y[scaf_test], scaf_pred)

        est_rand_params = {**base_estimator.get_params(), **best_params}
        rand_model = base_estimator.__class__(**est_rand_params)
        rand_model.fit(X[rand_train], y[rand_train])
        rand_pred = rand_model.predict(X[rand_test])
        rand_metrics = _evaluate_predictions(y[rand_test], rand_pred)

        leaderboard[algo_name] = {
            "scaffold": scaf_metrics,
            "random": rand_metrics,
            "best_params": best_params,
        }
        tuned_params_by_algo[algo_name] = best_params

    # 7th Candidate: Learned Stacking Ensemble (RidgeCV(positive=True) on Scaffold-OOF predictions)
    if progress_cb:
        progress_cb("Training learned StackingEnsemble (RidgeCV on Scaffold-OOF predictions)...")

    scaf_stack = _fit_stacking_on_split(
        base_names, specs, tuned_params_by_algo, X[scaf_train], y[scaf_train], all_groups[scaf_train]
    )
    stack_scaf_metrics = _evaluate_predictions(y[scaf_test], scaf_stack.predict(X[scaf_test]))

    rand_stack = _fit_stacking_on_split(
        base_names, specs, tuned_params_by_algo, X[rand_train], y[rand_train], all_groups[rand_train]
    )
    stack_rand_metrics = _evaluate_predictions(y[rand_test], rand_stack.predict(X[rand_test]))

    stack_weights = {
        name: round(float(w), 4)
        for name, w in zip(base_names, scaf_stack.meta_model.coef_)
    }
    leaderboard["StackingEnsemble"] = {
        "scaffold": stack_scaf_metrics,
        "random": stack_rand_metrics,
        "best_params": {
            "meta_alpha": round(float(scaf_stack.meta_model.alpha_), 4),
            "meta_weights": stack_weights,
        },
    }

    # Winner strictly by lowest Murcko Scaffold RMSE
    best_algo = min(leaderboard.keys(), key=lambda k: leaderboard[k]["scaffold"]["rmse"])
    best_entry = leaderboard[best_algo]

    if progress_cb:
        progress_cb(f"Calibrating Scaffold-OOF Adaptive Conformal 95% intervals for {best_algo}...")
    conformal_cal = _calibrate_adaptive_conformal(
        best_algo, base_names, specs, tuned_params_by_algo, X, y, all_groups
    )

    if progress_cb:
        progress_cb(f"Refitting champion ({best_algo}) + uncertainty ensemble on all {len(smiles_list)} molecules...")

    full_models: dict[str, Any] = {}
    for algo_name in base_names:
        base_estimator = specs[algo_name][0]
        params = {**base_estimator.get_params(), **tuned_params_by_algo[algo_name]}
        model = base_estimator.__class__(**params)
        model.fit(X, y)
        full_models[algo_name] = model

    if best_algo == "StackingEnsemble":
        full_stack = _fit_stacking_on_split(
            base_names, specs, tuned_params_by_algo, X, y, all_groups
        )
        primary_model: Any = full_stack
        final_best_params: dict[str, Any] = {
            "feature_schema": FEATURE_SCHEMA_V2,
            "meta_alpha": round(float(full_stack.meta_model.alpha_), 4),
            "meta_weights": {
                name: round(float(w), 4)
                for name, w in zip(base_names, full_stack.meta_model.coef_)
            },
            "conformal_calibration": conformal_cal,
        }
    else:
        primary_model = full_models[best_algo]
        final_best_params = {
            **tuned_params_by_algo[best_algo],
            "feature_schema": FEATURE_SCHEMA_V2,
            "conformal_calibration": conformal_cal,
        }

    existing_count = db.query(ModelRun).filter(ModelRun.target_id == target_id).count()
    timestamp_short = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    version_tag = f"v{existing_count + 1}-{timestamp_short}"

    artifact_dir = get_settings().models_dir
    artifact_path = artifact_dir / f"target_{target_id}_{version_tag}.joblib"

    bundle = {
        "version_tag": version_tag,
        "target_id": target_id,
        "feature_schema": FEATURE_SCHEMA_V2,
        "best_algorithm": best_algo,
        "primary_model": primary_model,
        "ensemble_models": full_models,
        "gpr_uncertainty_model": full_models["TanimotoGPR"],
        "conformal_calibration": conformal_cal,
        "train_smiles": smiles_list,
        "train_fps": fps,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    joblib.dump(bundle, artifact_path, compress=3)

    current_active = (
        db.query(ModelRun)
        .filter(ModelRun.target_id == target_id, ModelRun.is_active.is_(True))
        .first()
    )

    should_promote = False
    promotion_reason = "Saved as challenger (manual promotion available)"

    if auto_promote:
        if current_active is None:
            should_promote = True
            promotion_reason = "Initial champion model promoted automatically"
        elif best_entry["scaffold"]["rmse"] <= current_active.scaffold_rmse:
            should_promote = True
            promotion_reason = (
                f"Improved Murcko scaffold RMSE ({best_entry['scaffold']['rmse']:.4f} "
                f"<= {current_active.scaffold_rmse:.4f})"
            )
        elif (
            stats["n_lab_records"] > current_active.n_lab_records
            and best_entry["scaffold"]["rmse"] <= current_active.scaffold_rmse + 0.05
        ):
            should_promote = True
            promotion_reason = (
                f"Incorporated {stats['n_lab_records'] - current_active.n_lab_records} new lab record(s) "
                "within RMSE tolerance"
            )
        else:
            promotion_reason = (
                f"Challenger scaffold RMSE ({best_entry['scaffold']['rmse']:.4f}) did not beat "
                f"active champion ({current_active.scaffold_rmse:.4f})"
            )

    if should_promote and current_active is not None:
        current_active.is_active = False

    run = ModelRun(
        target_id=target_id,
        version_tag=version_tag,
        best_algorithm=best_algo,
        is_active=should_promote,
        promotion_reason=promotion_reason,
        n_total_molecules=len(smiles_list),
        n_chembl_records=stats["n_chembl_records"],
        n_lab_records=stats["n_lab_records"],
        n_excluded_benchmark=stats["n_excluded_benchmark"],
        random_r2=best_entry["random"]["r2"],
        random_rmse=best_entry["random"]["rmse"],
        random_mae=best_entry["random"]["mae"],
        scaffold_r2=best_entry["scaffold"]["r2"],
        scaffold_rmse=best_entry["scaffold"]["rmse"],
        scaffold_mae=best_entry["scaffold"]["mae"],
        leaderboard=leaderboard,
        best_params=final_best_params,
        artifact_path=str(artifact_path),
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    _MODEL_CACHE.pop(str(artifact_path), None)
    return run


def load_model_bundle(artifact_path: str) -> dict[str, Any]:
    """Load a persisted model artifact with in-memory caching."""
    resolved = str(Path(artifact_path).resolve())
    if resolved not in _MODEL_CACHE:
        if not Path(resolved).is_file():
            raise FileNotFoundError(f"Model artifact missing at {resolved}")
        _MODEL_CACHE[resolved] = joblib.load(resolved)
    return _MODEL_CACHE[resolved]


def predict_molecule_realtime(
    active_run: ModelRun,
    smiles: str,
    *,
    compound_name: Optional[str] = None,
    include_svg: bool = True,
) -> dict[str, Any]:
    """Run real-time pIC50 prediction, uncertainty, AD, descriptors, and SVG depiction."""
    canon = canonicalize_smiles(smiles)
    bundle = load_model_bundle(active_run.artifact_path)
    schema = bundle.get("feature_schema", FEATURE_SCHEMA_V1)

    features, fp, desc = featurize_smiles(canon, schema=schema)
    X_row = features.reshape(1, -1)

    primary_model = bundle["primary_model"]
    ensemble_models: dict[str, Any] = bundle.get("ensemble_models") or {}

    pred_pic50 = float(primary_model.predict(X_row)[0])

    uncertainty_std: Optional[float] = None
    gpr_model = bundle.get("gpr_uncertainty_model")
    if gpr_model is not None:
        _, gpr_std = gpr_model.predict(X_row, return_std=True)
        uncertainty_std = round(float(gpr_std[0]), 4)
    elif len(ensemble_models) >= 2:
        preds = [float(m.predict(X_row)[0]) for m in ensemble_models.values()]
        uncertainty_std = round(float(np.std(preds)), 4)

    ic50_nm = pic50_to_ic50_nm(pred_pic50)
    ic50_um = ic50_nm / 1000.0

    max_sim, nearest_smi, in_domain, domain_status = compute_applicability_domain(
        fp,
        bundle.get("train_fps", []),
        bundle.get("train_smiles", []),
    )

    svg = render_molecule_svg(canon) if include_svg else ""

    return {
        "compound_name": compound_name,
        "input_smiles": smiles.strip(),
        "canonical_smiles": canon,
        "model_version": active_run.version_tag,
        "model_algorithm": active_run.best_algorithm,
        "predicted_pic50": round(pred_pic50, 4),
        "predicted_ic50_nm": round(ic50_nm, 3),
        "predicted_ic50_um": round(ic50_um, 5),
        "potency_tier": classify_potency(pred_pic50),
        "max_tanimoto_similarity": max_sim,
        "nearest_training_smiles": nearest_smi,
        "in_applicability_domain": in_domain,
        "domain_status": domain_status,
        "uncertainty_std": uncertainty_std,
        "descriptors": desc.to_dict(),
        "structure_svg": svg,
    }
