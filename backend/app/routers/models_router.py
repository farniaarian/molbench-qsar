"""Model training, tuning, version history, Champion/Challenger promotion, and job polling."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import BackgroundJob, ModelRun, Target
from app.schemas import BackgroundJobOut, ModelRunOut, TrainRequest
from app.services.jobs import enqueue_model_training

router = APIRouter(prefix="/api", tags=["Training & Models"])


@router.post("/targets/{target_id}/train", response_model=BackgroundJobOut, status_code=status.HTTP_202_ACCEPTED)
def start_training(
    target_id: int,
    payload: TrainRequest,
    db: Session = Depends(get_db),
) -> BackgroundJobOut:
    """Enqueue QSAR training + hyperparameter tuning across RF, XGBoost, and LightGBM."""
    target = db.get(Target, target_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target not found.")

    running = (
        db.query(BackgroundJob)
        .filter(
            BackgroundJob.target_id == target_id,
            BackgroundJob.job_type == "train_model",
            BackgroundJob.status.in_(["queued", "running"]),
        )
        .first()
    )
    if running:
        raise HTTPException(
            status_code=409,
            detail=f"A training job (#{running.id}) is already running for this target.",
        )

    job = enqueue_model_training(
        db,
        target_id,
        tune_hyperparameters=payload.tune_hyperparameters,
        n_iter_search=payload.n_iter_search,
        exclude_benchmark_from_training=payload.exclude_benchmark_from_training,
        auto_promote=payload.auto_promote,
        trigger_label="User-initiated train & tune",
    )
    return BackgroundJobOut.model_validate(job)


@router.get("/targets/{target_id}/models", response_model=list[ModelRunOut])
def list_model_runs(target_id: int, db: Session = Depends(get_db)) -> list[ModelRunOut]:
    if not db.get(Target, target_id):
        raise HTTPException(status_code=404, detail="Target not found.")
    runs = (
        db.query(ModelRun)
        .filter(ModelRun.target_id == target_id)
        .order_by(ModelRun.created_at.desc(), ModelRun.id.desc())
        .all()
    )
    return [ModelRunOut.model_validate(r) for r in runs]


@router.post("/targets/{target_id}/models/{model_run_id}/promote", response_model=ModelRunOut)
def promote_model_run(
    target_id: int,
    model_run_id: int,
    db: Session = Depends(get_db),
) -> ModelRunOut:
    """Manually promote any historical ModelRun version to become the active Champion."""
    run = (
        db.query(ModelRun)
        .filter(ModelRun.id == model_run_id, ModelRun.target_id == target_id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Model run not found.")

    db.query(ModelRun).filter(
        ModelRun.target_id == target_id,
        ModelRun.is_active.is_(True),
    ).update({ModelRun.is_active: False})

    run.is_active = True
    run.promotion_reason = "Manually promoted by researcher"
    db.commit()
    db.refresh(run)
    return ModelRunOut.model_validate(run)


@router.get("/targets/{target_id}/jobs", response_model=list[BackgroundJobOut])
def list_target_jobs(
    target_id: int,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[BackgroundJobOut]:
    if not db.get(Target, target_id):
        raise HTTPException(status_code=404, detail="Target not found.")
    jobs = (
        db.query(BackgroundJob)
        .filter(BackgroundJob.target_id == target_id)
        .order_by(BackgroundJob.created_at.desc(), BackgroundJob.id.desc())
        .limit(limit)
        .all()
    )
    return [BackgroundJobOut.model_validate(j) for j in jobs]


@router.get("/jobs/{job_id}", response_model=BackgroundJobOut)
def get_job_status(job_id: int, db: Session = Depends(get_db)) -> BackgroundJobOut:
    job = db.get(BackgroundJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return BackgroundJobOut.model_validate(job)
