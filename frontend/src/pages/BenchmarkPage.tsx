import { useCallback, useEffect, useState } from 'react'
import { Download, FileUp, Loader2, PackageOpen, Scale } from 'lucide-react'
import { api, type BenchmarkSummary, type TargetSummary } from '../api/client'

interface BenchmarkPageProps {
  target: TargetSummary
  onBoltzChanged: () => void
}

export function BenchmarkPage({ target, onBoltzChanged }: BenchmarkPageProps) {
  const [summary, setSummary] = useState<BenchmarkSummary | null>(null)
  const [benchmarkOnly, setBenchmarkOnly] = useState(false)
  const [loading, setLoading] = useState(false)

  // Boltz-2 Upload / Manual Import state
  const [selectedSmiles, setSelectedSmiles] = useState('')
  const [selectedName, setSelectedName] = useState('')
  const [manualValue, setManualValue] = useState('')
  const [manualProb, setManualProb] = useState('')
  const [uploading, setUploading] = useState(false)
  const [feedback, setFeedback] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null)

  const loadBenchmark = useCallback(async () => {
    setLoading(true)
    try {
      const data = await api.getBenchmark(target.id, benchmarkOnly)
      setSummary(data)
      if (!selectedSmiles && data.rows.length > 0) {
        setSelectedSmiles(data.rows[0].canonical_smiles)
        setSelectedName(data.rows[0].compound_name ?? '')
      }
    } catch (err) {
      setFeedback({ kind: 'err', text: err instanceof Error ? err.message : 'Failed to load benchmark.' })
    } finally {
      setLoading(false)
    }
  }, [target.id, benchmarkOnly, selectedSmiles])

  useEffect(() => {
    void loadBenchmark()
  }, [loadBenchmark])

  const handleJsonUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file || !selectedSmiles.trim()) {
      setFeedback({ kind: 'err', text: 'Select or enter a compound SMILES before uploading affinity_*.json.' })
      e.target.value = ''
      return
    }
    setUploading(true)
    setFeedback(null)
    try {
      const res = await api.uploadBoltzJson(target.id, selectedSmiles.trim(), selectedName.trim(), file)
      setFeedback({
        kind: 'ok',
        text: `Imported Boltz-2 output (${res.source_filename}): pIC50=${res.predicted_pic50.toFixed(3)}, IC50=${res.predicted_ic50_nm.toFixed(1)} nM.`,
      })
      await loadBenchmark()
      onBoltzChanged()
    } catch (err) {
      setFeedback({ kind: 'err', text: err instanceof Error ? err.message : 'Failed to parse Boltz-2 JSON.' })
    } finally {
      setUploading(false)
      e.target.value = ''
    }
  }

  const handleManualImport = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedSmiles.trim() || !manualValue.trim()) return
    setUploading(true)
    setFeedback(null)
    try {
      const res = await api.importBoltzManual(target.id, {
        compound_name: selectedName.trim() || null,
        smiles: selectedSmiles.trim(),
        affinity_pred_value: Number(manualValue),
        affinity_probability_binary: manualProb.trim() ? Number(manualProb) : null,
      })
      setManualValue('')
      setManualProb('')
      setFeedback({
        kind: 'ok',
        text: `Saved Boltz-2 score: pIC50=${res.predicted_pic50.toFixed(3)} (IC50=${res.predicted_ic50_um.toFixed(4)} µM).`,
      })
      await loadBenchmark()
      onBoltzChanged()
    } catch (err) {
      setFeedback({ kind: 'err', text: err instanceof Error ? err.message : 'Could not save Boltz-2 value.' })
    } finally {
      setUploading(false)
    }
  }

  const rows = summary?.rows ?? []

  return (
    <div className="space-y-6">
      {/* Boltz-2 Colab Export + JSON Ingest Cards */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="flex flex-col justify-between rounded-xl border border-[#E4E6E1] bg-white p-5 lg:col-span-5">
          <div>
            <div className="flex items-center gap-2">
              <PackageOpen className="h-4 w-4 text-[#0D7A5F]" />
              <h2 className="text-sm font-semibold text-[#14171A]">Boltz-2 Colab GPU Pack</h2>
            </div>
            <p className="mt-1 text-xs text-[#5A636E]">
              Because this server runs on CPU, download a ready ZIP containing valid Boltz-2 <code className="font-mono">YAML</code> files (using target FASTA sequence) and an executable <code className="font-mono">run_boltz2_colab.ipynb</code> notebook for Google Colab T4 GPU.
            </p>
            {!target.has_sequence && (
              <p className="mt-2 rounded bg-[#FDF8EC] px-2.5 py-1.5 text-[11px] text-[#8E5713]">
                Missing target protein sequence — edit target or resolve UniProt/ChEMBL first.
              </p>
            )}
          </div>
          <div className="mt-4 flex flex-wrap gap-2 border-t border-[#EAECE7] pt-3">
            <a
              href={`/api/targets/${target.id}/boltz/colab-bundle?benchmark_only=${benchmarkOnly ? 'true' : 'false'}`}
              className={`inline-flex items-center gap-1.5 rounded-md bg-[#0D7A5F] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#0A624C] ${
                !target.has_sequence || rows.length === 0 ? 'pointer-events-none opacity-45' : ''
              }`}
            >
              <Download className="h-3.5 w-3.5" />
              Download Colab ZIP ({rows.length} compounds)
            </a>
          </div>
        </div>

        <div className="rounded-xl border border-[#E4E6E1] bg-white p-5 lg:col-span-7">
          <h2 className="text-sm font-semibold text-[#14171A]">Import Boltz-2 Affinity Result</h2>
          <p className="mt-0.5 text-xs text-[#5A636E]">
            Upload <code className="font-mono">affinity_*.json</code> from Colab or enter <code className="font-mono">affinity_pred_value = log10(IC50 in µM)</code>. Automatically converts via <code className="font-mono">pIC50 = 6 - y</code>.
          </p>

          <form onSubmit={handleManualImport} className="mt-3 space-y-3">
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              <div>
                <label htmlFor="boltz-compound" className="block text-[11px] font-medium text-[#374151]">
                  Registered Compound
                </label>
                <select
                  id="boltz-compound"
                  value={selectedSmiles}
                  onChange={(e) => {
                    setSelectedSmiles(e.target.value)
                    const match = rows.find((r) => r.canonical_smiles === e.target.value)
                    setSelectedName(match?.compound_name ?? '')
                  }}
                  className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 text-xs focus:border-[#0D7A5F] focus:outline-none"
                >
                  <option value="">-- Select or type SMILES below --</option>
                  {rows.map((r) => (
                    <option key={r.measurement_id} value={r.canonical_smiles}>
                      {r.compound_name || r.canonical_smiles.slice(0, 32)}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="boltz-smiles" className="block text-[11px] font-medium text-[#374151]">
                  Target SMILES *
                </label>
                <input
                  id="boltz-smiles"
                  type="text"
                  required
                  value={selectedSmiles}
                  onChange={(e) => setSelectedSmiles(e.target.value)}
                  placeholder="Canonical SMILES"
                  className="mt-1 w-full rounded-md border border-[#D4D7D0] px-2.5 py-1.5 font-mono text-xs focus:border-[#0D7A5F] focus:outline-none"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-end gap-2.5">
              <div className="w-40">
                <label htmlFor="boltz-val" className="block text-[11px] font-medium text-[#374151]">
                  log10(IC50 µM)
                </label>
                <input
                  id="boltz-val"
                  type="number"
                  step="any"
                  value={manualValue}
                  onChange={(e) => setManualValue(e.target.value)}
                  placeholder="e.g. -1.24"
                  className="mt-1 w-full rounded-md border border-[#D4D7D0] px-2.5 py-1.5 font-mono text-xs tabular-nums focus:border-[#0D7A5F] focus:outline-none"
                />
              </div>
              <div className="w-32">
                <label htmlFor="boltz-prob" className="block text-[11px] font-medium text-[#374151]">
                  P(bind) [0..1]
                </label>
                <input
                  id="boltz-prob"
                  type="number"
                  step="any"
                  min="0"
                  max="1"
                  value={manualProb}
                  onChange={(e) => setManualProb(e.target.value)}
                  placeholder="e.g. 0.89"
                  className="mt-1 w-full rounded-md border border-[#D4D7D0] px-2.5 py-1.5 font-mono text-xs tabular-nums focus:border-[#0D7A5F] focus:outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={uploading || !manualValue.trim() || !selectedSmiles.trim()}
                className="rounded-md bg-[#14171A] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#2B3137] disabled:opacity-45"
              >
                Save Score
              </button>
              <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-[#0D7A5F] bg-white px-3 py-1.5 text-xs font-medium text-[#0D7A5F] hover:bg-[#EBF7F3]">
                {uploading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileUp className="h-3.5 w-3.5" />}
                Upload affinity_*.json
                <input type="file" accept=".json,application/json" onChange={handleJsonUpload} className="sr-only" />
              </label>
            </div>
          </form>
        </div>
      </section>

      {feedback && (
        <div
          className={`rounded-md border px-3.5 py-2.5 text-xs ${
            feedback.kind === 'ok'
              ? 'border-[#CBE7DF] bg-[#EBF7F3] text-[#0B5D48]'
              : 'border-[#F5C6CB] bg-[#FDF3F2] text-[#A62B20]'
          }`}
        >
          {feedback.text}
        </div>
      )}

      {/* Summary MAE Comparison Strip */}
      <section className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="rounded-xl border border-[#E4E6E1] bg-white p-4">
          <span className="text-[11px] font-medium uppercase tracking-wider text-[#6B7280]">Active QSAR Model</span>
          <div className="mt-1 font-mono text-lg font-semibold text-[#14171A]">
            {summary?.active_model_algorithm ?? 'Not Trained'}
          </div>
          <span className="font-mono text-[11px] text-[#5A636E]">{summary?.active_model_version ?? '—'}</span>
        </div>
        <div className="rounded-xl border border-[#E4E6E1] bg-white p-4">
          <span className="text-[11px] font-medium uppercase tracking-wider text-[#6B7280]">
            QSAR MAE vs Wet-Lab (pIC50)
          </span>
          <div className="mt-1 font-mono text-2xl font-semibold tabular-nums text-[#0D7A5F]">
            {summary?.qsar_mae_vs_wet_lab !== null && summary?.qsar_mae_vs_wet_lab !== undefined
              ? summary.qsar_mae_vs_wet_lab.toFixed(3)
              : '—'}
          </div>
          <span className="text-[11px] text-[#5A636E]">Lower is closer to laboratory assay</span>
        </div>
        <div className="rounded-xl border border-[#E4E6E1] bg-white p-4">
          <span className="text-[11px] font-medium uppercase tracking-wider text-[#6B7280]">
            Boltz-2 MAE vs Wet-Lab (pIC50)
          </span>
          <div className="mt-1 font-mono text-2xl font-semibold tabular-nums text-[#14171A]">
            {summary?.boltz_mae_vs_wet_lab !== null && summary?.boltz_mae_vs_wet_lab !== undefined
              ? summary.boltz_mae_vs_wet_lab.toFixed(3)
              : '—'}
          </div>
          <span className="text-[11px] text-[#5A636E]">MIT Foundation Model Co-Folding</span>
        </div>
      </section>

      {/* Unified 4-Way Benchmark Table */}
      <section className="rounded-xl border border-[#E4E6E1] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#EAECE7] px-5 py-3.5">
          <div className="flex items-center gap-2">
            <Scale className="h-4 w-4 text-[#0D7A5F]" />
            <h2 id="benchmark-table-title" className="text-sm font-semibold text-[#14171A]">
              Unified Method Benchmark (Wet-Lab vs QSAR vs Boltz-2 vs AutoDock)
            </h2>
          </div>
          <div className="flex items-center gap-3">
            <label className="inline-flex items-center gap-1.5 text-xs text-[#374151]">
              <input
                type="checkbox"
                checked={benchmarkOnly}
                onChange={(e) => setBenchmarkOnly(e.target.checked)}
                className="rounded accent-[#0D7A5F]"
              />
              Held-out benchmark compounds only
            </label>
            <a
              href={`/api/targets/${target.id}/benchmark/export-csv?benchmark_only=${benchmarkOnly ? 'true' : 'false'}`}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#D4D7D0] bg-white px-3 py-1.5 text-xs font-medium text-[#14171A] hover:bg-[#F7F7F4]"
            >
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </a>
          </div>
        </div>

        <div tabIndex={0} role="region" aria-labelledby="benchmark-table-title" className="table-wrapper">
          <table className="data-table text-left text-xs">
            <thead>
              <tr className="bg-[#FAFAF8] text-[11px] font-semibold uppercase tracking-wider text-[#5A636E]">
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5">Compound</th>
                <th scope="col" className="border-b border-[#EAECE7] px-3 py-2.5 text-right">Wet-Lab pIC50</th>
                <th scope="col" className="border-b border-[#EAECE7] px-3 py-2.5 text-right">QSAR pIC50</th>
                <th scope="col" className="border-b border-[#EAECE7] px-3 py-2.5 text-right">Boltz-2 pIC50</th>
                <th scope="col" className="border-b border-[#EAECE7] px-3 py-2.5 text-right">Boltz P(bind)</th>
                <th scope="col" className="border-b border-[#EAECE7] px-3 py-2.5 text-right">AutoDock</th>
                <th scope="col" className="border-b border-[#EAECE7] px-3 py-2.5 text-right">AD Sim</th>
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5 text-right">Ro5 / QED</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F0F1EC]">
              {loading ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center">
                    <Loader2 className="mx-auto h-5 w-5 animate-spin text-[#0D7A5F]" />
                  </td>
                </tr>
              ) : rows.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-[#6B7280]">
                    No researcher compounds registered yet. Add compounds in the Data &amp; Lab Entry workspace to populate this benchmark.
                  </td>
                </tr>
              ) : (
                rows.map((r) => (
                  <tr key={r.measurement_id} className="hover:bg-[#FAFAF8]">
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-1.5 font-medium text-[#14171A]">
                        <span>{r.compound_name || `Compound #${r.measurement_id}`}</span>
                        {r.is_benchmark_compound && (
                          <span className="rounded bg-[#FEF6E6] px-1.5 py-0.5 text-[9px] font-semibold uppercase text-[#9A5B0B]">
                            Bench
                          </span>
                        )}
                      </div>
                      <div className="max-w-[200px] truncate font-mono text-[10px] text-[#6B7280]" title={r.canonical_smiles}>
                        {r.canonical_smiles}
                      </div>
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono font-semibold tabular-nums text-[#14171A]">
                      {r.wet_lab_pic50 !== null ? r.wet_lab_pic50.toFixed(3) : '—'}
                      {r.wet_lab_ic50_nm !== null && (
                        <div className="text-[10px] font-normal text-[#6B7280]">{r.wet_lab_ic50_nm.toFixed(1)} nM</div>
                      )}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono tabular-nums text-[#0D7A5F]">
                      {r.qsar_pic50 !== null ? r.qsar_pic50.toFixed(3) : '—'}
                      {r.qsar_abs_error_pic50 !== null && (
                        <div className="text-[10px] text-[#5A636E]">err {r.qsar_abs_error_pic50.toFixed(2)}</div>
                      )}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono tabular-nums text-[#14171A]">
                      {r.boltz_pic50 !== null ? r.boltz_pic50.toFixed(3) : '—'}
                      {r.boltz_abs_error_pic50 !== null && (
                        <div className="text-[10px] text-[#5A636E]">err {r.boltz_abs_error_pic50.toFixed(2)}</div>
                      )}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono tabular-nums text-[#374151]">
                      {r.boltz_probability !== null ? `${(r.boltz_probability * 100).toFixed(1)}%` : '—'}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono tabular-nums text-[#374151]">
                      {r.autodock_affinity_kcal !== null ? `${r.autodock_affinity_kcal.toFixed(2)} kcal` : '—'}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono tabular-nums text-[#5A636E]">
                      {r.qsar_max_tanimoto !== null ? `${(r.qsar_max_tanimoto * 100).toFixed(0)}%` : '—'}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                      <span className={r.lipinski_pass ? 'text-[#0D7A5F]' : 'text-[#C0392B]'}>
                        {r.lipinski_pass ? 'Pass' : 'Fail'}
                      </span>{' '}
                      <span className="text-[#6B7280]">/ {r.qed.toFixed(2)}</span>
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
