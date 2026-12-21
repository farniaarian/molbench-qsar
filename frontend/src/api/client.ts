/** Typed REST client for MolBench QSAR, Continuous Learning & Boltz-2 API. */

export interface TargetSummary {
  id: number
  name: string
  organism: string | null
  uniprot_id: string | null
  chembl_target_id: string | null
  has_sequence: boolean
  sequence_length: number
  description: string | null
  auto_retrain_threshold: number
  last_chembl_sync_at: string | null
  created_at: string
  total_measurements: number
  chembl_count: number
  lab_count: number
  benchmark_count: number
  boltz_count: number
  new_lab_records_since_last_train: number
  active_model_version: string | null
  active_model_algorithm: string | null
  active_model_scaffold_r2: number | null
  active_model_scaffold_rmse: number | null
}

export interface TargetResolveResponse {
  name: string
  organism: string | null
  uniprot_id: string | null
  chembl_target_id: string | null
  protein_sequence: string | null
  sequence_length: number
}

export interface TargetSearchHit {
  uniprot_id: string
  name: string
  gene: string | null
  organism: string | null
  sequence_length: number
}

export interface TargetCreatePayload {
  name: string
  organism?: string | null
  uniprot_id?: string | null
  chembl_target_id?: string | null
  protein_sequence?: string | null
  description?: string | null
  auto_retrain_threshold?: number
}

export interface Measurement {
  id: number
  target_id: number
  compound_name: string | null
  smiles: string
  canonical_smiles: string
  chembl_molecule_id: string | null
  source: 'chembl' | 'wet_lab' | 'csv_import' | 'candidate'
  is_benchmark_compound: boolean
  include_in_training: boolean
  ic50_nm: number | null
  pic50: number | null
  autodock_affinity_kcal: number | null
  assay_notes: string | null
  submitted_by: string | null
  created_at: string
  updated_at: string
}

export interface MeasurementListResponse {
  items: Measurement[]
  total: number
  limit: number
  offset: number
}

export interface MeasurementCreatePayload {
  compound_name?: string | null
  smiles: string
  source: 'wet_lab' | 'csv_import' | 'candidate'
  is_benchmark_compound: boolean
  include_in_training: boolean
  ic50_nm?: number | null
  autodock_affinity_kcal?: number | null
  assay_notes?: string | null
  submitted_by?: string | null
}

export interface Descriptors {
  mol_wt: number
  logp: number
  hbd: number
  hba: number
  tpsa: number
  rotatable_bonds: number
  qed: number
  lipinski_violations: number
  lipinski_pass: boolean
  fraction_csp3?: number
  num_aromatic_rings?: number
  heavy_atom_count?: number
  mol_mr?: number
  inchikey?: string
  pains_alerts?: string[]
  brenk_alerts?: string[]
  has_assay_interference?: boolean
}

export interface PredictionResult {
  compound_name: string | null
  input_smiles: string
  canonical_smiles: string
  model_version: string
  model_algorithm: string
  predicted_pic50: number
  predicted_ic50_nm: number
  predicted_ic50_um: number
  potency_tier: 'High' | 'Moderate' | 'Low'
  max_tanimoto_similarity: number
  nearest_training_smiles: string | null
  in_applicability_domain: boolean
  domain_status: 'High Confidence' | 'Moderate Confidence' | 'Extrapolation Warning'
  uncertainty_std: number | null
  descriptors: Descriptors
  structure_svg: string
}

export interface PubChemLookupResponse {
  query: string
  cid: number
  iupac_name: string | null
  canonical_smiles: string
  molecular_formula: string | null
}

export interface IC50EstimateInput {
  smiles: string
  compound_name?: string | null
  autodock_affinity_kcal?: number | null
  boltz_affinity_pred_value?: number | null
  boltz_probability?: number | null
  is_reference?: boolean
  hill_slope?: number
}

export interface ModalityEstimate {
  method: string
  pic50: number
  ic50_nm: number
  ic50_um: number
  weight: number
  note: string
}

