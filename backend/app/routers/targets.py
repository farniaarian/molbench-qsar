"""Biological Target CRUD, live UniProt/ChEMBL resolution, and ChEMBL bioactivity sync."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import BoltzPrediction, Measurement, ModelRun, Target
from app.schemas import (
    BackgroundJobOut,
    TargetCreate,
    TargetResolveResponse,
    TargetSearchHit,
    TargetSummary,
    TargetUpdate,
)
from app.services.external_apis import (
    ExternalApiError,
    resolve_target_metadata,
    search_uniprot_targets,
)
from app.services.jobs import count_new_lab_records_since_last_train, enqueue_chembl_sync

router = APIRouter(prefix="/api/targets", tags=["Targets"])


def _build_target_summary(db: Session, target: Target) -> TargetSummary:
    total = db.query(Measurement).filter(Measurement.target_id == target.id).count()
    chembl_count = (
        db.query(Measurement)
        .filter(Measurement.target_id == target.id, Measurement.source == "chembl")
        .count()
    )
    lab_count = total - chembl_count
    benchmark_count = (
        db.query(Measurement)
        .filter(Measurement.target_id == target.id, Measurement.is_benchmark_compound.is_(True))
        .count()
    )
    boltz_count = db.query(BoltzPrediction).filter(BoltzPrediction.target_id == target.id).count()

    active_run = (
        db.query(ModelRun)
        .filter(ModelRun.target_id == target.id, ModelRun.is_active.is_(True))
        .first()
    )
    new_lab_since_train = count_new_lab_records_since_last_train(db, target.id)
    seq_len = len(target.protein_sequence) if target.protein_sequence else 0

    return TargetSummary(
        id=target.id,
        name=target.name,
        organism=target.organism,
        uniprot_id=target.uniprot_id,
        chembl_target_id=target.chembl_target_id,
        has_sequence=seq_len > 0,
        sequence_length=seq_len,
        description=target.description,
        auto_retrain_threshold=target.auto_retrain_threshold,
        last_chembl_sync_at=target.last_chembl_sync_at,
        created_at=target.created_at,
        total_measurements=total,
        chembl_count=chembl_count,
        lab_count=lab_count,
        benchmark_count=benchmark_count,
        boltz_count=boltz_count,
        new_lab_records_since_last_train=new_lab_since_train,
        active_model_version=active_run.version_tag if active_run else None,
        active_model_algorithm=active_run.best_algorithm if active_run else None,
        active_model_scaffold_r2=active_run.scaffold_r2 if active_run else None,
        active_model_scaffold_rmse=active_run.scaffold_rmse if active_run else None,
    )


@router.get("/search", response_model=list[TargetSearchHit])
def search_targets(
    q: str = Query(..., min_length=2, max_length=120),
    limit: int = Query(default=8, ge=1, le=15),
) -> list[TargetSearchHit]:
    """Search reviewed protein/enzyme targets in UniProtKB by free-text keyword (e.g., 'tyrosine kinase')."""
    try:
        hits = search_uniprot_targets(q, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExternalApiError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return [TargetSearchHit(**h) for h in hits]


@router.get("/resolve", response_model=TargetResolveResponse)
def resolve_target(
    uniprot_id: Optional[str] = Query(default=None, max_length=32),
    chembl_target_id: Optional[str] = Query(default=None, max_length=32),
) -> TargetResolveResponse:
    """Resolve official target name, organism, ChEMBL ID, and protein sequence from UniProt/ChEMBL."""
    if not uniprot_id and not chembl_target_id:
        raise HTTPException(status_code=400, detail="Provide uniprot_id or chembl_target_id.")
    try:
        data = resolve_target_metadata(uniprot_id=uniprot_id, chembl_target_id=chembl_target_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExternalApiError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return TargetResolveResponse(**data)


@router.get("", response_model=list[TargetSummary])
def list_targets(db: Session = Depends(get_db)) -> list[TargetSummary]:
    targets = db.query(Target).order_by(Target.created_at.desc()).all()
    return [_build_target_summary(db, t) for t in targets]


@router.post("", response_model=TargetSummary, status_code=status.HTTP_201_CREATED)
def create_target(payload: TargetCreate, db: Session = Depends(get_db)) -> TargetSummary:
    target = Target(
        name=payload.name.strip(),
        organism=payload.organism.strip() if payload.organism else None,
        uniprot_id=payload.uniprot_id.upper() if payload.uniprot_id else None,
        chembl_target_id=payload.chembl_target_id.upper() if payload.chembl_target_id else None,
        protein_sequence=payload.protein_sequence,
        description=payload.description,
        auto_retrain_threshold=payload.auto_retrain_threshold,
    )
    db.add(target)
    db.commit()
    db.refresh(target)
    return _build_target_summary(db, target)


@router.get("/{target_id}", response_model=TargetSummary)
def get_target(target_id: int, db: Session = Depends(get_db)) -> TargetSummary:
    target = db.get(Target, target_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target not found.")
    return _build_target_summary(db, target)


@router.patch("/{target_id}", response_model=TargetSummary)
def update_target(target_id: int, payload: TargetUpdate, db: Session = Depends(get_db)) -> TargetSummary:
    target = db.get(Target, target_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target not found.")
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if field in ("uniprot_id", "chembl_target_id") and isinstance(value, str):
            value = value.upper()
        setattr(target, field, value)
    db.commit()
    db.refresh(target)
    return _build_target_summary(db, target)


@router.delete("/{target_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_target(target_id: int, db: Session = Depends(get_db)) -> Response:
    target = db.get(Target, target_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target not found.")
    db.delete(target)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{target_id}/sync-chembl", response_model=BackgroundJobOut, status_code=status.HTTP_202_ACCEPTED)
def sync_chembl(
    target_id: int,
    max_records: int = Query(default=3000, ge=50, le=10000),
    db: Session = Depends(get_db),
) -> BackgroundJobOut:
    """Enqueue an asynchronous job to pull exact IC50 (nM) bioactivities from ChEMBL."""
    target = db.get(Target, target_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target not found.")
    if not target.chembl_target_id:
        raise HTTPException(
            status_code=400,
            detail="Target has no ChEMBL Target ID. Resolve or edit the target to set one first.",
        )
    job = enqueue_chembl_sync(db, target_id, max_records=max_records)
    return BackgroundJobOut.model_validate(job)
