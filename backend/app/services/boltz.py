"""Boltz-2 YAML generator, Google Colab ZIP bundle builder, and JSON affinity output parser."""

from __future__ import annotations

import io
import json
import math
import re
import zipfile
from typing import Any, Optional

import yaml

from app.services.chemistry import canonicalize_smiles

_SAFE_SLUG_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def slugify_compound_name(name: Optional[str], fallback_index: int) -> str:
    """Produce a safe filesystem slug with zero path traversal characters."""
    raw = (name or f"compound_{fallback_index}").strip().lower()
    slug = _SAFE_SLUG_RE.sub("_", raw).strip("_")
    return slug[:64] or f"compound_{fallback_index}"


def build_boltz2_yaml(protein_sequence: str, smiles: str) -> str:
    """Generate a valid Boltz-2 v1 YAML input specification with affinity prediction enabled."""
    clean_seq = "".join(protein_sequence.split()).upper()
    if not clean_seq:
        raise ValueError("Target protein sequence is required to generate Boltz-2 YAML.")
    canon_smiles = canonicalize_smiles(smiles)

    payload = {
        "version": 1,
        "sequences": [
            {"protein": {"id": "A", "sequence": clean_seq}},
            {"ligand": {"id": "B", "smiles": canon_smiles}},
        ],
        "properties": [{"affinity": {"binder": "B"}}],
    }
    return yaml.safe_dump(payload, sort_keys=False, default_flow_style=False)


def convert_boltz_affinity(affinity_pred_value: float) -> dict[str, float]:
    """Convert Boltz-2 affinity_pred_value = log10(IC50 in uM) to pIC50, IC50, and deltaG."""
    if not math.isfinite(affinity_pred_value):
        raise ValueError("affinity_pred_value must be finite.")
    pic50 = 6.0 - float(affinity_pred_value)
    ic50_um = float(10.0 ** float(affinity_pred_value))
    ic50_nm = ic50_um * 1000.0
    # Official Boltz-2 approximation: deltaG ~ -(6 - y) * 1.364 kcal/mol
    delta_g = -(pic50 * 1.364)
    return {
        "predicted_pic50": round(pic50, 4),
        "predicted_ic50_um": round(ic50_um, 5),
        "predicted_ic50_nm": round(ic50_nm, 3),
        "estimated_delta_g_kcal": round(delta_g, 3),
    }


def parse_boltz_affinity_json(raw_bytes: bytes) -> dict[str, Any]:
    """Parse a Boltz-2 affinity_*.json file safely and compute standardized metrics."""
    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid Boltz-2 JSON file: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError("Boltz-2 affinity JSON root must be an object.")

    if "affinity_pred_value" not in data:
        raise ValueError("Missing required key 'affinity_pred_value' in Boltz-2 JSON.")

    try:
        aff_val = float(data["affinity_pred_value"])
    except (TypeError, ValueError) as exc:
        raise ValueError("'affinity_pred_value' must be numeric.") from exc

    prob_raw = data.get("affinity_probability_binary")
    prob_val: Optional[float] = None
    if prob_raw is not None:
        try:
            prob_val = round(float(prob_raw), 4)
        except (TypeError, ValueError) as exc:
            raise ValueError("'affinity_probability_binary' must be numeric.") from exc

    derived = convert_boltz_affinity(aff_val)
    return {
        "affinity_pred_value": round(aff_val, 5),
        "affinity_probability_binary": prob_val,
        **derived,
        "raw_payload": data,
    }


