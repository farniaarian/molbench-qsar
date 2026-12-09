"""Real-time QSAR prediction, batch screening, and PubChem structure lookup endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ModelRun, Target
from app.schemas import (
    BatchPredictRequest,
    PredictionOut,
    PredictRequest,
    PubChemLookupResponse,
)
from app.services.chemistry import InvalidSmilesError
from app.services.external_apis import ExternalApiError, lookup_pubchem_compound
from app.services.ml_pipeline import predict_molecule_realtime

router = APIRouter(prefix="/api", tags=["Real-Time Prediction"])


def _get_active_model(db: Session, target_id: int) -> ModelRun:
    target = db.get(Target, target_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target not found.")
    run = (
        db.query(ModelRun)
        .filter(ModelRun.target_id == target_id, ModelRun.is_active.is_(True))
        .first()
    )
    if not run:
        raise HTTPException(
            status_code=409,
            detail="No active QSAR model is trained for this target yet. Sync ChEMBL or add IC50 data and run training first.",
        )
    return run


@router.post("/targets/{target_id}/predict", response_model=PredictionOut)
def predict_single(
    target_id: int,
    payload: PredictRequest,
    db: Session = Depends(get_db),
) -> PredictionOut:
    """Predict pIC50, IC50, applicability domain, Lipinski properties, and 2D SVG in real time."""
    active_run = _get_active_model(db, target_id)
    try:
        result = predict_molecule_realtime(
            active_run,
            payload.smiles,
            compound_name=payload.compound_name,
            include_svg=True,
        )
    except InvalidSmilesError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return PredictionOut(**result)


@router.post("/targets/{target_id}/predict/batch", response_model=list[PredictionOut])
def predict_batch(
    target_id: int,
    payload: BatchPredictRequest,
    db: Session = Depends(get_db),
) -> list[PredictionOut]:
    """Screen up to 100 candidate molecules in one request."""
    active_run = _get_active_model(db, target_id)
    outputs: list[PredictionOut] = []
    for item in payload.compounds:
        try:
            res = predict_molecule_realtime(
                active_run,
                item.smiles,
                compound_name=item.compound_name,
                include_svg=False,
            )
            outputs.append(PredictionOut(**res))
        except InvalidSmilesError as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid SMILES for '{item.compound_name or item.smiles[:30]}': {exc}",
            ) from exc
    return outputs


@router.get("/chemistry/pubchem-lookup", response_model=PubChemLookupResponse)
def pubchem_lookup(
    name: str = Query(..., min_length=2, max_length=150),
) -> PubChemLookupResponse:
    """Resolve a compound's canonical SMILES from PubChem by common or IUPAC name."""
    try:
        data = lookup_pubchem_compound(name)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExternalApiError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return PubChemLookupResponse(**data)
