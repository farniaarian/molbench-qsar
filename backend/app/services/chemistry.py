"""Cheminformatics utilities built on RDKit (canonicalization, ECFP4, MACCS, descriptors, AD, SVG)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

import numpy as np
from rdkit import Chem, DataStructs, RDLogger
from rdkit.Chem import Descriptors, FilterCatalog, MACCSkeys, QED, rdFingerprintGenerator
from rdkit.Chem.Draw import rdMolDraw2D
from rdkit.Chem.MolStandardize import rdMolStandardize
from rdkit.Chem.Scaffolds import MurckoScaffold

RDLogger.DisableLog("rdApp.*")

# Cached RDKit standardization & medicinal chemistry structural alert catalogs (PAINS + Brenk)
_LARGEST_FRAGMENT = rdMolStandardize.LargestFragmentChooser()
_UNCHARGER = rdMolStandardize.Uncharger()

_PAINS_PARAMS = FilterCatalog.FilterCatalogParams()
_PAINS_PARAMS.AddCatalog(FilterCatalog.FilterCatalogParams.FilterCatalogs.PAINS)
_PAINS_CATALOG = FilterCatalog.FilterCatalog(_PAINS_PARAMS)

_BRENK_PARAMS = FilterCatalog.FilterCatalogParams()
_BRENK_PARAMS.AddCatalog(FilterCatalog.FilterCatalogParams.FilterCatalogs.BRENK)
_BRENK_CATALOG = FilterCatalog.FilterCatalog(_BRENK_PARAMS)

MORGAN_RADIUS = 2
MORGAN_NBITS = 2048
MACCS_NBITS = 167
BINARY_FP_NBITS = MORGAN_NBITS + MACCS_NBITS  # 2215 binary pharmacophore/topological bits
_MORGAN_GEN = rdFingerprintGenerator.GetMorganGenerator(radius=MORGAN_RADIUS, fpSize=MORGAN_NBITS)

FEATURE_SCHEMA_V1 = "v1_ecfp4_7desc"
FEATURE_SCHEMA_V2 = "v2_ecfp4_maccs_12desc"

DESCRIPTOR_NAMES_V1 = [
    "mol_wt",
    "logp",
    "hbd",
    "hba",
    "tpsa",
    "rotatable_bonds",
    "qed",
]

DESCRIPTOR_NAMES_V2 = [
    "mol_wt",
    "logp",
    "hbd",
    "hba",
    "tpsa",
    "rotatable_bonds",
    "qed",
    "fraction_csp3",
    "num_aromatic_rings",
    "num_aliphatic_rings",
    "heavy_atom_count",
    "mol_mr",
]


class InvalidSmilesError(ValueError):
    """Raised when an input SMILES string cannot be parsed by RDKit."""


@dataclass(frozen=True)
class MoleculeDescriptors:
    mol_wt: float
    logp: float
    hbd: int
    hba: int
    tpsa: float
    rotatable_bonds: int
    qed: float
    lipinski_violations: int
    lipinski_pass: bool
    fraction_csp3: float = 0.0
    num_aromatic_rings: int = 0
    num_aliphatic_rings: int = 0
    heavy_atom_count: int = 0
    mol_mr: float = 0.0
    inchikey: str = ""
    pains_alerts: tuple[str, ...] = ()
    brenk_alerts: tuple[str, ...] = ()

    def to_feature_array(self, schema: str = FEATURE_SCHEMA_V2) -> np.ndarray:
        if schema == FEATURE_SCHEMA_V1:
            return np.array(
                [
                    self.mol_wt,
                    self.logp,
                    float(self.hbd),
                    float(self.hba),
                    self.tpsa,
                    float(self.rotatable_bonds),
                    self.qed,
                ],
                dtype=np.float32,
            )
        return np.array(
            [
                self.mol_wt,
                self.logp,
                float(self.hbd),
                float(self.hba),
                self.tpsa,
                float(self.rotatable_bonds),
                self.qed,
                self.fraction_csp3,
                float(self.num_aromatic_rings),
                float(self.num_aliphatic_rings),
                float(self.heavy_atom_count),
                self.mol_mr,
            ],
            dtype=np.float32,
        )

    def to_dict(self) -> dict:
        return {
            "mol_wt": round(self.mol_wt, 2),
            "logp": round(self.logp, 3),
            "hbd": self.hbd,
            "hba": self.hba,
            "tpsa": round(self.tpsa, 2),
            "rotatable_bonds": self.rotatable_bonds,
            "qed": round(self.qed, 3),
            "lipinski_violations": self.lipinski_violations,
            "lipinski_pass": self.lipinski_pass,
            "fraction_csp3": round(self.fraction_csp3, 3),
            "num_aromatic_rings": self.num_aromatic_rings,
            "heavy_atom_count": self.heavy_atom_count,
            "mol_mr": round(self.mol_mr, 2),
            "inchikey": self.inchikey,
            "pains_alerts": list(self.pains_alerts),
            "brenk_alerts": list(self.brenk_alerts),
            "has_assay_interference": bool(self.pains_alerts or self.brenk_alerts),
        }


def standardize_mol(mol: Chem.Mol) -> Chem.Mol:
    """Standardize an RDKit molecule (cleanup, salt/solvent stripping, charge neutralization)."""
    try:
        cleaned = rdMolStandardize.Cleanup(mol)
        parent = _LARGEST_FRAGMENT.choose(cleaned)
        uncharged = _UNCHARGER.uncharge(parent)
        Chem.SanitizeMol(uncharged)
        return uncharged
    except Exception:
        return mol


def screen_structural_alerts(mol: Chem.Mol) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Screen molecule against RDKit PAINS (A+B+C) and Brenk medicinal chemistry alert catalogs."""
    pains = tuple(sorted({entry.GetDescription() for entry in _PAINS_CATALOG.GetMatches(mol)}))
    brenk = tuple(sorted({entry.GetDescription() for entry in _BRENK_CATALOG.GetMatches(mol)}))
    return pains, brenk


