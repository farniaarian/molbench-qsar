"""Allowlisted, SSRF-hardened clients for ChEMBL, UniProt, and PubChem APIs."""

from __future__ import annotations

import re
from typing import Any, Callable, Optional
from urllib.parse import quote

import requests

from app.config import get_settings

CHEMBL_BASE = "https://www.ebi.ac.uk/chembl/api/data"
UNIPROT_BASE = "https://rest.uniprot.org/uniprotkb"
PUBCHEM_BASE = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"

_UNIPROT_RE = re.compile(r"^[A-Za-z0-9_-]{3,20}$")
_CHEMBL_TARGET_RE = re.compile(r"^CHEMBL\d{1,12}$")


class ExternalApiError(RuntimeError):
    """Raised when an upstream scientific database fails or returns invalid data."""


def _http_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "Accept": "application/json",
            "User-Agent": "MolBench-QSAR-Platform/1.0 (Academic Research)",
        }
    )
    return session


def search_uniprot_targets(query: str, *, limit: int = 8) -> list[dict[str, Any]]:
    """Search reviewed Swiss-Prot protein targets in UniProtKB by free-text keyword."""
    cleaned = " ".join(query.strip().split())
    if len(cleaned) < 2 or len(cleaned) > 120:
        raise ValueError("Search query must be 2–120 characters.")
    # Strip characters that could break UniProt Lucene syntax
    safe_query = re.sub(r'["()\\/:*?<>|{}\[\]^~]', " ", cleaned).strip()
    if len(safe_query) < 2:
        raise ValueError("Search query contains no valid keywords.")

    lucene = f"({safe_query}) AND (reviewed:true)"
    url = f"{UNIPROT_BASE}/search"
    timeout = min(get_settings().external_http_timeout_seconds, 15)
    try:
        resp = _http_session().get(
            url,
            params={
                "query": lucene,
                "format": "json",
                "size": min(max(limit, 1), 15),
                "fields": "accession,protein_name,organism_name,gene_primary,length",
            },
            timeout=timeout,
        )
        resp.raise_for_status()
        results = resp.json().get("results") or []
    except requests.RequestException as exc:
        raise ExternalApiError(f"UniProt target search failed: {exc}") from exc

    hits: list[dict[str, Any]] = []
    for item in results:
        acc = item.get("primaryAccession")
        if not acc:
            continue
        pdesc = item.get("proteinDescription") or {}
        rec_name = (pdesc.get("recommendedName") or {}).get("fullName", {}).get("value")
        sub_names = pdesc.get("submissionNames") or []
        sub_name = sub_names[0].get("fullName", {}).get("value") if sub_names else None
        genes = item.get("genes") or []
        gene_primary = (genes[0].get("geneName") or {}).get("value") if genes else None
        org = (item.get("organism") or {}).get("scientificName")
        seq_len = int((item.get("sequence") or {}).get("length") or 0)
        hits.append(
            {
                "uniprot_id": str(acc),
                "name": str(rec_name or sub_name or acc),
                "gene": gene_primary,
                "organism": org,
                "sequence_length": seq_len,
            }
        )
    return hits


def fetch_uniprot_fasta(uniprot_id: str) -> Optional[str]:
    """Fetch a clean amino acid sequence from UniProt FASTA endpoint."""
    cleaned = uniprot_id.strip().upper()
    if not _UNIPROT_RE.match(cleaned):
        raise ValueError("Invalid UniProt accession format.")

    timeout = min(get_settings().external_http_timeout_seconds, 12)
    url = f"{UNIPROT_BASE}/{cleaned}.fasta"
    try:
        resp = _http_session().get(url, headers={"Accept": "text/plain"}, timeout=timeout)
        if resp.status_code != 200:
            return None
        lines = [line.strip() for line in resp.text.splitlines() if line.strip() and not line.startswith(">")]
        seq = "".join(lines).upper()
        return seq or None
    except requests.RequestException:
        return None


