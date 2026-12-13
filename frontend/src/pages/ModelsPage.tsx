import { useCallback, useEffect, useState } from 'react'
import {
  Award,
  CheckCircle2,
  Cpu,
  Loader2,
  Play,
  RefreshCw,
  SlidersHorizontal,
} from 'lucide-react'
import { api, type BackgroundJob, type ModelRun, type TargetSummary } from '../api/client'

interface ModelsPageProps {
  target: TargetSummary
  activeJobs: BackgroundJob[]
  onJobStarted: (jobId: number) => void
  onModelsChanged: () => void
}

export function ModelsPage({ target, activeJobs, onJobStarted, onModelsChanged }: ModelsPageProps) {
  const [runs, setRuns] = useState<ModelRun[]>([])
  const [loading, setLoading] = useState(false)

  const [tuneHyperparams, setTuneHyperparams] = useState(true)
  const [nIter, setNIter] = useState(12)
  const [excludeBenchmark, setExcludeBenchmark] = useState(true)
  const [autoPromote, setAutoPromote] = useState(true)

  const [autoThreshold, setAutoThreshold] = useState(target.auto_retrain_threshold)
  const [savingThreshold, setSavingThreshold] = useState(false)
  const [launching, setLaunching] = useState(false)
  const [promotingId, setPromotingId] = useState<number | null>(null)
  const [message, setMessage] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null)

  useEffect(() => {
    setAutoThreshold(target.auto_retrain_threshold)
  }, [target.auto_retrain_threshold])

  const loadRuns = useCallback(async () => {
    setLoading(true)
    try {
      const data = await api.listModelRuns(target.id)
      setRuns(data)
    } catch (err) {
      setMessage({ kind: 'err', text: err instanceof Error ? err.message : 'Failed to load model runs.' })
    } finally {
      setLoading(false)
    }
  }, [target.id])

  useEffect(() => {
    void loadRuns()
  }, [loadRuns, target.active_model_version])

  const handleTrain = async () => {
    setLaunching(true)
    setMessage(null)
    try {
      const job = await api.startTraining(target.id, {
        tune_hyperparameters: tuneHyperparams,
        n_iter_search: nIter,
        exclude_benchmark_from_training: excludeBenchmark,
        auto_promote: autoPromote,
      })
      onJobStarted(job.id)
      setMessage({ kind: 'ok', text: `Training job #${job.id} started on server.` })
    } catch (err) {
      setMessage({ kind: 'err', text: err instanceof Error ? err.message : 'Could not start training.' })
    } finally {
      setLaunching(false)
    }
  }

  const handlePromote = async (runId: number) => {
    setPromotingId(runId)
    setMessage(null)
    try {
      await api.promoteModel(target.id, runId)
      setMessage({ kind: 'ok', text: 'Champion model updated. Real-time inference now serves this version.' })
      await loadRuns()
      onModelsChanged()
    } catch (err) {
      setMessage({ kind: 'err', text: err instanceof Error ? err.message : 'Promotion failed.' })
    } finally {
      setPromotingId(null)
    }
  }

  const handleSaveThreshold = async () => {
    setSavingThreshold(true)
    setMessage(null)
    try {
      await api.updateTarget(target.id, { auto_retrain_threshold: autoThreshold })
      setMessage({ kind: 'ok', text: 'Continuous-learning auto-retrain threshold saved.' })
      onModelsChanged()
    } catch (err) {
      setMessage({ kind: 'err', text: err instanceof Error ? err.message : 'Failed to update setting.' })
    } finally {
      setSavingThreshold(false)
    }
  }

  const activeRun = runs.find((r) => r.is_active) ?? null
  const isTrainingRunning = activeJobs.some(
    (j) => j.target_id === target.id && j.job_type === 'train_model' && (j.status === 'queued' || j.status === 'running'),
  )

  return (
    <div className="space-y-6">
      {/* Continuous Learning Alert */}
      {target.new_lab_records_since_last_train > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#CBE7DF] bg-[#EBF7F3] px-4 py-3">
          <div className="flex items-center gap-2 text-xs text-[#0B5D48]">
            <RefreshCw className="h-4 w-4 shrink-0" />
            <span>
              <strong className="font-mono">{target.new_lab_records_since_last_train}</strong> new validated researcher lab record(s) collected since the last model run. Retrain to incorporate them into the active QSAR model.
            </span>
          </div>
          <button
            type="button"
            onClick={handleTrain}
            disabled={launching || isTrainingRunning}
            className="rounded-md bg-[#0D7A5F] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#0A624C] disabled:opacity-50"
          >
            Retrain Now
          </button>
        </div>
      )}

      {/* Training Controls + Auto-Retrain Policy */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="rounded-xl border border-[#E4E6E1] bg-white p-5 lg:col-span-8">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-[#14171A]">Train &amp; Tune QSAR Pipeline</h2>
              <p className="mt-0.5 text-xs text-[#5A636E]">
                Tunes 6 diverse families (Random Forest, ExtraTrees, XGBoost, LightGBM, Tanimoto-SVR, Bayesian Tanimoto-GPR) + a learned RidgeCV Stacking Ensemble on 2227-D ECFP4 + MACCS + physicochemical descriptors using Scaffold-Grouped CV, and calibrates Adaptive Conformal 95% intervals.
              </p>
            </div>
            <Cpu className="h-5 w-5 text-[#0D7A5F]" />
          </div>

          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="flex items-start gap-2 rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-3 text-xs">
              <input
                type="checkbox"
                checked={tuneHyperparams}
                onChange={(e) => setTuneHyperparams(e.target.checked)}
                className="mt-0.5 rounded accent-[#0D7A5F]"
              />
              <span>
                <strong className="block font-medium text-[#14171A]">Hyperparameter Tuning (CV)</strong>
                <span className="text-[#5A636E]">Runs 3-fold RandomizedSearchCV per algorithm to optimize scaffold RMSE.</span>
              </span>
            </label>

            <label className="flex items-start gap-2 rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-3 text-xs">
              <input
                type="checkbox"
                checked={excludeBenchmark}
                onChange={(e) => setExcludeBenchmark(e.target.checked)}
                className="mt-0.5 rounded accent-[#0D7A5F]"
              />
              <span>
                <strong className="block font-medium text-[#14171A]">Exclude Benchmark Compounds</strong>
                <span className="text-[#5A636E]">Prevents data leakage for held-out wet-lab benchmark compounds.</span>
              </span>
            </label>
          </div>

          <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-[#EAECE7] pt-3.5">
            <div className="flex flex-wrap items-center gap-4 text-xs text-[#374151]">
              {tuneHyperparams && (
                <label className="inline-flex items-center gap-1.5">
                  <SlidersHorizontal className="h-3.5 w-3.5 text-[#5A636E]" />
                  <span>CV Iterations:</span>
                  <input
                    type="number"
                    min={3}
                    max={40}
                    value={nIter}
                    onChange={(e) => setNIter(Number(e.target.value))}
                    className="w-14 rounded border border-[#D4D7D0] px-2 py-1 font-mono text-xs tabular-nums"
                  />
                </label>
              )}
              <label className="inline-flex items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={autoPromote}
                  onChange={(e) => setAutoPromote(e.target.checked)}
                  className="rounded accent-[#0D7A5F]"
                />
                Auto-promote Challenger if RMSE improves
              </label>
            </div>

            <button
              type="button"
              onClick={handleTrain}
              disabled={launching || isTrainingRunning}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#0D7A5F] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#0A624C] disabled:opacity-50"
            >
              {launching || isTrainingRunning ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Play className="h-3.5 w-3.5" />
              )}
              {isTrainingRunning ? 'Training Running...' : 'Run Training Pipeline'}
            </button>
          </div>
        </div>

        {/* Continuous Learning Policy */}
        <div className="flex flex-col justify-between rounded-xl border border-[#E4E6E1] bg-white p-5 lg:col-span-4">
          <div>
            <h2 className="text-sm font-semibold text-[#14171A]">Self-Updating Policy</h2>
            <p className="mt-0.5 text-xs text-[#5A636E]">
              Automatically trigger a background retrain &amp; tune cycle once enough new validated lab IC50 records arrive.
            </p>
            <div className="mt-4">
              <label htmlFor="auto-retrain-input" className="block text-xs font-medium text-[#374151]">
                Auto-retrain every N new lab records (0 = off)
              </label>
              <div className="mt-1.5 flex gap-2">
                <input
                  id="auto-retrain-input"
                  type="number"
                  min={0}
                  max={1000}
                  value={autoThreshold}
                  onChange={(e) => setAutoThreshold(Number(e.target.value))}
                  className="w-24 rounded-md border border-[#D4D7D0] px-3 py-1.5 font-mono text-sm tabular-nums focus:border-[#0D7A5F] focus:outline-none"
                />
                <button
                  type="button"
                  onClick={handleSaveThreshold}
                  disabled={savingThreshold}
                  className="rounded-md border border-[#D4D7D0] bg-[#FAFAF8] px-3 py-1.5 text-xs font-medium text-[#14171A] hover:bg-[#F0F1EC]"
                >
                  {savingThreshold ? 'Saving...' : 'Save Policy'}
                </button>
              </div>
            </div>
          </div>

          <div className="mt-4 rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-3 text-xs">
            <div className="flex justify-between text-[#5A636E]">
              <span>Trainable ChEMBL records</span>
              <span className="font-mono font-medium tabular-nums text-[#14171A]">{target.chembl_count}</span>
            </div>
            <div className="mt-1 flex justify-between text-[#5A636E]">
              <span>Researcher records</span>
              <span className="font-mono font-medium tabular-nums text-[#14171A]">{target.lab_count}</span>
            </div>
            <div className="mt-1 flex justify-between text-[#5A636E]">
              <span>New since last train</span>
              <span className="font-mono font-semibold tabular-nums text-[#0D7A5F]">
                {target.new_lab_records_since_last_train}
              </span>
            </div>
          </div>
        </div>
      </section>

      {message && (
        <div
          className={`rounded-md border px-3.5 py-2.5 text-xs ${
            message.kind === 'ok'
              ? 'border-[#CBE7DF] bg-[#EBF7F3] text-[#0B5D48]'
              : 'border-[#F5C6CB] bg-[#FDF3F2] text-[#A62B20]'
          }`}
        >
          {message.text}
        </div>
      )}

      {/* Active Champion Leaderboard */}
      {activeRun && (
        <section className="rounded-xl border border-[#E4E6E1] bg-white p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Award className="h-4 w-4 text-[#0D7A5F]" />
              <h2 className="text-sm font-semibold text-[#14171A]">
                Active Champion Breakdown — {activeRun.version_tag} ({activeRun.best_algorithm})
              </h2>
            </div>
            <span className="font-mono text-xs text-[#5A636E]">
              {activeRun.n_total_molecules} unique molecules ({activeRun.n_chembl_records} ChEMBL + {activeRun.n_lab_records} lab)
            </span>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            {Object.entries(activeRun.leaderboard).map(([algo, metrics]) => {
              const isWinner = algo === activeRun.best_algorithm
              return (
                <div
                  key={algo}
                  className={`rounded-lg border p-3.5 ${
                    isWinner ? 'border-[#0D7A5F] bg-[#F5FBF9]' : 'border-[#EAECE7] bg-[#FAFAF8]'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-[#14171A]">{algo}</span>
                    {isWinner && (
                      <span className="rounded bg-[#0D7A5F] px-1.5 py-0.5 text-[10px] font-medium text-white">
                        Selected
                      </span>
                    )}
                  </div>
                  <div className="mt-3 grid grid-cols-2 gap-2 text-[11px]">
                    <div className="rounded border border-[#EAECE7] bg-white p-2">
                      <span className="block font-medium text-[#5A636E]">Murcko Scaffold</span>
                      <div className="mt-1 font-mono tabular-nums text-[#14171A]">R² {metrics.scaffold.r2.toFixed(3)}</div>
                      <div className="font-mono tabular-nums text-[#0D7A5F]">RMSE {metrics.scaffold.rmse.toFixed(3)}</div>
                      <div className="font-mono tabular-nums text-[#5A636E]">MAE {metrics.scaffold.mae.toFixed(3)}</div>
                    </div>
                    <div className="rounded border border-[#EAECE7] bg-white p-2">
                      <span className="block font-medium text-[#5A636E]">Random Split</span>
                      <div className="mt-1 font-mono tabular-nums text-[#14171A]">R² {metrics.random.r2.toFixed(3)}</div>
                      <div className="font-mono tabular-nums text-[#14171A]">RMSE {metrics.random.rmse.toFixed(3)}</div>
                      <div className="font-mono tabular-nums text-[#5A636E]">MAE {metrics.random.mae.toFixed(3)}</div>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        </section>
      )}

      {/* Version History Table */}
      <section className="rounded-xl border border-[#E4E6E1] bg-white">
        <div className="border-b border-[#EAECE7] px-5 py-3.5">
          <h2 id="models-history-title" className="text-sm font-semibold text-[#14171A]">
            Model Version Registry (Champion / Challenger)
          </h2>
        </div>
        <div tabIndex={0} role="region" aria-labelledby="models-history-title" className="table-wrapper">
          <table className="data-table text-left text-xs">
            <thead>
              <tr className="bg-[#FAFAF8] text-[11px] font-semibold uppercase tracking-wider text-[#5A636E]">
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5">Version</th>
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5">Algorithm</th>
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5 text-right">Molecules</th>
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5 text-right">Scaffold R²</th>
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5 text-right">Scaffold RMSE</th>
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5 text-right">Random R²</th>
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5">Status</th>
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F0F1EC]">
              {loading ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center">
                    <Loader2 className="mx-auto h-5 w-5 animate-spin text-[#0D7A5F]" />
                  </td>
                </tr>
              ) : runs.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-[#6B7280]">
                    No trained models yet. Sync ChEMBL or add at least 15 labeled compounds and run the training pipeline above.
                  </td>
                </tr>
              ) : (
                runs.map((run) => (
                  <tr key={run.id} className="hover:bg-[#FAFAF8]">
                    <td className="px-4 py-2.5 font-mono font-medium text-[#14171A]">{run.version_tag}</td>
                    <td className="px-4 py-2.5 text-[#374151]">{run.best_algorithm}</td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                      {run.n_total_molecules}
                      <span className="ml-1 text-[10px] text-[#6B7280]">(+{run.n_lab_records} lab)</span>
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">{run.scaffold_r2.toFixed(3)}</td>
                    <td className="px-4 py-2.5 text-right font-mono font-semibold tabular-nums text-[#0D7A5F]">
                      {run.scaffold_rmse.toFixed(3)}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">{run.random_r2.toFixed(3)}</td>
                    <td className="px-4 py-2.5">
                      {run.is_active ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-[#EBF7F3] px-2 py-0.5 text-[10px] font-semibold text-[#0B5D48]">
                          <CheckCircle2 className="h-3 w-3" />
                          Active Champion
                        </span>
                      ) : (
                        <span className="text-[11px] text-[#6B7280]" title={run.promotion_reason ?? ''}>
                          Challenger
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      {!run.is_active && (
                        <button
                          type="button"
                          onClick={() => handlePromote(run.id)}
                          disabled={promotingId === run.id}
                          className="rounded border border-[#D4D7D0] bg-white px-2.5 py-1 text-[11px] font-medium text-[#14171A] hover:bg-[#F2F3EF]"
                        >
                          {promotingId === run.id ? 'Promoting...' : 'Promote'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