export interface DoseResponsePoint {
  log10_conc_nm: number
  conc_nm: number
  inhibition_pct: number
  ci_low_pct: number
  ci_high_pct: number
}

export interface SimulatedWellReadout {
  conc_um: number
  conc_nm: number
  inhibition_pct: number
  ci_low_pct: number
  ci_high_pct: number
  expected_absorbance: number
  absorbance_ci_low: number
  absorbance_ci_high: number
}

export interface AssayProtocol {
  id: number
  target_id: number
  protocol_name: string
  substrate_name: string
  substrate_smiles: string | null
  substrate_conc_um: number | null
  km_um: number | null
  cheng_prusoff_factor: number
  readout_type: 'spectrophotometric' | 'fluorometric' | 'luminescence' | 'lc_ms'
  wavelength_nm: number | null
  chromophore_product: string | null
  buffer_name: string | null
  buffer_ph: number | null
  temperature_c: number
  incubation_min: number | null
  solvent_cosolvent: string | null
  gold_standard_name: string | null
  gold_standard_smiles: string | null
  blank_absorbance: number
  control_absorbance: number
  default_concentrations_um: number[]
  notes: string | null
  updated_at: string
}

export interface AssayProtocolUpsert {
  protocol_name: string
  substrate_name: string
  substrate_smiles?: string | null
  substrate_conc_um?: number | null
  km_um?: number | null
  readout_type: 'spectrophotometric' | 'fluorometric' | 'luminescence' | 'lc_ms'
  wavelength_nm?: number | null
  chromophore_product?: string | null
  buffer_name?: string | null
  buffer_ph?: number | null
  temperature_c: number
  incubation_min?: number | null
  solvent_cosolvent?: string | null
  gold_standard_name?: string | null
  gold_standard_smiles?: string | null
  blank_absorbance: number
  control_absorbance: number
  default_concentrations_um: number[]
  notes?: string | null
}

export interface RawAssayAnalyzeResponse {
  enzyme_health_status: 'Healthy' | 'Weak Signal' | 'Degraded / Inactive Enzyme'
  enzyme_health_message: string
  net_control_signal_au: number
  signal_to_background: number
  z_prime_factor: number | null
  z_prime_grade: string | null
  total_readings: number
  computed_points: Array<{
    conc_um: number
    absorbance: number
    absorbance_sd: number | null
    n_replicates: number
    raw_absorbances: number[]
    inhibition_pct: number
    inhibition_sd: number | null
  }>
  fitted_ic50_um: number | null
  fitted_ic50_nm: number | null
  fitted_ic50_ci_low_um: number | null
  fitted_ic50_ci_high_um: number | null
  fitted_pic50: number | null
  fitted_hill_slope: number | null
  fit_r2: number | null
  fit_converged: boolean
  fit_note: string
  ml_predicted_ic50_um: number | null
  ml_model_version: string | null
}

export interface DynamicPlateSimulateRequest {
  smiles: string
  compound_name?: string | null
  concentrations_um: number[]
  plate_mode: 'replicates' | 'time_course'
  replicates: number
  time_points_min: number[]
  enzyme_concentration_factor: number
  enzyme_activity_pct: number
  substrate_conc_um: number
  km_um: number
  inhibition_mode: 'competitive' | 'non_competitive' | 'mixed'
  incubation_min: number
  temperature_c: number
  hill_slope: number
  noise_cv_pct: number
  random_seed: number
  autodock_affinity_kcal?: number | null
  boltz_affinity_pred_value?: number | null
}

export interface DynamicPlateRow {
  row_label: string
  conc_um: number
  absorbances: number[]
  mean_absorbance: number
  sd_absorbance: number
  inhibition_pct: number
  expected_inhibition_pct: number
  initial_velocity_au_per_min: number | null
}