def resolve_target_metadata(
    *,
    uniprot_id: Optional[str] = None,
    chembl_target_id: Optional[str] = None,
) -> dict[str, Any]:
    """Resolve protein target metadata & sequence from ChEMBL and UniProt."""
    if not uniprot_id and not chembl_target_id:
        raise ValueError("Provide either uniprot_id or chembl_target_id.")

    session = _http_session()
    timeout = get_settings().external_http_timeout_seconds
    target_record: Optional[dict[str, Any]] = None

    if chembl_target_id:
        cid = chembl_target_id.strip().upper()
        if not _CHEMBL_TARGET_RE.match(cid):
            raise ValueError("Invalid ChEMBL Target ID format (expected CHEMBLxxxx).")
        url = f"{CHEMBL_BASE}/target/{cid}.json"
        try:
            resp = session.get(url, timeout=timeout)
            if resp.status_code == 200:
                target_record = resp.json()
            elif resp.status_code == 404:
                raise ExternalApiError(f"ChEMBL target {cid} not found.")
            else:
                raise ExternalApiError(f"ChEMBL API returned HTTP {resp.status_code}.")
        except requests.RequestException as exc:
            raise ExternalApiError(f"Failed to contact ChEMBL API: {exc}") from exc
    elif uniprot_id:
        uid = uniprot_id.strip().upper()
        if not _UNIPROT_RE.match(uid):
            raise ValueError("Invalid UniProt ID format.")
        url = f"{CHEMBL_BASE}/target.json"
        try:
            resp = session.get(
                url,
                params={"target_components__accession": uid, "limit": 10},
                timeout=timeout,
            )
            if resp.status_code == 200:
                targets = resp.json().get("targets", [])
                # Prefer SINGLE PROTEIN target match
                single = [t for t in targets if t.get("target_type") == "SINGLE PROTEIN"]
                target_record = single[0] if single else (targets[0] if targets else None)
        except requests.RequestException as exc:
            raise ExternalApiError(f"Failed to contact ChEMBL API: {exc}") from exc

    resolved_uniprot = uniprot_id.strip().upper() if uniprot_id else None
    resolved_chembl = chembl_target_id.strip().upper() if chembl_target_id else None
    resolved_name = None
    resolved_organism = None
    sequence: Optional[str] = None

    if target_record:
        resolved_chembl = target_record.get("target_chembl_id") or resolved_chembl
        resolved_name = target_record.get("pref_name")
        resolved_organism = target_record.get("organism")
        components = target_record.get("target_components") or []
        if components:
            comp = components[0]
            resolved_uniprot = resolved_uniprot or comp.get("accession")
            comp_seq = comp.get("sequence")
            if comp_seq:
                sequence = "".join(str(comp_seq).split()).upper()

    if not sequence and resolved_uniprot:
        sequence = fetch_uniprot_fasta(resolved_uniprot)

    if not target_record and not sequence:
        raise ExternalApiError("Could not resolve target from ChEMBL or UniProt.")

    return {
        "name": resolved_name or resolved_uniprot or resolved_chembl or "Unknown Target",
        "organism": resolved_organism,
        "uniprot_id": resolved_uniprot,
        "chembl_target_id": resolved_chembl,
        "protein_sequence": sequence,
        "sequence_length": len(sequence) if sequence else 0,
    }


def fetch_chembl_ic50_activities(
    chembl_target_id: str,
    *,
    max_records: int = 3000,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> list[dict[str, Any]]:
    """Fetch exact-relation IC50 (nM) bioactivities for a ChEMBL target."""
    cid = chembl_target_id.strip().upper()
    if not _CHEMBL_TARGET_RE.match(cid):
        raise ValueError("Invalid ChEMBL Target ID format.")

    session = _http_session()
    timeout = get_settings().external_http_timeout_seconds
    page_size = 500
    offset = 0
    records: list[dict[str, Any]] = []

    while len(records) < max_records:
        params = {
            "target_chembl_id": cid,
            "standard_type": "IC50",
            "standard_units": "nM",
            "standard_relation": "=",
            "limit": min(page_size, max_records - len(records)),
            "offset": offset,
        }
        try:
            resp = session.get(f"{CHEMBL_BASE}/activity.json", params=params, timeout=timeout)
            resp.raise_for_status()
            payload = resp.json()
        except requests.RequestException as exc:
            raise ExternalApiError(f"ChEMBL activity sync failed at offset {offset}: {exc}") from exc

        activities = payload.get("activities") or []
        if not activities:
            break

        for act in activities:
            smi = act.get("canonical_smiles")
            raw_val = act.get("standard_value")
            if not smi or raw_val is None:
                continue
            try:
                val = float(raw_val)
            except (TypeError, ValueError):
                continue
            if val <= 0:
                continue
            records.append(
                {
                    "chembl_molecule_id": act.get("molecule_chembl_id"),
                    "compound_name": act.get("molecule_pref_name") or act.get("molecule_chembl_id"),
                    "smiles": str(smi).strip(),
                    "ic50_nm": val,
                }
            )

        if progress_cb:
            progress_cb(f"Fetched {len(records)} ChEMBL IC50 records so far...")

        page_meta = payload.get("page_meta") or {}
        if not page_meta.get("next"):
            break
        offset += len(activities)

    return records


def lookup_pubchem_compound(name: str) -> dict[str, Any]:
    """Look up a compound's canonical SMILES & CID by common name via PubChem PUG REST."""
    cleaned = name.strip()
    if not cleaned or len(cleaned) > 150:
        raise ValueError("Compound query must be 1–150 characters.")
    if any(ch in cleaned for ch in ("/", "\\", "?", "#", "\n", "\r")):
        raise ValueError("Compound query contains unsupported path characters.")

    encoded = quote(cleaned, safe="")
    url = (
        f"{PUBCHEM_BASE}/compound/name/{encoded}/property/"
        "CanonicalSMILES,IsomericSMILES,ConnectivitySMILES,IUPACName,MolecularFormula/JSON"
    )
    timeout = min(get_settings().external_http_timeout_seconds, 15)
    try:
        resp = _http_session().get(url, timeout=timeout)
        if resp.status_code == 404:
            raise ExternalApiError(f"Compound '{cleaned}' was not found in PubChem.")
        resp.raise_for_status()
        props = resp.json().get("PropertyTable", {}).get("Properties", [])
        if not props:
            raise ExternalApiError(f"No structure properties returned by PubChem for '{cleaned}'.")
        first = props[0]
        smiles = (
            first.get("IsomericSMILES")
            or first.get("CanonicalSMILES")
            or first.get("ConnectivitySMILES")
            or first.get("SMILES")
        )
        if not smiles:
            raise ExternalApiError(f"PubChem returned no SMILES for '{cleaned}'.")
        return {
            "query": cleaned,
            "cid": int(first["CID"]),
            "iupac_name": first.get("IUPACName"),
            "canonical_smiles": str(smiles),
            "molecular_formula": first.get("MolecularFormula"),
        }
    except requests.RequestException as exc:
        raise ExternalApiError(f"PubChem lookup failed: {exc}") from exc
