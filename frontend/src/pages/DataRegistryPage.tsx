import { useCallback, useEffect, useState } from 'react'
import {
  CloudDownload,
  Download,
  Loader2,
  Plus,
  Search,
  Trash2,
  Upload,
} from 'lucide-react'
import { api, type Measurement, type TargetSummary } from '../api/client'

interface DataRegistryPageProps {
  target: TargetSummary
  onDataChanged: () => void
  onJobStarted: (jobId: number) => void
}

export function DataRegistryPage({ target, onDataChanged, onJobStarted }: DataRegistryPageProps) {
  const [measurements, setMeasurements] = useState<Measurement[]>([])
  const [total, setTotal] = useState(0)
  const [sourceFilter, setSourceFilter] = useState<string>('researcher')
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(false)

  // Add compound form
  const [compoundName, setCompoundName] = useState('')
  const [smiles, setSmiles] = useState('')
  const [ic50Nm, setIc50Nm] = useState('')
  const [autodockKcal, setAutodockKcal] = useState('')
  const [source, setSource] = useState<'wet_lab' | 'candidate'>('wet_lab')
  const [isBenchmark, setIsBenchmark] = useState(false)
  const [includeInTrain, setIncludeInTrain] = useState(true)
  const [assayNotes, setAssayNotes] = useState('')
  const [submittedBy, setSubmittedBy] = useState('')

  const [submitting, setSubmitting] = useState(false)
  const [lookingUp, setLookingUp] = useState(false)
  const [syncing, setSyncing] = useState(false)
  const [importingCsv, setImportingCsv] = useState(false)
  const [feedback, setFeedback] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null)

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.listMeasurements(target.id, {
        source: sourceFilter === 'all' ? undefined : sourceFilter,
        search: search.trim() || undefined,
        limit: 100,
      })
      setMeasurements(res.items)
      setTotal(res.total)
    } catch (err) {
      setFeedback({ kind: 'err', text: err instanceof Error ? err.message : 'Failed to load measurements.' })
    } finally {
      setLoading(false)
    }
  }, [target.id, sourceFilter, search])

  useEffect(() => {
    void loadData()
  }, [loadData])

  const handleLookupPubChem = async () => {
    if (!compoundName.trim()) return
    setLookingUp(true)
    setFeedback(null)
    try {
      const res = await api.lookupPubChem(compoundName.trim())
      setSmiles(res.canonical_smiles)
      setFeedback({ kind: 'ok', text: `Resolved SMILES for ${res.query} (PubChem CID ${res.cid}).` })
    } catch (err) {
      setFeedback({ kind: 'err', text: err instanceof Error ? err.message : 'PubChem lookup failed.' })
    } finally {
      setLookingUp(false)
    }
  }

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    setFeedback(null)
    try {
      await api.createMeasurement(target.id, {
        compound_name: compoundName.trim() || null,
        smiles: smiles.trim(),
        source,
        is_benchmark_compound: isBenchmark,
        include_in_training: includeInTrain,
        ic50_nm: ic50Nm.trim() ? Number(ic50Nm) : null,
        autodock_affinity_kcal: autodockKcal.trim() ? Number(autodockKcal) : null,
        assay_notes: assayNotes.trim() || null,
        submitted_by: submittedBy.trim() || null,
      })
      setCompoundName('')
      setSmiles('')
      setIc50Nm('')
      setAutodockKcal('')
      setAssayNotes('')
      setFeedback({ kind: 'ok', text: 'Measurement recorded and validated with RDKit.' })
      await loadData()
      onDataChanged()
    } catch (err) {
      setFeedback({ kind: 'err', text: err instanceof Error ? err.message : 'Failed to save measurement.' })
    } finally {
      setSubmitting(false)
    }
  }

  const handleChemblSync = async () => {
    setSyncing(true)
    setFeedback(null)
    try {
      const job = await api.syncChembl(target.id, 3000)
      onJobStarted(job.id)
      setFeedback({ kind: 'ok', text: `ChEMBL sync job #${job.id} queued for ${target.chembl_target_id}.` })
    } catch (err) {
      setFeedback({ kind: 'err', text: err instanceof Error ? err.message : 'ChEMBL sync failed.' })
    } finally {
      setSyncing(false)
    }
  }

  const handleCsvUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setImportingCsv(true)
    setFeedback(null)
    try {
      const res = await api.importMeasurementsCsv(target.id, file)
      const retrainNote = res.auto_retrain_triggered
        ? ` Auto-retrain job #${res.auto_retrain_job_id} triggered!`
        : ''
      if (res.auto_retrain_job_id) onJobStarted(res.auto_retrain_job_id)
      setFeedback({
        kind: 'ok',
        text: `Imported ${res.inserted} record(s), skipped ${res.skipped_invalid}.${retrainNote}`,
      })
      await loadData()
      onDataChanged()
    } catch (err) {
      setFeedback({ kind: 'err', text: err instanceof Error ? err.message : 'CSV import failed.' })
    } finally {
      setImportingCsv(false)
      e.target.value = ''
    }
  }

  const handleDelete = async (id: number) => {
    try {
      await api.deleteMeasurement(target.id, id)
      await loadData()
      onDataChanged()
    } catch (err) {
      setFeedback({ kind: 'err', text: err instanceof Error ? err.message : 'Delete failed.' })
    }
  }

  return (
    <div className="space-y-6">
      {/* Top Action Bar: ChEMBL Historical Sync + CSV Import/Export */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="flex flex-col justify-between rounded-xl border border-[#E4E6E1] bg-white p-4 lg:col-span-7">
          <div>
            <h2 className="text-sm font-semibold text-[#14171A]">Historical ChEMBL Bioactivity Corpus</h2>
            <p className="mt-0.5 text-xs text-[#5A636E]">
              Pulls exact-relation (<code className="font-mono">=</code>) nanomolar <code className="font-mono">IC50</code> records from ChEMBL for{' '}
              <span className="font-mono font-medium text-[#14171A]">{target.chembl_target_id || 'no ChEMBL ID set'}</span> without overwriting researcher lab records.
            </p>
          </div>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[#EAECE7] pt-3">
            <div className="font-mono text-xs tabular-nums text-[#5A636E]">
              Synced records: <strong className="text-[#14171A]">{target.chembl_count}</strong>
            </div>
            <button
              type="button"
              onClick={handleChemblSync}
              disabled={syncing || !target.chembl_target_id}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#0D7A5F] px-3.5 py-2 text-xs font-medium text-white transition-colors hover:bg-[#0A624C] disabled:opacity-50"
            >
              {syncing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CloudDownload className="h-3.5 w-3.5" />}
              Sync ChEMBL IC50 Data
            </button>
          </div>
        </div>

        <div className="flex flex-col justify-between rounded-xl border border-[#E4E6E1] bg-white p-4 lg:col-span-5">
          <div>
            <h2 className="text-sm font-semibold text-[#14171A]">Batch CSV Import &amp; Export</h2>
            <p className="mt-0.5 text-xs text-[#5A636E]">
              Upload CSV with <code className="font-mono">smiles</code> and optional <code className="font-mono">compound_name, ic50_nm, autodock_affinity_kcal, is_benchmark_compound</code>.
            </p>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-[#EAECE7] pt-3">
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-[#D4D7D0] bg-white px-3 py-2 text-xs font-medium text-[#14171A] hover:bg-[#F7F7F4]">
              {importingCsv ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
              Import CSV
              <input type="file" accept=".csv,text/csv" onChange={handleCsvUpload} className="sr-only" />
            </label>
            <a
              href={`/api/targets/${target.id}/measurements/export-csv${sourceFilter !== 'all' ? `?source=${sourceFilter}` : ''}`}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#D4D7D0] bg-white px-3 py-2 text-xs font-medium text-[#14171A] hover:bg-[#F7F7F4]"
            >
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </a>
          </div>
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

      {/* Manual Compound / Wet-Lab Submission Form */}
      <section className="rounded-xl border border-[#E4E6E1] bg-white p-5">
        <h2 className="text-sm font-semibold text-[#14171A]">Register Compound / Wet-Lab Measurement</h2>
        <p className="mt-0.5 text-xs text-[#5A636E]">
          Add new experimental IC50 values, AutoDock binding affinities, or untested candidate molecules. Non-benchmark lab entries automatically feed the continuous-learning pipeline.
        </p>

        <form onSubmit={handleCreate} className="mt-4 space-y-3">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
            <div className="md:col-span-4">
              <label htmlFor="reg-name" className="block text-xs font-medium text-[#374151]">
                Compound Name
              </label>
              <div className="mt-1 flex gap-1.5">
                <input
                  id="reg-name"
                  type="text"
                  value={compoundName}
                  onChange={(e) => setCompoundName(e.target.value)}
                  placeholder="e.g. Orlistat"
                  className="w-full rounded-md border border-[#D4D7D0] px-2.5 py-1.5 text-sm focus:border-[#0D7A5F] focus:outline-none"
                />
                <button
                  type="button"
                  onClick={handleLookupPubChem}
                  disabled={lookingUp || !compoundName.trim()}
                  title="Auto-fill SMILES from PubChem"
                  className="inline-flex shrink-0 items-center gap-1 rounded-md border border-[#D4D7D0] bg-[#FAFAF8] px-2.5 py-1.5 text-xs font-medium text-[#374151] hover:bg-[#F0F1EC] disabled:opacity-40"
                >
                  {lookingUp ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Search className="h-3.5 w-3.5" />}
                  PubChem
                </button>
              </div>
            </div>

            <div className="md:col-span-8">
              <label htmlFor="reg-smiles" className="block text-xs font-medium text-[#374151]">
                SMILES *
              </label>
              <input
                id="reg-smiles"
                type="text"
                required
                value={smiles}
                onChange={(e) => setSmiles(e.target.value)}
                placeholder="Canonical or isomeric SMILES"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] px-2.5 py-1.5 font-mono text-sm focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <div>
              <label htmlFor="reg-ic50" className="block text-xs font-medium text-[#374151]">
                Wet-Lab IC50 (nM)
              </label>
              <input
                id="reg-ic50"
                type="number"
                step="any"
                min="0.0001"
                value={ic50Nm}
                onChange={(e) => setIc50Nm(e.target.value)}
                placeholder="Optional"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] px-2.5 py-1.5 font-mono text-sm tabular-nums focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="reg-dock" className="block text-xs font-medium text-[#374151]">
                AutoDock (kcal/mol)
              </label>
              <input
                id="reg-dock"
                type="number"
                step="any"
                value={autodockKcal}
                onChange={(e) => setAutodockKcal(e.target.value)}
                placeholder="e.g. -8.2"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] px-2.5 py-1.5 font-mono text-sm tabular-nums focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="reg-source" className="block text-xs font-medium text-[#374151]">
                Record Type
              </label>
              <select
                id="reg-source"
                value={source}
                onChange={(e) => setSource(e.target.value as 'wet_lab' | 'candidate')}
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 text-sm focus:border-[#0D7A5F] focus:outline-none"
              >
                <option value="wet_lab">Wet-Lab Measurement</option>
                <option value="candidate">Untested Candidate</option>
              </select>
            </div>
            <div>
              <label htmlFor="reg-by" className="block text-xs font-medium text-[#374151]">
                Researcher / Lab
              </label>
              <input
                id="reg-by"
                type="text"
                value={submittedBy}
                onChange={(e) => setSubmittedBy(e.target.value)}
                placeholder="Optional"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] px-2.5 py-1.5 text-sm focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="reg-notes" className="block text-xs font-medium text-[#374151]">
                Assay Notes
              </label>
              <input
                id="reg-notes"
                type="text"
                value={assayNotes}
                onChange={(e) => setAssayNotes(e.target.value)}
                placeholder="Protocol / solvent"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] px-2.5 py-1.5 text-sm focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <div className="flex flex-wrap items-center gap-4 text-xs text-[#374151]">
              <label className="inline-flex items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={isBenchmark}
                  onChange={(e) => {
                    setIsBenchmark(e.target.checked)
                    if (e.target.checked) setIncludeInTrain(false)
                  }}
                  className="rounded accent-[#0D7A5F]"
                />
                Mark as Held-Out Benchmark (prevents data leakage during QSAR training)
              </label>
              <label className="inline-flex items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={includeInTrain}
                  onChange={(e) => setIncludeInTrain(e.target.checked)}
                  className="rounded accent-[#0D7A5F]"
                />
                Include in QSAR training
              </label>
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#14171A] px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-[#2B3137] disabled:opacity-50"
            >
              {submitting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
              Add Record
            </button>
          </div>
        </form>
      </section>

      {/* Filterable Sticky Data Table */}
      <section className="rounded-xl border border-[#E4E6E1] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#EAECE7] px-5 py-3.5">
          <div className="flex items-center gap-2">
            <h2 id="measurements-table-title" className="text-sm font-semibold text-[#14171A]">
              Collected Measurements
            </h2>
            <span className="rounded-full bg-[#F2F3EF] px-2 py-0.5 font-mono text-[11px] tabular-nums text-[#4B5563]">
              {total}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-md border border-[#D4D7D0] bg-[#FAFAF8] p-0.5 text-xs">
              {[
                ['researcher', 'Researcher Lab'],
                ['chembl', 'ChEMBL'],
                ['all', 'All'],
              ].map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setSourceFilter(key)}
                  className={`rounded px-2.5 py-1 font-medium transition-colors ${
                    sourceFilter === key ? 'bg-white text-[#14171A] shadow-xs' : 'text-[#5A636E] hover:text-[#14171A]'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search name or SMILES..."
              aria-label="Filter measurements"
              className="rounded-md border border-[#D4D7D0] px-2.5 py-1.5 text-xs focus:border-[#0D7A5F] focus:outline-none"
            />
          </div>
        </div>

        <div tabIndex={0} role="region" aria-labelledby="measurements-table-title" className="table-wrapper">
          <table className="data-table text-left text-xs">
            <thead>
              <tr className="bg-[#FAFAF8] text-[11px] font-semibold uppercase tracking-wider text-[#5A636E]">
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5">Compound</th>
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5">Source</th>
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5 text-right">IC50 (nM)</th>
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5 text-right">pIC50</th>
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5 text-right">AutoDock</th>
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5">Role</th>
                <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F0F1EC]">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-[#5A636E]">
                    <Loader2 className="mx-auto h-5 w-5 animate-spin text-[#0D7A5F]" />
                  </td>
                </tr>
              ) : measurements.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-[#6B7280]">
                    No records match this filter yet. Add researcher compounds above or sync ChEMBL bioactivity data.
                  </td>
                </tr>
              ) : (
                measurements.map((m) => (
                  <tr key={m.id} className="transition-colors hover:bg-[#FAFAF8]">
                    <td className="px-4 py-2.5">
                      <div className="font-medium text-[#14171A]">{m.compound_name || `Compound #${m.id}`}</div>
                      <div className="max-w-[260px] truncate font-mono text-[11px] text-[#6B7280]" title={m.canonical_smiles}>
                        {m.canonical_smiles}
                      </div>
                    </td>
                    <td className="px-4 py-2.5">
                      <span
                        className={`inline-block rounded px-2 py-0.5 font-mono text-[10px] font-medium uppercase ${
                          m.source === 'chembl'
                            ? 'bg-[#EEF2F6] text-[#334E68]'
                            : m.source === 'wet_lab'
                              ? 'bg-[#EBF7F3] text-[#0B5D48]'
                              : 'bg-[#F3F4F6] text-[#4B5563]'
                        }`}
                      >
                        {m.source}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[#14171A]">
                      {m.ic50_nm !== null ? m.ic50_nm.toFixed(1) : '—'}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono font-medium tabular-nums text-[#0D7A5F]">
                      {m.pic50 !== null ? m.pic50.toFixed(3) : '—'}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[#14171A]">
                      {m.autodock_affinity_kcal !== null ? `${m.autodock_affinity_kcal.toFixed(2)} kcal/mol` : '—'}
                    </td>
                    <td className="px-4 py-2.5">
                      {m.is_benchmark_compound ? (
                        <span className="rounded bg-[#FEF6E6] px-2 py-0.5 text-[10px] font-medium text-[#9A5B0B]">
                          Benchmark Holdout
                        </span>
                      ) : m.include_in_training ? (
                        <span className="text-[11px] text-[#5A636E]">Trainable</span>
                      ) : (
                        <span className="text-[11px] text-[#9CA3AF]">Excluded</span>
                      )}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() => handleDelete(m.id)}
                        aria-label={`Delete ${m.compound_name || m.id}`}
                        className="rounded p-1 text-[#6B7280] hover:bg-[#FDF3F2] hover:text-[#C0392B]"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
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
