"""Pydantic v2 request and response schemas with strict validation."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ---------------------------------------------------------------------------
# Targets
# ---------------------------------------------------------------------------
class TargetCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    organism: Optional[str] = Field(default=None, max_length=120)
    uniprot_id: Optional[str] = Field(default=None, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    chembl_target_id: Optional[str] = Field(default=None, max_length=32, pattern=r"^CHEMBL\d+$")
    protein_sequence: Optional[str] = Field(default=None, max_length=20000)
    description: Optional[str] = Field(default=None, max_length=2000)
    auto_retrain_threshold: int = Field(default=5, ge=0, le=1000)

    @field_validator("protein_sequence")
    @classmethod
    def clean_sequence(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = "".join(line.strip() for line in value.splitlines() if not line.startswith(">"))
        cleaned = cleaned.replace(" ", "").upper()
        if not cleaned:
            return None
        allowed = set("ACDEFGHIKLMNPQRSTVWYBXZOU")
        if any(ch not in allowed for ch in cleaned):
            raise ValueError("Protein sequence contains invalid amino acid characters.")
        return cleaned


class TargetUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    organism: Optional[str] = Field(default=None, max_length=120)
    uniprot_id: Optional[str] = Field(default=None, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    chembl_target_id: Optional[str] = Field(default=None, max_length=32, pattern=r"^CHEMBL\d+$")
    protein_sequence: Optional[str] = Field(default=None, max_length=20000)
    description: Optional[str] = Field(default=None, max_length=2000)
    auto_retrain_threshold: Optional[int] = Field(default=None, ge=0, le=1000)


class TargetResolveResponse(BaseModel):
    name: str
    organism: Optional[str] = None
    uniprot_id: Optional[str] = None
    chembl_target_id: Optional[str] = None
    protein_sequence: Optional[str] = None
    sequence_length: int = 0


class TargetSearchHit(BaseModel):
    uniprot_id: str
    name: str
    gene: Optional[str] = None
    organism: Optional[str] = None
    sequence_length: int = 0


class TargetSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    organism: Optional[str]
    uniprot_id: Optional[str]
    chembl_target_id: Optional[str]
    has_sequence: bool
    sequence_length: int
    description: Optional[str]
    auto_retrain_threshold: int
    last_chembl_sync_at: Optional[datetime]
    created_at: datetime

    total_measurements: int
    chembl_count: int
    lab_count: int
    benchmark_count: int
    boltz_count: int
    new_lab_records_since_last_train: int
    active_model_version: Optional[str]
    active_model_algorithm: Optional[str]
    active_model_scaffold_r2: Optional[float]
    active_model_scaffold_rmse: Optional[float]


# ---------------------------------------------------------------------------
# Measurements / Data Collection
# ---------------------------------------------------------------------------
class MeasurementCreate(BaseModel):
    compound_name: Optional[str] = Field(default=None, max_length=200)
    smiles: str = Field(..., min_length=1, max_length=1000)
    source: Literal["wet_lab", "csv_import", "candidate"] = "wet_lab"
    is_benchmark_compound: bool = False
    include_in_training: bool = True
    ic50_nm: Optional[float] = Field(default=None, gt=0.0, lt=1e12)
    autodock_affinity_kcal: Optional[float] = Field(default=None, ge=-50.0, le=50.0)
    assay_notes: Optional[str] = Field(default=None, max_length=2000)
    submitted_by: Optional[str] = Field(default=None, max_length=120)


class MeasurementUpdate(BaseModel):
    compound_name: Optional[str] = Field(default=None, max_length=200)
    source: Optional[Literal["wet_lab", "csv_import", "candidate", "chembl"]] = None
    is_benchmark_compound: Optional[bool] = None
    include_in_training: Optional[bool] = None
    ic50_nm: Optional[float] = Field(default=None, gt=0.0, lt=1e12)
    autodock_affinity_kcal: Optional[float] = Field(default=None, ge=-50.0, le=50.0)
    assay_notes: Optional[str] = Field(default=None, max_length=2000)
    submitted_by: Optional[str] = Field(default=None, max_length=120)


class MeasurementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    target_id: int
    compound_name: Optional[str]
    smiles: str
    canonical_smiles: str
    chembl_molecule_id: Optional[str]
    source: str
    is_benchmark_compound: bool
    include_in_training: bool
    ic50_nm: Optional[float]
    pic50: Optional[float]
    autodock_affinity_kcal: Optional[float]
    assay_notes: Optional[str]
    submitted_by: Optional[str]
    created_at: datetime
    updated_at: datetime


class MeasurementListResponse(BaseModel):
    items: list[MeasurementOut]
    total: int
    limit: int
    offset: int


class CsvImportResponse(BaseModel):
    inserted: int
    skipped_invalid: int
    errors: list[str]
    auto_retrain_triggered: bool = False
    auto_retrain_job_id: Optional[int] = None


# ---------------------------------------------------------------------------
# Real-Time Prediction & Descriptors
# ---------------------------------------------------------------------------
class DescriptorsOut(BaseModel):
    mol_wt: float
    logp: float
    hbd: int
    hba: int
    tpsa: float
    rotatable_bonds: int
    qed: float
    lipinski_violations: int
    lipinski_pass: bool
    fraction_csp3: float = 0.0
    num_aromatic_rings: int = 0
    heavy_atom_count: int = 0
    mol_mr: float = 0.0
    inchikey: str = ""
    pains_alerts: list[str] = Field(default_factory=list)
    brenk_alerts: list[str] = Field(default_factory=list)
    has_assay_interference: bool = False


class PredictRequest(BaseModel):
    smiles: str = Field(..., min_length=1, max_length=1000)
    compound_name: Optional[str] = Field(default=None, max_length=200)


class BatchPredictRequest(BaseModel):
    compounds: list[PredictRequest] = Field(..., min_length=1, max_length=100)


class PredictionOut(BaseModel):
    compound_name: Optional[str]
    input_smiles: str
    canonical_smiles: str
    model_version: str
    model_algorithm: str

    predicted_pic50: float
    predicted_ic50_nm: float
    predicted_ic50_um: float
    potency_tier: Literal["High", "Moderate", "Low"]

    # Applicability Domain & Uncertainty
    max_tanimoto_similarity: float
    nearest_training_smiles: Optional[str]
    in_applicability_domain: bool
    domain_status: Literal["High Confidence", "Moderate Confidence", "Extrapolation Warning"]
    uncertainty_std: Optional[float] = None

    descriptors: DescriptorsOut
    structure_svg: str


class PubChemLookupResponse(BaseModel):
    query: str
    cid: int
    iupac_name: Optional[str] = None
    canonical_smiles: str
    molecular_formula: Optional[str] = None


# ---------------------------------------------------------------------------
# In-Silico IC50 Recovery (No Wet-Lab IC50 Required)
# ---------------------------------------------------------------------------
class IC50EstimateRequest(BaseModel):
    smiles: str = Field(..., min_length=1, max_length=1000)
    compound_name: Optional[str] = Field(default=None, max_length=200)
    autodock_affinity_kcal: Optional[float] = Field(default=None, ge=-30.0, le=5.0)
    boltz_affinity_pred_value: Optional[float] = Field(default=None, ge=-10.0, le=10.0)
    boltz_probability: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    is_reference: bool = False
    hill_slope: float = Field(default=1.0, ge=0.25, le=4.0)


class IC50PanelEstimateRequest(BaseModel):
    compounds: list[IC50EstimateRequest] = Field(..., min_length=1, max_length=20)


class ModalityEstimateOut(BaseModel):
    method: str
    pic50: float
    ic50_nm: float
    ic50_um: float
    weight: float
    note: str


class DoseResponsePointOut(BaseModel):
    log10_conc_nm: float
    conc_nm: float
    inhibition_pct: float
    ci_low_pct: float
    ci_high_pct: float


class SimulatedWellReadoutOut(BaseModel):
    conc_um: float
    conc_nm: float
    inhibition_pct: float
    ci_low_pct: float
    ci_high_pct: float
    expected_absorbance: float
    absorbance_ci_low: float
    absorbance_ci_high: float


class AssayProtocolUpsert(BaseModel):
    protocol_name: str = Field(..., min_length=2, max_length=200)
    substrate_name: str = Field(..., min_length=2, max_length=200)
    substrate_smiles: Optional[str] = Field(default=None, max_length=1000)
    substrate_conc_um: Optional[float] = Field(default=None, gt=0.0, lt=1e7)
    km_um: Optional[float] = Field(default=None, gt=0.0, lt=1e7)
    readout_type: Literal["spectrophotometric", "fluorometric", "luminescence", "lc_ms"] = "spectrophotometric"
    wavelength_nm: Optional[int] = Field(default=None, ge=190, le=1200)
    chromophore_product: Optional[str] = Field(default=None, max_length=200)
    buffer_name: Optional[str] = Field(default=None, max_length=200)
    buffer_ph: Optional[float] = Field(default=None, ge=1.0, le=14.0)
    temperature_c: float = Field(default=37.0, ge=0.0, le=90.0)
    incubation_min: Optional[float] = Field(default=None, gt=0.0, le=1440.0)
    solvent_cosolvent: Optional[str] = Field(default=None, max_length=200)
    gold_standard_name: Optional[str] = Field(default=None, max_length=200)
    gold_standard_smiles: Optional[str] = Field(default=None, max_length=1000)
    blank_absorbance: float = Field(default=0.05, ge=0.0, le=4.0)
    control_absorbance: float = Field(default=0.85, ge=0.0, le=4.0)
    default_concentrations_um: list[float] = Field(
        default_factory=lambda: [0.01, 0.1, 1.0, 10.0, 50.0, 100.0, 500.0],
        max_length=20,
    )
    notes: Optional[str] = Field(default=None, max_length=2000)


class AssayProtocolOut(BaseModel):
    id: int
    target_id: int
    protocol_name: str
    substrate_name: str
    substrate_smiles: Optional[str]
    substrate_conc_um: Optional[float]
    km_um: Optional[float]
    cheng_prusoff_factor: float
    readout_type: str
    wavelength_nm: Optional[int]
    chromophore_product: Optional[str]
    buffer_name: Optional[str]
    buffer_ph: Optional[float]
    temperature_c: float
    incubation_min: Optional[float]
    solvent_cosolvent: Optional[str]
    gold_standard_name: Optional[str]
    gold_standard_smiles: Optional[str]
    blank_absorbance: float
    control_absorbance: float
    default_concentrations_um: list[float]
    notes: Optional[str]
    updated_at: datetime


class RawAbsorbancePoint(BaseModel):
    conc_um: float = Field(..., gt=0.0, lt=1e8)
    absorbance: Optional[float] = Field(default=None, ge=0.0, le=5.0)
    absorbances: Optional[list[float]] = Field(default=None, min_length=1, max_length=12)

    @field_validator("absorbances")
    @classmethod
    def validate_replicates(cls, values: Optional[list[float]]) -> Optional[list[float]]:
        if values is None:
            return None
        for v in values:
            if v < 0.0 or v > 5.0:
                raise ValueError("Each raw absorbance value must be between 0.0 and 5.0 AU.")
        return values


class RawAssayAnalyzeRequest(BaseModel):
    compound_name: Optional[str] = Field(default=None, max_length=200)
    smiles: Optional[str] = Field(default=None, max_length=1000)
    blank_absorbance: float = Field(..., ge=0.0, le=5.0)
    control_absorbance: float = Field(..., ge=0.0, le=5.0)
    blank_replicates: Optional[list[float]] = Field(default=None, max_length=12)
    control_replicates: Optional[list[float]] = Field(default=None, max_length=12)
    wavelength_nm: Optional[int] = Field(default=None, ge=190, le=1200)
    points: list[RawAbsorbancePoint] = Field(..., min_length=1, max_length=40)


class ComputedAbsorbancePointOut(BaseModel):
    conc_um: float
    absorbance: float
    absorbance_sd: Optional[float] = None
    n_replicates: int = 1
    raw_absorbances: list[float] = Field(default_factory=list)
    inhibition_pct: float
    inhibition_sd: Optional[float] = None


class RawAssayAnalyzeResponse(BaseModel):
    enzyme_health_status: Literal["Healthy", "Weak Signal", "Degraded / Inactive Enzyme"]
    enzyme_health_message: str
    net_control_signal_au: float
    signal_to_background: float
    z_prime_factor: Optional[float] = None
    z_prime_grade: Optional[str] = None
    total_readings: int = 0
    computed_points: list[ComputedAbsorbancePointOut]
    fitted_ic50_um: Optional[float] = None
    fitted_ic50_nm: Optional[float] = None
    fitted_ic50_ci_low_um: Optional[float] = None
    fitted_ic50_ci_high_um: Optional[float] = None
    fitted_pic50: Optional[float] = None
    fitted_hill_slope: Optional[float] = None
    fit_r2: Optional[float] = None
    fit_converged: bool
    fit_note: str
    ml_predicted_ic50_um: Optional[float] = None
    ml_model_version: Optional[str] = None


class DynamicPlateSimulateRequest(BaseModel):
    smiles: str = Field(..., min_length=1, max_length=1000)
    compound_name: Optional[str] = Field(default=None, max_length=200)
    concentrations_um: list[float] = Field(
        default_factory=lambda: [1.0, 5.0, 15.0, 50.0, 150.0, 300.0, 600.0, 1200.0],
        min_length=2,
        max_length=16,
    )
    plate_mode: Literal["replicates", "time_course"] = "replicates"
    replicates: int = Field(default=4, ge=1, le=8)
    time_points_min: list[float] = Field(
        default_factory=lambda: [5.0, 10.0, 20.0, 30.0],
        min_length=1,
        max_length=8,
    )
    enzyme_concentration_factor: float = Field(default=1.0, ge=0.05, le=5.0)
    enzyme_activity_pct: float = Field(default=100.0, ge=0.0, le=100.0)
    substrate_conc_um: float = Field(default=500.0, gt=0.0, lt=1e7)
    km_um: float = Field(default=250.0, gt=0.0, lt=1e7)
    inhibition_mode: Literal["competitive", "non_competitive", "mixed"] = "competitive"
    incubation_min: float = Field(default=30.0, gt=0.0, le=240.0)
    temperature_c: float = Field(default=37.0, ge=4.0, le=80.0)
    hill_slope: float = Field(default=1.0, ge=0.25, le=4.0)
    noise_cv_pct: float = Field(default=2.0, ge=0.0, le=15.0)
    random_seed: int = Field(default=42, ge=0, le=999999)
    autodock_affinity_kcal: Optional[float] = Field(default=None, ge=-30.0, le=5.0)
    boltz_affinity_pred_value: Optional[float] = Field(default=None, ge=-10.0, le=10.0)


class DynamicPlateRowOut(BaseModel):
    row_label: str
    conc_um: float
    absorbances: list[float]
    mean_absorbance: float
    sd_absorbance: float
    inhibition_pct: float
    expected_inhibition_pct: float
    initial_velocity_au_per_min: Optional[float] = None


class DynamicPlateSimulateResponse(BaseModel):
    compound_name: Optional[str]
    canonical_smiles: str
    substrate_name: str
    wavelength_nm: int
    plate_mode: Literal["replicates", "time_course"]
    column_labels: list[str]
    total_sample_absorbances: int
    blank_absorbances: list[float]
    control_absorbances: list[float]
    blank_mean_au: float
    control_mean_au: float
    net_control_signal_au: float
    signal_to_background: float
    z_prime_factor: Optional[float] = None
    enzyme_health_status: Literal["Healthy", "Weak Signal", "Degraded / Inactive Enzyme"]
    enzyme_health_message: str
    inhibition_mode: str
    cheng_prusoff_factor: float
    michaelis_saturation_pct: float
    ml_model_version: str
    ml_model_algorithm: str
    ml_reference_ic50_um: float
    dynamic_apparent_ic50_um: float
    dynamic_apparent_ic50_nm: float
    ci95_ic50_low_um: float
    ci95_ic50_high_um: float
    fitted_ic50_from_plate_um: Optional[float] = None
    fitted_plate_r2: Optional[float] = None
    max_tanimoto_similarity: float
    domain_status: str
    descriptors: DescriptorsOut
    rows: list[DynamicPlateRowOut]


class IC50EstimateOut(BaseModel):
    compound_name: Optional[str]
    input_smiles: str
    canonical_smiles: str
    is_reference: bool
    model_version: str
    model_algorithm: str

    consensus_pic50: float
    consensus_ic50_nm: float
    consensus_ic50_um: float
    pic50_ci_low: float
    pic50_ci_high: float
    ic50_nm_ci_low: float
    ic50_nm_ci_high: float
    uncertainty_std: float
    ci_method: str
    potency_tier: Literal["High", "Moderate", "Low"]
    relative_potency_vs_reference: Optional[float] = None

    max_tanimoto_similarity: float
    nearest_training_smiles: Optional[str]
    in_applicability_domain: bool
    domain_status: Literal["High Confidence", "Moderate Confidence", "Extrapolation Warning"]

    modalities: list[ModalityEstimateOut]
    descriptors: DescriptorsOut
    structure_svg: str
    dose_response_curve: list[DoseResponsePointOut]
    assay_readout_table: list[SimulatedWellReadoutOut] = Field(default_factory=list)
    recommended_dilution_um: list[float] = Field(default_factory=list)


class IC50PanelEstimateResponse(BaseModel):
    model_version: str
    model_algorithm: str
    reference_compound: Optional[str] = None
    assay_protocol: Optional[AssayProtocolOut] = None
    cheng_prusoff_factor: float = 1.0
    results: list[IC50EstimateOut]


# ---------------------------------------------------------------------------
# Training & Model Runs
# ---------------------------------------------------------------------------
class TrainRequest(BaseModel):
    tune_hyperparameters: bool = True
    n_iter_search: int = Field(default=12, ge=3, le=40)
    exclude_benchmark_from_training: bool = True
    auto_promote: bool = True


class ModelRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    target_id: int
    version_tag: str
    best_algorithm: str
    is_active: bool
    promotion_reason: Optional[str]
    n_total_molecules: int
    n_chembl_records: int
    n_lab_records: int
    n_excluded_benchmark: int
    random_r2: float
    random_rmse: float
    random_mae: float
    scaffold_r2: float
    scaffold_rmse: float
    scaffold_mae: float
    leaderboard: dict[str, Any]
    best_params: dict[str, Any]
    created_at: datetime


class BackgroundJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    target_id: int
    job_type: str
    status: str
    progress_message: Optional[str]
    result_summary: Optional[dict[str, Any]]
    error_message: Optional[str]
    created_at: datetime
    started_at: Optional[datetime]
    finished_at: Optional[datetime]


# ---------------------------------------------------------------------------
# Boltz-2 & Unified Benchmark
# ---------------------------------------------------------------------------
class BoltzManualImportRequest(BaseModel):
    compound_name: Optional[str] = Field(default=None, max_length=200)
    smiles: str = Field(..., min_length=1, max_length=1000)
    affinity_pred_value: float = Field(..., ge=-10.0, le=10.0)
    affinity_probability_binary: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    source_filename: Optional[str] = Field(default=None, max_length=255)


class BoltzPredictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    target_id: int
    compound_name: Optional[str]
    canonical_smiles: str
    affinity_pred_value: float
    affinity_probability_binary: Optional[float]
    predicted_pic50: float
    predicted_ic50_nm: float
    predicted_ic50_um: float
    estimated_delta_g_kcal: float
    source_filename: Optional[str]
    created_at: datetime


class BenchmarkRow(BaseModel):
    measurement_id: int
    compound_name: Optional[str]
    canonical_smiles: str
    source: str
    is_benchmark_compound: bool

    wet_lab_ic50_nm: Optional[float] = None
    wet_lab_pic50: Optional[float] = None
    autodock_affinity_kcal: Optional[float] = None

    qsar_pic50: Optional[float] = None
    qsar_ic50_nm: Optional[float] = None
    qsar_max_tanimoto: Optional[float] = None
    qsar_abs_error_pic50: Optional[float] = None

    boltz_affinity_pred_value: Optional[float] = None
    boltz_probability: Optional[float] = None
    boltz_pic50: Optional[float] = None
    boltz_ic50_nm: Optional[float] = None
    boltz_abs_error_pic50: Optional[float] = None

    lipinski_pass: bool
    qed: float
    mol_wt: float
    logp: float


class BenchmarkSummaryResponse(BaseModel):
    target_id: int
    target_name: str
    active_model_version: Optional[str]
    active_model_algorithm: Optional[str]
    rows: list[BenchmarkRow]
    qsar_mae_vs_wet_lab: Optional[float] = None
    boltz_mae_vs_wet_lab: Optional[float] = None
