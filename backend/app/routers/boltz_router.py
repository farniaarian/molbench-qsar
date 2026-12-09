"""Boltz-2 Colab bundle export, affinity JSON upload/import, and unified benchmark reporting."""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import BoltzPrediction, Measurement, ModelRun, Target
from app.schemas import (
    BenchmarkRow,
    BenchmarkSummaryResponse,
    BoltzManualImportRequest,
    BoltzPredictionOut,
)
from app.services.boltz import (
    build_boltz_colab_zip,
    convert_boltz_affinity,
    parse_boltz_affinity_json,
    slugify_compound_name,
)
from app.services.chemistry import (
    InvalidSmilesError,
    canonicalize_smiles,
    compute_descriptors,
    parse_mol,
    sanitize_csv_cell,
)
from app.services.ml_pipeline import predict_molecule_realtime

router = APIRouter(prefix="/api/targets/{target_id}", tags=["Boltz-2 & Benchmark"])


def _require_target(db: Session, target_id: int) -> Target:
    target = db.get(Target, target_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target not found.")
    return target


def _upsert_boltz_prediction(
    db: Session,
    *,
    target_id: int,
    canonical_smiles: str,
    compound_name: Optional[str],
    affinity_pred_value: float,
    affinity_probability_binary: Optional[float],
    derived: dict[str, float],
    raw_payload: Optional[dict],
    source_filename: Optional[str],
) -> BoltzPrediction:
    existing = (
        db.query(BoltzPrediction)
        .filter(
            BoltzPrediction.target_id == target_id,
            BoltzPrediction.canonical_smiles == canonical_smiles,
        )
        .first()
    )
    if existing:
        existing.compound_name = compound_name or existing.compound_name
        existing.affinity_pred_value = affinity_pred_value
        existing.affinity_probability_binary = affinity_probability_binary
        existing.predicted_pic50 = derived["predicted_pic50"]
        existing.predicted_ic50_nm = derived["predicted_ic50_nm"]
        existing.predicted_ic50_um = derived["predicted_ic50_um"]
        existing.estimated_delta_g_kcal = derived["estimated_delta_g_kcal"]
        existing.raw_payload = raw_payload
        existing.source_filename = source_filename
        db.commit()
        db.refresh(existing)
        return existing

    rec = BoltzPrediction(
        target_id=target_id,
        compound_name=compound_name,
        canonical_smiles=canonical_smiles,
        affinity_pred_value=affinity_pred_value,
        affinity_probability_binary=affinity_probability_binary,
        predicted_pic50=derived["predicted_pic50"],
        predicted_ic50_nm=derived["predicted_ic50_nm"],
        predicted_ic50_um=derived["predicted_ic50_um"],
        estimated_delta_g_kcal=derived["estimated_delta_g_kcal"],
        raw_payload=raw_payload,
        source_filename=source_filename,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


@router.get("/boltz/colab-bundle")
def download_boltz_colab_bundle(
    target_id: int,
    benchmark_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> Response:
    """Generate a ZIP containing Boltz-2 YAML files + a ready Google Colab T4 GPU notebook."""
    target = _require_target(db, target_id)
    if not target.protein_sequence:
        raise HTTPException(
            status_code=400,
            detail="Target has no protein sequence. Resolve from UniProt/ChEMBL or paste FASTA sequence first.",
        )

    q = db.query(Measurement).filter(
        Measurement.target_id == target_id,
        Measurement.source != "chembl",
    )
    if benchmark_only:
        q = q.filter(Measurement.is_benchmark_compound.is_(True))

    rows = q.order_by(Measurement.id.asc()).all()
    if not rows:
        raise HTTPException(
            status_code=400,
            detail="No researcher compounds registered for this target yet. Add compounds first.",
        )

    # Deduplicate by canonical SMILES
    seen: set[str] = set()
    compounds: list[dict[str, str]] = []
    for m in rows:
        if m.canonical_smiles in seen:
            continue
        seen.add(m.canonical_smiles)
        compounds.append(
            {
                "compound_name": m.compound_name or f"compound_{m.id}",
                "canonical_smiles": m.canonical_smiles,
            }
        )

    zip_bytes = build_boltz_colab_zip(target.name, target.protein_sequence, compounds)
    safe_target = slugify_compound_name(target.name, target.id)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="boltz2_{safe_target}_colab_pack.zip"'},
    )


@router.get("/boltz/predictions", response_model=list[BoltzPredictionOut])
def list_boltz_predictions(target_id: int, db: Session = Depends(get_db)) -> list[BoltzPredictionOut]:
    _require_target(db, target_id)
    items = (
        db.query(BoltzPrediction)
        .filter(BoltzPrediction.target_id == target_id)
        .order_by(BoltzPrediction.updated_at.desc())
        .all()
    )
    return [BoltzPredictionOut.model_validate(item) for item in items]


@router.post("/boltz/import-manual", response_model=BoltzPredictionOut, status_code=status.HTTP_201_CREATED)
def import_boltz_manual(
    target_id: int,
    payload: BoltzManualImportRequest,
    db: Session = Depends(get_db),
) -> BoltzPredictionOut:
    """Register Boltz-2 affinity_pred_value & probability directly."""
    _require_target(db, target_id)
    try:
        canon = canonicalize_smiles(payload.smiles)
    except InvalidSmilesError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    derived = convert_boltz_affinity(payload.affinity_pred_value)
    rec = _upsert_boltz_prediction(
        db,
        target_id=target_id,
        canonical_smiles=canon,
        compound_name=payload.compound_name,
        affinity_pred_value=round(payload.affinity_pred_value, 5),
        affinity_probability_binary=payload.affinity_probability_binary,
        derived=derived,
        raw_payload=None,
        source_filename=payload.source_filename,
    )
    return BoltzPredictionOut.model_validate(rec)


@router.post("/boltz/upload-json", response_model=BoltzPredictionOut, status_code=status.HTTP_201_CREATED)
async def upload_boltz_json(
    target_id: int,
    smiles: str = Form(..., min_length=1, max_length=1000),
    compound_name: Optional[str] = Form(default=None, max_length=200),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> BoltzPredictionOut:
    """Upload a Boltz-2 affinity_*.json output file and attach it to a molecule."""
    _require_target(db, target_id)
    try:
        canon = canonicalize_smiles(smiles)
    except InvalidSmilesError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    max_bytes = get_settings().max_upload_bytes
    raw = await file.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise HTTPException(status_code=413, detail="Uploaded JSON exceeds 5 MB limit.")

    try:
        parsed = parse_boltz_affinity_json(raw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    safe_name = Path(file.filename or "affinity.json").name[:255]
    rec = _upsert_boltz_prediction(
        db,
        target_id=target_id,
        canonical_smiles=canon,
        compound_name=compound_name,
        affinity_pred_value=parsed["affinity_pred_value"],
        affinity_probability_binary=parsed["affinity_probability_binary"],
        derived={
            "predicted_pic50": parsed["predicted_pic50"],
            "predicted_ic50_nm": parsed["predicted_ic50_nm"],
            "predicted_ic50_um": parsed["predicted_ic50_um"],
            "estimated_delta_g_kcal": parsed["estimated_delta_g_kcal"],
        },
        raw_payload=parsed["raw_payload"],
        source_filename=safe_name,
    )
    return BoltzPredictionOut.model_validate(rec)


@router.delete("/boltz/predictions/{prediction_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_boltz_prediction(
    target_id: int,
    prediction_id: int,
    db: Session = Depends(get_db),
) -> Response:
    _require_target(db, target_id)
    rec = (
        db.query(BoltzPrediction)
        .filter(BoltzPrediction.id == prediction_id, BoltzPrediction.target_id == target_id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Boltz-2 prediction not found.")
    db.delete(rec)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _compute_benchmark(db: Session, target: Target, benchmark_only: bool) -> BenchmarkSummaryResponse:
    active_run = (
        db.query(ModelRun)
        .filter(ModelRun.target_id == target.id, ModelRun.is_active.is_(True))
        .first()
    )

    q = db.query(Measurement).filter(
        Measurement.target_id == target.id,
        Measurement.source != "chembl",
    )
    if benchmark_only:
        q = q.filter(Measurement.is_benchmark_compound.is_(True))

    measurements = q.order_by(Measurement.is_benchmark_compound.desc(), Measurement.created_at.desc()).all()
    boltz_map = {
        bp.canonical_smiles: bp
        for bp in db.query(BoltzPrediction).filter(BoltzPrediction.target_id == target.id).all()
    }

    rows: list[BenchmarkRow] = []
    qsar_errors: list[float] = []
    boltz_errors: list[float] = []

    for m in measurements:
        mol = parse_mol(m.canonical_smiles)
        desc = compute_descriptors(mol)

        qsar_pic50 = None
        qsar_ic50_nm = None
        qsar_sim = None
        qsar_err = None

        if active_run is not None:
            try:
                pred = predict_molecule_realtime(active_run, m.canonical_smiles, include_svg=False)
                qsar_pic50 = pred["predicted_pic50"]
                qsar_ic50_nm = pred["predicted_ic50_nm"]
                qsar_sim = pred["max_tanimoto_similarity"]
                if m.pic50 is not None:
                    qsar_err = round(abs(qsar_pic50 - m.pic50), 4)
                    qsar_errors.append(qsar_err)
            except FileNotFoundError:
                pass

        bp = boltz_map.get(m.canonical_smiles)
        boltz_err = None
        if bp is not None and m.pic50 is not None:
            boltz_err = round(abs(bp.predicted_pic50 - m.pic50), 4)
            boltz_errors.append(boltz_err)

        rows.append(
            BenchmarkRow(
                measurement_id=m.id,
                compound_name=m.compound_name,
                canonical_smiles=m.canonical_smiles,
                source=m.source,
                is_benchmark_compound=m.is_benchmark_compound,
                wet_lab_ic50_nm=m.ic50_nm,
                wet_lab_pic50=m.pic50,
                autodock_affinity_kcal=m.autodock_affinity_kcal,
                qsar_pic50=qsar_pic50,
                qsar_ic50_nm=qsar_ic50_nm,
                qsar_max_tanimoto=qsar_sim,
                qsar_abs_error_pic50=qsar_err,
                boltz_affinity_pred_value=bp.affinity_pred_value if bp else None,
                boltz_probability=bp.affinity_probability_binary if bp else None,
                boltz_pic50=bp.predicted_pic50 if bp else None,
                boltz_ic50_nm=bp.predicted_ic50_nm if bp else None,
                boltz_abs_error_pic50=boltz_err,
                lipinski_pass=desc.lipinski_pass,
                qed=round(desc.qed, 3),
                mol_wt=round(desc.mol_wt, 2),
                logp=round(desc.logp, 3),
            )
        )

    qsar_mae = round(sum(qsar_errors) / len(qsar_errors), 4) if qsar_errors else None
    boltz_mae = round(sum(boltz_errors) / len(boltz_errors), 4) if boltz_errors else None

    return BenchmarkSummaryResponse(
        target_id=target.id,
        target_name=target.name,
        active_model_version=active_run.version_tag if active_run else None,
        active_model_algorithm=active_run.best_algorithm if active_run else None,
        rows=rows,
        qsar_mae_vs_wet_lab=qsar_mae,
        boltz_mae_vs_wet_lab=boltz_mae,
    )


@router.get("/benchmark", response_model=BenchmarkSummaryResponse)
def get_benchmark(
    target_id: int,
    benchmark_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> BenchmarkSummaryResponse:
    """Unified comparison of Wet-Lab IC50, QSAR ML, Boltz-2, and AutoDock Vina."""
    target = _require_target(db, target_id)
    return _compute_benchmark(db, target, benchmark_only=benchmark_only)


@router.get("/benchmark/export-csv")
def export_benchmark_csv(
    target_id: int,
    benchmark_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Export unified benchmark report to CSV for papers or theses."""
    target = _require_target(db, target_id)
    summary = _compute_benchmark(db, target, benchmark_only=benchmark_only)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "compound_name",
            "canonical_smiles",
            "is_benchmark",
            "wet_lab_ic50_nm",
            "wet_lab_pic50",
            "qsar_pic50",
            "qsar_ic50_nm",
            "qsar_abs_error_pic50",
            "qsar_max_tanimoto",
            "boltz_log10_ic50_um",
            "boltz_pic50",
            "boltz_ic50_nm",
            "boltz_probability",
            "boltz_abs_error_pic50",
            "autodock_kcal_mol",
            "mol_wt",
            "logp",
            "qed",
            "lipinski_pass",
        ]
    )
    for r in summary.rows:
        writer.writerow(
            [
                sanitize_csv_cell(r.compound_name),
                sanitize_csv_cell(r.canonical_smiles),
                r.is_benchmark_compound,
                r.wet_lab_ic50_nm if r.wet_lab_ic50_nm is not None else "",
                r.wet_lab_pic50 if r.wet_lab_pic50 is not None else "",
                r.qsar_pic50 if r.qsar_pic50 is not None else "",
                r.qsar_ic50_nm if r.qsar_ic50_nm is not None else "",
                r.qsar_abs_error_pic50 if r.qsar_abs_error_pic50 is not None else "",
                r.qsar_max_tanimoto if r.qsar_max_tanimoto is not None else "",
                r.boltz_affinity_pred_value if r.boltz_affinity_pred_value is not None else "",
                r.boltz_pic50 if r.boltz_pic50 is not None else "",
                r.boltz_ic50_nm if r.boltz_ic50_nm is not None else "",
                r.boltz_probability if r.boltz_probability is not None else "",
                r.boltz_abs_error_pic50 if r.boltz_abs_error_pic50 is not None else "",
                r.autodock_affinity_kcal if r.autodock_affinity_kcal is not None else "",
                r.mol_wt,
                r.logp,
                r.qed,
                r.lipinski_pass,
            ]
        )
    buf.seek(0)
    safe_target = slugify_compound_name(target.name, target.id)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="benchmark_{safe_target}.csv"'},
    )
