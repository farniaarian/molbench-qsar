import { useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FlaskConical,
  Info,
  Loader2,
  Plus,
  Search,
  Sparkles,
  Trash2,
} from 'lucide-react'
import {
  api,
  type AssayProtocol,
  type IC50EstimateInput,
  type IC50PanelEstimateResponse,
  type TargetSummary,
} from '../api/client'
import { AssayEnvironmentPanel } from '../components/AssayEnvironmentPanel'
import { DoseResponseChart, formatConc } from '../components/DoseResponseChart'
import { DynamicMicroplateLab } from '../components/DynamicMicroplateLab'

interface IC50EstimatorPageProps {
  target: TargetSummary
  onSwitchToLab: (subTab?: 'data' | 'models') => void
}

interface PanelDraftItem {
  localId: string
  compound_name: string
  smiles: string
  autodock_affinity_kcal: string
  boltz_affinity_pred_value: string
  boltz_probability: string
  is_reference: boolean
}

function csvSafe(val: unknown): string {
  const s = val === null || val === undefined ? '' : String(val)
  const neutralized = /^[=+\-@\t\r]/.test(s) ? `'${s}` : s
  return `"${neutralized.replace(/"/g, '""')}"`
}

export function IC50EstimatorPage({ target, onSwitchToLab }: IC50EstimatorPageProps) {
  const [pubchemQuery, setPubchemQuery] = useState('')
  const [lookingUp, setLookingUp] = useState(false)

  const [draftName, setDraftName] = useState('')
  const [draftSmiles, setDraftSmiles] = useState('')
  const [draftDock, setDraftDock] = useState('')
  const [draftBoltz, setDraftBoltz] = useState('')
  const [draftBoltzProb, setDraftBoltzProb] = useState('')
  const [draftIsRef, setDraftIsRef] = useState(false)

  const [panel, setPanel] = useState<PanelDraftItem[]>([])
  const [activeProtocol, setActiveProtocol] = useState<AssayProtocol | null>(null)
  const [estimating, setEstimating] = useState(false)
  const [response, setResponse] = useState<IC50PanelEstimateResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  const handleAddGoldStandard = (goldName: string, goldSmiles: string) => {
    setPanel((prev) => {
      if (prev.some((p) => p.smiles === goldSmiles)) return prev
      const cleared = prev.map((p) => ({ ...p, is_reference: false }))
      return [
        {
          localId: `gold-${Date.now()}`,
          compound_name: goldName,
          smiles: goldSmiles,
          autodock_affinity_kcal: '',
          boltz_affinity_pred_value: '',
          boltz_probability: '',
          is_reference: true,
        },
        ...cleared,
      ]
    })
  }

  const hasActiveModel = Boolean(target.active_model_version)

  const handlePubChemLookup = async () => {
    if (!pubchemQuery.trim()) return
    setError(null)
    setLookingUp(true)
    try {
      const res = await api.lookupPubChem(pubchemQuery.trim())
      setDraftName(res.query)
      setDraftSmiles(res.canonical_smiles)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'PubChem lookup failed.')
    } finally {
      setLookingUp(false)
    }
  }

  const addDraftToPanel = () => {
    if (!draftSmiles.trim()) {
      setError('Enter a valid SMILES string or resolve a compound name via PubChem first.')
      return
    }
    setError(null)
    const item: PanelDraftItem = {
      localId: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      compound_name: draftName.trim() || `Compound ${panel.length + 1}`,
      smiles: draftSmiles.trim(),
      autodock_affinity_kcal: draftDock.trim(),
      boltz_affinity_pred_value: draftBoltz.trim(),
      boltz_probability: draftBoltzProb.trim(),
      is_reference: draftIsRef,
    }
    setPanel((prev) => {
      const cleared = item.is_reference ? prev.map((p) => ({ ...p, is_reference: false })) : prev
      return [...cleared, item]
    })
    setPubchemQuery('')
    setDraftName('')
    setDraftSmiles('')
    setDraftDock('')
    setDraftBoltz('')
    setDraftBoltzProb('')
    setDraftIsRef(false)
  }

  const removePanelItem = (localId: string) => {
    setPanel((prev) => prev.filter((p) => p.localId !== localId))
  }

  const toggleReference = (localId: string) => {
    setPanel((prev) =>
      prev.map((p) => ({
        ...p,
        is_reference: p.localId === localId ? !p.is_reference : false,
      })),
    )
  }

  const buildPayloadFromPanelAndDraft = (): IC50EstimateInput[] => {
    const items = [...panel]
    if (draftSmiles.trim()) {
      items.push({
        localId: 'draft-inline',
        compound_name: draftName.trim() || `Compound ${items.length + 1}`,
        smiles: draftSmiles.trim(),
        autodock_affinity_kcal: draftDock.trim(),
        boltz_affinity_pred_value: draftBoltz.trim(),
        boltz_probability: draftBoltzProb.trim(),
        is_reference: draftIsRef && !items.some((i) => i.is_reference),
      })
    }
    return items.map((item) => ({
      compound_name: item.compound_name || null,
      smiles: item.smiles,
      autodock_affinity_kcal: item.autodock_affinity_kcal ? Number(item.autodock_affinity_kcal) : null,
      boltz_affinity_pred_value: item.boltz_affinity_pred_value ? Number(item.boltz_affinity_pred_value) : null,
      boltz_probability: item.boltz_probability ? Number(item.boltz_probability) : null,
      is_reference: item.is_reference,
      hill_slope: 1.0,
    }))
  }

  const handleRunEstimation = async () => {
    const compounds = buildPayloadFromPanelAndDraft()
    if (compounds.length === 0) {
      setError('Add at least one compound (via PubChem lookup or SMILES) to estimate its missing IC50.')
      return
    }
    setError(null)
    setEstimating(true)
    try {
      const res = await api.estimateIC50Panel(target.id, compounds)
      setResponse(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'IC50 estimation failed.')
    } finally {
      setEstimating(false)
    }
  }

  const handleExportCsv = () => {
    if (!response) return
    const headers = [
      'compound_name',
      'canonical_smiles',
      'is_reference',
      'consensus_pic50',
      'consensus_ic50_nm',
      'consensus_ic50_um',
      'ic50_nm_ci95_low',
      'ic50_nm_ci95_high',
      'potency_tier',
      'relative_potency_vs_reference',
      'max_tanimoto',
      'domain_status',
      'modalities_used',
    ]
    const lines = [
      headers.join(','),
      ...response.results.map((r) =>
        [
          csvSafe(r.compound_name),
          csvSafe(r.canonical_smiles),
          r.is_reference,
          r.consensus_pic50,
          r.consensus_ic50_nm,
          r.consensus_ic50_um,
          r.ic50_nm_ci_low,
          r.ic50_nm_ci_high,
          r.potency_tier,
          r.relative_potency_vs_reference ?? '',
          r.max_tanimoto_similarity,
          csvSafe(r.domain_status),
          csvSafe(r.modalities.map((m) => `${m.method}:${Math.round(m.weight * 100)}%`).join('; ')),
        ].join(','),
      ),
    ]
    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `in_silico_ic50_recovery_target_${target.id}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-6">
      {/* Structured Problem / Inputs / Outputs Scientific Scope Banner */}
      <section className="rounded-xl border border-[#CBE7DF] bg-white p-5">
        <div className="flex items-start gap-2.5 border-b border-[#EAECE7] pb-3.5">
          <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[#EBF7F3] text-[#0D7A5F]">
            <Info className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-[#14171A]">
              In-Silico IC50 Recovery — What Problem Does This Workspace Solve?
            </h2>
            <p className="mt-0.5 text-xs leading-relaxed text-[#4B5563]">
              Built specifically for experimental bottlenecks where <strong>wet-lab IC50 could not be obtained</strong> — for example, when an enzyme batch is degraded or inactive, colorimetric readouts fail to converge, or you need a quantitative potency estimate prior to assay purchase. <strong>No wet-lab IC50 is required as input.</strong>
            </p>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3.5 md:grid-cols-3">
          <div className="rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-3.5">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[#0B5D48]">
              1. Problem Solved
            </span>
            <p className="mt-1.5 text-xs leading-relaxed text-[#374151]">
              Recovers missing half-maximal inhibitory concentration (<code className="font-mono">IC50</code>) and simulates expected inhibition curves for one or multiple candidate compounds relative to a Gold Standard inhibitor (e.g., Orlistat).
            </p>
          </div>
          <div className="rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-3.5">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[#0B5D48]">
              2. What You Provide (Inputs)
            </span>
            <ul className="mt-1.5 space-y-1 text-xs text-[#374151]">
              <li>• <strong>Required:</strong> Compound <code className="font-mono">SMILES</code> or PubChem name</li>
              <li>• <strong>Optional:</strong> Your <code className="font-mono">AutoDock</code> ΔG (<code className="font-mono">kcal/mol</code>)</li>
              <li>• <strong>Optional:</strong> <code className="font-mono">Boltz-2</code> <code className="font-mono">log10(IC50 µM)</code> score</li>
              <li>• <strong>Optional:</strong> Flag 1 compound as Gold Standard Reference</li>
            </ul>
          </div>
          <div className="rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-3.5">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[#0B5D48]">
              3. What You Recover (Outputs)
            </span>
            <ul className="mt-1.5 space-y-1 text-xs text-[#374151]">
              <li>• <strong>Consensus <code className="font-mono">IC50</code> (nM / µM)</strong> &amp; calibrated <strong>95% CI</strong></li>
              <li>• <strong>Simulated Hill Dose–Response Curves</strong> (0–100%)</li>
              <li>• <strong>QSAR + Docking (ΔG = RT ln Ki) + Boltz-2</strong> fusion</li>
              <li>• <strong>Relative Potency Ratio</strong> vs. Gold Standard &amp; Tanimoto AD</li>
            </ul>
          </div>
        </div>
      </section>

      {!hasActiveModel && (
        <div className="flex flex-col justify-between gap-3 rounded-lg border border-[#E5C994] bg-[#FDF8EC] p-4 sm:flex-row sm:items-center">
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#B4690E]" />
            <div>
              <p className="text-sm font-medium text-[#7C4706]">No active QSAR model for {target.name} yet</p>
              <p className="mt-0.5 text-xs text-[#8E5713]">
                Switch to the <strong>QSAR Training &amp; Validation Lab</strong> tab to sync ChEMBL bioactivity data and train a model first.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onSwitchToLab('models')}
            className="shrink-0 rounded-md bg-[#0D7A5F] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#0A624C]"
          >
            Open Training Lab
          </button>
        </div>
      )}

      {/* Configurable Wet-Lab Assay Environment & Raw OD QC */}
      <AssayEnvironmentPanel
        target={target}
        onLoadGoldStandard={handleAddGoldStandard}
        onProtocolChanged={setActiveProtocol}
      />

      {/* Interactive Dynamic Microplate Kinetics Lab (6/8 Conc x Enzyme x Substrate -> 32 ODs & IC50) */}
      <DynamicMicroplateLab
        target={target}
        protocol={activeProtocol}
        candidateCompounds={panel.map((p) => ({ compound_name: p.compound_name, smiles: p.smiles }))}
      />

      {/* Multi-Compound Panel Input Builder */}
      <section className="rounded-xl border border-[#E4E6E1] bg-white p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-[#14171A]">
              Build Candidate Panel (Single Compound or Head-to-Head Comparison)
            </h3>
            <p className="text-xs text-[#5A636E]">
              Enter a single compound and click <strong>Estimate Missing IC50</strong>, or add multiple compounds (e.g., Gold Standard + test compounds) to overlay their Hill curves.
            </p>
          </div>
          {hasActiveModel && (
            <span className="rounded-full border border-[#CBE7DF] bg-[#EBF7F3] px-2.5 py-1 font-mono text-[11px] font-medium text-[#0B5D48]">
              Engine: {target.active_model_algorithm} · {target.active_model_version}
            </span>
          )}
        </div>

        {/* PubChem Name Lookup */}
        <div className="mb-4 flex flex-col gap-2 rounded-lg border border-[#ECEEE9] bg-[#FAFAF8] p-3 sm:flex-row sm:items-end">
          <div className="flex-1">
            <label htmlFor="est-pubchem" className="block text-xs font-medium text-[#5A636E]">
              Quick Drug / Ligand Lookup (PubChem → fills SMILES automatically)
            </label>
            <input
              id="est-pubchem"
              type="text"
              value={pubchemQuery}
              onChange={(e) => setPubchemQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault()
                  void handlePubChemLookup()
                }
              }}
              placeholder="e.g. Orlistat, Cinnamaldehyde, Ethyl cinnamate..."
              className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-3 py-1.5 text-sm focus:border-[#0D7A5F] focus:outline-none"
            />
          </div>
          <button
            type="button"
            onClick={handlePubChemLookup}
            disabled={lookingUp || !pubchemQuery.trim()}
            className="inline-flex items-center justify-center gap-1.5 rounded-md border border-[#D4D7D0] bg-white px-3.5 py-2 text-xs font-medium text-[#14171A] hover:bg-[#F2F3EF] disabled:opacity-50"
          >
            {lookingUp ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Search className="h-3.5 w-3.5" />}
            Lookup SMILES
          </button>
        </div>

        {/* Compound Entry Form */}
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="md:col-span-3">
            <label htmlFor="est-name" className="block text-xs font-medium text-[#374151]">
              Compound Name
            </label>
            <input
              id="est-name"
              type="text"
              value={draftName}
              onChange={(e) => setDraftName(e.target.value)}
              placeholder="e.g. Cinnamaldehyde"
              className="mt-1 w-full rounded-md border border-[#D4D7D0] px-2.5 py-1.5 text-sm focus:border-[#0D7A5F] focus:outline-none"
            />
          </div>
          <div className="md:col-span-5">
            <label htmlFor="est-smiles" className="block text-xs font-medium text-[#374151]">
              SMILES Structure *
            </label>
            <input
              id="est-smiles"
              type="text"
              value={draftSmiles}
              onChange={(e) => setDraftSmiles(e.target.value)}
              placeholder="Paste canonical/isomeric SMILES..."
              className="mt-1 w-full rounded-md border border-[#D4D7D0] px-2.5 py-1.5 font-mono text-sm focus:border-[#0D7A5F] focus:outline-none"
            />
          </div>
          <div className="md:col-span-2">
            <label htmlFor="est-dock" className="block text-xs font-medium text-[#374151]">
              AutoDock ΔG (optional)
            </label>
            <input
              id="est-dock"
              type="number"
              step="any"
              value={draftDock}
              onChange={(e) => setDraftDock(e.target.value)}
              placeholder="-7.5 kcal/mol"
              className="mt-1 w-full rounded-md border border-[#D4D7D0] px-2.5 py-1.5 font-mono text-sm tabular-nums focus:border-[#0D7A5F] focus:outline-none"
            />
          </div>
          <div className="md:col-span-2">
            <label htmlFor="est-boltz" className="block text-xs font-medium text-[#374151]">
              Boltz-2 y (optional)
            </label>
            <input
              id="est-boltz"
              type="number"
              step="any"
              value={draftBoltz}
              onChange={(e) => setDraftBoltz(e.target.value)}
              placeholder="log10(IC50 µM)"
              className="mt-1 w-full rounded-md border border-[#D4D7D0] px-2.5 py-1.5 font-mono text-sm tabular-nums focus:border-[#0D7A5F] focus:outline-none"
            />
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <label className="inline-flex items-center gap-1.5 text-xs text-[#374151]">
            <input
              type="checkbox"
              checked={draftIsRef}
              onChange={(e) => setDraftIsRef(e.target.checked)}
              className="rounded accent-[#0D7A5F]"
            />
            Mark as Gold Standard Reference (computes relative potency fold-ratio for all other compounds)
          </label>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={addDraftToPanel}
              disabled={!draftSmiles.trim()}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#D4D7D0] bg-white px-3.5 py-2 text-xs font-medium text-[#14171A] hover:bg-[#F7F7F4] disabled:opacity-45"
            >
              <Plus className="h-3.5 w-3.5" />
              Add to Comparison Panel
            </button>
            <button
              type="button"
              onClick={handleRunEstimation}
              disabled={estimating || !hasActiveModel || (panel.length === 0 && !draftSmiles.trim())}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#0D7A5F] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#0A624C] disabled:opacity-50"
            >
              {estimating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
              Estimate Missing IC50 &amp; Simulate Curves
            </button>
          </div>
        </div>

        {/* Queued Comparison Panel List */}
        {panel.length > 0 && (
          <div className="mt-4 rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-3">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-xs font-semibold text-[#374151]">
                Comparison Panel ({panel.length} compound{panel.length === 1 ? '' : 's'})
              </span>
              <button
                type="button"
                onClick={() => setPanel([])}
                className="text-[11px] text-[#6B7280] hover:text-[#C0392B]"
              >
                Clear panel
              </button>
            </div>
            <div className="divide-y divide-[#EAECE7] rounded-md border border-[#EAECE7] bg-white">
              {panel.map((item) => (
                <div key={item.localId} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-xs">
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="font-medium text-[#14171A]">{item.compound_name}</span>
                      {item.is_reference && (
                        <span className="rounded bg-[#EBF7F3] px-1.5 py-0.5 text-[10px] font-semibold text-[#0B5D48]">
                          Gold Standard
                        </span>
                      )}
                      {item.autodock_affinity_kcal && (
                        <span className="font-mono text-[10px] text-[#5A636E]">
                          ΔG {item.autodock_affinity_kcal} kcal/mol
                        </span>
                      )}
                      {item.boltz_affinity_pred_value && (
                        <span className="font-mono text-[10px] text-[#5A636E]">
                          Boltz y={item.boltz_affinity_pred_value}
                        </span>
                      )}
                    </div>
                    <div className="truncate font-mono text-[11px] text-[#6B7280]">{item.smiles}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => toggleReference(item.localId)}
                      className="rounded border border-[#D4D7D0] px-2 py-0.5 text-[10px] font-medium text-[#374151] hover:bg-[#F2F3EF]"
                    >
                      {item.is_reference ? 'Unset Ref' : 'Set Ref'}
                    </button>
                    <button
                      type="button"
                      onClick={() => removePanelItem(item.localId)}
                      aria-label={`Remove ${item.compound_name}`}
                      className="rounded p-1 text-[#6B7280] hover:bg-[#FDF3F2] hover:text-[#C0392B]"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {error && (
          <div className="mt-3 rounded-md border border-[#F5C6CB] bg-[#FDF3F2] px-3 py-2 text-xs text-[#A62B20]">
            {error}
          </div>
        )}
      </section>

      {/* Estimation Results */}
      {response && (
        <div className="space-y-6">
          {/* Overlaid Dose-Response Curves */}
          <DoseResponseChart results={response.results} />

          {/* Summary Recovered IC50 Comparison Table */}
          <section className="rounded-xl border border-[#E4E6E1] bg-white">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EAECE7] px-5 py-3.5">
              <div className="flex items-center gap-2">
                <FlaskConical className="h-4 w-4 text-[#0D7A5F]" />
                <h3 id="recovered-ic50-table" className="text-sm font-semibold text-[#14171A]">
                  Recovered In-Silico IC50 Summary (No Wet-Lab IC50 Required)
                </h3>
              </div>
              <button
                type="button"
                onClick={handleExportCsv}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#D4D7D0] bg-white px-3 py-1.5 text-xs font-medium text-[#14171A] hover:bg-[#F7F7F4]"
              >
                <Download className="h-3.5 w-3.5" />
                Export CSV
              </button>
            </div>

            <div tabIndex={0} role="region" aria-labelledby="recovered-ic50-table" className="table-wrapper">
              <table className="data-table text-left text-xs">
                <thead>
                  <tr className="bg-[#FAFAF8] text-[11px] font-semibold uppercase tracking-wider text-[#5A636E]">
                    <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5">Compound</th>
                    <th scope="col" className="border-b border-[#EAECE7] px-3 py-2.5 text-right">Recovered IC50</th>
                    <th scope="col" className="border-b border-[#EAECE7] px-3 py-2.5 text-right">95% Prediction Interval</th>
                    <th scope="col" className="border-b border-[#EAECE7] px-3 py-2.5 text-right">Consensus pIC50</th>
                    <th scope="col" className="border-b border-[#EAECE7] px-3 py-2.5 text-right">vs. Gold Standard</th>
                    <th scope="col" className="border-b border-[#EAECE7] px-3 py-2.5">Potency / AD</th>
                    <th scope="col" className="border-b border-[#EAECE7] px-4 py-2.5">Modalities Fused</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F0F1EC]">
                  {response.results.map((r, idx) => (
                    <tr key={`${r.canonical_smiles}-row-${idx}`} className="hover:bg-[#FAFAF8]">
                      <td className="px-4 py-2.5">
                        <div className="flex items-center gap-1.5 font-medium text-[#14171A]">
                          <span>{r.compound_name || `Compound #${idx + 1}`}</span>
                          {r.is_reference && (
                            <span className="rounded bg-[#EBF7F3] px-1.5 py-0.5 text-[9px] font-semibold uppercase text-[#0B5D48]">
                              Reference
                            </span>
                          )}
                        </div>
                        <div className="max-w-[200px] truncate font-mono text-[10px] text-[#6B7280]" title={r.canonical_smiles}>
                          {r.canonical_smiles}
                        </div>
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono font-semibold tabular-nums text-[#0D7A5F]">
                        {formatConc(r.consensus_ic50_nm)}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono text-[11px] tabular-nums text-[#4B5563]">
                        {formatConc(r.ic50_nm_ci_low)} – {formatConc(r.ic50_nm_ci_high)}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono tabular-nums text-[#14171A]">
                        {r.consensus_pic50.toFixed(3)}
                        <div className="text-[10px] text-[#6B7280]">±{(1.96 * r.uncertainty_std).toFixed(2)}</div>
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono tabular-nums text-[#14171A]">
                        {r.relative_potency_vs_reference !== null
                          ? r.is_reference
                            ? '1.0× (Ref)'
                            : `${r.relative_potency_vs_reference.toFixed(1)}×`
                          : '—'}
                      </td>
                      <td className="px-3 py-2.5">
                        <span
                          className={`inline-block rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                            r.potency_tier === 'High'
                              ? 'bg-[#EBF7F3] text-[#0B5D48]'
                              : r.potency_tier === 'Moderate'
                                ? 'bg-[#FEF6E6] text-[#9A5B0B]'
                                : 'bg-[#F2F3EF] text-[#4B5563]'
                          }`}
                        >
                          {r.potency_tier}
                        </span>
                        <div
                          className={`mt-0.5 text-[10px] font-medium ${
                            r.domain_status === 'High Confidence'
                              ? 'text-[#0D7A5F]'
                              : r.domain_status === 'Moderate Confidence'
                                ? 'text-[#B4690E]'
                                : 'text-[#C0392B]'
                          }`}
                        >
                          T={r.max_tanimoto_similarity.toFixed(2)} · {r.domain_status}
                        </div>
                      </td>
                      <td className="px-4 py-2.5 text-[11px] text-[#374151]">
                        {r.modalities.map((m) => (
                          <div key={m.method} className="font-mono text-[10px]">
                            {m.method}: <strong>{Math.round(m.weight * 100)}%</strong> ({formatConc(m.ic50_nm)})
                          </div>
                        ))}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* Detailed Modality & Structure Cards */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {response.results.map((r, idx) => (
              <article
                key={`${r.canonical_smiles}-card-${idx}`}
                className="flex flex-col justify-between rounded-xl border border-[#E4E6E1] bg-white p-4"
              >
                <div>
                  <div className="flex items-start justify-between gap-2 border-b border-[#EAECE7] pb-2.5">
                    <div>
                      <h4 className="text-sm font-semibold text-[#14171A]">
                        {r.compound_name || `Compound #${idx + 1}`}
                      </h4>
                      <p className="font-mono text-[11px] text-[#0D7A5F]">
                        Consensus IC50 = {formatConc(r.consensus_ic50_nm)} (pIC50 = {r.consensus_pic50.toFixed(3)})
                      </p>
                    </div>
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium ${
                        r.descriptors.lipinski_pass ? 'bg-[#EBF7F3] text-[#0B5D48]' : 'bg-[#FDF3F2] text-[#A62B20]'
                      }`}
                    >
                      <CheckCircle2 className="h-3 w-3" />
                      Ro5 {r.descriptors.lipinski_pass ? 'Pass' : 'Fail'} · QED {r.descriptors.qed.toFixed(2)}
                    </span>
                  </div>

                  <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-12">
                    <div className="flex flex-col items-center justify-center rounded-lg border border-[#ECEEE9] bg-white p-2 sm:col-span-5">
                      <div
                        className="flex min-h-[140px] w-full items-center justify-center"
                        dangerouslySetInnerHTML={{ __html: r.structure_svg }}
                      />
                      {r.descriptors.inchikey && (
                        <span className="mt-1 truncate font-mono text-[9px] text-[#6B7280]" title={r.descriptors.inchikey}>
                          InChIKey: {r.descriptors.inchikey}
                        </span>
                      )}
                    </div>
                    <div className="space-y-2 sm:col-span-7">
                      <span className="block text-[10px] font-semibold uppercase tracking-wider text-[#5A636E]">
                        Modality Breakdown &amp; Learned Calibration
                      </span>
                      <div className="rounded-md border border-[#CBE7DF] bg-[#F5FBF9] px-2 py-1.5 text-[10px] text-[#0B5D48]">
                        {r.ci_method}
                      </div>
                      {r.descriptors.has_assay_interference && (
                        <div className="rounded-md border border-[#E5C994] bg-[#FDF8EC] px-2 py-1 text-[10px] text-[#7C4706]">
                          <strong>PAINS/Brenk Alert:</strong>{' '}
                          {[...(r.descriptors.pains_alerts ?? []), ...(r.descriptors.brenk_alerts ?? [])].join(', ')}
                        </div>
                      )}
                      {r.modalities.map((m) => (
                        <div key={m.method} className="rounded-md border border-[#EAECE7] bg-[#FAFAF8] p-2 text-[11px]">
                          <div className="flex items-center justify-between font-medium text-[#14171A]">
                            <span>{m.method}</span>
                            <span className="font-mono text-[#0D7A5F]">
                              {formatConc(m.ic50_nm)} ({Math.round(m.weight * 100)}%)
                            </span>
                          </div>
                          <p className="mt-0.5 text-[10px] text-[#5A636E]">{m.note}</p>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Virtual Spectrophotometer Plate Readout & Recommended Dilution Series */}
                  {r.assay_readout_table && r.assay_readout_table.length > 0 && (
                    <div className="mt-3.5 border-t border-[#EAECE7] pt-3">
                      <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                        <span className="text-[10px] font-semibold uppercase tracking-wider text-[#1D4E7A]">
                          Simulated Spectrophotometer Plate Readout{' '}
                          {response.assay_protocol?.wavelength_nm
                            ? `(OD @ ${response.assay_protocol.wavelength_nm} nm · ${response.assay_protocol.substrate_name})`
                            : activeProtocol?.wavelength_nm
                              ? `(OD @ ${activeProtocol.wavelength_nm} nm)`
                              : '(Expected OD)'}
                        </span>
                        <span className="font-mono text-[10px] text-[#5A636E]">
                          Blank {(response.assay_protocol?.blank_absorbance ?? 0.05).toFixed(2)} · Control{' '}
                          {(response.assay_protocol?.control_absorbance ?? 0.85).toFixed(2)} AU
                        </span>
                      </div>
                      <div className="overflow-x-auto rounded-md border border-[#EAECE7]">
                        <table className="w-full text-left font-mono text-[11px]">
                          <thead>
                            <tr className="bg-[#FAFAF8] text-[10px] text-[#5A636E]">
                              <th className="px-2 py-1.5">Conc (µM)</th>
                              <th className="px-2 py-1.5 text-right">% Inhibition</th>
                              <th className="px-2 py-1.5 text-right">Expected OD (AU)</th>
                              <th className="px-2 py-1.5 text-right">95% OD Band</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[#F0F1EC]">
                            {r.assay_readout_table.map((w) => (
                              <tr key={w.conc_um}>
                                <td className="px-2 py-1 tabular-nums text-[#14171A]">{w.conc_um}</td>
                                <td className="px-2 py-1 text-right font-semibold tabular-nums text-[#0D7A5F]">
                                  {w.inhibition_pct.toFixed(1)}%
                                </td>
                                <td className="px-2 py-1 text-right tabular-nums text-[#14171A]">
                                  {w.expected_absorbance.toFixed(3)}
                                </td>
                                <td className="px-2 py-1 text-right text-[10px] tabular-nums text-[#6B7280]">
                                  {w.absorbance_ci_low.toFixed(3)} – {w.absorbance_ci_high.toFixed(3)}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      {r.recommended_dilution_um.length > 0 && (
                        <div className="mt-2 rounded bg-[#FAFAF8] px-2.5 py-1.5 text-[10px] text-[#4B5563]">
                          <strong className="text-[#14171A]">Recommended fresh-enzyme serial dilution (µM):</strong>{' '}
                          <span className="font-mono">{r.recommended_dilution_um.join(' · ')}</span>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </article>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
