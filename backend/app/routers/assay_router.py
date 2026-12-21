"""Configurable wet-lab Assay Protocol CRUD, dynamic N×M plate simulator, and raw OD QC / Hill fitting API."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AssayProtocol, ModelRun, Target
from app.schemas import (
    AssayProtocolOut,
    AssayProtocolUpsert,
    DynamicPlateSimulateRequest,
    DynamicPlateSimulateResponse,
    RawAssayAnalyzeRequest,
    RawAssayAnalyzeResponse,
)
from app.services.assay_simulator import (
    analyze_raw_spectrophotometer_assay,
    serialize_assay_protocol,
    simulate_dynamic_microplate,
)
from app.services.chemistry import InvalidSmilesError, canonicalize_smiles
from app.services.ic50_estimator import estimate_single_ic50, fit_docking_pocket_calibration

router = APIRouter(prefix="/api/targets/{target_id}", tags=["Assay Environment"])


def _require_target(db: Session, target_id: int) -> Target:
    target = db.get(Target, target_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target not found.")
    return target


def _require_active_model(db: Session, target_id: int) -> ModelRun:
    active_run = (
        db.query(ModelRun)
        .filter(ModelRun.target_id == target_id, ModelRun.is_active.is_(True))
        .first()
    )
    if active_run is None:
        raise HTTPException(
            status_code=400,
            detail="No active trained QSAR model found for this target. Train a model first in Tab 2.",
        )
    return active_run


@router.get("/assay-protocol", response_model=Optional[AssayProtocolOut])
def get_assay_protocol(target_id: int, db: Session = Depends(get_db)) -> Optional[AssayProtocolOut]:
    _require_target(db, target_id)
    proto = db.query(AssayProtocol).filter(AssayProtocol.target_id == target_id).first()
    if not proto:
        return None
    return serialize_assay_protocol(proto)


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
        proto = AssayProtocol(
            target_id=target_id,
            protocol_name=payload.protocol_name,
            substrate_name=payload.substrate_name,
        )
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
    return serialize_assay_protocol(proto)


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
    """Run enzyme-activity QC (ΔA, S/B, Z'-factor) on single or multi-replicate raw OD readings and fit Hill IC50."""
    _require_target(db, target_id)
    proto = db.query(AssayProtocol).filter(AssayProtocol.target_id == target_id).first()
    wavelength = payload.wavelength_nm or (proto.wavelength_nm if proto else None)

    result = analyze_raw_spectrophotometer_assay(
        blank_absorbance=payload.blank_absorbance,
        control_absorbance=payload.control_absorbance,
        points=[p.model_dump() for p in payload.points],
        wavelength_nm=wavelength,
        blank_replicates=payload.blank_replicates,
        control_replicates=payload.control_replicates,
    )

    # Optionally attach live ML reference prediction when SMILES is supplied
    if payload.smiles:
        active_run = (
            db.query(ModelRun)
            .filter(ModelRun.target_id == target_id, ModelRun.is_active.is_(True))
            .first()
        )
        if active_run is not None:
            try:
                est = estimate_single_ic50(
                    active_run,
                    smiles=payload.smiles,
                    compound_name=payload.compound_name,
                    include_svg=False,
                    assay_protocol=proto,
                )
                result["ml_predicted_ic50_um"] = est["consensus_ic50_um"]
                result["ml_model_version"] = est["model_version"]
            except InvalidSmilesError:
                pass

    return RawAssayAnalyzeResponse(**result)


@router.post("/assay/simulate-plate", response_model=DynamicPlateSimulateResponse)
def simulate_dynamic_plate(
    target_id: int,
    payload: DynamicPlateSimulateRequest,
    db: Session = Depends(get_db),
) -> DynamicPlateSimulateResponse:
    """Dynamically simulate N×M spectrophotometer absorbances (e.g., 6 or 8 conc × 4 = 32 ODs) driven by active QSAR ML + enzyme kinetics."""
    _require_target(db, target_id)
    active_run = _require_active_model(db, target_id)
    proto = db.query(AssayProtocol).filter(AssayProtocol.target_id == target_id).first()
    dock_cal = fit_docking_pocket_calibration(db, target_id)

    try:
        est = estimate_single_ic50(
            active_run,
            smiles=payload.smiles,
            compound_name=payload.compound_name,
            autodock_affinity_kcal=payload.autodock_affinity_kcal,
            boltz_affinity_pred_value=payload.boltz_affinity_pred_value,
            hill_slope=payload.hill_slope,
            include_svg=False,
            dock_calibration=dock_cal,
            assay_protocol=proto,
        )
    except InvalidSmilesError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    sim = simulate_dynamic_microplate(
        compound_name=est["compound_name"],
        canonical_smiles=est["canonical_smiles"],
        ml_reference_ic50_nm=est["consensus_ic50_nm"],
        ci95_ic50_low_nm=est["ic50_nm_ci_low"],
        ci95_ic50_high_nm=est["ic50_nm_ci_high"],
        ml_model_version=est["model_version"],
        ml_model_algorithm=est["model_algorithm"],
        max_tanimoto_similarity=est["max_tanimoto_similarity"],
        domain_status=est["domain_status"],
        descriptors=est["descriptors"],
        concentrations_um=payload.concentrations_um,
        plate_mode=payload.plate_mode,
        replicates=payload.replicates,
        time_points_min=payload.time_points_min,
        enzyme_concentration_factor=payload.enzyme_concentration_factor,
        enzyme_activity_pct=payload.enzyme_activity_pct,
        substrate_conc_um=payload.substrate_conc_um,
        km_um=payload.km_um,
        inhibition_mode=payload.inhibition_mode,
        incubation_min=payload.incubation_min,
        temperature_c=payload.temperature_c,
        hill_slope=payload.hill_slope,
        noise_cv_pct=payload.noise_cv_pct,
        random_seed=payload.random_seed,
        assay_protocol=proto,
    )
    return DynamicPlateSimulateResponse(**sim)
