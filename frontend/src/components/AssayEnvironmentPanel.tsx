import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  Beaker,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Loader2,
  Plus,
  Search,
  Settings2,
  TestTube2,
} from 'lucide-react'
import {
  api,
  type AssayProtocol,
  type RawAssayAnalyzeResponse,
  type TargetSummary,
} from '../api/client'

interface AssayEnvironmentPanelProps {
  target: TargetSummary
  onLoadGoldStandard: (name: string, smiles: string) => void
  onProtocolChanged: (protocol: AssayProtocol | null) => void
}

export function AssayEnvironmentPanel({
  target,
  onLoadGoldStandard,
  onProtocolChanged,
}: AssayEnvironmentPanelProps) {
  const [protocol, setProtocol] = useState<AssayProtocol | null>(null)
  const [loading, setLoading] = useState(true)
  const [editorOpen, setEditorOpen] = useState(false)
  const [rawQcOpen, setRawQcOpen] = useState(false)

  // Protocol form fields
  const [protocolName, setProtocolName] = useState('')
  const [substrateName, setSubstrateName] = useState('')
  const [substrateSmiles, setSubstrateSmiles] = useState('')
  const [substrateConc, setSubstrateConc] = useState('')
  const [kmUm, setKmUm] = useState('')
  const [readoutType, setReadoutType] = useState<'spectrophotometric' | 'fluorometric' | 'luminescence' | 'lc_ms'>('spectrophotometric')
  const [wavelengthNm, setWavelengthNm] = useState('405')
  const [chromophore, setChromophore] = useState('')
  const [bufferName, setBufferName] = useState('')
  const [bufferPh, setBufferPh] = useState('7.4')
  const [tempC, setTempC] = useState('37')
  const [incubationMin, setIncubationMin] = useState('30')
  const [solvent, setSolvent] = useState('')
  const [goldName, setGoldName] = useState('')
  const [goldSmiles, setGoldSmiles] = useState('')
  const [blankAbs, setBlankAbs] = useState('0.05')
  const [ctrlAbs, setCtrlAbs] = useState('0.85')
  const [concsText, setConcsText] = useState('0.01, 0.1, 1, 10, 50, 100, 500')
  const [notes, setNotes] = useState('')

  const [saving, setSaving] = useState(false)
  const [lookingUpField, setLookingUpField] = useState<'substrate' | 'gold' | null>(null)
  const [feedback, setFeedback] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null)

  // Raw Spectrophotometer OD QC tool
  const [qcBlank, setQcBlank] = useState('0.05')
  const [qcCtrl, setQcCtrl] = useState('0.85')
  const [qcCompound, setQcCompound] = useState('')
  const [qcRowsText, setQcRowsText] = useState('0.1, 0.80\n1, 0.68\n10, 0.45\n50, 0.22\n100, 0.14\n500, 0.08')
  const [qcRunning, setQcRunning] = useState(false)
  const [qcResult, setQcResult] = useState<RawAssayAnalyzeResponse | null>(null)

  const populateForm = useCallback((p: AssayProtocol | null) => {
    if (!p) {
      setProtocolName('')
      setSubstrateName('')
      setSubstrateSmiles('')
      setSubstrateConc('')
      setKmUm('')
      setReadoutType('spectrophotometric')
      setWavelengthNm('405')
      setChromophore('')
      setBufferName('')
      setBufferPh('7.4')
      setTempC('37')
      setIncubationMin('30')
      setSolvent('')
      setGoldName('')
      setGoldSmiles('')
      setBlankAbs('0.05')
      setCtrlAbs('0.85')
      setConcsText('0.01, 0.1, 1, 10, 50, 100, 500')
      setNotes('')
      return
    }
    setProtocolName(p.protocol_name)
    setSubstrateName(p.substrate_name)
    setSubstrateSmiles(p.substrate_smiles ?? '')
    setSubstrateConc(p.substrate_conc_um !== null ? String(p.substrate_conc_um) : '')
    setKmUm(p.km_um !== null ? String(p.km_um) : '')
    setReadoutType(p.readout_type)
    setWavelengthNm(p.wavelength_nm !== null ? String(p.wavelength_nm) : '')
    setChromophore(p.chromophore_product ?? '')
    setBufferName(p.buffer_name ?? '')
    setBufferPh(p.buffer_ph !== null ? String(p.buffer_ph) : '')
    setTempC(String(p.temperature_c))
    setIncubationMin(p.incubation_min !== null ? String(p.incubation_min) : '')
    setSolvent(p.solvent_cosolvent ?? '')
    setGoldName(p.gold_standard_name ?? '')
    setGoldSmiles(p.gold_standard_smiles ?? '')
    setBlankAbs(String(p.blank_absorbance))
    setCtrlAbs(String(p.control_absorbance))
    setConcsText(p.default_concentrations_um.join(', '))
    setNotes(p.notes ?? '')
    setQcBlank(String(p.blank_absorbance))
    setQcCtrl(String(p.control_absorbance))
  }, [])

  useEffect(() => {
    let active = true
    setLoading(true)
    api
      .getAssayProtocol(target.id)
      .then((p) => {
        if (!active) return
        setProtocol(p)
        populateForm(p)
        onProtocolChanged(p)
      })
      .catch(() => {
        if (active) setProtocol(null)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [target.id, populateForm, onProtocolChanged])

  const handleLookup = async (which: 'substrate' | 'gold') => {
    const q = which === 'substrate' ? substrateName.trim() : goldName.trim()
    if (!q) return
    setLookingUpField(which)
    setFeedback(null)
    try {
      const res = await api.lookupPubChem(q)
      if (which === 'substrate') setSubstrateSmiles(res.canonical_smiles)
      else setGoldSmiles(res.canonical_smiles)
      setFeedback({ kind: 'ok', text: `Resolved SMILES for ${res.query} (PubChem CID ${res.cid}).` })
    } catch (err) {
      setFeedback({ kind: 'err', text: err instanceof Error ? err.message : 'PubChem lookup failed.' })
    } finally {
      setLookingUpField(null)
    }
  }

  const handleSaveProtocol = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    setFeedback(null)
    try {
      const parsedConcs = concsText
        .split(/[,\s]+/)
        .map((s) => Number(s.trim()))
        .filter((n) => Number.isFinite(n) && n > 0)

      const saved = await api.saveAssayProtocol(target.id, {
        protocol_name: protocolName.trim(),
        substrate_name: substrateName.trim(),
        substrate_smiles: substrateSmiles.trim() || null,
        substrate_conc_um: substrateConc.trim() ? Number(substrateConc) : null,
        km_um: kmUm.trim() ? Number(kmUm) : null,
        readout_type: readoutType,
        wavelength_nm: wavelengthNm.trim() ? Number(wavelengthNm) : null,
        chromophore_product: chromophore.trim() || null,
        buffer_name: bufferName.trim() || null,
        buffer_ph: bufferPh.trim() ? Number(bufferPh) : null,
        temperature_c: Number(tempC) || 37.0,
        incubation_min: incubationMin.trim() ? Number(incubationMin) : null,
        solvent_cosolvent: solvent.trim() || null,
        gold_standard_name: goldName.trim() || null,
        gold_standard_smiles: goldSmiles.trim() || null,
        blank_absorbance: Number(blankAbs) || 0.05,
        control_absorbance: Number(ctrlAbs) || 0.85,
        default_concentrations_um: parsedConcs.length > 0 ? parsedConcs : [0.01, 0.1, 1, 10, 50, 100, 500],
        notes: notes.trim() || null,
      })
      setProtocol(saved)
      populateForm(saved)
      onProtocolChanged(saved)
      setEditorOpen(false)
      setFeedback({ kind: 'ok', text: 'Wet-lab assay environment saved. Virtual spectrophotometer & Cheng–Prusoff kinetics updated.' })
    } catch (err) {
      setFeedback({ kind: 'err', text: err instanceof Error ? err.message : 'Failed to save assay protocol.' })
    } finally {
      setSaving(false)
    }
  }

  const handleRunRawQc = async (e: React.FormEvent) => {
    e.preventDefault()
    setQcRunning(true)
    setFeedback(null)
    try {
      const points = qcRowsText
        .split(/\n+/)
        .map((line) => line.trim())
        .filter(Boolean)
        .map((line) => {
          const [cStr, aStr] = line.split(/[,\t;\s]+/)
          return { conc_um: Number(cStr), absorbance: Number(aStr) }
        })
        .filter((p) => Number.isFinite(p.conc_um) && p.conc_um > 0 && Number.isFinite(p.absorbance) && p.absorbance >= 0)

      if (points.length === 0) {
        throw new Error('Enter at least one valid "concentration_uM, absorbance" pair.')
      }

      const res = await api.analyzeRawAssay(target.id, {
        compound_name: qcCompound.trim() || null,
        blank_absorbance: Number(qcBlank),
        control_absorbance: Number(qcCtrl),
        wavelength_nm: protocol?.wavelength_nm ?? (wavelengthNm ? Number(wavelengthNm) : null),
        points,
      })
      setQcResult(res)
    } catch (err) {
      setFeedback({ kind: 'err', text: err instanceof Error ? err.message : 'Raw OD analysis failed.' })
    } finally {
      setQcRunning(false)
    }
  }

  return (
    <section className="rounded-xl border border-[#E4E6E1] bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#EEF2F6] text-[#1D4E7A]">
            <Beaker className="h-4 w-4" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-[#14171A]">
              Wet-Lab Assay Environment &amp; Spectrophotometer Protocol
            </h3>
            <p className="mt-0.5 text-xs text-[#5A636E]">
              Configure the exact substrate, detection wavelength (λ), temperature, buffer pH, Cheng–Prusoff kinetics ([S] &amp; Km), and Gold Standard control for <strong>{target.name}</strong>.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {protocol?.gold_standard_name && protocol.gold_standard_smiles && (
            <button
              type="button"
              onClick={() => onLoadGoldStandard(protocol.gold_standard_name!, protocol.gold_standard_smiles!)}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#0D7A5F] bg-[#EBF7F3] px-3 py-1.5 text-xs font-medium text-[#0B5D48] hover:bg-[#DCF1EA]"
            >
              <Plus className="h-3.5 w-3.5" />
              Add {protocol.gold_standard_name} (Gold Standard)
            </button>
          )}
          <button
            type="button"
            onClick={() => setRawQcOpen((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#D4D7D0] bg-white px-3 py-1.5 text-xs font-medium text-[#374151] hover:bg-[#F7F7F4]"
          >
            <TestTube2 className="h-3.5 w-3.5" />
            Raw OD QC / Enzyme Health
            {rawQcOpen ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
          </button>
          <button
            type="button"
            onClick={() => setEditorOpen((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#D4D7D0] bg-white px-3 py-1.5 text-xs font-medium text-[#14171A] hover:bg-[#F7F7F4]"
          >
            <Settings2 className="h-3.5 w-3.5" />
            {protocol ? 'Edit Lab Protocol' : 'Configure Assay Protocol'}
            {editorOpen ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
          </button>
        </div>
      </div>

      {/* Active Protocol Summary Strip */}
      {loading ? (
        <div className="mt-3 flex items-center gap-2 text-xs text-[#5A636E]">
          <Loader2 className="h-3.5 w-3.5 animate-spin" /> Loading assay environment...
        </div>
      ) : protocol ? (
        <div className="mt-3.5 grid grid-cols-2 gap-2 rounded-lg border border-[#EAECE7] bg-[#FAFAF8] p-3 text-xs sm:grid-cols-3 lg:grid-cols-6">
          <div>
            <span className="block text-[10px] font-semibold uppercase tracking-wider text-[#6B7280]">Substrate</span>
            <span className="font-medium text-[#14171A]">{protocol.substrate_name}</span>
          </div>
          <div>
            <span className="block text-[10px] font-semibold uppercase tracking-wider text-[#6B7280]">Detection</span>
            <span className="font-mono font-semibold text-[#0D7A5F]">
              {protocol.wavelength_nm ? `λ = ${protocol.wavelength_nm} nm` : protocol.readout_type}
            </span>
            {protocol.chromophore_product && (
              <span className="block text-[10px] text-[#5A636E]">{protocol.chromophore_product}</span>
            )}
          </div>
          <div>
            <span className="block text-[10px] font-semibold uppercase tracking-wider text-[#6B7280]">Conditions</span>
            <span className="font-mono text-[#14171A]">
              {protocol.temperature_c.toFixed(1)} °C
              {protocol.buffer_ph ? ` · pH ${protocol.buffer_ph}` : ''}
            </span>
            {protocol.incubation_min && (
              <span className="block text-[10px] text-[#5A636E]">{protocol.incubation_min} min</span>
            )}
          </div>
          <div>
            <span className="block text-[10px] font-semibold uppercase tracking-wider text-[#6B7280]">Cheng–Prusoff</span>
            <span className="font-mono font-medium tabular-nums text-[#14171A]">
              1+[S]/Km = {protocol.cheng_prusoff_factor.toFixed(2)}×
            </span>
            <span className="block text-[10px] text-[#5A636E]">
              {protocol.substrate_conc_um && protocol.km_um
                ? `[S]=${protocol.substrate_conc_um}, Km=${protocol.km_um} µM`
                : 'Assumes [S] << Km'}
            </span>
          </div>
          <div>
            <span className="block text-[10px] font-semibold uppercase tracking-wider text-[#6B7280]">OD Window</span>
            <span className="font-mono tabular-nums text-[#14171A]">
              {protocol.blank_absorbance.toFixed(2)} – {protocol.control_absorbance.toFixed(2)} AU
            </span>
            <span className="block text-[10px] text-[#5A636E]">Blank → 100% Activity</span>
          </div>
          <div>
            <span className="block text-[10px] font-semibold uppercase tracking-wider text-[#6B7280]">Gold Standard</span>
            <span className="font-medium text-[#14171A]">{protocol.gold_standard_name || 'Not set'}</span>
            {protocol.buffer_name && (
              <span className="block truncate text-[10px] text-[#5A636E]" title={protocol.buffer_name}>
                {protocol.buffer_name}
              </span>
            )}
          </div>
        </div>
      ) : (
        <div className="mt-3 rounded-lg border border-dashed border-[#D4D7D0] bg-[#FAFAF8] px-3.5 py-2.5 text-xs text-[#5A636E]">
          No custom wet-lab protocol configured for this target yet. Click <strong>Configure Assay Protocol</strong> to set substrate (e.g., pNPP), detection wavelength (e.g., 405 nm), temperature, [S]/Km kinetics, and Gold Standard control.
        </div>
      )}

      {feedback && (
        <div
          className={`mt-3 rounded-md border px-3 py-2 text-xs ${
            feedback.kind === 'ok'
              ? 'border-[#CBE7DF] bg-[#EBF7F3] text-[#0B5D48]'
              : 'border-[#F5C6CB] bg-[#FDF3F2] text-[#A62B20]'
          }`}
        >
          {feedback.text}
        </div>
      )}

      {/* Configurable Protocol Editor */}
      {editorOpen && (
        <form onSubmit={handleSaveProtocol} className="mt-4 space-y-3.5 rounded-lg border border-[#D9DCE3] bg-[#FAFAF8] p-4">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <div>
              <label htmlFor="ap-name" className="block text-xs font-medium text-[#374151]">
                Protocol Name *
              </label>
              <input
                id="ap-name"
                type="text"
                required
                value={protocolName}
                onChange={(e) => setProtocolName(e.target.value)}
                placeholder="e.g. pNPP Colorimetric Lipase Assay"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 text-xs focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="ap-sub" className="block text-xs font-medium text-[#374151]">
                Substrate Name *
              </label>
              <div className="mt-1 flex gap-1.5">
                <input
                  id="ap-sub"
                  type="text"
                  required
                  value={substrateName}
                  onChange={(e) => setSubstrateName(e.target.value)}
                  placeholder="e.g. 4-nitrophenyl palmitate"
                  className="w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 text-xs focus:border-[#0D7A5F] focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => void handleLookup('substrate')}
                  disabled={lookingUpField === 'substrate' || !substrateName.trim()}
                  className="inline-flex shrink-0 items-center gap-1 rounded-md border border-[#D4D7D0] bg-white px-2 py-1 text-[11px] text-[#374151] hover:bg-[#F0F1EC]"
                >
                  {lookingUpField === 'substrate' ? <Loader2 className="h-3 w-3 animate-spin" /> : <Search className="h-3 w-3" />}
                  SMILES
                </button>
              </div>
            </div>
            <div>
              <label htmlFor="ap-sub-smi" className="block text-xs font-medium text-[#374151]">
                Substrate SMILES (optional)
              </label>
              <input
                id="ap-sub-smi"
                type="text"
                value={substrateSmiles}
                onChange={(e) => setSubstrateSmiles(e.target.value)}
                placeholder="RDKit-validated SMILES"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <div>
              <label htmlFor="ap-readout" className="block text-xs font-medium text-[#374151]">
                Readout Mode
              </label>
              <select
                id="ap-readout"
                value={readoutType}
                onChange={(e) => setReadoutType(e.target.value as AssayProtocol['readout_type'])}
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2 py-1.5 text-xs focus:border-[#0D7A5F] focus:outline-none"
              >
                <option value="spectrophotometric">Spectrophotometric</option>
                <option value="fluorometric">Fluorometric</option>
                <option value="luminescence">Luminescence</option>
                <option value="lc_ms">HPLC / LC-MS</option>
              </select>
            </div>
            <div>
              <label htmlFor="ap-wl" className="block text-xs font-medium text-[#374151]">
                Wavelength λ (nm)
              </label>
              <input
                id="ap-wl"
                type="number"
                min={190}
                max={1200}
                value={wavelengthNm}
                onChange={(e) => setWavelengthNm(e.target.value)}
                placeholder="405"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs tabular-nums focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="ap-chromo" className="block text-xs font-medium text-[#374151]">
                Measured Product
              </label>
              <input
                id="ap-chromo"
                type="text"
                value={chromophore}
                onChange={(e) => setChromophore(e.target.value)}
                placeholder="p-Nitrophenol (pNP)"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 text-xs focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="ap-temp" className="block text-xs font-medium text-[#374151]">
                Temp (°C)
              </label>
              <input
                id="ap-temp"
                type="number"
                step="any"
                value={tempC}
                onChange={(e) => setTempC(e.target.value)}
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs tabular-nums focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="ap-ph" className="block text-xs font-medium text-[#374151]">
                Buffer pH
              </label>
              <input
                id="ap-ph"
                type="number"
                step="any"
                value={bufferPh}
                onChange={(e) => setBufferPh(e.target.value)}
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs tabular-nums focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="ap-inc" className="block text-xs font-medium text-[#374151]">
                Incubation (min)
              </label>
              <input
                id="ap-inc"
                type="number"
                step="any"
                value={incubationMin}
                onChange={(e) => setIncubationMin(e.target.value)}
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs tabular-nums focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <div>
              <label htmlFor="ap-s" className="block text-xs font-medium text-[#374151]">
                [S] Substrate (µM)
              </label>
              <input
                id="ap-s"
                type="number"
                step="any"
                value={substrateConc}
                onChange={(e) => setSubstrateConc(e.target.value)}
                placeholder="e.g. 500"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs tabular-nums focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="ap-km" className="block text-xs font-medium text-[#374151]">
                Enzyme Km (µM)
              </label>
              <input
                id="ap-km"
                type="number"
                step="any"
                value={kmUm}
                onChange={(e) => setKmUm(e.target.value)}
                placeholder="e.g. 500"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs tabular-nums focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="ap-blank" className="block text-xs font-medium text-[#374151]">
                Blank OD (AU)
              </label>
              <input
                id="ap-blank"
                type="number"
                step="any"
                value={blankAbs}
                onChange={(e) => setBlankAbs(e.target.value)}
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs tabular-nums focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="ap-ctrl" className="block text-xs font-medium text-[#374151]">
                Control OD (100%)
              </label>
              <input
                id="ap-ctrl"
                type="number"
                step="any"
                value={ctrlAbs}
                onChange={(e) => setCtrlAbs(e.target.value)}
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs tabular-nums focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="ap-buf" className="block text-xs font-medium text-[#374151]">
                Buffer System
              </label>
              <input
                id="ap-buf"
                type="text"
                value={bufferName}
                onChange={(e) => setBufferName(e.target.value)}
                placeholder="Tris-HCl + Triton X-100"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 text-xs focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="ap-solv" className="block text-xs font-medium text-[#374151]">
                Solvent / Co-Solvent
              </label>
              <input
                id="ap-solv"
                type="text"
                value={solvent}
                onChange={(e) => setSolvent(e.target.value)}
                placeholder="DMSO / Isopropanol"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 text-xs focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
            <div className="md:col-span-3">
              <label htmlFor="ap-gold" className="block text-xs font-medium text-[#374151]">
                Gold Standard (Positive Control)
              </label>
              <div className="mt-1 flex gap-1.5">
                <input
                  id="ap-gold"
                  type="text"
                  value={goldName}
                  onChange={(e) => setGoldName(e.target.value)}
                  placeholder="e.g. Orlistat"
                  className="w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 text-xs focus:border-[#0D7A5F] focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => void handleLookup('gold')}
                  disabled={lookingUpField === 'gold' || !goldName.trim()}
                  className="inline-flex shrink-0 items-center gap-1 rounded-md border border-[#D4D7D0] bg-white px-2 py-1 text-[11px] text-[#374151] hover:bg-[#F0F1EC]"
                >
                  {lookingUpField === 'gold' ? <Loader2 className="h-3 w-3 animate-spin" /> : <Search className="h-3 w-3" />}
                  SMILES
                </button>
              </div>
            </div>
            <div className="md:col-span-5">
              <label htmlFor="ap-gold-smi" className="block text-xs font-medium text-[#374151]">
                Gold Standard SMILES
              </label>
              <input
                id="ap-gold-smi"
                type="text"
                value={goldSmiles}
                onChange={(e) => setGoldSmiles(e.target.value)}
                placeholder="Canonical SMILES of reference inhibitor"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div className="md:col-span-4">
              <label htmlFor="ap-concs" className="block text-xs font-medium text-[#374151]">
                Plate Dilution Series (µM, comma-separated)
              </label>
              <input
                id="ap-concs"
                type="text"
                value={concsText}
                onChange={(e) => setConcsText(e.target.value)}
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
          </div>

          <div className="flex items-center justify-between gap-2 border-t border-[#EAECE7] pt-3">
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Optional experimental protocol notes..."
              className="flex-1 rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 text-xs focus:border-[#0D7A5F] focus:outline-none"
            />
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#0D7A5F] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[#0A624C] disabled:opacity-50"
            >
              {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              Save Assay Protocol
            </button>
          </div>
        </form>
      )}

      {/* Raw Spectrophotometer OD Quality Control & Nonlinear Hill Curve Fitter */}
      {rawQcOpen && (
        <div className="mt-4 rounded-lg border border-[#D9DCE3] bg-[#FAFAF8] p-4">
          <div className="mb-3">
            <h4 className="text-xs font-semibold text-[#14171A]">
              Raw Spectrophotometer OD Diagnostic &amp; Enzyme Health QC ({protocol?.wavelength_nm ? `λ = ${protocol.wavelength_nm} nm` : 'Any λ'})
            </h4>
            <p className="text-[11px] text-[#5A636E]">
              Paste raw absorbance readings from your spectrophotometer to check whether your enzyme preparation was catalytically active (ΔA &amp; S/B ratio) and, if healthy, fit experimental IC50 via nonlinear Hill regression.
            </p>
          </div>

          <form onSubmit={handleRunRawQc} className="grid grid-cols-1 gap-3 lg:grid-cols-12">
            <div className="space-y-2.5 lg:col-span-5">
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label htmlFor="qc-blank" className="block text-[11px] font-medium text-[#374151]">
                    Blank OD (no enzyme)
                  </label>
                  <input
                    id="qc-blank"
                    type="number"
                    step="any"
                    required
                    value={qcBlank}
                    onChange={(e) => setQcBlank(e.target.value)}
                    className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs tabular-nums"
                  />
                </div>
                <div>
                  <label htmlFor="qc-ctrl" className="block text-[11px] font-medium text-[#374151]">
                    Control OD (uninhibited)
                  </label>
                  <input
                    id="qc-ctrl"
                    type="number"
                    step="any"
                    required
                    value={qcCtrl}
                    onChange={(e) => setQcCtrl(e.target.value)}
                    className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs tabular-nums"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="qc-comp" className="block text-[11px] font-medium text-[#374151]">
                  Sample Label (optional)
                </label>
                <input
                  id="qc-comp"
                  type="text"
                  value={qcCompound}
                  onChange={(e) => setQcCompound(e.target.value)}
                  placeholder="e.g. Cinnamaldehyde run #1"
                  className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 text-xs"
                />
              </div>
              <div>
                <label htmlFor="qc-rows" className="block text-[11px] font-medium text-[#374151]">
                  Concentration (µM), Absorbance (AU) — one pair per line
                </label>
                <textarea
                  id="qc-rows"
                  rows={5}
                  value={qcRowsText}
                  onChange={(e) => setQcRowsText(e.target.value)}
                  className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-2.5 py-1.5 font-mono text-xs"
                />
              </div>
              <button
                type="submit"
                disabled={qcRunning}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#14171A] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#2B3137] disabled:opacity-50"
              >
                {qcRunning ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Activity className="h-3.5 w-3.5" />}
                Analyze Raw Absorbance
              </button>
            </div>

            <div className="lg:col-span-7">
              {qcResult ? (
                <div className="space-y-3 rounded-lg border border-[#EAECE7] bg-white p-3.5 text-xs">
                  <div
                    className={`flex items-start gap-2 rounded-md border p-2.5 ${
                      qcResult.enzyme_health_status === 'Healthy'
                        ? 'border-[#CBE7DF] bg-[#EBF7F3] text-[#0B5D48]'
                        : qcResult.enzyme_health_status === 'Weak Signal'
                          ? 'border-[#E5C994] bg-[#FDF8EC] text-[#7C4706]'
                          : 'border-[#F5C6CB] bg-[#FDF3F2] text-[#A62B20]'
                    }`}
                  >
                    {qcResult.enzyme_health_status === 'Healthy' ? (
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
                    ) : (
                      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                    )}
                    <div>
                      <div className="font-semibold">
                        Enzyme QC: {qcResult.enzyme_health_status} (ΔA = {qcResult.net_control_signal_au.toFixed(3)} AU · S/B = {qcResult.signal_to_background.toFixed(2)}×)
                      </div>
                      <p className="mt-0.5 text-[11px]">{qcResult.enzyme_health_message}</p>
                    </div>
                  </div>

                  <div className="rounded-md border border-[#EAECE7] bg-[#FAFAF8] p-2.5">
                    <div className="font-semibold text-[#14171A]">
                      {qcResult.fitted_ic50_um !== null
                        ? `Fitted Wet-Lab IC50 = ${qcResult.fitted_ic50_um.toFixed(3)} µM (pIC50 = ${qcResult.fitted_pic50?.toFixed(3)}, Hill h = ${qcResult.fitted_hill_slope?.toFixed(2)}, R² = ${qcResult.fit_r2?.toFixed(3)})`
                        : 'Wet-Lab IC50 Fit Unavailable'}
                    </div>
                    <p className="mt-0.5 text-[11px] text-[#5A636E]">{qcResult.fit_note}</p>
                  </div>

                  <div className="overflow-x-auto">
                    <table className="w-full text-left font-mono text-[11px]">
                      <thead>
                        <tr className="border-b border-[#EAECE7] text-[#5A636E]">
                          <th className="py-1">Conc (µM)</th>
                          <th className="py-1 text-right">Raw OD (AU)</th>
                          <th className="py-1 text-right">% Inhibition</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#F0F1EC]">
                        {qcResult.computed_points.map((pt) => (
                          <tr key={pt.conc_um}>
                            <td className="py-1 tabular-nums">{pt.conc_um}</td>
                            <td className="py-1 text-right tabular-nums">{pt.absorbance.toFixed(4)}</td>
                            <td className="py-1 text-right font-semibold tabular-nums text-[#0D7A5F]">
                              {pt.inhibition_pct.toFixed(1)}%
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ) : (
                <div className="flex h-full min-h-[180px] items-center justify-center rounded-lg border border-dashed border-[#D4D7D0] bg-white p-4 text-center text-xs text-[#6B7280]">
                  Enter Blank OD, uninhibited Control OD, and sample absorbance points on the left to diagnose enzyme degradation or fit experimental IC50 directly from spectrophotometer output.
                </div>
              )}
            </div>
          </form>
        </div>
      )}
    </section>
  )
}
