"""Unit tests for RDKit chemistry utilities and Boltz-2 math conversions."""

from __future__ import annotations

import math

import pytest

from app.services.boltz import (
    build_boltz2_yaml,
    convert_boltz_affinity,
    parse_boltz_affinity_json,
)
from app.services.chemistry import (
    InvalidSmilesError,
    canonicalize_smiles,
    compute_descriptors,
    featurize_smiles,
    ic50_nm_to_pic50,
    parse_mol,
    pic50_to_ic50_nm,
    render_molecule_svg,
    sanitize_csv_cell,
)


def test_smiles_canonicalization_and_invalid():
    c1 = canonicalize_smiles("c1ccccc1C=CC=O")
    c2 = canonicalize_smiles("O=CC=Cc1ccccc1")
    assert c1 == c2

    with pytest.raises(InvalidSmilesError):
        canonicalize_smiles("NOT_A_VALID_SMILES_123")


def test_pic50_roundtrip():
    # 1000 nM == 1 uM == 1e-6 M -> pIC50 == 6.0
    assert math.isclose(ic50_nm_to_pic50(1000.0), 6.0, rel_tol=1e-6)
    assert math.isclose(pic50_to_ic50_nm(6.0), 1000.0, rel_tol=1e-6)
    # 1 nM -> pIC50 == 9.0
    assert math.isclose(ic50_nm_to_pic50(1.0), 9.0, rel_tol=1e-6)

    with pytest.raises(ValueError):
        ic50_nm_to_pic50(-10.0)


def test_featurization_and_svg():
    vec, fp, desc = featurize_smiles("CCOC(=O)/C=C/c1ccccc1")
    assert vec.shape == (2055,)
    assert fp.GetNumBits() == 2048
    assert desc.lipinski_pass is True
    assert 0.0 <= desc.qed <= 1.0

    svg = render_molecule_svg("CCOC(=O)/C=C/c1ccccc1")
    assert "<svg" in svg and "</svg>" in svg


def test_boltz2_affinity_conversion_and_yaml():
    # affinity_pred_value = 0.0 -> IC50 = 1 uM = 1000 nM -> pIC50 = 6.0
    conv = convert_boltz_affinity(0.0)
    assert math.isclose(conv["predicted_pic50"], 6.0, abs_tol=1e-4)
    assert math.isclose(conv["predicted_ic50_um"], 1.0, abs_tol=1e-4)
    assert math.isclose(conv["predicted_ic50_nm"], 1000.0, abs_tol=1e-2)

    # affinity_pred_value = -3.0 -> IC50 = 1 nM -> pIC50 = 9.0
    strong = convert_boltz_affinity(-3.0)
    assert math.isclose(strong["predicted_pic50"], 9.0, abs_tol=1e-4)
    assert math.isclose(strong["predicted_ic50_nm"], 1.0, abs_tol=1e-3)

    parsed = parse_boltz_affinity_json(
        b'{"affinity_pred_value": -1.5, "affinity_probability_binary": 0.91}'
    )
    assert math.isclose(parsed["predicted_pic50"], 7.5, abs_tol=1e-4)
    assert parsed["affinity_probability_binary"] == 0.91

    yaml_text = build_boltz2_yaml("MKTLLLTLVVVTIVCLDLGYT", "O=C/C=C/c1ccccc1")
    assert "version: 1" in yaml_text
    assert "binder: B" in yaml_text


def test_csv_formula_sanitization():
    assert sanitize_csv_cell("=CMD|' /C calc'!A0").startswith("'=")
    assert sanitize_csv_cell("+SUM(A1:A2)").startswith("'+")
    assert sanitize_csv_cell("Normal Name") == "Normal Name"
