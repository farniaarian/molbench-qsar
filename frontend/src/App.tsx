import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  Cpu,
  Database,
  Dna,
  FlaskConical,
  Info,
  Loader2,
  Microscope,
  Plus,
  Scale,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { api, type BackgroundJob, type TargetSummary } from './api/client'
import { TargetModal } from './components/TargetModal'
import { BenchmarkPage } from './pages/BenchmarkPage'
import { DataRegistryPage } from './pages/DataRegistryPage'
import { IC50EstimatorPage } from './pages/IC50EstimatorPage'
import { ModelsPage } from './pages/ModelsPage'
import { PredictorPage } from './pages/PredictorPage'

type TopMode = 'ic50_recovery' | 'qsar_lab'
type LabTabKey = 'predictor' | 'data' | 'models' | 'benchmark'

export default function App() {
  const [targets, setTargets] = useState<TargetSummary[]>([])
  const [selectedTargetId, setSelectedTargetId] = useState<number | null>(null)
  const [topMode, setTopMode] = useState<TopMode>('ic50_recovery')
  const [labTab, setLabTab] = useState<LabTabKey>('data')
  const [loadingTargets, setLoadingTargets] = useState(true)
  const [targetModalOpen, setTargetModalOpen] = useState(false)
  const [jobs, setJobs] = useState<BackgroundJob[]>([])
  const [globalError, setGlobalError] = useState<string | null>(null)

  const refreshTargets = useCallback(async (preferredId?: number) => {
    try {
      const list = await api.listTargets()
      setTargets(list)
      setSelectedTargetId((prev) => {
        if (preferredId && list.some((t) => t.id === preferredId)) return preferredId
        if (prev && list.some((t) => t.id === prev)) return prev
        return list[0]?.id ?? null
      })
      setGlobalError(null)
    } catch (err) {
      setGlobalError(err instanceof Error ? err.message : 'Unable to connect to MolBench API server.')
    } finally {
      setLoadingTargets(false)
    }
  }, [])

  const refreshJobs = useCallback(async (targetId: number) => {
    try {
      const list = await api.listJobs(targetId)
      setJobs(list)
    } catch {
      // ignore transient polling error
    }
  }, [])

  useEffect(() => {
    void refreshTargets()
  }, [refreshTargets])

  useEffect(() => {
    if (!selectedTargetId) {
      setJobs([])
      return
    }
    void refreshJobs(selectedTargetId)
  }, [selectedTargetId, refreshJobs])

  const hasRunningJob = jobs.some((j) => j.status === 'queued' || j.status === 'running')
  useEffect(() => {
    if (!selectedTargetId || !hasRunningJob) return
    const timer = window.setInterval(async () => {
      const list = await api.listJobs(selectedTargetId)
      setJobs(list)
      const stillRunning = list.some((j) => j.status === 'queued' || j.status === 'running')
      if (!stillRunning) {
        void refreshTargets(selectedTargetId)
      }
    }, 2500)
    return () => window.clearInterval(timer)
  }, [selectedTargetId, hasRunningJob, refreshTargets])

  const selectedTarget = targets.find((t) => t.id === selectedTargetId) ?? null
  const latestJob = jobs[0] ?? null

  const handleDeleteTarget = async (id: number) => {
    if (!window.confirm('Delete this target along with all its measurements, models, and Boltz-2 predictions?')) {
      return
    }
    try {
      await api.deleteTarget(id)
      await refreshTargets()
    } catch (err) {
      setGlobalError(err instanceof Error ? err.message : 'Delete failed.')
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-[#F7F7F4] text-[#14171A] md:flex-row">
      {/* Left Laboratory Navigation Rail */}
      <aside className="flex w-full shrink-0 flex-col border-b border-[#E2E4DF] bg-white md:w-64 md:border-r md:border-b-0">
        <div className="flex items-center justify-between border-b border-[#EAECE7] px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#0D7A5F] text-white">
              <FlaskConical className="h-4 w-4" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-[#14171A]">MolBench</div>
              <div className="font-mono text-[10px] uppercase tracking-wider text-[#5A636E]">
                IC50 Recovery · QSAR · Boltz-2
              </div>
            </div>
          </div>
        </div>

        {/* Target Switcher */}
        <div className="border-b border-[#EAECE7] p-4">
          <div className="mb-1.5 flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[#5A636E]">
              Biological Target
            </span>
            <button
              type="button"
              onClick={() => setTargetModalOpen(true)}
              className="inline-flex items-center gap-0.5 text-[11px] font-medium text-[#0D7A5F] hover:underline"
            >
              <Plus className="h-3 w-3" /> New
            </button>
          </div>
          {targets.length > 0 ? (
            <select
              aria-label="Select biological target"
              value={selectedTargetId ?? ''}
              onChange={(e) => setSelectedTargetId(Number(e.target.value))}
              className="w-full rounded-md border border-[#D4D7D0] bg-[#FAFAF8] px-2.5 py-2 text-xs font-medium text-[#14171A] focus:border-[#0D7A5F] focus:outline-none"
            >
              {targets.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name} {t.uniprot_id ? `(${t.uniprot_id})` : ''}
                </option>
              ))}
            </select>
          ) : (
            <button
              type="button"
              onClick={() => setTargetModalOpen(true)}
              className="w-full rounded-md border border-dashed border-[#C7CBC2] bg-[#FAFAF8] px-3 py-2 text-xs font-medium text-[#5A636E] hover:border-[#0D7A5F] hover:text-[#0D7A5F]"
            >
              + Register First Target
            </button>
          )}
        </div>

        {/* Primary Mode Selector */}
        <nav className="flex-1 space-y-4 p-3" aria-label="Primary workspaces">
          <div>
            <div className="mb-1.5 px-2 text-[10px] font-semibold uppercase tracking-wider text-[#6B7280]">
              Primary Application
            </div>
            <button
              type="button"
              disabled={!selectedTarget}
              onClick={() => setTopMode('ic50_recovery')}
              className={`flex w-full items-start gap-2.5 rounded-lg px-3 py-2.5 text-left transition-colors disabled:opacity-40 ${
                topMode === 'ic50_recovery'
                  ? 'bg-[#0D7A5F] text-white'
                  : 'text-[#374151] hover:bg-[#F4F5F1] hover:text-[#14171A]'
              }`}
            >
              <Microscope className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <div className="text-xs font-semibold">In-Silico IC50 Recovery</div>
                <div
                  className={`text-[10px] leading-tight ${
                    topMode === 'ic50_recovery' ? 'text-white/80' : 'text-[#6B7280]'
                  }`}
                >
                  Predict missing IC50 without wet-lab assay
                </div>
              </div>
            </button>
          </div>

          <div>
            <div className="mb-1.5 px-2 text-[10px] font-semibold uppercase tracking-wider text-[#6B7280]">
              QSAR Lab &amp; Validation Suite
            </div>
            <div className="space-y-1">
              {(
                [
                  ['predictor', 'Single Predictor', Sparkles],
                  ['data', 'Data & Lab Registry', Database],
                  ['models', 'Model & Tuning', Cpu],
                  ['benchmark', 'Boltz-2 & Benchmark', Scale],
                ] as const
              ).map(([key, label, Icon]) => {
                const active = topMode === 'qsar_lab' && labTab === key
                return (
                  <button
                    key={key}
                    type="button"
                    disabled={!selectedTarget}
                    onClick={() => {
                      setTopMode('qsar_lab')
                      setLabTab(key)
                    }}
                    className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs font-medium transition-colors disabled:opacity-40 ${
                      active
                        ? 'bg-[#EBF7F3] text-[#0B5D48]'
                        : 'text-[#374151] hover:bg-[#F4F5F1] hover:text-[#14171A]'
                    }`}
                  >
                    <span className="flex items-center gap-2.5">
                      <Icon className="h-4 w-4" />
                      {label}
                    </span>
                    {key === 'models' && selectedTarget && selectedTarget.new_lab_records_since_last_train > 0 && (
                      <span className="rounded-full bg-[#0D7A5F] px-1.5 py-0.5 font-mono text-[10px] text-white">
                        +{selectedTarget.new_lab_records_since_last_train}
                      </span>
                    )}
                  </button>
                )
              })}
            </div>
          </div>
        </nav>

        {/* Active Target Metadata Footer */}
        {selectedTarget && (
          <div className="border-t border-[#EAECE7] bg-[#FAFAF8] p-4 text-[11px]">
            <div className="flex items-center justify-between">
              <span className="font-mono text-[#5A636E]">
                {selectedTarget.chembl_target_id || 'Custom Target'}
              </span>
              <button
                type="button"
                onClick={() => handleDeleteTarget(selectedTarget.id)}
                title="Delete target"
                className="text-[#9CA3AF] hover:text-[#C0392B]"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
            <div className="mt-2 space-y-1 text-[#5A636E]">
              <div className="flex justify-between">
                <span>Training records</span>
                <span className="font-mono tabular-nums text-[#14171A]">{selectedTarget.total_measurements}</span>
              </div>
              <div className="flex justify-between">
                <span>FASTA sequence</span>
                <span className="font-mono tabular-nums text-[#14171A]">
                  {selectedTarget.has_sequence ? `${selectedTarget.sequence_length} aa` : 'Missing'}
                </span>
              </div>
              <div className="flex justify-between">
                <span>Murcko RMSE</span>
                <span className="font-mono tabular-nums text-[#0D7A5F]">
                  {selectedTarget.active_model_scaffold_rmse !== null
                    ? selectedTarget.active_model_scaffold_rmse.toFixed(3)
                    : '—'}
                </span>
              </div>
            </div>
          </div>
        )}
      </aside>

      {/* Main Content Workspace */}
      <main className="flex-1 overflow-x-hidden">
        {/* Top Instrumentation Header with Explicit Two-Mode Switcher */}
        <header className="border-b border-[#E2E4DF] bg-white px-6 py-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-lg font-semibold tracking-tight text-[#14171A]">
                {selectedTarget ? selectedTarget.name : 'Welcome to MolBench'}
              </h1>
              <p className="text-xs text-[#5A636E]">
                {selectedTarget
                  ? [
                      selectedTarget.organism,
                      selectedTarget.uniprot_id ? `UniProt ${selectedTarget.uniprot_id}` : null,
                      selectedTarget.chembl_target_id ? `ChEMBL ${selectedTarget.chembl_target_id}` : null,
                    ]
                      .filter(Boolean)
                      .join(' · ') || 'Biological assay target'
                  : 'In-Silico IC50 Recovery, QSAR Modeling & Boltz-2 Benchmarking Workbench.'}
              </p>
            </div>

            {latestJob && (latestJob.status === 'queued' || latestJob.status === 'running') && (
              <div className="inline-flex items-center gap-2 rounded-full border border-[#CBE7DF] bg-[#EBF7F3] px-3 py-1.5 text-xs text-[#0B5D48]">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                <span className="font-medium">{latestJob.progress_message || 'Background job running...'}</span>
              </div>
            )}
            {latestJob && latestJob.status === 'failed' && (
              <div className="inline-flex items-center gap-2 rounded-full border border-[#F5C6CB] bg-[#FDF3F2] px-3 py-1.5 text-xs text-[#A62B20]">
                <span>Last job failed: {latestJob.error_message?.slice(0, 90)}</span>
              </div>
            )}
          </div>

          {/* Clear Two-Tab Mode Bar */}
          {selectedTarget && (
            <div className="mt-4 flex flex-wrap gap-2 border-t border-[#EAECE7] pt-3" role="tablist" aria-label="Workbench modes">
              <button
                type="button"
                role="tab"
                aria-selected={topMode === 'ic50_recovery'}
                onClick={() => setTopMode('ic50_recovery')}
                className={`inline-flex items-center gap-2 rounded-lg border px-3.5 py-2 text-xs font-semibold transition-colors ${
                  topMode === 'ic50_recovery'
                    ? 'border-[#0D7A5F] bg-[#EBF7F3] text-[#0B5D48]'
                    : 'border-[#E0E2DC] bg-[#FAFAF8] text-[#4B5563] hover:bg-[#F2F3EF]'
                }`}
              >
                <Microscope className="h-3.5 w-3.5" />
                Tab 1: In-Silico IC50 Recovery (No Wet-Lab IC50 Needed)
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={topMode === 'qsar_lab'}
                onClick={() => setTopMode('qsar_lab')}
                className={`inline-flex items-center gap-2 rounded-lg border px-3.5 py-2 text-xs font-semibold transition-colors ${
                  topMode === 'qsar_lab'
                    ? 'border-[#0D7A5F] bg-[#EBF7F3] text-[#0B5D48]'
                    : 'border-[#E0E2DC] bg-[#FAFAF8] text-[#4B5563] hover:bg-[#F2F3EF]'
                }`}
              >
                <Cpu className="h-3.5 w-3.5" />
                Tab 2: QSAR Model Lab, Data Curation &amp; Experimental Validation
              </button>
            </div>
          )}
        </header>

        <div className="mx-auto max-w-7xl p-6">
          {globalError && (
            <div className="mb-4 rounded-lg border border-[#F5C6CB] bg-[#FDF3F2] px-4 py-3 text-xs text-[#A62B20]">
              {globalError}
            </div>
          )}

          {loadingTargets ? (
            <div className="flex items-center justify-center py-24">
              <Loader2 className="h-6 w-6 animate-spin text-[#0D7A5F]" />
            </div>
          ) : !selectedTarget ? (
            <div className="mx-auto max-w-xl rounded-xl border border-[#E4E6E1] bg-white p-8 text-center">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-[#EBF7F3] text-[#0D7A5F]">
                <Dna className="h-6 w-6" />
              </div>
              <h2 className="mt-4 text-base font-semibold text-[#14171A]">
                Register a Biological Target to Begin
              </h2>
              <p className="mt-1.5 text-xs leading-relaxed text-[#5A636E]">
                Search any protein or enzyme by name via UniProtKB (for example,{' '}
                <code className="rounded bg-[#F2F3EF] px-1.5 py-0.5 font-mono text-[#14171A]">pancreatic lipase</code> or{' '}
                <code className="rounded bg-[#F2F3EF] px-1.5 py-0.5 font-mono text-[#14171A]">tyrosine kinase</code>) to sync public bioactivity data, train QSAR models, and recover missing IC50 estimates.
              </p>
              <button
                type="button"
                onClick={() => setTargetModalOpen(true)}
                className="mt-5 inline-flex items-center gap-1.5 rounded-md bg-[#0D7A5F] px-4 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-[#0A624C]"
              >
                <Plus className="h-4 w-4" />
                Register First Target
              </button>
            </div>
          ) : (
            <>
              {/* Compact Target KPI Strip */}
              <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
                <div className="rounded-lg border border-[#E4E6E1] bg-white px-4 py-3">
                  <span className="text-[11px] font-medium text-[#5A636E]">Active Champion</span>
                  <div className="mt-0.5 flex items-center gap-1.5 font-mono text-sm font-semibold text-[#14171A]">
                    <Activity className="h-3.5 w-3.5 text-[#0D7A5F]" />
                    {selectedTarget.active_model_algorithm ?? 'Untrained'}
                  </div>
                </div>
                <div className="rounded-lg border border-[#E4E6E1] bg-white px-4 py-3">
                  <span className="text-[11px] font-medium text-[#5A636E]">Murcko Scaffold R² / RMSE</span>
                  <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-[#0D7A5F]">
                    {selectedTarget.active_model_scaffold_r2 !== null && selectedTarget.active_model_scaffold_rmse !== null
                      ? `${selectedTarget.active_model_scaffold_r2.toFixed(3)} / ${selectedTarget.active_model_scaffold_rmse.toFixed(3)}`
                      : '—'}
                  </div>
                </div>
                <div className="rounded-lg border border-[#E4E6E1] bg-white px-4 py-3">
                  <span className="text-[11px] font-medium text-[#5A636E]">Curated Bioactivity Records</span>
                  <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-[#14171A]">
                    {selectedTarget.total_measurements} ({selectedTarget.chembl_count} ChEMBL + {selectedTarget.lab_count} imported/lab)
                  </div>
                </div>
                <div className="rounded-lg border border-[#E4E6E1] bg-white px-4 py-3">
                  <span className="text-[11px] font-medium text-[#5A636E]">Benchmark / Boltz-2 Records</span>
                  <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-[#14171A]">
                    {selectedTarget.benchmark_count} / {selectedTarget.boltz_count}
                  </div>
                </div>
              </div>

              {topMode === 'ic50_recovery' ? (
                <IC50EstimatorPage
                  target={selectedTarget}
                  onSwitchToLab={(sub) => {
                    setTopMode('qsar_lab')
                    if (sub) setLabTab(sub)
                  }}
                />
              ) : (
                <div className="space-y-6">
                  {/* Tab 2 Scope / Inputs / Outputs Explainer Banner */}
                  <section className="rounded-xl border border-[#D9DCE3] bg-white p-5">
                    <div className="flex items-start gap-2.5 border-b border-[#EAECE7] pb-3.5">
                      <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[#EEF2F6] text-[#1D4E7A]">
                        <Info className="h-4 w-4" />
                      </div>
                      <div>
                        <h2 className="text-sm font-semibold text-[#14171A]">
                          QSAR Model Lab &amp; Experimental Validation — Scope, Inputs &amp; Outputs
                        </h2>
                        <p className="mt-0.5 text-xs leading-relaxed text-[#4B5563]">
                          Use this workspace to <strong>build, tune, and continuously improve</strong> target-specific QSAR models from curated public or in-house <code className="font-mono">IC50</code> datasets, generate Google Colab GPU packs for <strong>Boltz-2</strong>, and quantitatively benchmark all computational methods against <strong>confirmed wet-lab IC50 measurements</strong>.
                        </p>
                      </div>
                    </div>

                    <div className="mt-4 grid grid-cols-1 gap-3.5 md:grid-cols-3">
                      <div className="rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-3.5">
                        <span className="text-[11px] font-semibold uppercase tracking-wider text-[#1D4E7A]">
                          1. Problem Solved
                        </span>
                        <p className="mt-1.5 text-xs leading-relaxed text-[#374151]">
                          Model training, hyperparameter optimization, continuous active retraining from new lab data, and four-way accuracy benchmarking (MAE) once experimental ground-truth <code className="font-mono">IC50</code> values become available.
                        </p>
                      </div>
                      <div className="rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-3.5">
                        <span className="text-[11px] font-semibold uppercase tracking-wider text-[#1D4E7A]">
                          2. What You Provide (Inputs)
                        </span>
                        <ul className="mt-1.5 space-y-1 text-xs text-[#374151]">
                          <li>• Protein target (<code className="font-mono">UniProtKB</code> / <code className="font-mono">ChEMBL</code>)</li>
                          <li>• Historical <code className="font-mono">ChEMBL</code> sync or CSV / wet-lab <code className="font-mono">IC50</code></li>
                          <li>• Optional <code className="font-mono">AutoDock</code> &amp; <code className="font-mono">Boltz-2</code> <code className="font-mono">affinity_*.json</code></li>
                        </ul>
                      </div>
                      <div className="rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-3.5">
                        <span className="text-[11px] font-semibold uppercase tracking-wider text-[#1D4E7A]">
                          3. What It Produces (Outputs)
                        </span>
                        <ul className="mt-1.5 space-y-1 text-xs text-[#374151]">
                          <li>• Murcko-validated <code className="font-mono">RF</code> / <code className="font-mono">XGBoost</code> / <code className="font-mono">LightGBM</code> models</li>
                          <li>• Champion/Challenger auto-retraining &amp; versioning</li>
                          <li>• <code className="font-mono">Boltz-2</code> Colab ZIP pack &amp; 4-way benchmark CSV</li>
                        </ul>
                      </div>
                    </div>

                    {/* Sub-navigation pills for Tab 2 */}
                    <div className="mt-4 flex flex-wrap gap-2 border-t border-[#EAECE7] pt-3.5">
                      {(
                        [
                          ['data', 'Data & Lab Registry', Database],
                          ['models', 'Model & Tuning', Cpu],
                          ['benchmark', 'Boltz-2 & Benchmark', Scale],
                          ['predictor', 'Single Predictor', Sparkles],
                        ] as const
                      ).map(([key, label, Icon]) => (
                        <button
                          key={key}
                          type="button"
                          onClick={() => setLabTab(key)}
                          className={`inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                            labTab === key
                              ? 'border-[#14171A] bg-[#14171A] text-white'
                              : 'border-[#D4D7D0] bg-white text-[#374151] hover:bg-[#F7F7F4]'
                          }`}
                        >
                          <Icon className="h-3.5 w-3.5" />
                          {label}
                        </button>
                      ))}
                    </div>
                  </section>

                  {labTab === 'predictor' && (
                    <PredictorPage
                      target={selectedTarget}
                      onSavedToRegistry={() => void refreshTargets(selectedTarget.id)}
                      onNavigateTab={(tab) => setLabTab(tab)}
                    />
                  )}
                  {labTab === 'data' && (
                    <DataRegistryPage
                      target={selectedTarget}
                      onDataChanged={() => void refreshTargets(selectedTarget.id)}
                      onJobStarted={() => void refreshJobs(selectedTarget.id)}
                    />
                  )}
                  {labTab === 'models' && (
                    <ModelsPage
                      target={selectedTarget}
                      activeJobs={jobs}
                      onJobStarted={() => void refreshJobs(selectedTarget.id)}
                      onModelsChanged={() => void refreshTargets(selectedTarget.id)}
                    />
                  )}
                  {labTab === 'benchmark' && (
                    <BenchmarkPage
                      target={selectedTarget}
                      onBoltzChanged={() => void refreshTargets(selectedTarget.id)}
                    />
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </main>

      <TargetModal
        open={targetModalOpen}
        onClose={() => setTargetModalOpen(false)}
        onCreated={(created) => {
          void refreshTargets(created.id)
          setTopMode('qsar_lab')
          setLabTab('data')
        }}
      />
    </div>
  )
}