def build_colab_notebook_json(target_name: str, compound_slugs: list[str]) -> str:
    """Create an executable Google Colab .ipynb notebook that runs Boltz-2 on uploaded YAMLs."""
    cells = [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                f"# Boltz-2 Affinity & 3D Co-Folding Runner — {target_name}\n",
                "\n",
                "1. In Google Colab, select **Runtime → Change runtime type → T4 GPU** (or A100/L4).\n",
                "2. Upload this entire unzipped `boltz_inputs/` folder (or upload the ZIP and unzip below).\n",
                "3. Run all cells, then upload the generated `affinity_*.json` files back into the MolBench server.\n",
            ],
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 1. Install Boltz-2 with CUDA support\n",
                "!pip install -q 'boltz[cuda]'\n",
            ],
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 2. Upload the downloaded ZIP pack from MolBench (skip if boltz_inputs/ is already present)\n",
                "import os, zipfile\n",
                "from google.colab import files\n",
                "\n",
                "if not os.path.isdir('boltz_inputs'):\n",
                "    uploaded = files.upload()\n",
                "    for fname in uploaded:\n",
                "        if fname.endswith('.zip'):\n",
                "            with zipfile.ZipFile(fname, 'r') as zf:\n",
                "                zf.extractall('.')\n",
                "print('YAML inputs:', sorted(os.listdir('boltz_inputs')))\n",
            ],
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 3. Run Boltz-2 co-folding + binding affinity prediction\n",
                "!boltz predict boltz_inputs --out_dir boltz_results --use_msa_server\n",
            ],
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 4. Inspect affinity results & download a clean ZIP of affinity JSONs to upload back to MolBench\n",
                "import glob, json, zipfile\n",
                "from google.colab import files\n",
                "\n",
                "json_files = sorted(glob.glob('boltz_results/**/affinity_*.json', recursive=True))\n",
                "print(f'Found {len(json_files)} affinity JSON file(s):')\n",
                "with zipfile.ZipFile('boltz_affinity_outputs.zip', 'w') as zf:\n",
                "    for path in json_files:\n",
                "        with open(path) as f:\n",
                "            data = json.load(f)\n",
                "        y = data.get('affinity_pred_value')\n",
                "        p = data.get('affinity_probability_binary')\n",
                "        pic50 = 6.0 - y if y is not None else None\n",
                "        print(f'  {os.path.basename(path)} -> log10(IC50_uM)={y:.4f}, pIC50={pic50:.3f}, P(bind)={p}')\n",
                "        zf.write(path, arcname=os.path.basename(path))\n",
                "\n",
                "files.download('boltz_affinity_outputs.zip')\n",
            ],
        },
    ]

    notebook = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "colab": {"provenance": [], "gpuType": "T4"},
            "kernelspec": {"name": "python3", "display_name": "Python 3"},
            "accelerator": "GPU",
        },
        "cells": cells,
    }
    return json.dumps(notebook, indent=2)


def build_boltz_colab_zip(
    target_name: str,
    protein_sequence: str,
    compounds: list[dict[str, str]],
) -> bytes:
    """Bundle all Boltz-2 YAML files, a compound manifest, and a ready Colab notebook into a ZIP."""
    buf = io.BytesIO()
    manifest: list[dict[str, str]] = []
    seen_slugs: set[str] = set()

    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for idx, item in enumerate(compounds, start=1):
            base_slug = slugify_compound_name(item.get("compound_name"), idx)
            slug = base_slug
            counter = 2
            while slug in seen_slugs:
                slug = f"{base_slug}_{counter}"
                counter += 1
            seen_slugs.add(slug)

            yaml_text = build_boltz2_yaml(protein_sequence, item["canonical_smiles"])
            zf.writestr(f"boltz_inputs/{slug}.yaml", yaml_text)
            manifest.append(
                {
                    "slug": slug,
                    "compound_name": item.get("compound_name") or slug,
                    "canonical_smiles": item["canonical_smiles"],
                    "expected_output_json": f"affinity_{slug}.json",
                }
            )

        zf.writestr("boltz_manifest.json", json.dumps(manifest, indent=2))
        zf.writestr(
            "run_boltz2_colab.ipynb",
            build_colab_notebook_json(target_name, [m["slug"] for m in manifest]),
        )

    return buf.getvalue()
