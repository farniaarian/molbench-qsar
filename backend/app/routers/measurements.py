"""Researcher data collection endpoints (manual entry, batch CSV import, export, CRUD)."""

from __future__ import annotations

import csv
import io
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Measurement, Target
from app.schemas import (
    CsvImportResponse,
    MeasurementCreate,
    MeasurementListResponse,
    MeasurementOut,
    MeasurementUpdate,
)
from app.services.chemistry import (
    InvalidSmilesError,
    canonicalize_smiles,
    ic50_nm_to_pic50,
    sanitize_csv_cell,
)
from app.services.jobs import maybe_trigger_auto_retrain

router = APIRouter(prefix="/api/targets/{target_id}/measurements", tags=["Measurements"])


def _require_target(db: Session, target_id: int) -> Target:
    target = db.get(Target, target_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target not found.")
    return target


@router.get("", response_model=MeasurementListResponse)
def list_measurements(
    target_id: int,
    source: Optional[str] = Query(default=None),
    benchmark_only: bool = Query(default=False),
    search: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> MeasurementListResponse:
    _require_target(db, target_id)
    q = db.query(Measurement).filter(Measurement.target_id == target_id)

    if source == "researcher":
        q = q.filter(Measurement.source != "chembl")
    elif source:
        q = q.filter(Measurement.source == source)

    if benchmark_only:
        q = q.filter(Measurement.is_benchmark_compound.is_(True))

    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            (Measurement.compound_name.ilike(term))
            | (Measurement.canonical_smiles.ilike(term))
            | (Measurement.chembl_molecule_id.ilike(term))
        )

    total = q.count()
    items = q.order_by(Measurement.created_at.desc(), Measurement.id.desc()).offset(offset).limit(limit).all()
    return MeasurementListResponse(
        items=[MeasurementOut.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=MeasurementOut, status_code=status.HTTP_201_CREATED)
def create_measurement(
    target_id: int,
    payload: MeasurementCreate,
    db: Session = Depends(get_db),
) -> MeasurementOut:
    """Register a new compound / wet-lab IC50 / AutoDock affinity measurement dynamically."""
    target = _require_target(db, target_id)

    try:
        canon = canonicalize_smiles(payload.smiles)
    except InvalidSmilesError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    pic50: Optional[float] = None
    if payload.ic50_nm is not None:
        pic50 = round(ic50_nm_to_pic50(payload.ic50_nm), 4)

    record = Measurement(
        target_id=target_id,
        compound_name=payload.compound_name.strip() if payload.compound_name else None,
        smiles=payload.smiles.strip(),
        canonical_smiles=canon,
        source=payload.source,
        is_benchmark_compound=payload.is_benchmark_compound,
        include_in_training=payload.include_in_training,
        ic50_nm=payload.ic50_nm,
        pic50=pic50,
        autodock_affinity_kcal=payload.autodock_affinity_kcal,
        assay_notes=payload.assay_notes,
        submitted_by=payload.submitted_by.strip() if payload.submitted_by else None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    # Check continuous-learning auto-retrain threshold when labeled non-benchmark data arrives
    if record.pic50 is not None and record.include_in_training and not record.is_benchmark_compound:
        maybe_trigger_auto_retrain(db, target)

    return MeasurementOut.model_validate(record)


@router.patch("/{measurement_id}", response_model=MeasurementOut)
def update_measurement(
    target_id: int,
    measurement_id: int,
    payload: MeasurementUpdate,
    db: Session = Depends(get_db),
) -> MeasurementOut:
    target = _require_target(db, target_id)
    record = (
        db.query(Measurement)
        .filter(Measurement.id == measurement_id, Measurement.target_id == target_id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Measurement not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(record, field, value)

    if "ic50_nm" in updates:
        record.pic50 = round(ic50_nm_to_pic50(record.ic50_nm), 4) if record.ic50_nm is not None else None

    db.commit()
    db.refresh(record)

    if record.pic50 is not None and record.include_in_training and not record.is_benchmark_compound:
        maybe_trigger_auto_retrain(db, target)

    return MeasurementOut.model_validate(record)


@router.delete("/{measurement_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_measurement(
    target_id: int,
    measurement_id: int,
    db: Session = Depends(get_db),
) -> Response:
    _require_target(db, target_id)
    record = (
        db.query(Measurement)
        .filter(Measurement.id == measurement_id, Measurement.target_id == target_id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Measurement not found.")
    db.delete(record)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/import-csv", response_model=CsvImportResponse)
async def import_measurements_csv(
    target_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> CsvImportResponse:
    """Import researcher measurements from CSV (required column: smiles; optional: compound_name, ic50_nm, autodock_affinity_kcal, is_benchmark_compound, include_in_training, assay_notes, submitted_by)."""
    target = _require_target(db, target_id)
    max_bytes = get_settings().max_upload_bytes
    raw = await file.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise HTTPException(status_code=413, detail="CSV file exceeds maximum size limit (5 MB).")

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV file must be UTF-8 encoded.") from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or "smiles" not in {f.strip().lower() for f in reader.fieldnames}:
        raise HTTPException(status_code=400, detail="CSV must include a 'smiles' column header.")

    inserted = 0
    skipped = 0
    errors: list[str] = []

    def _parse_bool(val: Optional[str], default: bool) -> bool:
        if val is None or val.strip() == "":
            return default
        return val.strip().lower() in ("1", "true", "yes", "y")

    for row_num, raw_row in enumerate(reader, start=2):
        row = {k.strip().lower(): (v.strip() if isinstance(v, str) else "") for k, v in raw_row.items() if k}
        smi = row.get("smiles", "")
        if not smi:
            skipped += 1
            continue
        try:
            canon = canonicalize_smiles(smi)
        except InvalidSmilesError:
            skipped += 1
            if len(errors) < 15:
                errors.append(f"Row {row_num}: invalid SMILES '{smi[:40]}'")
            continue

        ic50_nm: Optional[float] = None
        pic50: Optional[float] = None
        raw_ic50 = row.get("ic50_nm") or row.get("ic50")
        if raw_ic50:
            try:
                ic50_nm = float(raw_ic50)
                if ic50_nm <= 0:
                    raise ValueError("IC50 must be positive")
                pic50 = round(ic50_nm_to_pic50(ic50_nm), 4)
            except ValueError:
                skipped += 1
                if len(errors) < 15:
                    errors.append(f"Row {row_num}: invalid ic50_nm '{raw_ic50}'")
                continue

        dock_kcal: Optional[float] = None
        raw_dock = row.get("autodock_affinity_kcal") or row.get("autodock")
        if raw_dock:
            try:
                dock_kcal = float(raw_dock)
            except ValueError:
                if len(errors) < 15:
                    errors.append(f"Row {row_num}: invalid autodock_affinity_kcal '{raw_dock}' (ignored)")

        db.add(
            Measurement(
                target_id=target_id,
                compound_name=row.get("compound_name") or row.get("name") or None,
                smiles=smi,
                canonical_smiles=canon,
                source=row.get("source") if row.get("source") in ("wet_lab", "csv_import", "candidate") else "csv_import",
                is_benchmark_compound=_parse_bool(row.get("is_benchmark_compound"), False),
                include_in_training=_parse_bool(row.get("include_in_training"), True),
                ic50_nm=ic50_nm,
                pic50=pic50,
                autodock_affinity_kcal=dock_kcal,
                assay_notes=row.get("assay_notes") or None,
                submitted_by=row.get("submitted_by") or "CSV Import",
            )
        )
        inserted += 1

    db.commit()
    auto_job = maybe_trigger_auto_retrain(db, target) if inserted > 0 else None

    return CsvImportResponse(
        inserted=inserted,
        skipped_invalid=skipped,
        errors=errors,
        auto_retrain_triggered=auto_job is not None,
        auto_retrain_job_id=auto_job.id if auto_job else None,
    )


@router.get("/export-csv")
def export_measurements_csv(
    target_id: int,
    source: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Export target measurements as a formula-injection-safe CSV."""
    _require_target(db, target_id)
    q = db.query(Measurement).filter(Measurement.target_id == target_id)
    if source == "researcher":
        q = q.filter(Measurement.source != "chembl")
    elif source:
        q = q.filter(Measurement.source == source)

    rows = q.order_by(Measurement.id.asc()).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "compound_name",
            "canonical_smiles",
            "source",
            "is_benchmark_compound",
            "include_in_training",
            "ic50_nm",
            "pic50",
            "autodock_affinity_kcal",
            "assay_notes",
            "submitted_by",
        ]
    )
    for m in rows:
        writer.writerow(
            [
                m.id,
                sanitize_csv_cell(m.compound_name),
                sanitize_csv_cell(m.canonical_smiles),
                m.source,
                m.is_benchmark_compound,
                m.include_in_training,
                m.ic50_nm if m.ic50_nm is not None else "",
                m.pic50 if m.pic50 is not None else "",
                m.autodock_affinity_kcal if m.autodock_affinity_kcal is not None else "",
                sanitize_csv_cell(m.assay_notes),
                sanitize_csv_cell(m.submitted_by),
            ]
        )

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="target_{target_id}_measurements.csv"'},
    )
