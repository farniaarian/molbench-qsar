"""Database ORM models for multi-target QSAR, active data collection, and Boltz-2 benchmarking."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Target(Base):
    """A biological target (enzyme/protein) with its own bioactivity dataset and ML models."""

    __tablename__ = "targets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    organism: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    uniprot_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    chembl_target_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    protein_sequence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    auto_retrain_threshold: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    last_chembl_sync_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    measurements: Mapped[list["Measurement"]] = relationship(
        back_populates="target", cascade="all, delete-orphan"
    )
    model_runs: Mapped[list["ModelRun"]] = relationship(
        back_populates="target", cascade="all, delete-orphan"
    )
    boltz_predictions: Mapped[list["BoltzPrediction"]] = relationship(
        back_populates="target", cascade="all, delete-orphan"
    )
    jobs: Mapped[list["BackgroundJob"]] = relationship(
        back_populates="target", cascade="all, delete-orphan"
    )
    assay_protocol: Mapped[Optional["AssayProtocol"]] = relationship(
        back_populates="target", uselist=False, cascade="all, delete-orphan"
    )


class AssayProtocol(Base):
    """Configurable wet-lab enzymatic assay environment linked to a biological target."""

    __tablename__ = "assay_protocols"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    target_id: Mapped[int] = mapped_column(
        ForeignKey("targets.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )

    protocol_name: Mapped[str] = mapped_column(String(200), nullable=False)
    substrate_name: Mapped[str] = mapped_column(String(200), nullable=False)
    substrate_smiles: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    substrate_conc_um: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    km_um: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    readout_type: Mapped[str] = mapped_column(String(32), default="spectrophotometric", nullable=False)
    wavelength_nm: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    chromophore_product: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    buffer_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    buffer_ph: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    temperature_c: Mapped[float] = mapped_column(Float, default=37.0, nullable=False)
    incubation_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    solvent_cosolvent: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    gold_standard_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    gold_standard_smiles: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    blank_absorbance: Mapped[float] = mapped_column(Float, default=0.05, nullable=False)
    control_absorbance: Mapped[float] = mapped_column(Float, default=0.85, nullable=False)
    default_concentrations_um: Mapped[list] = mapped_column(
        JSON, default=lambda: [0.01, 0.1, 1.0, 10.0, 50.0, 100.0, 500.0], nullable=False
    )

    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    target: Mapped["Target"] = relationship(back_populates="assay_protocol")


class Measurement(Base):
    """Bioactivity, docking, or candidate compound record collected from ChEMBL or researchers."""

    __tablename__ = "measurements"
    __table_args__ = (
        Index("ix_measurements_target_source", "target_id", "source"),
        Index("ix_measurements_target_smiles", "target_id", "canonical_smiles"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("targets.id", ondelete="CASCADE"), nullable=False)

    compound_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    smiles: Mapped[str] = mapped_column(String(1000), nullable=False)
    canonical_smiles: Mapped[str] = mapped_column(String(1000), nullable=False, index=True)
    chembl_molecule_id: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)

    # Source: "chembl", "wet_lab", "csv_import", "candidate"
    source: Mapped[str] = mapped_column(String(32), default="wet_lab", nullable=False)
    is_benchmark_compound: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    include_in_training: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Experimental potency (optional for candidate compounds not yet tested in wet lab)
    ic50_nm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pic50: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Classical docking score (e.g. AutoDock / AutoDock Vina kcal/mol)
    autodock_affinity_kcal: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    assay_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    submitted_by: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    target: Mapped["Target"] = relationship(back_populates="measurements")


class BoltzPrediction(Base):
    """Imported Boltz-2 affinity and binding probability prediction for a compound on a target."""

    __tablename__ = "boltz_predictions"
    __table_args__ = (
        UniqueConstraint("target_id", "canonical_smiles", name="uq_boltz_target_smiles"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("targets.id", ondelete="CASCADE"), nullable=False)
    compound_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    canonical_smiles: Mapped[str] = mapped_column(String(1000), nullable=False, index=True)

    # Raw Boltz-2 outputs: log10(IC50 in uM) and binding probability [0, 1]
    affinity_pred_value: Mapped[float] = mapped_column(Float, nullable=False)
    affinity_probability_binary: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Derived standardized quantities
    predicted_pic50: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_ic50_nm: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_ic50_um: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_delta_g_kcal: Mapped[float] = mapped_column(Float, nullable=False)

    raw_payload: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    source_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    target: Mapped["Target"] = relationship(back_populates="boltz_predictions")


class ModelRun(Base):
    """Versioned QSAR model artifact with Random & Murcko Scaffold evaluation metrics."""

    __tablename__ = "model_runs"
    __table_args__ = (Index("ix_model_runs_target_active", "target_id", "is_active"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("targets.id", ondelete="CASCADE"), nullable=False)

    version_tag: Mapped[str] = mapped_column(String(64), nullable=False)
    best_algorithm: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    promotion_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Dataset snapshot counts
    n_total_molecules: Mapped[int] = mapped_column(Integer, nullable=False)
    n_chembl_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    n_lab_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    n_excluded_benchmark: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Primary metrics of winning algorithm
    random_r2: Mapped[float] = mapped_column(Float, nullable=False)
    random_rmse: Mapped[float] = mapped_column(Float, nullable=False)
    random_mae: Mapped[float] = mapped_column(Float, nullable=False)

    scaffold_r2: Mapped[float] = mapped_column(Float, nullable=False)
    scaffold_rmse: Mapped[float] = mapped_column(Float, nullable=False)
    scaffold_mae: Mapped[float] = mapped_column(Float, nullable=False)

    # Full comparison table across RF, XGBoost, LightGBM + tuned params
    leaderboard: Mapped[dict] = mapped_column(JSON, nullable=False)
    best_params: Mapped[dict] = mapped_column(JSON, nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(500), nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    target: Mapped["Target"] = relationship(back_populates="model_runs")


class BackgroundJob(Base):
    """Tracks asynchronous server jobs (ChEMBL sync, QSAR training/tuning)."""

    __tablename__ = "background_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("targets.id", ondelete="CASCADE"), nullable=False)
    job_type: Mapped[str] = mapped_column(String(32), nullable=False)  # chembl_sync | train_model
    status: Mapped[str] = mapped_column(String(24), default="queued", nullable=False)  # queued|running|completed|failed
    progress_message: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    result_summary: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    target: Mapped["Target"] = relationship(back_populates="jobs")
