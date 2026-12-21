import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Download,
  FlaskConical,
  Grid3X3,
  Loader2,
  Plus,
  Search,
  Sliders,
  Trash2,
} from 'lucide-react'
import {
  api,
  type AssayProtocol,
  type DynamicPlateSimulateResponse,
  type RawAssayAnalyzeResponse,
  type TargetSummary,
} from '../api/client'
import { formatConc } from './DoseResponseChart'

interface DynamicMicroplateLabProps {
  target: TargetSummary
  protocol: AssayProtocol | null
  candidateCompounds?: Array<{ compound_name: string; smiles: string }>
}

interface RawRowDraft {
  id: string
  conc: string
  wells: string[]
}

const PRESET_6_CONCS = [5, 20, 60, 150, 400, 1000]
const PRESET_8_CONCS = [1, 5, 15, 50, 150, 300, 600, 1200]

function csvCell(val: unknown): string {
  const s = val === null || val === undefined ? '' : String(val)
  const safe = /^[=+\-@\t\r]/.test(s) ? `'${s}` : s
  return `"${safe.replace(/"/g, '""')}"`
}

function wellColorStyle(od: number, blank: number, ctrl: number): string {
  const span = Math.max(ctrl - blank, 0.1)
  const frac = Math.max(0, Math.min(1, (od - blank) / span))
  // Colorimetric p-nitrophenol @ 405 nm visual scale (clear -> warm amber-gold)
  if (frac > 0.78) return 'bg-[#FEF3C7] text-[#78350F] border-[#FCD34D]'
  if (frac > 0.52) return 'bg-[#FEF9C3] text-[#713F12] border-[#FDE047]'
  if (frac > 0.25) return 'bg-[#ECFDF5] text-[#065F46] border-[#A7F3D0]'
  return 'bg-[#E0F2FE] text-[#075985] border-[#BAE6FD]'
}

