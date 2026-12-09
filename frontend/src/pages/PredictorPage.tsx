import { useState } from 'react'
import {
  Activity,
  AlertTriangle,
  BookmarkPlus,
  CheckCircle2,
  FlaskConical,
  Loader2,
  Search,
  Sparkles,
} from 'lucide-react'
import { api, type PredictionResult, type TargetSummary } from '../api/client'

interface PredictorPageProps {
  target: TargetSummary
  onSavedToRegistry: () => void
  onNavigateTab: (tab: 'data' | 'models') => void
}

export function PredictorPage({ target, onSavedToRegistry, onNavigateTab }: PredictorPageProps) {
  const [pubchemQuery, setPubchemQuery] = useState('')
  const [lookingUp, setLookingUp] = useState(false)

  const [compoundName, setCompoundName] = useState('')
  const [smiles, setSmiles] = useState('')
  const [predicting, setPredicting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<PredictionResult | null>(null)

  // Save to Lab Registry feedback form
  const [saveOpen, setSaveOpen] = useState(false)
  const [labIc50, setLabIc50] = useState('')
  const [dockAffinity, setDockAffinity] = useState('')
  const [isBenchmark, setIsBenchmark] = useState(true)
  const [includeInTrain, setIncludeInTrain] = useState(false)
  const [notes, setNotes] = useState('')
  const [saving, setSaving] = useState(false)
  const [savedNotice, setSavedNotice] = useState<string | null>(null)

  const handlePubChemLookup = async () => {
    if (!pubchemQuery.trim()) return
    setError(null)
    setLookingUp(true)
    try {
      const res = await api.lookupPubChem(pubchemQuery.trim())
      setSmiles(res.canonical_smiles)
      setCompoundName(res.query)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'PubChem lookup failed.')
    } finally {
      setLookingUp(false)
    }
  }

  const handlePredict = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!smiles.trim()) return
    setError(null)
    setSavedNotice(null)
    setPredicting(true)
    try {
      const res = await api.predict(target.id, smiles.trim(), compoundName.trim() || undefined)
      setResult(res)
      setSaveOpen(false)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Prediction failed.')
    } finally {
      setPredicting(false)
    }
  }

  const handleSaveToRegistry = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!result) return
    setSaving(true)
    setError(null)
    try {
      const ic50Val = labIc50.trim() ? Number(labIc50) : null
      const dockVal = dockAffinity.trim() ? Number(dockAffinity) : null
      await api.createMeasurement(target.id, {
        compound_name: compoundName.trim() || result.compound_name || null,
        smiles: result.canonical_smiles,
        source: ic50Val !== null ? 'wet_lab' : 'candidate',
        is_benchmark_compound: isBenchmark,
        include_in_training: includeInTrain,
        ic50_nm: ic50Val,
        autodock_affinity_kcal: dockVal,
        assay_notes: notes.trim() || null,
      })
      setSavedNotice('Compound saved to research registry. Continuous-learning counts updated.')
      setSaveOpen(false)
      setLabIc50('')
      setDockAffinity('')
      setNotes('')
      onSavedToRegistry()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save compound.')
    } finally {
      setSaving(false)
    }
  }

  const hasActiveModel = Boolean(target.active_model_version)

  return (
    <div className="space-y-6">
      {!hasActiveModel && (
        <div className="flex flex-col justify-between gap-3 rounded-lg border border-[#E5C994] bg-[#FDF8EC] p-4 sm:flex-row sm:items-center">
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#B4690E]" />
            <div>
              <p className="text-sm font-medium text-[#7C4706]">No active QSAR model trained for {target.name} yet</p>
              <p className="mt-0.5 text-xs text-[#8E5713]">
                Sync historical bioactivity from ChEMBL (or upload CSV lab records) and run the training pipeline to unlock real-time pIC50 predictions.
              </p>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={() => onNavigateTab('data')}
              className="rounded-md border border-[#D4B06A] bg-white px-3 py-1.5 text-xs font-medium text-[#7C4706] hover:bg-[#FAF1DB]"
            >
              1. Sync / Add Data
            </button>
            <button
              type="button"
              onClick={() => onNavigateTab('models')}
              className="rounded-md bg-[#0D7A5F] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#0A624C]"
            >
              2. Train Model
            </button>
          </div>
        </div>
      )}

      {/* Input Workbench */}
      <section className="rounded-xl border border-[#E4E6E1] bg-white p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-[#14171A]">Real-Time Inhibitor Inference</h2>
            <p className="text-xs text-[#5A636E]">
              Enter a SMILES string or resolve any compound by name via PubChem for instant potency, applicability domain, and Lipinski screening.
            </p>
          </div>
          {hasActiveModel && (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-[#CBE7DF] bg-[#EBF7F3] px-2.5 py-1 font-mono text-[11px] font-medium text-[#0B5D48]">
              <Activity className="h-3 w-3" />
              {target.active_model_algorithm} · {target.active_model_version}
            </span>
          )}
        </div>

        {/* PubChem Name Resolver */}
        <div className="mb-4 flex flex-col gap-2 rounded-lg border border-[#ECEEE9] bg-[#FAFAF8] p-3 sm:flex-row sm:items-end">
          <div className="flex-1">
            <label htmlFor="pubchem-lookup" className="block text-xs font-medium text-[#5A636E]">
              PubChem Small-Molecule Lookup (drugs &amp; ligands only — use "+ New" in sidebar to search protein targets)
            </label>
            <input
              id="pubchem-lookup"
              type="text"
              value={pubchemQuery}
              onChange={(e) => setPubchemQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault()
                  void handlePubChemLookup()
                }
              }}
              placeholder="Type a small-molecule drug or compound name (e.g. Orlistat, Imatinib, Cinnamaldehyde)..."
              className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-3 py-1.5 text-sm focus:border-[#0D7A5F] focus:outline-none"
            />
          </div>
          <button
            type="button"
            onClick={handlePubChemLookup}
            disabled={lookingUp || !pubchemQuery.trim()}
            className="inline-flex items-center justify-center gap-1.5 rounded-md border border-[#D4D7D0] bg-white px-3.5 py-2 text-xs font-medium text-[#14171A] transition-colors hover:bg-[#F2F3EF] disabled:opacity-50"
          >
            {lookingUp ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Search className="h-3.5 w-3.5" />}
            Lookup SMILES
          </button>
        </div>

        <form onSubmit={handlePredict} className="space-y-3">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <div>
              <label htmlFor="pred-name" className="block text-xs font-medium text-[#374151]">
                Compound Name / Lab ID
              </label>
              <input
                id="pred-name"
                type="text"
                value={compoundName}
                onChange={(e) => setCompoundName(e.target.value)}
                placeholder="Optional label"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] px-3 py-2 text-sm focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div className="md:col-span-2">
              <label htmlFor="pred-smiles" className="block text-xs font-medium text-[#374151]">
                SMILES Structure *
              </label>
              <input
                id="pred-smiles"
                type="text"
                required
                value={smiles}
                onChange={(e) => setSmiles(e.target.value)}
                placeholder="Paste SMILES string..."
                className="mt-1 w-full rounded-md border border-[#D4D7D0] px-3 py-2 font-mono text-sm focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
          </div>

          <div className="flex items-center justify-end gap-2">
            <button
              type="submit"
              disabled={predicting || !hasActiveModel}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#0D7A5F] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#0A624C] disabled:opacity-50"
            >
              {predicting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
              Predict Potency
            </button>
          </div>
        </form>

        {error && (
          <div className="mt-3 rounded-md border border-[#F5C6CB] bg-[#FDF3F2] px-3 py-2 text-xs text-[#A62B20]">
            {error}
          </div>
        )}
        {savedNotice && (
          <div className="mt-3 flex items-center gap-2 rounded-md border border-[#CBE7DF] bg-[#EBF7F3] px-3 py-2 text-xs text-[#0B5D48]">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{savedNotice}</span>
          </div>
        )}
      </section>

      {/* Prediction Result Panel */}
      {result && (
        <section className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          {/* Left: Metrics & Applicability Domain */}
          <div className="space-y-4 rounded-xl border border-[#E4E6E1] bg-white p-5 lg:col-span-7">
            <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[#EAECE7] pb-3.5">
              <div>
                <h3 className="text-base font-semibold text-[#14171A]">
                  {result.compound_name || 'Predicted Compound'}
                </h3>
                <p className="mt-0.5 break-all font-mono text-[11px] text-[#5A636E]">{result.canonical_smiles}</p>
              </div>
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                  result.potency_tier === 'High'
                    ? 'bg-[#EBF7F3] text-[#0B5D48]'
                    : result.potency_tier === 'Moderate'
                      ? 'bg-[#FEF6E6] text-[#9A5B0B]'
                      : 'bg-[#F2F3EF] text-[#4B5563]'
                }`}
              >
                {result.potency_tier} Potency
              </span>
            </div>

            {/* Primary Quantitative Strip */}
            <div className="grid grid-cols-3 divide-x divide-[#EAECE7] rounded-lg border border-[#EAECE7] bg-[#FAFAF8]">
              <div className="p-3.5">
                <span className="block text-[11px] font-medium uppercase tracking-wider text-[#6B7280]">
                  Predicted pIC50
                </span>
                <span className="mt-1 block font-mono text-2xl font-semibold tabular-nums text-[#14171A]">
                  {result.predicted_pic50.toFixed(3)}
                </span>
                {result.uncertainty_std !== null && (
                  <span className="mt-0.5 block font-mono text-[11px] text-[#5A636E]">
                    ±{result.uncertainty_std.toFixed(3)} ensemble SD
                  </span>
                )}
              </div>
              <div className="p-3.5">
                <span className="block text-[11px] font-medium uppercase tracking-wider text-[#6B7280]">
                  Predicted IC50 (nM)
                </span>
                <span className="mt-1 block font-mono text-2xl font-semibold tabular-nums text-[#0D7A5F]">
                  {result.predicted_ic50_nm >= 1000
                    ? `${(result.predicted_ic50_nm / 1000).toFixed(2)} µM`
                    : `${result.predicted_ic50_nm.toFixed(1)} nM`}
                </span>
                <span className="mt-0.5 block font-mono text-[11px] text-[#5A636E]">
                  {result.predicted_ic50_nm.toFixed(1)} nM
                </span>
              </div>
              <div className="p-3.5">
                <span className="block text-[11px] font-medium uppercase tracking-wider text-[#6B7280]">
                  Max Tanimoto (AD)
                </span>
                <span className="mt-1 block font-mono text-2xl font-semibold tabular-nums text-[#14171A]">
                  {(result.max_tanimoto_similarity * 100).toFixed(1)}%
                </span>
                <span
                  className={`mt-0.5 block text-[11px] font-medium ${
                    result.domain_status === 'High Confidence'
                      ? 'text-[#0D7A5F]'
                      : result.domain_status === 'Moderate Confidence'
                        ? 'text-[#B4690E]'
                        : 'text-[#C0392B]'
                  }`}
                >
                  {result.domain_status}
                </span>
              </div>
            </div>

            {/* Physicochemical & Lipinski Rule of 5 */}
            <div>
              <div className="mb-2 flex items-center justify-between">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-[#5A636E]">
                  Drug-Likeness &amp; Physicochemical Profile
                </h4>
                <span
                  className={`rounded px-2 py-0.5 text-[11px] font-medium ${
                    result.descriptors.lipinski_pass
                      ? 'bg-[#EBF7F3] text-[#0B5D48]'
                      : 'bg-[#FDF3F2] text-[#A62B20]'
                  }`}
                >
                  Lipinski Ro5: {result.descriptors.lipinski_pass ? 'Pass' : 'Fail'} ({result.descriptors.lipinski_violations} violation{result.descriptors.lipinski_violations === 1 ? '' : 's'})
                </span>
              </div>
              <dl className="grid grid-cols-3 gap-2 sm:grid-cols-7">
                {[
                  ['MW', `${result.descriptors.mol_wt.toFixed(1)}`],
                  ['LogP', `${result.descriptors.logp.toFixed(2)}`],
                  ['HBD', `${result.descriptors.hbd}`],
                  ['HBA', `${result.descriptors.hba}`],
                  ['TPSA', `${result.descriptors.tpsa.toFixed(1)}`],
                  ['RotB', `${result.descriptors.rotatable_bonds}`],
                  ['QED', `${result.descriptors.qed.toFixed(3)}`],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-md border border-[#EAECE7] bg-[#FAFAF8] px-2.5 py-2 text-center">
                    <dt className="text-[10px] font-medium text-[#6B7280]">{label}</dt>
                    <dd className="mt-0.5 font-mono text-xs font-semibold tabular-nums text-[#14171A]">{value}</dd>
                  </div>
                ))}
              </dl>
            </div>

            {/* Feedback Loop CTA */}
            <div className="border-t border-[#EAECE7] pt-3.5">
              {!saveOpen ? (
                <button
                  type="button"
                  onClick={() => setSaveOpen(true)}
                  className="inline-flex items-center gap-1.5 rounded-md border border-[#0D7A5F] bg-white px-3.5 py-2 text-xs font-medium text-[#0D7A5F] transition-colors hover:bg-[#EBF7F3]"
                >
                  <BookmarkPlus className="h-3.5 w-3.5" />
                  Save to Research Registry / Log Wet-Lab IC50
                </button>
              ) : (
                <form onSubmit={handleSaveToRegistry} className="space-y-3 rounded-lg border border-[#CBE7DF] bg-[#F5FBF9] p-3.5">
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-xs font-semibold text-[#0B5D48]">
                      <FlaskConical className="h-3.5 w-3.5" />
                      Log Compound &amp; Experimental Feedback
                    </span>
                    <button
                      type="button"
                      onClick={() => setSaveOpen(false)}
                      className="text-xs text-[#5A636E] hover:text-[#14171A]"
                    >
                      Close
                    </button>
                  </div>
                  <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                    <div>
                      <label htmlFor="save-ic50" className="block text-[11px] font-medium text-[#374151]">
                        Wet-Lab IC50 (nM) — leave blank if untested
                      </label>
                      <input
                        id="save-ic50"
                        type="number"
                        step="any"
                        min="0.0001"
                        value={labIc50}
                        onChange={(e) => setLabIc50(e.target.value)}
                        placeholder="e.g. 120.5"
                        className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs tabular-nums focus:border-[#0D7A5F] focus:outline-none"
                      />
                    </div>
                    <div>
                      <label htmlFor="save-dock" className="block text-[11px] font-medium text-[#374151]">
                        AutoDock Affinity (kcal/mol)
                      </label>
                      <input
                        id="save-dock"
                        type="number"
                        step="any"
                        value={dockAffinity}
                        onChange={(e) => setDockAffinity(e.target.value)}
                        placeholder="e.g. -8.4"
                        className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs tabular-nums focus:border-[#0D7A5F] focus:outline-none"
                      />
                    </div>
                  </div>
                  <input
                    type="text"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Assay notes (optional)"
                    className="w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 text-xs focus:border-[#0D7A5F] focus:outline-none"
                  />
                  <div className="flex flex-wrap items-center gap-4 text-xs text-[#374151]">
                    <label className="inline-flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        checked={isBenchmark}
                        onChange={(e) => setIsBenchmark(e.target.checked)}
                        className="rounded border-[#D4D7D0] accent-[#0D7A5F]"
                      />
                      Hold out as Benchmark compound
                    </label>
                    <label className="inline-flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        checked={includeInTrain}
                        onChange={(e) => setIncludeInTrain(e.target.checked)}
                        className="rounded border-[#D4D7D0] accent-[#0D7A5F]"
                      />
                      Use in future QSAR retraining
                    </label>
                  </div>
                  <div className="flex justify-end">
                    <button
                      type="submit"
                      disabled={saving}
                      className="inline-flex items-center gap-1.5 rounded-md bg-[#0D7A5F] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#0A624C] disabled:opacity-50"
                    >
                      {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                      Save Record
                    </button>
                  </div>
                </form>
              )}
            </div>
          </div>

          {/* Right: RDKit 2D Structure Depiction */}
          <div className="flex flex-col justify-between rounded-xl border border-[#E4E6E1] bg-white p-5 lg:col-span-5">
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-[#5A636E]">
                2D Chemical Structure (RDKit)
              </h3>
              <div
                className="mt-3 flex min-h-[240px] items-center justify-center rounded-lg border border-[#ECEEE9] bg-[#FAFAF8] p-3"
                dangerouslySetInnerHTML={{ __html: result.structure_svg }}
              />
            </div>
            {result.nearest_training_smiles && (
              <div className="mt-4 rounded-md border border-[#ECEEE9] bg-[#FAFAF8] p-2.5">
                <span className="block text-[10px] font-semibold uppercase tracking-wider text-[#6B7280]">
                  Nearest Training Analog (Tanimoto {(result.max_tanimoto_similarity * 100).toFixed(1)}%)
                </span>
                <p className="mt-1 break-all font-mono text-[11px] text-[#374151]">
                  {result.nearest_training_smiles}
                </p>
              </div>
            )}
          </div>
        </section>
      )}
    </div>
  )
}
