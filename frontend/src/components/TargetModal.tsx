import { useState } from 'react'
import { Loader2, Search, CheckCircle2, Dna } from 'lucide-react'
import { api, type TargetSearchHit, type TargetSummary } from '../api/client'
import { ModalDialog } from './ModalDialog'

interface TargetModalProps {
  open: boolean
  onClose: () => void
  onCreated: (target: TargetSummary) => void
}

export function TargetModal({ open, onClose, onCreated }: TargetModalProps) {
  const [keyword, setKeyword] = useState('')
  const [searching, setSearching] = useState(false)
  const [searchHits, setSearchHits] = useState<TargetSearchHit[]>([])
  const [hasSearched, setHasSearched] = useState(false)

  const [uniprotId, setUniprotId] = useState('')
  const [chemblId, setChemblId] = useState('')
  const [name, setName] = useState('')
  const [organism, setOrganism] = useState('')
  const [sequence, setSequence] = useState('')
  const [description, setDescription] = useState('')
  const [autoRetrainThreshold, setAutoRetrainThreshold] = useState(5)

  const [resolving, setResolving] = useState(false)
  const [resolvedMsg, setResolvedMsg] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleKeywordSearch = async () => {
    if (keyword.trim().length < 2) {
      setError('Enter at least 2 characters to search UniProt proteins (e.g. tyrosine kinase, EGFR, lipase).')
      return
    }
    setError(null)
    setSearching(true)
    setHasSearched(false)
    try {
      const hits = await api.searchTargets(keyword.trim(), 8)
      setSearchHits(hits)
      setHasSearched(true)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Protein keyword search failed.')
    } finally {
      setSearching(false)
    }
  }

  const handleResolve = async (overrideUniprot?: string) => {
    const uid = (overrideUniprot ?? uniprotId).trim()
    const cid = overrideUniprot ? '' : chemblId.trim()
    if (!uid && !cid) {
      setError('Enter a UniProt Accession (e.g., P16233) or ChEMBL Target ID (e.g., CHEMBL1812) to resolve.')
      return
    }
    setError(null)
    setResolvedMsg(null)
    setResolving(true)
    try {
      const data = await api.resolveTarget({
        uniprot_id: uid || undefined,
        chembl_target_id: cid || undefined,
      })
      setName(data.name)
      setOrganism(data.organism ?? '')
      if (data.uniprot_id) setUniprotId(data.uniprot_id)
      setChemblId(data.chembl_target_id ?? '')
      if (data.protein_sequence) setSequence(data.protein_sequence)
      setResolvedMsg(
        `Resolved ${data.name}${data.chembl_target_id ? ` · ${data.chembl_target_id}` : ''}${data.sequence_length ? ` (${data.sequence_length} aa sequence loaded)` : ' (sequence unavailable — paste FASTA if using Boltz-2)'}.`,
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to resolve target metadata.')
    } finally {
      setResolving(false)
    }
  }

  const handleSelectHit = (hit: TargetSearchHit) => {
    setUniprotId(hit.uniprot_id)
    setName(hit.name)
    setOrganism(hit.organism ?? '')
    setSearchHits([])
    setHasSearched(false)
    void handleResolve(hit.uniprot_id)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      const created = await api.createTarget({
        name: name.trim(),
        organism: organism.trim() || null,
        uniprot_id: uniprotId.trim() || null,
        chembl_target_id: chemblId.trim() || null,
        protein_sequence: sequence.trim() || null,
        description: description.trim() || null,
        auto_retrain_threshold: autoRetrainThreshold,
      })
      setKeyword('')
      setSearchHits([])
      setUniprotId('')
      setChemblId('')
      setName('')
      setOrganism('')
      setSequence('')
      setDescription('')
      setResolvedMsg(null)
      onCreated(created)
      onClose()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create target.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <ModalDialog
      open={open}
      onClose={onClose}
      title="Register Biological Target"
      subtitle="Search any protein/enzyme by keyword (UniProtKB) or resolve by UniProt / ChEMBL ID."
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {/* Free-text Protein / Enzyme Keyword Search */}
        <div className="rounded-lg border border-[#CBE7DF] bg-[#F5FBF9] p-3.5">
          <label htmlFor="target-keyword-search" className="flex items-center gap-1.5 text-xs font-semibold text-[#0B5D48]">
            <Dna className="h-3.5 w-3.5" />
            Search Protein / Enzyme by Name (UniProtKB)
          </label>
          <div className="mt-1.5 flex gap-2">
            <input
              id="target-keyword-search"
              type="text"
              autoFocus
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault()
                  void handleKeywordSearch()
                }
              }}
              placeholder="e.g. tyrosine kinase, EGFR, pancreatic lipase, COX-2..."
              className="w-full rounded-md border border-[#BBDCD2] bg-white px-3 py-1.5 text-sm focus:border-[#0D7A5F] focus:outline-none"
            />
            <button
              type="button"
              onClick={handleKeywordSearch}
              disabled={searching}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-md bg-[#0D7A5F] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#0A624C] disabled:opacity-50"
            >
              {searching ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Search className="h-3.5 w-3.5" />}
              Search
            </button>
          </div>
          {searchHits.length > 0 && (
            <ul className="mt-2 max-h-44 divide-y divide-[#E4E6E1] overflow-y-auto rounded-md border border-[#D4D7D0] bg-white">
              {searchHits.map((hit) => (
                <li key={hit.uniprot_id}>
                  <button
                    type="button"
                    onClick={() => handleSelectHit(hit)}
                    className="flex w-full items-start justify-between gap-2 px-3 py-2 text-left transition-colors hover:bg-[#EBF7F3]"
                  >
                    <div className="min-w-0">
                      <div className="truncate text-xs font-medium text-[#14171A]">{hit.name}</div>
                      <div className="text-[11px] text-[#5A636E]">
                        {hit.organism || 'Unknown organism'}
                        {hit.gene ? ` · Gene ${hit.gene}` : ''} · {hit.sequence_length} aa
                      </div>
                    </div>
                    <span className="shrink-0 rounded bg-[#F2F3EF] px-1.5 py-0.5 font-mono text-[11px] font-semibold text-[#0B5D48]">
                      {hit.uniprot_id}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
          {hasSearched && searchHits.length === 0 && (
            <p className="mt-2 text-[11px] text-[#5A636E]">No reviewed UniProt proteins matched that keyword.</p>
          )}
        </div>

        {/* Direct ID Resolver */}
        <div className="rounded-lg border border-[#E4E6E1] bg-[#FAFAF8] p-3.5">
          <p className="mb-2 text-xs font-medium text-[#374151]">Or Resolve by Exact Identifier</p>
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            <div>
              <label htmlFor="resolve-uniprot" className="block text-xs font-medium text-[#5A636E]">
                UniProt Accession
              </label>
              <input
                id="resolve-uniprot"
                type="text"
                value={uniprotId}
                onChange={(e) => setUniprotId(e.target.value)}
                placeholder="e.g. P16233 or P00533"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-3 py-1.5 font-mono text-sm focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="resolve-chembl" className="block text-xs font-medium text-[#5A636E]">
                ChEMBL Target ID
              </label>
              <input
                id="resolve-chembl"
                type="text"
                value={chemblId}
                onChange={(e) => setChemblId(e.target.value)}
                placeholder="e.g. CHEMBL1812"
                className="mt-1 w-full rounded-md border border-[#D4D7D0] bg-white px-3 py-1.5 font-mono text-sm focus:border-[#0D7A5F] focus:outline-none"
              />
            </div>
          </div>
          <div className="mt-2.5 flex items-center justify-between gap-2">
            <span className="text-[11px] text-[#6B7280]">Fetches official ChEMBL Target ID, organism &amp; FASTA sequence.</span>
            <button
              type="button"
              onClick={() => void handleResolve()}
              disabled={resolving}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#0D7A5F] bg-white px-3 py-1.5 text-xs font-medium text-[#0D7A5F] transition-colors hover:bg-[#0D7A5F]/5 disabled:opacity-50"
            >
              {resolving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Search className="h-3.5 w-3.5" />}
              Auto-Resolve ID
            </button>
          </div>
          {resolvedMsg && (
            <div className="mt-2.5 flex items-start gap-1.5 rounded-md bg-[#EBF7F3] px-2.5 py-2 text-xs text-[#0B5D48]">
              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>{resolvedMsg}</span>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="target-name" className="block text-xs font-medium text-[#374151]">
              Target Name *
            </label>
            <input
              id="target-name"
              type="text"
              required
              minLength={2}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Pancreatic triacylglycerol lipase"
              className="mt-1 w-full rounded-md border border-[#D4D7D0] px-3 py-1.5 text-sm focus:border-[#0D7A5F] focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="target-organism" className="block text-xs font-medium text-[#374151]">
              Organism
            </label>
            <input
              id="target-organism"
              type="text"
              value={organism}
              onChange={(e) => setOrganism(e.target.value)}
              placeholder="Homo sapiens"
              className="mt-1 w-full rounded-md border border-[#D4D7D0] px-3 py-1.5 text-sm focus:border-[#0D7A5F] focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label htmlFor="target-sequence" className="block text-xs font-medium text-[#374151]">
            Protein Amino Acid Sequence (FASTA — required for Boltz-2 YAML export)
          </label>
          <textarea
            id="target-sequence"
            rows={3}
            value={sequence}
            onChange={(e) => setSequence(e.target.value)}
            placeholder="Paste raw amino acid sequence or FASTA block..."
            className="mt-1 w-full rounded-md border border-[#D4D7D0] px-3 py-1.5 font-mono text-xs focus:border-[#0D7A5F] focus:outline-none"
          />
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="target-retrain" className="block text-xs font-medium text-[#374151]">
              Auto-Retrain Threshold (new lab records)
            </label>
            <span className="block text-[11px] text-[#6B7280]">Set 0 to disable automatic background retraining.</span>
            <input
              id="target-retrain"
              type="number"
              min={0}
              max={1000}
              value={autoRetrainThreshold}
              onChange={(e) => setAutoRetrainThreshold(Number(e.target.value))}
              className="mt-1 w-full rounded-md border border-[#D4D7D0] px-3 py-1.5 font-mono text-sm tabular-nums focus:border-[#0D7A5F] focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="target-desc" className="block text-xs font-medium text-[#374151]">
              Research Notes
            </label>
            <span className="block text-[11px] text-[#6B7280]">Assay context or thesis reference.</span>
            <input
              id="target-desc"
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Optional project context"
              className="mt-1 w-full rounded-md border border-[#D4D7D0] px-3 py-1.5 text-sm focus:border-[#0D7A5F] focus:outline-none"
            />
          </div>
        </div>

        {error && (
          <div className="rounded-md border border-[#F5C6CB] bg-[#FDF3F2] px-3 py-2 text-xs text-[#A62B20]">
            {error}
          </div>
        )}

        <div className="flex items-center justify-end gap-2 border-t border-[#EAECE7] pt-3">
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-[#D4D7D0] bg-white px-3.5 py-2 text-xs font-medium text-[#374151] hover:bg-[#F7F7F4]"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#0D7A5F] px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-[#0A624C] disabled:opacity-50"
          >
            {submitting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            Create Target
          </button>
        </div>
      </form>
    </ModalDialog>
  )
}