export function DynamicMicroplateLab({
  target,
  protocol,
  candidateCompounds = [],
}: DynamicMicroplateLabProps) {
  const [subMode, setSubMode] = useState<'simulator' | 'raw_fitter'>('simulator')

  // Inhibitor selection
  const [lookupText, setLookupText] = useState('')
  const [lookingUp, setLookingUp] = useState(false)
  const [compoundName, setCompoundName] = useState('')
  const [smiles, setSmiles] = useState('')

  // Dynamic concentrations (supports 6, 8, or custom 2-16)
  const [concentrations, setConcentrations] = useState<number[]>(PRESET_8_CONCS)
  const [newConcInput, setNewConcInput] = useState('')

  // Dynamic Enzyme + Substrate + Plate kinetics parameters
  const [plateMode, setPlateMode] = useState<'replicates' | 'time_course'>('replicates')
  const [replicates, setReplicates] = useState(4)
  const [timePointsText, setTimePointsText] = useState('5, 10, 20, 30')
  const [enzymeFactor, setEnzymeFactor] = useState(1.0)
  const [enzymeActivityPct, setEnzymeActivityPct] = useState(100)
  const [substrateConc, setSubstrateConc] = useState(500)
  const [kmUm, setKmUm] = useState(250)
  const [inhibitionMode, setInhibitionMode] = useState<'competitive' | 'non_competitive' | 'mixed'>('competitive')
  const [incubationMin, setIncubationMin] = useState(30)
  const [tempC, setTempC] = useState(37)
  const [noiseCvPct, setNoiseCvPct] = useState(2.0)

  const [simLoading, setSimLoading] = useState(false)
  const [simError, setSimError] = useState<string | null>(null)
  const [simResult, setSimResult] = useState<DynamicPlateSimulateResponse | null>(null)

  // Raw 32-well (N x M) matrix fitter state
  const [rawBlankWells, setRawBlankWells] = useState<string[]>(['0.050', '0.052', '0.049', '0.051'])
  const [rawCtrlWells, setRawCtrlWells] = useState<string[]>(['0.845', '0.858', '0.839', '0.852'])
  const [rawRows, setRawRows] = useState<RawRowDraft[]>(() =>
    PRESET_8_CONCS.map((c, idx) => ({
      id: `r-${idx}`,
      conc: String(c),
      wells: ['', '', '', ''],
    })),
  )
  const [rawLoading, setRawLoading] = useState(false)
  const [rawError, setRawError] = useState<string | null>(null)
  const [rawResult, setRawResult] = useState<RawAssayAnalyzeResponse | null>(null)

  const debounceRef = useRef<number | null>(null)

  // Sync defaults from target's AssayProtocol when protocol loads
  useEffect(() => {
    if (!protocol) return
    if (protocol.substrate_conc_um) setSubstrateConc(protocol.substrate_conc_um)
    if (protocol.km_um) setKmUm(protocol.km_um)
    if (protocol.incubation_min) setIncubationMin(protocol.incubation_min)
    if (protocol.temperature_c) setTempC(protocol.temperature_c)
  }, [protocol])

  const hasActiveModel = Boolean(target.active_model_version)

  const runSimulation = useCallback(async () => {
    if (!hasActiveModel || !smiles.trim() || concentrations.length < 2) return
    setSimLoading(true)
    setSimError(null)
    try {
      const parsedTimes = timePointsText
        .split(/[,\s]+/)
        .map((s) => Number(s.trim()))
        .filter((n) => Number.isFinite(n) && n > 0)
      const res = await api.simulateDynamicPlate(target.id, {
        smiles: smiles.trim(),
        compound_name: compoundName.trim() || null,
        concentrations_um: concentrations,
        plate_mode: plateMode,
        replicates,
        time_points_min: parsedTimes.length > 0 ? parsedTimes : [5, 10, 20, 30],
        enzyme_concentration_factor: enzymeFactor,
        enzyme_activity_pct: enzymeActivityPct,
        substrate_conc_um: substrateConc,
        km_um: kmUm,
        inhibition_mode: inhibitionMode,
        incubation_min: incubationMin,
        temperature_c: tempC,
        hill_slope: 1.0,
        noise_cv_pct: noiseCvPct,
        random_seed: 42,
      })
      setSimResult(res)
    } catch (err) {
      setSimError(err instanceof Error ? err.message : 'Plate simulation failed.')
    } finally {
      setSimLoading(false)
    }
  }, [
    hasActiveModel,
    target.id,
    smiles,
    compoundName,
    concentrations,
    plateMode,
    replicates,
    timePointsText,
    enzymeFactor,
    enzymeActivityPct,
    substrateConc,
    kmUm,
    inhibitionMode,
    incubationMin,
    tempC,
    noiseCvPct,
  ])

  // Live reactive simulation whenever any lab parameter changes (debounced 240ms)
  useEffect(() => {
    if (!smiles.trim() || !hasActiveModel || subMode !== 'simulator') return
    if (debounceRef.current) window.clearTimeout(debounceRef.current)
    debounceRef.current = window.setTimeout(() => {
      void runSimulation()
    }, 240)
    return () => {
      if (debounceRef.current) window.clearTimeout(debounceRef.current)
    }
  }, [runSimulation, smiles, hasActiveModel, subMode])

  const handlePubChemLookup = async () => {
    if (!lookupText.trim()) return
    setLookingUp(true)
    setSimError(null)
    try {
      const res = await api.lookupPubChem(lookupText.trim())
      setCompoundName(res.query)
      setSmiles(res.canonical_smiles)
    } catch (err) {
      setSimError(err instanceof Error ? err.message : 'PubChem lookup failed.')
    } finally {
      setLookingUp(false)
    }
  }

  const handleAddConcentration = () => {
    const val = Number(newConcInput)
    if (!Number.isFinite(val) || val <= 0) return
    if (concentrations.length >= 16) return
    const next = Array.from(new Set([...concentrations, val])).sort((a, b) => a - b)
    setConcentrations(next)
    setNewConcInput('')
  }

  const handleRemoveConcentration = (val: number) => {
    if (concentrations.length <= 2) return
    setConcentrations((prev) => prev.filter((c) => c !== val))
  }

  const handleCenterOnPredictedIC50 = (count: 6 | 8) => {
    if (!simResult) return
    const ic50 = Math.max(simResult.dynamic_apparent_ic50_um, 0.001)
    const mults = count === 6 ? [0.05, 0.2, 0.6, 1.5, 5, 15] : [0.02, 0.06, 0.2, 0.5, 1.2, 3, 8, 20]
    const next = mults.map((m) => {
      const v = ic50 * m
      return v >= 100 ? Math.round(v) : v >= 10 ? Number(v.toFixed(1)) : v >= 1 ? Number(v.toFixed(2)) : Number(v.toFixed(4))
    })
    setConcentrations(Array.from(new Set(next)).sort((a, b) => a - b))
  }

  const handleTransferToRawFitter = () => {
    if (!simResult) return
    setRawBlankWells(simResult.blank_absorbances.map((v) => v.toFixed(4)))
    setRawCtrlWells(simResult.control_absorbances.map((v) => v.toFixed(4)))
    setRawRows(
      simResult.rows.map((r, idx) => ({
        id: `sim-${idx}-${Date.now()}`,
        conc: String(r.conc_um),
        wells: r.absorbances.map((v) => v.toFixed(4)),
      })),
    )
    setSubMode('raw_fitter')
    setRawResult(null)
  }

  const handleExportPlateCsv = () => {
    if (!simResult) return
    const headers = [
      'row',
      'conc_um',
      ...simResult.column_labels,
      'mean_od_au',
      'sd_od_au',
      'inhibition_pct',
      'v0_au_per_min',
    ]
    const lines = [
      headers.join(','),
      [
        csvCell('Blank (No Enzyme)'),
        0,
        ...simResult.blank_absorbances,
        simResult.blank_mean_au,
        '',
        '',
        '',
      ].join(','),
      [
        csvCell('Control (100% Activity)'),
        0,
        ...simResult.control_absorbances,
        simResult.control_mean_au,
        '',
        0,
        '',
      ].join(','),
      ...simResult.rows.map((r) =>
        [
          csvCell(r.row_label),
          r.conc_um,
          ...r.absorbances,
          r.mean_absorbance,
          r.sd_absorbance,
          r.inhibition_pct,
          r.initial_velocity_au_per_min ?? '',
        ].join(','),
      ),
    ]
    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `dynamic_plate_${simResult.total_sample_absorbances}ods_target_${target.id}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  const handleRawRowCountPreset = (count: 6 | 8) => {
    const concs = count === 6 ? PRESET_6_CONCS : PRESET_8_CONCS
    const cols = rawRows[0]?.wells.length || 4
    setRawRows(
      concs.map((c, i) => ({
        id: `preset-${count}-${i}`,
        conc: String(c),
        wells: Array.from({ length: cols }, (_, j) => rawRows[i]?.wells[j] ?? ''),
      })),
    )
  }

  const handleAddRawRow = () => {
    const cols = rawRows[0]?.wells.length || 4
    setRawRows((prev) => [
      ...prev,
      { id: `raw-${Date.now()}`, conc: '', wells: Array.from({ length: cols }, () => '') },
    ])
  }

  const handleRunRawMatrixFit = async (e: React.FormEvent) => {
    e.preventDefault()
    setRawLoading(true)
    setRawError(null)
    try {
      const blanks = rawBlankWells.map(Number).filter((n) => Number.isFinite(n) && n >= 0)
      const ctrls = rawCtrlWells.map(Number).filter((n) => Number.isFinite(n) && n >= 0)
      if (blanks.length === 0 || ctrls.length === 0) {
        throw new Error('Enter at least one valid Blank OD and Control OD value.')
      }
      const points = rawRows
        .map((r) => {
          const c = Number(r.conc)
          const vals = r.wells.map((w) => w.trim()).filter(Boolean).map(Number).filter((n) => Number.isFinite(n) && n >= 0)
          return { conc_um: c, absorbances: vals }
        })
        .filter((p) => Number.isFinite(p.conc_um) && p.conc_um > 0 && p.absorbances.length > 0)

      if (points.length < 4) {
        throw new Error('Fill at least 4 concentration rows with raw OD readings to determine IC50.')
      }

      const blankMean = blanks.reduce((a, b) => a + b, 0) / blanks.length
      const ctrlMean = ctrls.reduce((a, b) => a + b, 0) / ctrls.length
      const res = await api.analyzeRawAssay(target.id, {
        compound_name: compoundName.trim() || null,
        smiles: smiles.trim() || null,
        blank_absorbance: blankMean,
        control_absorbance: ctrlMean,
        blank_replicates: blanks,
        control_replicates: ctrls,
        wavelength_nm: protocol?.wavelength_nm ?? 405,
        points,
      })
      setRawResult(res)
    } catch (err) {
      setRawError(err instanceof Error ? err.message : 'Raw matrix analysis failed.')
    } finally {
      setRawLoading(false)
    }
  }

  const rawColCount = rawRows[0]?.wells.length || 4
  const totalRawCells = rawRows.length * rawColCount

  return (
    <section className="rounded-xl border border-[#D9E2EC] bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#EAECE7] pb-3.5">
        <div className="flex items-start gap-2.5">
          <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#EBF7F3] text-[#0D7A5F]">
            <Grid3X3 className="h-4 w-4" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-[#14171A]">
              Dynamic Microplate Kinetics Lab (Multi-Concentration × Enzyme × Substrate → Live OD Matrix &amp; IC50)
            </h3>
            <p className="mt-0.5 text-xs text-[#5A636E]">
              Configure <strong>6, 8, or custom inhibitor concentrations</strong>, adjust enzyme amount/activity and substrate{' '}
              <strong>({protocol?.substrate_name ?? 'pNPP'})</strong> to generate live kinetic/replicate absorbances (e.g.{' '}
              <code className="font-mono">8 × 4 = 32 ODs</code> at <code className="font-mono">{protocol?.wavelength_nm ?? 405} nm</code>), or enter your real 32-well spectrophotometer matrix to determine wet-lab <code className="font-mono">IC50</code>.
            </p>
          </div>
        </div>

        <div className="inline-flex rounded-lg border border-[#D4D7D0] bg-[#FAFAF8] p-0.5 text-xs">
          <button
            type="button"
            onClick={() => setSubMode('simulator')}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium transition-colors ${
              subMode === 'simulator' ? 'bg-white text-[#0D7A5F] shadow-xs' : 'text-[#5A636E] hover:text-[#14171A]'
            }`}
          >
            <Sliders className="h-3.5 w-3.5" />
            Dynamic Plate Simulator
          </button>
          <button
            type="button"
            onClick={() => setSubMode('raw_fitter')}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium transition-colors ${
              subMode === 'raw_fitter' ? 'bg-white text-[#0D7A5F] shadow-xs' : 'text-[#5A636E] hover:text-[#14171A]'
            }`}
          >
            <Activity className="h-3.5 w-3.5" />
            Raw Matrix Fitter ({totalRawCells} ODs)
          </button>
        </div>
      </div>

      {/* Shared Inhibitor Selector Bar */}
      <div className="mt-3.5 flex flex-wrap items-end gap-2.5 rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-3">
        <div className="min-w-[180px] flex-1">
          <label htmlFor="dp-lookup" className="block text-[11px] font-medium text-[#5A636E]">
            Inhibitor Lookup (PubChem → SMILES)
          </label>
          <div className="mt-1 flex gap-1.5">
            <input
              id="dp-lookup"
              type="text"
              value={lookupText}
              onChange={(e) => setLookupText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault()
                  void handlePubChemLookup()
                }
              }}
              placeholder="e.g. Ethyl cinnamate, Cinnamaldehyde, Orlistat"
              className="w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 text-xs focus:border-[#0D7A5F] focus:outline-none"
            />
            <button
              type="button"
              onClick={() => void handlePubChemLookup()}
              disabled={lookingUp || !lookupText.trim()}
              className="inline-flex shrink-0 items-center gap-1 rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 text-xs font-medium text-[#14171A] hover:bg-[#F0F1EC] disabled:opacity-50"
            >
              {lookingUp ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Search className="h-3.5 w-3.5" />}
              Resolve
            </button>
          </div>
        </div>
        <div className="min-w-[140px] flex-1">
          <label htmlFor="dp-name" className="block text-[11px] font-medium text-[#5A636E]">
            Inhibitor Name
          </label>
          <input
            id="dp-name"
            type="text"
            value={compoundName}
            onChange={(e) => setCompoundName(e.target.value)}
            placeholder="Inhibitor label"
            className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 text-xs focus:border-[#0D7A5F] focus:outline-none"
          />
        </div>
        <div className="min-w-[220px] flex-[1.6]">
          <label htmlFor="dp-smiles" className="block text-[11px] font-medium text-[#5A636E]">
            Inhibitor SMILES (feeds active ML model)
          </label>
          <input
            id="dp-smiles"
            type="text"
            value={smiles}
            onChange={(e) => setSmiles(e.target.value)}
            placeholder="Paste canonical SMILES or resolve above..."
            className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs focus:border-[#0D7A5F] focus:outline-none"
          />
        </div>
        {candidateCompounds.length > 0 && (
          <div className="flex w-full flex-wrap items-center gap-1.5 pt-1 text-[11px]">
            <span className="text-[#5A636E]">Load from panel:</span>
            {candidateCompounds.map((c, idx) => (
              <button
                key={`${c.smiles}-${idx}`}
                type="button"
                onClick={() => {
                  setCompoundName(c.compound_name)
                  setSmiles(c.smiles)
                }}
                className="rounded-full border border-[#CBE7DF] bg-[#EBF7F3] px-2.5 py-0.5 text-[11px] font-medium text-[#0B5D48] hover:bg-[#DCF1EA]"
              >
                {c.compound_name}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* =================================================================== */}
      {/* MODE 1: DYNAMIC MICROPLATE & KINETICS SIMULATOR                     */}
      {/* =================================================================== */}
      {subMode === 'simulator' && (
        <div className="mt-4 space-y-4">
          {/* Concentration Series Editor (6, 8, or custom) */}
          <div className="rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[#14171A]">
                1. Inhibitor Concentration Series ({concentrations.length} concentrations ×{' '}
                {plateMode === 'replicates'
                  ? `${replicates} replicates = ${concentrations.length * replicates}`
                  : `${timePointsText.split(/[,\s]+/).filter(Boolean).length} time points = ${
                      concentrations.length * Math.max(1, timePointsText.split(/[,\s]+/).filter(Boolean).length)
                    }`}{' '}
                sample absorbances)
              </span>
              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setConcentrations(PRESET_6_CONCS)}
                  className="rounded border border-[#D4D7D0] bg-white px-2 py-1 text-[11px] font-medium text-[#374151] hover:bg-[#F0F1EC]"
                >
                  6 Concentrations
                </button>
                <button
                  type="button"
                  onClick={() => setConcentrations(PRESET_8_CONCS)}
                  className="rounded border border-[#0D7A5F] bg-[#EBF7F3] px-2 py-1 text-[11px] font-medium text-[#0B5D48] hover:bg-[#DCF1EA]"
                >
                  8 Concentrations (32 ODs)
                </button>
                {simResult && (
                  <button
                    type="button"
                    onClick={() => handleCenterOnPredictedIC50(concentrations.length <= 6 ? 6 : 8)}
                    className="rounded border border-[#1D4E7A] bg-[#EEF2F6] px-2 py-1 text-[11px] font-medium text-[#1D4E7A] hover:bg-[#E1EAF2]"
                  >
                    Auto-Center on ML IC50
                  </button>
                )}
              </div>
            </div>

            <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
              {concentrations.map((c, idx) => (
                <span
                  key={`${c}-${idx}`}
                  className="inline-flex items-center gap-1 rounded-md border border-[#D4D7D0] bg-white px-2 py-1 font-mono text-xs text-[#14171A]"
                >
                  <span className="text-[10px] text-[#6B7280]">{String.fromCharCode(65 + idx)}:</span>
                  {c} µM
                  {concentrations.length > 2 && (
                    <button
                      type="button"
                      onClick={() => handleRemoveConcentration(c)}
                      aria-label={`Remove ${c} uM`}
                      className="ml-0.5 text-[#9CA3AF] hover:text-[#C0392B]"
                    >
                      ×
                    </button>
                  )}
                </span>
              ))}
              <div className="inline-flex items-center gap-1">
                <input
                  type="number"
                  step="any"
                  min={0}
                  value={newConcInput}
                  onChange={(e) => setNewConcInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault()
                      handleAddConcentration()
                    }
                  }}
                  placeholder="+ µM"
                  className="w-20 rounded-md border border-[#D4D7D0] bg-white px-2 py-1 font-mono text-xs focus:border-[#0D7A5F] focus:outline-none"
                />
                <button
                  type="button"
                  onClick={handleAddConcentration}
                  className="inline-flex items-center rounded-md border border-[#D4D7D0] bg-white px-2 py-1 text-xs text-[#14171A] hover:bg-[#F0F1EC]"
                >
                  <Plus className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </div>

          {/* Dynamic Enzyme (Lipase) + Substrate (pNPP) + Plate Controls */}
          <div className="grid grid-cols-1 gap-3 rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-3.5 md:grid-cols-2 lg:grid-cols-4">
            <div>
              <div className="flex items-center justify-between text-[11px] font-medium text-[#374151]">
                <span>Enzyme Amount ([E])</span>
                <span className="font-mono font-semibold text-[#0D7A5F]">{enzymeFactor.toFixed(2)}×</span>
              </div>
              <input
                type="range"
                min={0.1}
                max={3.0}
                step={0.05}
                value={enzymeFactor}
                onChange={(e) => setEnzymeFactor(Number(e.target.value))}
                className="mt-1.5 w-full accent-[#0D7A5F]"
              />
              <span className="text-[10px] text-[#6B7280]">Scales catalytic Vmax linearly</span>
            </div>

            <div>
              <div className="flex items-center justify-between text-[11px] font-medium text-[#374151]">
                <span>Enzyme Health (% Active)</span>
                <span
                  className={`font-mono font-semibold ${
                    enzymeActivityPct >= 60
                      ? 'text-[#0D7A5F]'
                      : enzymeActivityPct >= 25
                        ? 'text-[#B4690E]'
                        : 'text-[#C0392B]'
                  }`}
                >
                  {enzymeActivityPct}%
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={100}
                step={2}
                value={enzymeActivityPct}
                onChange={(e) => setEnzymeActivityPct(Number(e.target.value))}
                className="mt-1.5 w-full accent-[#0D7A5F]"
              />
              <span className="text-[10px] text-[#6B7280]">Slide low to simulate degraded enzyme</span>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label htmlFor="dp-sub" className="block text-[11px] font-medium text-[#374151]">
                  [S] Substrate (µM)
                </label>
                <input
                  id="dp-sub"
                  type="number"
                  min={1}
                  step={25}
                  value={substrateConc}
                  onChange={(e) => setSubstrateConc(Math.max(1, Number(e.target.value) || 1))}
                  className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2 py-1 font-mono text-xs tabular-nums"
                />
              </div>
              <div>
                <label htmlFor="dp-km" className="block text-[11px] font-medium text-[#374151]">
                  Enzyme Km (µM)
                </label>
                <input
                  id="dp-km"
                  type="number"
                  min={1}
                  step={25}
                  value={kmUm}
                  onChange={(e) => setKmUm(Math.max(1, Number(e.target.value) || 1))}
                  className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2 py-1 font-mono text-xs tabular-nums"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label htmlFor="dp-mode" className="block text-[11px] font-medium text-[#374151]">
                  Inhibition Type
                </label>
                <select
                  id="dp-mode"
                  value={inhibitionMode}
                  onChange={(e) => setInhibitionMode(e.target.value as 'competitive' | 'non_competitive' | 'mixed')}
                  className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-1.5 py-1 text-xs"
                >
                  <option value="competitive">Competitive</option>
                  <option value="mixed">Mixed</option>
                  <option value="non_competitive">Non-Comp.</option>
                </select>
              </div>
              <div>
                <label htmlFor="dp-pmode" className="block text-[11px] font-medium text-[#374151]">
                  Matrix Axis
                </label>
                <select
                  id="dp-pmode"
                  value={plateMode}
                  onChange={(e) => setPlateMode(e.target.value as 'replicates' | 'time_course')}
                  className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-1.5 py-1 text-xs"
                >
                  <option value="replicates">Replicates (×n)</option>
                  <option value="time_course">Time-Course (min)</option>
                </select>
              </div>
            </div>

            {plateMode === 'replicates' ? (
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label htmlFor="dp-reps" className="block text-[11px] font-medium text-[#374151]">
                    Replicates / Conc
                  </label>
                  <input
                    id="dp-reps"
                    type="number"
                    min={1}
                    max={8}
                    value={replicates}
                    onChange={(e) => setReplicates(Math.max(1, Math.min(8, Number(e.target.value) || 1)))}
                    className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2 py-1 font-mono text-xs tabular-nums"
                  />
                </div>
                <div>
                  <label htmlFor="dp-inc" className="block text-[11px] font-medium text-[#374151]">
                    Incubation (min)
                  </label>
                  <input
                    id="dp-inc"
                    type="number"
                    min={1}
                    max={240}
                    value={incubationMin}
                    onChange={(e) => setIncubationMin(Math.max(1, Number(e.target.value) || 30))}
                    className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2 py-1 font-mono text-xs tabular-nums"
                  />
                </div>
              </div>
            ) : (
              <div>
                <label htmlFor="dp-times" className="block text-[11px] font-medium text-[#374151]">
                  Kinetic Time Points (min, comma-sep)
                </label>
                <input
                  id="dp-times"
                  type="text"
                  value={timePointsText}
                  onChange={(e) => setTimePointsText(e.target.value)}
                  className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2 py-1 font-mono text-xs"
                />
              </div>
            )}

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label htmlFor="dp-temp" className="block text-[11px] font-medium text-[#374151]">
                  Temp (°C)
                </label>
                <input
                  id="dp-temp"
                  type="number"
                  min={4}
                  max={80}
                  value={tempC}
                  onChange={(e) => setTempC(Number(e.target.value) || 37)}
                  className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2 py-1 font-mono text-xs tabular-nums"
                />
              </div>
              <div>
                <label htmlFor="dp-cv" className="block text-[11px] font-medium text-[#374151]">
                  Well Noise CV%
                </label>
                <input
                  id="dp-cv"
                  type="number"
                  min={0}
                  max={15}
                  step={0.5}
                  value={noiseCvPct}
                  onChange={(e) => setNoiseCvPct(Math.max(0, Math.min(15, Number(e.target.value) || 0)))}
                  className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2 py-1 font-mono text-xs tabular-nums"
                />
              </div>
            </div>

            <div className="flex items-end gap-2 lg:col-span-2">
              <button
                type="button"
                onClick={() => void runSimulation()}
                disabled={simLoading || !hasActiveModel || !smiles.trim()}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#0D7A5F] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#0A624C] disabled:opacity-50"
              >
                {simLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FlaskConical className="h-3.5 w-3.5" />}
                Simulate Plate
              </button>
              {simResult && (
                <>
                  <button
                    type="button"
                    onClick={handleTransferToRawFitter}
                    className="inline-flex items-center gap-1 rounded-md border border-[#1D4E7A] bg-[#EEF2F6] px-2.5 py-1.5 text-xs font-medium text-[#1D4E7A] hover:bg-[#E1EAF2]"
                  >
                    Edit in Raw Fitter
                    <ArrowRight className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={handleExportPlateCsv}
                    className="inline-flex items-center gap-1 rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 text-xs font-medium text-[#14171A] hover:bg-[#F0F1EC]"
                  >
                    <Download className="h-3.5 w-3.5" />
                    CSV
                  </button>
                </>
              )}
            </div>
          </div>

          {simError && (
            <div className="rounded-md border border-[#F5C6CB] bg-[#FDF3F2] px-3 py-2 text-xs text-[#A62B20]">
              {simError}
            </div>
          )}

          {!smiles.trim() && (
            <div className="rounded-lg border border-dashed border-[#D4D7D0] bg-[#FAFAF8] p-5 text-center text-xs text-[#6B7280]">
              Resolve an inhibitor above (e.g., <strong>Ethyl cinnamate</strong>, <strong>Cinnamaldehyde</strong>, or{' '}
              <strong>Orlistat</strong>) or click any compound from your panel to generate a live dynamic{' '}
              <code className="font-mono">{concentrations.length * replicates}</code>-absorbance spectrophotometer plate driven by{' '}
              <strong>{target.active_model_algorithm ?? 'QSAR ML'}</strong> + Michaelis–Menten / Cheng–Prusoff kinetics.
            </div>
          )}

          {simResult && (
            <div className="space-y-3.5">
              {/* Live KPI Strip */}
              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
                <div className="rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-2.5">
                  <span className="block text-[10px] font-semibold uppercase text-[#6B7280]">Matrix Readings</span>
                  <span className="font-mono text-base font-bold text-[#14171A]">
                    {simResult.total_sample_absorbances} ODs
                  </span>
                  <span className="block text-[10px] text-[#5A636E]">
                    @ λ={simResult.wavelength_nm} nm · {simResult.plate_mode}
                  </span>
                </div>
                <div className="rounded-lg border border-[#CBE7DF] bg-[#F5FBF9] p-2.5">
                  <span className="block text-[10px] font-semibold uppercase text-[#0B5D48]">Dynamic Apparent IC50</span>
                  <span className="font-mono text-base font-bold text-[#0D7A5F]">
                    {formatConc(simResult.dynamic_apparent_ic50_nm)}
                  </span>
                  <span className="block font-mono text-[10px] text-[#5A636E]">
                    ML ref: {simResult.ml_reference_ic50_um.toFixed(2)} µM
                  </span>
                </div>
                <div className="rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-2.5">
                  <span className="block text-[10px] font-semibold uppercase text-[#6B7280]">Hill Fit from Plate</span>
                  <span className="font-mono text-base font-bold text-[#14171A]">
                    {simResult.fitted_ic50_from_plate_um !== null
                      ? formatConc(simResult.fitted_ic50_from_plate_um * 1000)
                      : 'Blocked'}
                  </span>
                  <span className="block font-mono text-[10px] text-[#5A636E]">
                    {simResult.fitted_plate_r2 !== null ? `R² = ${simResult.fitted_plate_r2.toFixed(3)}` : 'Signal failed QC'}
                  </span>
                </div>
                <div className="rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-2.5">
                  <span className="block text-[10px] font-semibold uppercase text-[#6B7280]">Cheng–Prusoff / Sat.</span>
                  <span className="font-mono text-sm font-semibold text-[#14171A]">
                    {simResult.cheng_prusoff_factor.toFixed(2)}× · {simResult.michaelis_saturation_pct}%
                  </span>
                  <span className="block text-[10px] text-[#5A636E]">
                    {simResult.inhibition_mode} · [S]/(Km+[S])
                  </span>
                </div>
                <div className="rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-2.5">
                  <span className="block text-[10px] font-semibold uppercase text-[#6B7280]">Assay Window / Z&apos;</span>
                  <span className="font-mono text-sm font-semibold text-[#14171A]">
                    ΔA {simResult.net_control_signal_au.toFixed(3)} ·{' '}
                    {simResult.z_prime_factor !== null ? `Z'=${simResult.z_prime_factor.toFixed(2)}` : `S/B ${simResult.signal_to_background}×`}
                  </span>
                  <span className="block text-[10px] text-[#5A636E]">
                    Blank {simResult.blank_mean_au.toFixed(3)} → Ctrl {simResult.control_mean_au.toFixed(3)}
                  </span>
                </div>
                <div
                  className={`rounded-lg border p-2.5 ${
                    simResult.enzyme_health_status === 'Healthy'
                      ? 'border-[#CBE7DF] bg-[#EBF7F3] text-[#0B5D48]'
                      : simResult.enzyme_health_status === 'Weak Signal'
                        ? 'border-[#E5C994] bg-[#FDF8EC] text-[#7C4706]'
                        : 'border-[#F5C6CB] bg-[#FDF3F2] text-[#A62B20]'
                  }`}
                >
                  <span className="block text-[10px] font-semibold uppercase">Enzyme QC</span>
                  <span className="text-xs font-bold">{simResult.enzyme_health_status}</span>
                  <span className="block text-[10px]">
                    Tanimoto {simResult.max_tanimoto_similarity.toFixed(2)} ({simResult.domain_status.split(' ')[0]})
                  </span>
                </div>
              </div>

              {/* PAINS / Brenk Interference Notice if triggered */}
              {simResult.descriptors.has_assay_interference && (
                <div className="flex items-start gap-2 rounded-md border border-[#E5C994] bg-[#FDF8EC] px-3 py-2 text-[11px] text-[#7C4706]">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <div>
                    <strong>Medicinal Chemistry Assay-Interference Alert (RDKit PAINS/Brenk):</strong>{' '}
                    {[...(simResult.descriptors.pains_alerts ?? []), ...(simResult.descriptors.brenk_alerts ?? [])].join(', ')}.{' '}
                    Include a compound-only optical blank at {simResult.wavelength_nm} nm to rule out colorimetric interference.
                  </div>
                </div>
              )}

              {/* Live Color-Coded Spectrophotometer Microplate Matrix */}
              <div className="overflow-x-auto rounded-lg border border-[#EAECE7]">
                <table className="w-full text-left font-mono text-xs">
                  <thead>
                    <tr className="bg-[#FAFAF8] text-[10px] font-semibold uppercase tracking-wider text-[#5A636E]">
                      <th className="border-b border-[#EAECE7] px-3 py-2">Plate Row</th>
                      <th className="border-b border-[#EAECE7] px-2.5 py-2 text-right">Conc (µM)</th>
                      {simResult.column_labels.map((col) => (
                        <th key={col} className="border-b border-[#EAECE7] px-2 py-2 text-center">
                          {col}
                        </th>
                      ))}
                      <th className="border-b border-[#EAECE7] px-2.5 py-2 text-right">Mean ± SD</th>
                      <th className="border-b border-[#EAECE7] px-2.5 py-2 text-right">% Inh</th>
                      <th className="border-b border-[#EAECE7] px-2.5 py-2 text-right">v0 (AU/m)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#F0F1EC]">
                    {/* Blank Row */}
                    <tr className="bg-[#F8FAFC] text-[11px]">
                      <td className="px-3 py-1.5 font-sans font-medium text-[#475569]">Blank (No Enzyme)</td>
                      <td className="px-2.5 py-1.5 text-right text-[#64748B]">0</td>
                      {simResult.blank_absorbances.map((v, i) => (
                        <td key={`b-${i}`} className="px-1.5 py-1 text-center">
                          <span className="inline-block w-16 rounded border border-[#E2E8F0] bg-white px-1.5 py-0.5 tabular-nums text-[#475569]">
                            {v.toFixed(3)}
                          </span>
                        </td>
                      ))}
                      <td className="px-2.5 py-1.5 text-right tabular-nums text-[#475569]">
                        {simResult.blank_mean_au.toFixed(3)}
                      </td>
                      <td className="px-2.5 py-1.5 text-right text-[#94A3B8]">—</td>
                      <td className="px-2.5 py-1.5 text-right text-[#94A3B8]">0.000</td>
                    </tr>

                    {/* Control Row */}
                    <tr className="bg-[#FFFBEB]/60 text-[11px]">
                      <td className="px-3 py-1.5 font-sans font-medium text-[#92400E]">Control (Enzyme + {simResult.substrate_name.split(' ')[0]})</td>
                      <td className="px-2.5 py-1.5 text-right text-[#92400E]">0</td>
                      {simResult.control_absorbances.map((v, i) => (
                        <td key={`c-${i}`} className="px-1.5 py-1 text-center">
                          <span
                            className={`inline-block w-16 rounded border px-1.5 py-0.5 font-semibold tabular-nums ${wellColorStyle(
                              v,
                              simResult.blank_mean_au,
                              simResult.control_mean_au,
                            )}`}
                          >
                            {v.toFixed(3)}
                          </span>
                        </td>
                      ))}
                      <td className="px-2.5 py-1.5 text-right font-semibold tabular-nums text-[#92400E]">
                        {simResult.control_mean_au.toFixed(3)}
                      </td>
                      <td className="px-2.5 py-1.5 text-right text-[#92400E]">0.0%</td>
                      <td className="px-2.5 py-1.5 text-right text-[#92400E]">
                        {((simResult.control_mean_au - simResult.blank_mean_au) / Math.max(incubationMin, 1)).toFixed(4)}
                      </td>
                    </tr>

                    {/* Sample Concentration Rows */}
                    {simResult.rows.map((row) => (
                      <tr key={row.row_label} className="hover:bg-[#FAFAF8]">
                        <td className="px-3 py-1.5 font-sans text-xs font-medium text-[#14171A]">{row.row_label}</td>
                        <td className="px-2.5 py-1.5 text-right font-semibold tabular-nums text-[#14171A]">
                          {row.conc_um}
                        </td>
                        {row.absorbances.map((v, ci) => (
                          <td key={`${row.row_label}-${ci}`} className="px-1.5 py-1 text-center">
                            <span
                              className={`inline-block w-16 rounded border px-1.5 py-0.5 tabular-nums ${wellColorStyle(
                                v,
                                simResult.blank_mean_au,
                                simResult.control_mean_au,
                              )}`}
                            >
                              {v.toFixed(3)}
                            </span>
                          </td>
                        ))}
                        <td className="px-2.5 py-1.5 text-right text-[11px] tabular-nums text-[#14171A]">
                          {row.mean_absorbance.toFixed(3)}{' '}
                          <span className="text-[#6B7280]">±{row.sd_absorbance.toFixed(3)}</span>
                        </td>
                        <td className="px-2.5 py-1.5 text-right font-semibold tabular-nums text-[#0D7A5F]">
                          {row.inhibition_pct.toFixed(1)}%
                        </td>
                        <td className="px-2.5 py-1.5 text-right text-[11px] tabular-nums text-[#5A636E]">
                          {row.initial_velocity_au_per_min !== null ? row.initial_velocity_au_per_min.toFixed(4) : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {/* =================================================================== */}
      {/* MODE 2: EDITABLE MULTI-WELL RAW OD MATRIX FITTER (e.g. 32 ODs)      */}
      {/* =================================================================== */}
      {subMode === 'raw_fitter' && (
        <form onSubmit={handleRunRawMatrixFit} className="mt-4 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-semibold text-[#14171A]">
              Editable Spectrophotometer Well Matrix ({rawRows.length} concentrations × {rawColCount} replicates = {totalRawCells} sample ODs @ {protocol?.wavelength_nm ?? 405} nm)
            </span>
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                onClick={() => handleRawRowCountPreset(6)}
                className="rounded border border-[#D4D7D0] bg-white px-2 py-1 text-[11px] font-medium text-[#374151] hover:bg-[#F0F1EC]"
              >
                6 Rows (24 ODs)
              </button>
              <button
                type="button"
                onClick={() => handleRawRowCountPreset(8)}
                className="rounded border border-[#0D7A5F] bg-[#EBF7F3] px-2 py-1 text-[11px] font-medium text-[#0B5D48] hover:bg-[#DCF1EA]"
              >
                8 Rows (32 ODs)
              </button>
              <button
                type="button"
                onClick={handleAddRawRow}
                className="inline-flex items-center gap-1 rounded border border-[#D4D7D0] bg-white px-2 py-1 text-[11px] font-medium text-[#14171A] hover:bg-[#F0F1EC]"
              >
                <Plus className="h-3 w-3" /> Add Row
              </button>
            </div>
          </div>

          <div className="overflow-x-auto rounded-lg border border-[#EAECE7]">
            <table className="w-full text-left font-mono text-xs">
              <thead>
                <tr className="bg-[#FAFAF8] text-[10px] font-semibold uppercase text-[#5A636E]">
                  <th className="border-b border-[#EAECE7] px-3 py-2">Row</th>
                  <th className="border-b border-[#EAECE7] px-2 py-2">Conc (µM)</th>
                  {Array.from({ length: rawColCount }, (_, j) => (
                    <th key={j} className="border-b border-[#EAECE7] px-2 py-2 text-center">
                      Rep {j + 1} (AU)
                    </th>
                  ))}
                  <th className="border-b border-[#EAECE7] px-2 py-2" />
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F0F1EC]">
                <tr className="bg-[#F8FAFC]">
                  <td className="px-3 py-1.5 font-sans text-[11px] font-medium text-[#475569]">Blank (No Enzyme)</td>
                  <td className="px-2 py-1.5 text-[#94A3B8]">0</td>
                  {rawBlankWells.map((val, j) => (
                    <td key={`rb-${j}`} className="px-1.5 py-1">
                      <input
                        type="number"
                        step="any"
                        value={val}
                        onChange={(e) =>
                          setRawBlankWells((prev) => prev.map((x, idx) => (idx === j ? e.target.value : x)))
                        }
                        className="w-20 rounded border border-[#CBD5E1] bg-white px-1.5 py-1 text-center font-mono text-xs tabular-nums"
                      />
                    </td>
                  ))}
                  <td />
                </tr>
                <tr className="bg-[#FFFBEB]/60">
                  <td className="px-3 py-1.5 font-sans text-[11px] font-medium text-[#92400E]">Control (100% Enz)</td>
                  <td className="px-2 py-1.5 text-[#92400E]">0</td>
                  {rawCtrlWells.map((val, j) => (
                    <td key={`rc-${j}`} className="px-1.5 py-1">
                      <input
                        type="number"
                        step="any"
                        value={val}
                        onChange={(e) =>
                          setRawCtrlWells((prev) => prev.map((x, idx) => (idx === j ? e.target.value : x)))
                        }
                        className="w-20 rounded border border-[#FCD34D] bg-white px-1.5 py-1 text-center font-mono text-xs tabular-nums"
                      />
                    </td>
                  ))}
                  <td />
                </tr>
                {rawRows.map((row, ri) => (
                  <tr key={row.id}>
                    <td className="px-3 py-1.5 font-sans text-xs font-medium text-[#14171A]">
                      Row {String.fromCharCode(65 + (ri % 26))}
                    </td>
                    <td className="px-1.5 py-1">
                      <input
                        type="number"
                        step="any"
                        value={row.conc}
                        onChange={(e) =>
                          setRawRows((prev) =>
                            prev.map((r, idx) => (idx === ri ? { ...r, conc: e.target.value } : r)),
                          )
                        }
                        placeholder="µM"
                        className="w-20 rounded border border-[#D4D7D0] bg-white px-1.5 py-1 font-mono text-xs tabular-nums"
                      />
                    </td>
                    {row.wells.map((w, ci) => (
                      <td key={`${row.id}-${ci}`} className="px-1.5 py-1">
                        <input
                          type="number"
                          step="any"
                          value={w}
                          onChange={(e) =>
                            setRawRows((prev) =>
                              prev.map((r, idx) =>
                                idx === ri
                                  ? { ...r, wells: r.wells.map((x, j) => (j === ci ? e.target.value : x)) }
                                  : r,
                              ),
                            )
                          }
                          placeholder="0.450"
                          className="w-20 rounded border border-[#D4D7D0] bg-white px-1.5 py-1 text-center font-mono text-xs tabular-nums focus:border-[#0D7A5F] focus:outline-none"
                        />
                      </td>
                    ))}
                    <td className="px-1.5 py-1 text-right">
                      {rawRows.length > 4 && (
                        <button
                          type="button"
                          onClick={() => setRawRows((prev) => prev.filter((_, idx) => idx !== ri))}
                          className="rounded p-1 text-[#9CA3AF] hover:text-[#C0392B]"
                          aria-label="Remove row"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-[11px] text-[#5A636E]">
              Tip: Click <strong>Edit in Raw Fitter</strong> in the Simulator tab to pre-fill a 32-well plate, or type your real spectrophotometer ODs directly above.
            </span>
            <button
              type="submit"
              disabled={rawLoading}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#14171A] px-4 py-2 text-xs font-semibold text-white hover:bg-[#2B3137] disabled:opacity-50"
            >
              {rawLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Activity className="h-3.5 w-3.5" />}
              Determine IC50 &amp; Run Z&apos; Enzyme QC
            </button>
          </div>

          {rawError && (
            <div className="rounded-md border border-[#F5C6CB] bg-[#FDF3F2] px-3 py-2 text-xs text-[#A62B20]">
              {rawError}
            </div>
          )}

          {rawResult && (
            <div className="space-y-3 rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-4 text-xs">
              <div
                className={`flex items-start gap-2 rounded-md border p-3 ${
                  rawResult.enzyme_health_status === 'Healthy'
                    ? 'border-[#CBE7DF] bg-[#EBF7F3] text-[#0B5D48]'
                    : rawResult.enzyme_health_status === 'Weak Signal'
                      ? 'border-[#E5C994] bg-[#FDF8EC] text-[#7C4706]'
                      : 'border-[#F5C6CB] bg-[#FDF3F2] text-[#A62B20]'
                }`}
              >
                {rawResult.enzyme_health_status === 'Healthy' ? (
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
                ) : (
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                )}
                <div>
                  <div className="font-semibold">
                    Enzyme QC ({rawResult.total_readings} readings): {rawResult.enzyme_health_status} · ΔA ={' '}
                    {rawResult.net_control_signal_au.toFixed(3)} AU · S/B = {rawResult.signal_to_background.toFixed(2)}×
                    {rawResult.z_prime_factor !== null && ` · Z' = ${rawResult.z_prime_factor.toFixed(3)} (${rawResult.z_prime_grade})`}
                  </div>
                  <p className="mt-0.5 text-[11px]">{rawResult.enzyme_health_message}</p>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="rounded-md border border-[#EAECE7] bg-white p-3">
                  <span className="block text-[10px] font-semibold uppercase text-[#6B7280]">
                    Determined Wet-Lab IC50 (Nonlinear Hill Fit)
                  </span>
                  <div className="mt-1 font-mono text-base font-bold text-[#0D7A5F]">
                    {rawResult.fitted_ic50_um !== null ? formatConc(rawResult.fitted_ic50_um * 1000) : 'Unavailable (QC Failed)'}
                  </div>
                  {rawResult.fitted_ic50_ci_low_um !== null && rawResult.fitted_ic50_ci_high_um !== null && (
                    <div className="font-mono text-[11px] text-[#4B5563]">
                      95% CI: {formatConc(rawResult.fitted_ic50_ci_low_um * 1000)} –{' '}
                      {formatConc(rawResult.fitted_ic50_ci_high_um * 1000)} · Hill h = {rawResult.fitted_hill_slope?.toFixed(2)} · R² ={' '}
                      {rawResult.fit_r2?.toFixed(3)}
                    </div>
                  )}
                  <p className="mt-1 text-[11px] text-[#5A636E]">{rawResult.fit_note}</p>
                </div>

                <div className="rounded-md border border-[#EAECE7] bg-white p-3">
                  <span className="block text-[10px] font-semibold uppercase text-[#6B7280]">
                    Side-by-Side Active ML Prediction
                  </span>
                  <div className="mt-1 font-mono text-base font-bold text-[#1D4E7A]">
                    {rawResult.ml_predicted_ic50_um !== null
                      ? formatConc(rawResult.ml_predicted_ic50_um * 1000)
                      : 'Provide SMILES above for ML comparison'}
                  </div>
                  {rawResult.ml_model_version && (
                    <div className="font-mono text-[11px] text-[#5A636E]">Model: {rawResult.ml_model_version}</div>
                  )}
                </div>
              </div>
            </div>
          )}
        </form>
      )}
    </section>
  )
}