def parse_mol(smiles: str, *, standardize: bool = True) -> Chem.Mol:
    """Parse a SMILES string into a standardized RDKit Mol or raise InvalidSmilesError."""
    if not smiles or not isinstance(smiles, str):
        raise InvalidSmilesError("SMILES string must be non-empty.")
    cleaned = smiles.strip()
    if len(cleaned) > 1000:
        raise InvalidSmilesError("SMILES string exceeds maximum length (1000).")
    mol = Chem.MolFromSmiles(cleaned)
    if mol is None:
        raise InvalidSmilesError(f"Invalid SMILES structure: {cleaned[:80]}")
    return standardize_mol(mol) if standardize else mol


def canonicalize_smiles(smiles: str) -> str:
    """Return standardized canonical isomeric SMILES for a valid SMILES input."""
    mol = parse_mol(smiles, standardize=True)
    return Chem.MolToSmiles(mol, canonical=True, isomericSmiles=True)


def ic50_nm_to_pic50(ic50_nm: float) -> float:
    """Convert IC50 in nanomolar (nM) to pIC50 (-log10(IC50 in Molar))."""
    if not math.isfinite(ic50_nm) or ic50_nm <= 0:
        raise ValueError("IC50 (nM) must be a positive finite number.")
    return 9.0 - math.log10(ic50_nm)


def pic50_to_ic50_nm(pic50: float) -> float:
    """Convert pIC50 back to IC50 in nanomolar (nM)."""
    if not math.isfinite(pic50):
        raise ValueError("pIC50 must be finite.")
    return float(10.0 ** (9.0 - pic50))


def classify_potency(pic50: float) -> str:
    """Standard medicinal chemistry potency tiers based on pIC50."""
    if pic50 >= 7.0:  # <= 100 nM
        return "High"
    if pic50 >= 5.5:  # 100 nM - ~3.16 uM
        return "Moderate"
    return "Low"


def compute_descriptors(mol: Chem.Mol) -> MoleculeDescriptors:
    """Compute physicochemical descriptors, QED, 3D saturation, molar refractivity, and Lipinski Ro5."""
    mol_wt = float(Descriptors.MolWt(mol))
    logp = float(Descriptors.MolLogP(mol))
    hbd = int(Descriptors.NumHDonors(mol))
    hba = int(Descriptors.NumHAcceptors(mol))
    tpsa = float(Descriptors.TPSA(mol))
    rot_bonds = int(Descriptors.NumRotatableBonds(mol))
    qed_score = float(QED.qed(mol))
    frac_csp3 = float(Descriptors.FractionCSP3(mol))
    arom_rings = int(Descriptors.NumAromaticRings(mol))
    aliph_rings = int(Descriptors.NumAliphaticRings(mol))
    heavy_atoms = int(Descriptors.HeavyAtomCount(mol))
    mol_mr = float(Descriptors.MolMR(mol))

    violations = int(mol_wt > 500.0) + int(logp > 5.0) + int(hbd > 5) + int(hba > 10)
    try:
        inchikey = str(Chem.MolToInchiKey(mol))
    except Exception:
        inchikey = ""
    pains_alerts, brenk_alerts = screen_structural_alerts(mol)

    return MoleculeDescriptors(
        mol_wt=mol_wt,
        logp=logp,
        hbd=hbd,
        hba=hba,
        tpsa=tpsa,
        rotatable_bonds=rot_bonds,
        qed=qed_score,
        lipinski_violations=violations,
        lipinski_pass=violations <= 1,
        fraction_csp3=frac_csp3,
        num_aromatic_rings=arom_rings,
        num_aliphatic_rings=aliph_rings,
        heavy_atom_count=heavy_atoms,
        mol_mr=mol_mr,
        inchikey=inchikey,
        pains_alerts=pains_alerts,
        brenk_alerts=brenk_alerts,
    )


