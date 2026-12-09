"""QSAR ML training, hyperparameter tuning, Murcko scaffold splitting, and real-time inference."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import KFold, RandomizedSearchCV, train_test_split
from sqlalchemy.orm import Session
from xgboost import XGBRegressor

from app.config import get_settings
from app.models import Measurement, ModelRun
from app.services.chemistry import (
    canonicalize_smiles,
    classify_potency,
    compute_applicability_domain,
    featurize_smiles,
    featurize_smiles_batch,
    murcko_scaffold_smiles,
    pic50_to_ic50_nm,
    render_molecule_svg,
)

MIN_MOLECULES_TO_TRAIN = 15

# In-process LRU-like cache for active loaded models so real-time inference stays < 20ms
_MODEL_CACHE: dict[str, dict[str, Any]] = {}


class InsufficientDataError(ValueError):
    """Raised when a target lacks enough labeled IC50 records to train QSAR models."""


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

    # Sort largest scaffolds first (classic DeepChem deterministic scaffold split)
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

    # Edge case: if all molecules share 1 giant scaffold, fall back cleanly to random split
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
    """Model families and CPU-friendly hyperparameter search grids."""
    return {
        "RandomForest": (
            RandomForestRegressor(random_state=42, n_jobs=-1),
            {
                "n_estimators": [150, 250, 400],
                "max_depth": [None, 12, 20, 30],
                "min_samples_split": [2, 5, 8],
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
                "max_depth": [4, 6, 8],
                "learning_rate": [0.03, 0.06, 0.1],
                "subsample": [0.7, 0.85, 1.0],
                "colsample_bytree": [0.4, 0.6, 0.8],
                "reg_lambda": [1.0, 3.0, 10.0],
            },
        ),
        "LightGBM": (
            LGBMRegressor(
                random_state=42,
                n_jobs=-1,
                verbosity=-1,
            ),
            {
                "n_estimators": [150, 250, 400],
                "num_leaves": [15, 31, 63],
                "learning_rate": [0.03, 0.06, 0.1],
                "subsample": [0.75, 0.9, 1.0],
                "colsample_bytree": [0.4, 0.6, 0.8],
                "min_child_samples": [5, 10, 20],
            },
        ),
    }


def _fit_and_tune_model(
    name: str,
    estimator: Any,
    param_grid: dict[str, list[Any]],
    X_train: np.ndarray,
    y_train: np.ndarray,
    *,
    tune: bool,
    n_iter: int,
) -> tuple[Any, dict[str, Any]]:
    if not tune or len(y_train) < 24:
        model = estimator.fit(X_train, y_train)
        return model, {}

    n_splits = 3 if len(y_train) >= 30 else 2
    cv = KFold(n_splits=n_splits, shuffle=True, random_state=42)
    search = RandomizedSearchCV(
        estimator=estimator,
        param_distributions=param_grid,
        n_iter=min(n_iter, 16),
        scoring="neg_root_mean_squared_error",
        cv=cv,
        random_state=42,
        n_jobs=1,  # estimators themselves use n_jobs=-1
        refit=True,
    )
    search.fit(X_train, y_train)
    best_params = {k: (v.item() if isinstance(v, np.generic) else v) for k, v in search.best_params_.items()}
    return search.best_estimator_, best_params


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
    # If researcher wet-lab measurements exist for a molecule, prioritize them over ChEMBL replicates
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
    """Train, tune, evaluate (Random + Murcko Scaffold), persist, and optionally promote a ModelRun."""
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
        progress_cb(f"Extracting RDKit ECFP4 fingerprints + descriptors for {len(smiles_list)} molecules...")
    X, fps = featurize_smiles_batch(smiles_list)

    # Splits
    idx_all = np.arange(len(smiles_list))
    rand_train, rand_test = train_test_split(idx_all, test_size=0.2, random_state=42)
    scaf_train, scaf_test = murcko_scaffold_split_indices(smiles_list, test_size=0.2, seed=42)

    specs = _candidate_specs()
    leaderboard: dict[str, dict[str, Any]] = {}
    tuned_params_by_algo: dict[str, dict[str, Any]] = {}

    for algo_name, (base_estimator, grid) in specs.items():
        if progress_cb:
            mode = "Tuning" if tune_hyperparameters else "Training"
            progress_cb(f"{mode} {algo_name} on Murcko scaffold & random splits...")

        # 1. Tune & evaluate on Murcko Scaffold split (primary generalization metric)
        est_scaf = base_estimator.__class__(**base_estimator.get_params())
        scaf_model, best_params = _fit_and_tune_model(
            algo_name,
            est_scaf,
            grid,
            X[scaf_train],
            y[scaf_train],
            tune=tune_hyperparameters,
            n_iter=n_iter_search,
        )
        scaf_pred = scaf_model.predict(X[scaf_test])
        scaf_metrics = _evaluate_predictions(y[scaf_test], scaf_pred)

        # 2. Evaluate same hyperparameters on Random split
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

    # Winner by lowest Murcko Scaffold RMSE
    best_algo = min(leaderboard.keys(), key=lambda k: leaderboard[k]["scaffold"]["rmse"])
    best_entry = leaderboard[best_algo]

    if progress_cb:
        progress_cb(f"Refitting champion ({best_algo}) + uncertainty ensemble on all {len(smiles_list)} molecules...")

    full_models: dict[str, Any] = {}
    for algo_name, (base_estimator, _) in specs.items():
        params = {**base_estimator.get_params(), **tuned_params_by_algo[algo_name]}
        model = base_estimator.__class__(**params)
        model.fit(X, y)
        full_models[algo_name] = model

    # Version tag & persistence
    existing_count = db.query(ModelRun).filter(ModelRun.target_id == target_id).count()
    timestamp_short = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    version_tag = f"v{existing_count + 1}-{timestamp_short}"

    artifact_dir = get_settings().models_dir
    artifact_path = artifact_dir / f"target_{target_id}_{version_tag}.joblib"

    bundle = {
        "version_tag": version_tag,
        "target_id": target_id,
        "best_algorithm": best_algo,
        "primary_model": full_models[best_algo],
        "ensemble_models": full_models,
        "train_smiles": smiles_list,
        "train_fps": fps,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    joblib.dump(bundle, artifact_path, compress=3)

    # Champion / Challenger decision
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
        best_params=tuned_params_by_algo[best_algo],
        artifact_path=str(artifact_path),
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    # Clear cache for this target so next prediction loads the new active artifact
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
    features, fp, desc = featurize_smiles(canon)
    X_row = features.reshape(1, -1)

    bundle = load_model_bundle(active_run.artifact_path)
    primary_model = bundle["primary_model"]
    ensemble_models: dict[str, Any] = bundle.get("ensemble_models") or {}

    pred_pic50 = float(primary_model.predict(X_row)[0])

    # Cross-model disagreement standard deviation across RF / XGBoost / LightGBM
    uncertainty_std: Optional[float] = None
    if len(ensemble_models) >= 2:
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