export interface DynamicPlateSimulateResponse {
  compound_name: string | null
  canonical_smiles: string
  substrate_name: string
  wavelength_nm: number
  plate_mode: 'replicates' | 'time_course'
  column_labels: string[]
  total_sample_absorbances: number
  blank_absorbances: number[]
  control_absorbances: number[]
  blank_mean_au: number
  control_mean_au: number
  net_control_signal_au: number
  signal_to_background: number
  z_prime_factor: number | null
  enzyme_health_status: 'Healthy' | 'Weak Signal' | 'Degraded / Inactive Enzyme'
  enzyme_health_message: string
  inhibition_mode: string
  cheng_prusoff_factor: number
  michaelis_saturation_pct: number
  ml_model_version: string
  ml_model_algorithm: string
  ml_reference_ic50_um: number
  dynamic_apparent_ic50_um: number
  dynamic_apparent_ic50_nm: number
  ci95_ic50_low_um: number
  ci95_ic50_high_um: number
  fitted_ic50_from_plate_um: number | null
  fitted_plate_r2: number | null
  max_tanimoto_similarity: number
  domain_status: string
  descriptors: Descriptors
  rows: DynamicPlateRow[]
}

export interface IC50EstimateResult {
  compound_name: string | null
  input_smiles: string
  canonical_smiles: string
  is_reference: boolean
  model_version: string
  model_algorithm: string
  consensus_pic50: number
  consensus_ic50_nm: number
  consensus_ic50_um: number
  pic50_ci_low: number
  pic50_ci_high: number
  ic50_nm_ci_low: number
  ic50_nm_ci_high: number
  uncertainty_std: number
  ci_method: string
  potency_tier: 'High' | 'Moderate' | 'Low'
  relative_potency_vs_reference: number | null
  max_tanimoto_similarity: number
  nearest_training_smiles: string | null
  in_applicability_domain: boolean
  domain_status: 'High Confidence' | 'Moderate Confidence' | 'Extrapolation Warning'
  modalities: ModalityEstimate[]
  descriptors: Descriptors
  structure_svg: string
  dose_response_curve: DoseResponsePoint[]
  assay_readout_table: SimulatedWellReadout[]
  recommended_dilution_um: number[]
}

export interface IC50PanelEstimateResponse {
  model_version: string
  model_algorithm: string
  reference_compound: string | null
  assay_protocol: AssayProtocol | null
  cheng_prusoff_factor: number
  results: IC50EstimateResult[]
}

export interface SplitMetrics {
  r2: number
  rmse: number
  mae: number
}

export interface ModelRun {
  id: number
  target_id: number
  version_tag: string
  best_algorithm: string
  is_active: boolean
  promotion_reason: string | null
  n_total_molecules: number
  n_chembl_records: number
  n_lab_records: number
  n_excluded_benchmark: number
  random_r2: number
  random_rmse: number
  random_mae: number
  scaffold_r2: number
  scaffold_rmse: number
  scaffold_mae: number
  leaderboard: Record<string, { scaffold: SplitMetrics; random: SplitMetrics; best_params: Record<string, unknown> }>
  best_params: Record<string, unknown>
  created_at: string
}

export interface BackgroundJob {
  id: number
  target_id: number
  job_type: 'chembl_sync' | 'train_model'
  status: 'queued' | 'running' | 'completed' | 'failed'
  progress_message: string | null
  result_summary: Record<string, unknown> | null
  error_message: string | null
  created_at: string
  started_at: string | null
  finished_at: string | null
}

export interface BoltzPrediction {
  id: number
  target_id: number
  compound_name: string | null
  canonical_smiles: string
  affinity_pred_value: number
  affinity_probability_binary: number | null
  predicted_pic50: number
  predicted_ic50_nm: number
  predicted_ic50_um: number
  estimated_delta_g_kcal: number
  source_filename: string | null
  created_at: string
}

export interface BenchmarkRow {
  measurement_id: number
  compound_name: string | null
  canonical_smiles: string
  source: string
  is_benchmark_compound: boolean
  wet_lab_ic50_nm: number | null
  wet_lab_pic50: number | null
  autodock_affinity_kcal: number | null
  qsar_pic50: number | null
  qsar_ic50_nm: number | null
  qsar_max_tanimoto: number | null
  qsar_abs_error_pic50: number | null
  boltz_affinity_pred_value: number | null
  boltz_probability: number | null
  boltz_pic50: number | null
  boltz_ic50_nm: number | null
  boltz_abs_error_pic50: number | null
  lipinski_pass: boolean
  qed: number
  mol_wt: number
  logp: number
}