def morgan_bitvect(mol: Chem.Mol) -> DataStructs.ExplicitBitVect:
    """Generate ECFP4 (radius 2, 2048 bits) RDKit ExplicitBitVect."""
    return _MORGAN_GEN.GetFingerprint(mol)


def maccs_bitarray(mol: Chem.Mol) -> np.ndarray:
    """Generate 167-bit MACCS structural keys numpy vector."""
    fp = MACCSkeys.GenMACCSKeys(mol)
    arr = np.zeros((MACCS_NBITS,), dtype=np.float32)
    DataStructs.ConvertToNumpyArray(fp, arr)
    return arr


def featurize_smiles(
    smiles: str,
    *,
    schema: str = FEATURE_SCHEMA_V2,
) -> tuple[np.ndarray, DataStructs.ExplicitBitVect, MoleculeDescriptors]:
    """Compute molecular feature vector.

    - v2 (default): [Morgan ECFP4 (2048) + MACCS keys (167) + 12 physicochemical descriptors] = 2227-D
    - v1 (legacy compatibility): [Morgan ECFP4 (2048) + 7 physicochemical descriptors] = 2055-D
    """
    mol = parse_mol(smiles)
    fp = morgan_bitvect(mol)
    fp_arr = np.zeros((MORGAN_NBITS,), dtype=np.float32)
    DataStructs.ConvertToNumpyArray(fp, fp_arr)
    desc = compute_descriptors(mol)

    if schema == FEATURE_SCHEMA_V1:
        features = np.concatenate([fp_arr, desc.to_feature_array(FEATURE_SCHEMA_V1)], axis=0)
    else:
        maccs_arr = maccs_bitarray(mol)
        features = np.concatenate(
            [fp_arr, maccs_arr, desc.to_feature_array(FEATURE_SCHEMA_V2)],
            axis=0,
        )
    return features, fp, desc


def featurize_smiles_batch(
    smiles_list: list[str],
    *,
    schema: str = FEATURE_SCHEMA_V2,
) -> tuple[np.ndarray, list[DataStructs.ExplicitBitVect]]:
    """Vectorize a batch of valid canonical SMILES strings."""
    rows: list[np.ndarray] = []
    fps: list[DataStructs.ExplicitBitVect] = []
    for smi in smiles_list:
        vec, fp, _ = featurize_smiles(smi, schema=schema)
        rows.append(vec)
        fps.append(fp)
    return np.vstack(rows).astype(np.float32), fps


def murcko_scaffold_smiles(smiles: str) -> str:
    """Compute Bemis-Murcko scaffold SMILES for leak-free scaffold splitting."""
    mol = parse_mol(smiles)
    scaffold = MurckoScaffold.GetScaffoldForMol(mol)
    if scaffold is None or scaffold.GetNumAtoms() == 0:
        return canonicalize_smiles(smiles)
    return Chem.MolToSmiles(scaffold, canonical=True)


def compute_applicability_domain(
    query_fp: DataStructs.ExplicitBitVect,
    train_fps: list[DataStructs.ExplicitBitVect],
    train_smiles: list[str],
) -> tuple[float, Optional[str], bool, str]:
    """Evaluate Tanimoto similarity to the closest molecule in the training set."""
    if not train_fps:
        return 0.0, None, False, "Extrapolation Warning"

    similarities = DataStructs.BulkTanimotoSimilarity(query_fp, train_fps)
    best_idx = int(np.argmax(similarities))
    max_sim = float(similarities[best_idx])
    nearest_smi = train_smiles[best_idx] if best_idx < len(train_smiles) else None

    if max_sim >= 0.55:
        return round(max_sim, 4), nearest_smi, True, "High Confidence"
    if max_sim >= 0.30:
        return round(max_sim, 4), nearest_smi, True, "Moderate Confidence"
    return round(max_sim, 4), nearest_smi, False, "Extrapolation Warning"


def render_molecule_svg(smiles: str, width: int = 360, height: int = 230) -> str:
    """Render a clean ACS-style 2D molecular structure SVG using RDKit."""
    mol = parse_mol(smiles)
    drawer = rdMolDraw2D.MolDraw2DSVG(width, height)
    opts = drawer.drawOptions()
    opts.clearBackground = True
    opts.bondLineWidth = 1.8
    opts.padding = 0.08
    opts.addStereoAnnotation = True
    rdMolDraw2D.PrepareAndDrawMolecule(drawer, mol)
    drawer.FinishDrawing()
    return drawer.GetDrawingText()


def sanitize_csv_cell(value: object) -> str:
    """Prevent spreadsheet formula injection when exporting user-supplied text to CSV."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text
