"""Configurable wet-lab Assay Protocol CRUD and raw spectrophotometer OD QC / Hill fitting API."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AssayProtocol, Target
from app.schemas import (
    AssayProtocolOut,
    AssayProtocolUpsert,
    RawAssayAnalyzeRequest,
    RawAssayAnalyzeResponse,
)
from app.services.assay_simulator import analyze_raw_spectrophotometer_assay, compute_cheng_prusoff_factor
from app.services.chemistry import InvalidSmilesError, canonicalize_smiles

router = APIRouter(prefix="/api/targets/{target_id}", tags=["Assay Environment"])


def _require_target(db: Session, target_id: int) -> Target:
    target = db.get(Target, target_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target not found.")
    return target


def _serialize_protocol(proto: AssayProtocol) -> AssayProtocolOut:
    cp = compute_cheng_prusoff_factor(proto.substrate_conc_um, proto.km_um)
    return AssayProtocolOut(
        id=proto.id,
        target_id=proto.target_id,
        protocol_name=proto.protocol_name,
        substrate_name=proto.substrate_name,
        substrate_smiles=proto.substrate_smiles,
        substrate_conc_um=proto.substrate_conc_um,
        km_um=proto.km_um,
        cheng_prusoff_factor=round(cp, 4),
        readout_type=proto.readout_type,
        wavelength_nm=proto.wavelength_nm,
        chromophore_product=proto.chromophore_product,
        buffer_name=proto.buffer_name,
        buffer_ph=proto.buffer_ph,
        temperature_c=proto.temperature_c,
        incubation_min=proto.incubation_min,
        solvent_cosolvent=proto.solvent_cosolvent,
        gold_standard_name=proto.gold_standard_name,
        gold_standard_smiles=proto.gold_standard_smiles,
        blank_absorbance=proto.blank_absorbance,
        control_absorbance=proto.control_absorbance,
        default_concentrations_um=[float(x) for x in (proto.default_concentrations_um or [])],
        notes=proto.notes,
        updated_at=proto.updated_at,
    )


@router.get("/assay-protocol", response_model=Optional[AssayProtocolOut])
def get_assay_protocol(target_id: int, db: Session = Depends(get_db)) -> Optional[AssayProtocolOut]:
    _require_target(db, target_id)
    proto = db.query(AssayProtocol).filter(AssayProtocol.target_id == target_id).first()
    if not proto:
        return None
    return _serialize_protocol(proto)


@router.put("/assay-protocol", response_model=AssayProtocolOut)
def upsert_assay_protocol(
    target_id: int,
    payload: AssayProtocolUpsert,
    db: Session = Depends(get_db),
) -> AssayProtocolOut:
    """Create or update the wet-lab assay protocol environment for any biological target."""
    _require_target(db, target_id)

    sub_smiles: Optional[str] = None
    if payload.substrate_smiles:
        try:
            sub_smiles = canonicalize_smiles(payload.substrate_smiles)
        except InvalidSmilesError as exc:
            raise HTTPException(status_code=422, detail=f"Invalid substrate SMILES: {exc}") from exc

    gs_smiles: Optional[str] = None
    if payload.gold_standard_smiles:
        try:
            gs_smiles = canonicalize_smiles(payload.gold_standard_smiles)
        except InvalidSmilesError as exc:
            raise HTTPException(status_code=422, detail=f"Invalid Gold Standard SMILES: {exc}") from exc

    concs = sorted({round(float(c), 6) for c in payload.default_concentrations_um if c > 0})
    if not concs:
        concs = [0.01, 0.1, 1.0, 10.0, 50.0, 100.0, 500.0]

    proto = db.query(AssayProtocol).filter(AssayProtocol.target_id == target_id).first()
    if proto is None:
        proto = AssayProtocol(target_id=target_id, protocol_name=payload.protocol_name, substrate_name=payload.substrate_name)
        db.add(proto)

    proto.protocol_name = payload.protocol_name.strip()
    proto.substrate_name = payload.substrate_name.strip()
    proto.substrate_smiles = sub_smiles
    proto.substrate_conc_um = payload.substrate_conc_um
    proto.km_um = payload.km_um
    proto.readout_type = payload.readout_type
    proto.wavelength_nm = payload.wavelength_nm
    proto.chromophore_product = payload.chromophore_product.strip() if payload.chromophore_product else None
    proto.buffer_name = payload.buffer_name.strip() if payload.buffer_name else None
    proto.buffer_ph = payload.buffer_ph
    proto.temperature_c = payload.temperature_c
    proto.incubation_min = payload.incubation_min
    proto.solvent_cosolvent = payload.solvent_cosolvent.strip() if payload.solvent_cosolvent else None
    proto.gold_standard_name = payload.gold_standard_name.strip() if payload.gold_standard_name else None
    proto.gold_standard_smiles = gs_smiles
    proto.blank_absorbance = payload.blank_absorbance
    proto.control_absorbance = payload.control_absorbance
    proto.default_concentrations_um = concs
    proto.notes = payload.notes.strip() if payload.notes else None

    db.commit()
    db.refresh(proto)
    return _serialize_protocol(proto)


@router.delete("/assay-protocol", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_assay_protocol(target_id: int, db: Session = Depends(get_db)) -> Response:
    _require_target(db, target_id)
    proto = db.query(AssayProtocol).filter(AssayProtocol.target_id == target_id).first()
    if proto:
        db.delete(proto)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/assay/analyze-raw", response_model=RawAssayAnalyzeResponse)
def analyze_raw_assay(
    target_id: int,
    payload: RawAssayAnalyzeRequest,
    db: Session = Depends(get_db),
) -> RawAssayAnalyzeResponse:
    """Run enzyme-activity QC on raw spectrophotometer OD readings and attempt Hill IC50 fitting."""
    _require_target(db, target_id)
    proto = db.query(AssayProtocol).filter(AssayProtocol.target_id == target_id).first()
    wavelength = payload.wavelength_nm or (proto.wavelength_nm if proto else None)

    result = analyze_raw_spectrophotometer_assay(
        blank_absorbance=payload.blank_absorbance,
        control_absorbance=payload.control_absorbance,
        points=[p.model_dump() for p in payload.points],
        wavelength_nm=wavelength,
    )
    return RawAssayAnalyzeResponse(**result)
