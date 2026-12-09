# Boltz-2 Co-Folding & Four-Way Benchmark Protocol

Because production web servers for academic labs commonly run on **CPU-only Linux instances**, MolBench decouples real-time QSAR serving from GPU-intensive deep biomolecular structure prediction (**Boltz-2**, MIT) through an automated **Colab GPU Bridge**.

---

## 1. Four-Way Scientific Benchmark Design

MolBench evaluates candidate inhibitors across four complementary modalities on identical canonical SMILES:

| Method | Modality | Primary Output | Standardized Scale | Computational Cost |
| :--- | :--- | :--- | :--- | :--- |
| **Wet-Lab Assay** | Experimental ground truth | $\mathrm{IC}_{50}$ ($\mathrm{nM}$) | $\mathrm{pIC}_{50} = 9 - \log_{10}(\mathrm{IC}_{50,\mathrm{nM}})$ | High (lab assay) |
| **MolBench QSAR** | Classical ML (`RF`/`XGB`/`LGBM`) | $\mathrm{pIC}_{50}$, $\sigma_{\mathrm{ens}}$, $T_{\max}$ | $\mathrm{pIC}_{50}$ (Molar) | $< 20\;\mathrm{ms}$ on CPU |
| **Boltz-2** | Deep co-folding + affinity head | `affinity_pred_value`, `P(bind)`, `.cif` | $\mathrm{pIC}_{50} = 6 - \texttt{affinity\_pred\_value}$ | Minutes on T4/L4 GPU |
| **AutoDock Vina** | Physics-based docking | Binding energy ($\Delta G$, $\mathrm{kcal/mol}$) | $\mathrm{kcal/mol}$ (rank-order comparison) | Seconds–minutes on CPU |

---

## 2. Boltz-2 Thermodynamic & Potency Conversions

Per the official `jwohlwend/boltz` Boltz-2 specification:

- `affinity_pred_value` ($y$) represents $\log_{10}(\mathrm{IC}_{50}\;\text{in }\mu\mathrm{M})$, where **more negative values indicate stronger binding**:
  - $y = -3.0 \implies \mathrm{IC}_{50} = 1\;\mathrm{nM} \implies \mathrm{pIC}_{50} = 9.0$ (strong nanomolar binder)
  - $y = 0.0 \implies \mathrm{IC}_{50} = 1\;\mu\mathrm{M} \implies \mathrm{pIC}_{50} = 6.0$ (moderate micromolar binder)
  - $y = +2.0 \implies \mathrm{IC}_{50} = 100\;\mu\mathrm{M} \implies \mathrm{pIC}_{50} = 4.0$ (weak binder / decoy)
- `affinity_probability_binary` $\in [0, 1]$ estimates the probability that the ligand is a true binder versus a decoy.
- Approximate binding free energy at $298\;\mathrm{K}$ ($RT \ln 10 \approx 1.364\;\mathrm{kcal/mol}$):
  $$
  \Delta G_{\text{est}} \approx -(6 - y) \times 1.364\;\mathrm{kcal/mol}
  $$

---

## 3. End-to-End CPU Server $\leftrightarrow$ Google Colab GPU Workflow

1. **Register Compounds on MolBench:** Add candidate/benchmark compounds in the **Data & Lab Registry** workspace (optionally flagging `Mark as Held-Out Benchmark` to prevent training leakage).
2. **Download Colab ZIP Pack:** In **Boltz-2 & Benchmark**, click **Download Colab ZIP**. MolBench automatically validates the target's UniProt FASTA sequence and packages:
   - `boltz_inputs/<compound_slug>.yaml` — valid Boltz-2 `version: 1` YAML inputs:
     ```yaml
     version: 1
     sequences:
       - protein:
           id: A
           sequence: <TARGET_AMINO_ACID_SEQUENCE>
       - ligand:
           id: B
           smiles: '<CANONICAL_SMILES>'
     properties:
       - affinity:
           binder: B
     ```
   - `boltz_manifest.json` — slug-to-canonical-SMILES mapping.
   - `run_boltz2_colab.ipynb` — pre-configured notebook for **Google Colab T4 GPU**.
3. **Execute on Colab GPU:** Open `run_boltz2_colab.ipynb` in Colab (`Runtime → T4 GPU`), upload the ZIP, run all cells (`boltz predict boltz_inputs --out_dir boltz_results --use_msa_server`), and download `boltz_affinity_outputs.zip`.
4. **Upload Results Back to MolBench:** Upload each `affinity_*.json` file (or enter the values manually) in **Boltz-2 & Benchmark**. MolBench computes $\mathrm{pIC}_{50}$, $\mathrm{IC}_{50}$, $\Delta G_{\text{est}}$, per-compound absolute error $|\hat{y} - y_{\text{wet-lab}}|$, and cohort-level **QSAR MAE vs. Boltz-2 MAE** against experimental measurements, exportable as CSV for publication tables.