export interface BenchmarkSummary {
  target_id: number
  target_name: string
  active_model_version: string | null
  active_model_algorithm: string | null
  rows: BenchmarkRow[]
  qsar_mae_vs_wet_lab: number | null
  boltz_mae_vs_wet_lab: number | null
}

export interface CsvImportResult {
  inserted: number
  skipped_invalid: number
  errors: string[]
  auto_retrain_triggered: boolean
  auto_retrain_job_id: number | null
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init)
  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const err = await res.json()
      if (typeof err.detail === 'string') {
        message = err.detail
      } else if (Array.isArray(err.detail) && err.detail[0]?.msg) {
        message = err.detail.map((d: { loc?: string[]; msg: string }) => `${d.loc?.slice(-1)[0] ?? 'field'}: ${d.msg}`).join('; ')
      }
    } catch {
      // keep fallback message
    }
    throw new Error(message)
  }
  if (res.status === 204) {
    return undefined as T
  }
  return res.json() as Promise<T>
}

export const api = {
  // Targets
  listTargets: () => request<TargetSummary[]>('/api/targets'),
  getTarget: (id: number) => request<TargetSummary>(`/api/targets/${id}`),
  searchTargets: (q: string, limit = 8) =>
    request<TargetSearchHit[]>(`/api/targets/search?q=${encodeURIComponent(q)}&limit=${limit}`),
  resolveTarget: (params: { uniprot_id?: string; chembl_target_id?: string }) => {
    const qs = new URLSearchParams()
    if (params.uniprot_id) qs.set('uniprot_id', params.uniprot_id)
    if (params.chembl_target_id) qs.set('chembl_target_id', params.chembl_target_id)
    return request<TargetResolveResponse>(`/api/targets/resolve?${qs.toString()}`)
  },
  createTarget: (payload: TargetCreatePayload) =>
    request<TargetSummary>('/api/targets', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  updateTarget: (id: number, payload: Partial<TargetCreatePayload>) =>
    request<TargetSummary>(`/api/targets/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteTarget: (id: number) =>
    request<void>(`/api/targets/${id}`, { method: 'DELETE' }),
  syncChembl: (targetId: number, maxRecords = 3000) =>
    request<BackgroundJob>(`/api/targets/${targetId}/sync-chembl?max_records=${maxRecords}`, {
      method: 'POST',
    }),

  // Measurements
  listMeasurements: (
    targetId: number,
    opts?: { source?: string; benchmark_only?: boolean; search?: string; limit?: number; offset?: number },
  ) => {
    const qs = new URLSearchParams()
    if (opts?.source) qs.set('source', opts.source)
    if (opts?.benchmark_only) qs.set('benchmark_only', 'true')
    if (opts?.search) qs.set('search', opts.search)
    if (opts?.limit) qs.set('limit', String(opts.limit))
    if (opts?.offset) qs.set('offset', String(opts.offset))
    return request<MeasurementListResponse>(`/api/targets/${targetId}/measurements?${qs.toString()}`)
  },
  createMeasurement: (targetId: number, payload: MeasurementCreatePayload) =>
    request<Measurement>(`/api/targets/${targetId}/measurements`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  updateMeasurement: (targetId: number, measurementId: number, payload: Partial<MeasurementCreatePayload>) =>
    request<Measurement>(`/api/targets/${targetId}/measurements/${measurementId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteMeasurement: (targetId: number, measurementId: number) =>
    request<void>(`/api/targets/${targetId}/measurements/${measurementId}`, { method: 'DELETE' }),
  importMeasurementsCsv: (targetId: number, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<CsvImportResult>(`/api/targets/${targetId}/measurements/import-csv`, {
      method: 'POST',
      body: form,
    })
  },

  // Assay Environment & Raw Spectrophotometer QC
  getAssayProtocol: (targetId: number) =>
    request<AssayProtocol | null>(`/api/targets/${targetId}/assay-protocol`),
  saveAssayProtocol: (targetId: number, payload: AssayProtocolUpsert) =>
    request<AssayProtocol>(`/api/targets/${targetId}/assay-protocol`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteAssayProtocol: (targetId: number) =>
    request<void>(`/api/targets/${targetId}/assay-protocol`, { method: 'DELETE' }),
  analyzeRawAssay: (
    targetId: number,
    payload: {
      compound_name?: string | null
      smiles?: string | null
      blank_absorbance: number
      control_absorbance: number
      blank_replicates?: number[] | null
      control_replicates?: number[] | null
      wavelength_nm?: number | null
      points: Array<{ conc_um: number; absorbance?: number; absorbances?: number[] }>
    },
  ) =>
    request<RawAssayAnalyzeResponse>(`/api/targets/${targetId}/assay/analyze-raw`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  simulateDynamicPlate: (targetId: number, payload: DynamicPlateSimulateRequest) =>
    request<DynamicPlateSimulateResponse>(`/api/targets/${targetId}/assay/simulate-plate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  // Real-time Prediction & PubChem
  predict: (targetId: number, smiles: string, compoundName?: string) =>
    request<PredictionResult>(`/api/targets/${targetId}/predict`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ smiles, compound_name: compoundName || null }),
    }),
  estimateIC50Panel: (targetId: number, compounds: IC50EstimateInput[]) =>
    request<IC50PanelEstimateResponse>(`/api/targets/${targetId}/estimate-ic50/panel`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ compounds }),
    }),
  lookupPubChem: (name: string) =>
    request<PubChemLookupResponse>(`/api/chemistry/pubchem-lookup?name=${encodeURIComponent(name)}`),

  // Training, Models, Jobs
  startTraining: (
    targetId: number,
    opts: {
      tune_hyperparameters: boolean
      n_iter_search: number
      exclude_benchmark_from_training: boolean
      auto_promote: boolean
    },
  ) =>
    request<BackgroundJob>(`/api/targets/${targetId}/train`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(opts),
    }),
  listModelRuns: (targetId: number) => request<ModelRun[]>(`/api/targets/${targetId}/models`),
  promoteModel: (targetId: number, modelRunId: number) =>
    request<ModelRun>(`/api/targets/${targetId}/models/${modelRunId}/promote`, { method: 'POST' }),
  listJobs: (targetId: number) => request<BackgroundJob[]>(`/api/targets/${targetId}/jobs`),
  getJob: (jobId: number) => request<BackgroundJob>(`/api/jobs/${jobId}`),

  // Boltz-2 & Benchmark
  listBoltzPredictions: (targetId: number) =>
    request<BoltzPrediction[]>(`/api/targets/${targetId}/boltz/predictions`),
  importBoltzManual: (
    targetId: number,
    payload: {
      compound_name?: string | null
      smiles: string
      affinity_pred_value: number
      affinity_probability_binary?: number | null
    },
  ) =>
    request<BoltzPrediction>(`/api/targets/${targetId}/boltz/import-manual`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  uploadBoltzJson: (targetId: number, smiles: string, compoundName: string, file: File) => {
    const form = new FormData()
    form.append('smiles', smiles)
    if (compoundName) form.append('compound_name', compoundName)
    form.append('file', file)
    return request<BoltzPrediction>(`/api/targets/${targetId}/boltz/upload-json`, {
      method: 'POST',
      body: form,
    })
  },
  deleteBoltzPrediction: (targetId: number, predictionId: number) =>
    request<void>(`/api/targets/${targetId}/boltz/predictions/${predictionId}`, { method: 'DELETE' }),
  getBenchmark: (targetId: number, benchmarkOnly = false) =>
    request<BenchmarkSummary>(
      `/api/targets/${targetId}/benchmark?benchmark_only=${benchmarkOnly ? 'true' : 'false'}`,
    ),
}
