"""Thread-safe background job runner for ChEMBL bioactivity sync and QSAR model retraining."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import BackgroundJob, Measurement, ModelRun, Target
from app.services.chemistry import InvalidSmilesError, canonicalize_smiles, ic50_nm_to_pic50
from app.services.external_apis import fetch_chembl_ic50_activities
from app.services.ml_pipeline import train_qsar_models_for_target

_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="molbench-job")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _update_job(
    job_id: int,
    *,
    status: Optional[str] = None,
    progress_message: Optional[str] = None,
    result_summary: Optional[dict] = None,
    error_message: Optional[str] = None,
    started: bool = False,
    finished: bool = False,
) -> None:
    db = SessionLocal()
    try:
        job = db.get(BackgroundJob, job_id)
        if not job:
            return
        if status is not None:
            job.status = status
        if progress_message is not None:
            job.progress_message = progress_message[:300]
        if result_summary is not None:
            job.result_summary = result_summary
        if error_message is not None:
            job.error_message = error_message[:2000]
        if started:
            job.started_at = _utcnow()
        if finished:
            job.finished_at = _utcnow()
        db.commit()
    finally:
        db.close()


def _run_chembl_sync_worker(job_id: int, target_id: int, max_records: int) -> None:
    _update_job(job_id, status="running", progress_message="Connecting to ChEMBL REST API...", started=True)
    db = SessionLocal()
    try:
        target = db.get(Target, target_id)
        if not target or not target.chembl_target_id:
            raise ValueError("Target does not have a valid ChEMBL Target ID configured.")

        activities = fetch_chembl_ic50_activities(
            target.chembl_target_id,
            max_records=max_records,
            progress_cb=lambda msg: _update_job(job_id, progress_message=msg),
        )

        _update_job(job_id, progress_message=f"Validating {len(activities)} ChEMBL records with RDKit...")

        # Replace previous ChEMBL snapshot for this target while keeping all researcher lab/candidate records intact
        db.query(Measurement).filter(
            Measurement.target_id == target_id,
            Measurement.source == "chembl",
        ).delete(synchronize_session=False)

        inserted = 0
        invalid = 0
        batch: list[Measurement] = []
        for rec in activities:
            try:
                canon = canonicalize_smiles(rec["smiles"])
                pic50 = ic50_nm_to_pic50(rec["ic50_nm"])
            except (InvalidSmilesError, ValueError):
                invalid += 1
                continue

            batch.append(
                Measurement(
                    target_id=target_id,
                    compound_name=rec.get("compound_name"),
                    smiles=rec["smiles"],
                    canonical_smiles=canon,
                    chembl_molecule_id=rec.get("chembl_molecule_id"),
                    source="chembl",
                    is_benchmark_compound=False,
                    include_in_training=True,
                    ic50_nm=float(rec["ic50_nm"]),
                    pic50=round(pic50, 4),
                    submitted_by="ChEMBL Sync",
                )
            )
            inserted += 1

        if batch:
            db.bulk_save_objects(batch)

        target.last_chembl_sync_at = _utcnow()
        db.commit()

        unique_smiles = len({m.canonical_smiles for m in batch})
        _update_job(
            job_id,
            status="completed",
            progress_message=f"Synced {inserted} ChEMBL IC50 records ({unique_smiles} unique molecules).",
            result_summary={
                "fetched_raw": len(activities),
                "inserted_records": inserted,
                "unique_molecules": unique_smiles,
                "skipped_invalid": invalid,
            },
            finished=True,
        )
    except Exception as exc:
        db.rollback()
        _update_job(
            job_id,
            status="failed",
            progress_message="ChEMBL sync failed.",
            error_message=str(exc),
            finished=True,
        )
    finally:
        db.close()


def _run_training_worker(
    job_id: int,
    target_id: int,
    tune_hyperparameters: bool,
    n_iter_search: int,
    exclude_benchmark_from_training: bool,
    auto_promote: bool,
) -> None:
    _update_job(job_id, status="running", progress_message="Initializing QSAR training pipeline...", started=True)
    db = SessionLocal()
    try:
        run = train_qsar_models_for_target(
            db,
            target_id,
            tune_hyperparameters=tune_hyperparameters,
            n_iter_search=n_iter_search,
            exclude_benchmark_from_training=exclude_benchmark_from_training,
            auto_promote=auto_promote,
            progress_cb=lambda msg: _update_job(job_id, progress_message=msg),
        )
        _update_job(
            job_id,
            status="completed",
            progress_message=(
                f"Trained {run.version_tag} ({run.best_algorithm}) — "
                f"Scaffold R²={run.scaffold_r2:.3f}, RMSE={run.scaffold_rmse:.3f}"
            ),
            result_summary={
                "model_run_id": run.id,
                "version_tag": run.version_tag,
                "best_algorithm": run.best_algorithm,
                "is_active": run.is_active,
                "promotion_reason": run.promotion_reason,
                "scaffold_r2": run.scaffold_r2,
                "scaffold_rmse": run.scaffold_rmse,
                "random_r2": run.random_r2,
                "random_rmse": run.random_rmse,
                "n_total_molecules": run.n_total_molecules,
            },
            finished=True,
        )
    except Exception as exc:
        db.rollback()
        _update_job(
            job_id,
            status="failed",
            progress_message="Model training failed.",
            error_message=str(exc),
            finished=True,
        )
    finally:
        db.close()


def enqueue_chembl_sync(db: Session, target_id: int, max_records: int = 3000) -> BackgroundJob:
    """Create a BackgroundJob and dispatch ChEMBL bioactivity sync."""
    job = BackgroundJob(
        target_id=target_id,
        job_type="chembl_sync",
        status="queued",
        progress_message="Queued ChEMBL bioactivity sync...",
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    _EXECUTOR.submit(_run_chembl_sync_worker, job.id, target_id, max_records)
    return job


def enqueue_model_training(
    db: Session,
    target_id: int,
    *,
    tune_hyperparameters: bool = True,
    n_iter_search: int = 12,
    exclude_benchmark_from_training: bool = True,
    auto_promote: bool = True,
    trigger_label: str = "Manual training run",
) -> BackgroundJob:
    """Create a BackgroundJob and dispatch QSAR training & hyperparameter tuning."""
    job = BackgroundJob(
        target_id=target_id,
        job_type="train_model",
        status="queued",
        progress_message=f"Queued ({trigger_label})...",
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    _EXECUTOR.submit(
        _run_training_worker,
        job.id,
        target_id,
        tune_hyperparameters,
        n_iter_search,
        exclude_benchmark_from_training,
        auto_promote,
    )
    return job


def count_new_lab_records_since_last_train(db: Session, target_id: int) -> int:
    """Count training-eligible non-ChEMBL IC50 records created after the latest ModelRun."""
    latest_run = (
        db.query(ModelRun)
        .filter(ModelRun.target_id == target_id)
        .order_by(ModelRun.created_at.desc())
        .first()
    )
    query = db.query(Measurement).filter(
        Measurement.target_id == target_id,
        Measurement.source != "chembl",
        Measurement.include_in_training.is_(True),
        Measurement.is_benchmark_compound.is_(False),
        Measurement.pic50.is_not(None),
    )
    if latest_run is not None:
        query = query.filter(Measurement.created_at > latest_run.created_at)
    return query.count()


def maybe_trigger_auto_retrain(db: Session, target: Target) -> Optional[BackgroundJob]:
    """Automatically enqueue a retraining job when new lab measurements cross target threshold."""
    if target.auto_retrain_threshold <= 0:
        return None

    # Do not stack duplicate training jobs
    active_job = (
        db.query(BackgroundJob)
        .filter(
            BackgroundJob.target_id == target.id,
            BackgroundJob.job_type == "train_model",
            BackgroundJob.status.in_(["queued", "running"]),
        )
        .first()
    )
    if active_job is not None:
        return None

    # Require at least 15 total training-eligible molecules before auto-retraining
    total_labeled = (
        db.query(Measurement)
        .filter(
            Measurement.target_id == target.id,
            Measurement.include_in_training.is_(True),
            Measurement.is_benchmark_compound.is_(False),
            Measurement.pic50.is_not(None),
        )
        .count()
    )
    if total_labeled < 15:
        return None

    new_lab_count = count_new_lab_records_since_last_train(db, target.id)
    if new_lab_count >= target.auto_retrain_threshold:
        return enqueue_model_training(
            db,
            target.id,
            tune_hyperparameters=True,
            n_iter_search=10,
            exclude_benchmark_from_training=True,
            auto_promote=True,
            trigger_label=f"Auto-retrain ({new_lab_count} new lab records)",
        )
    return None
