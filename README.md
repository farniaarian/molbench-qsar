# MolBench: A Multi-Target QSAR, In-Silico $\mathrm{IC}_{50}$ Recovery, and Co-Folding Affinity Benchmarking Workbench

<div align="center">

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![RDKit](https://img.shields.io/badge/RDKit-2024.9-1B5E20?style=for-the-badge)
![ML](https://img.shields.io/badge/7%20Models%20%7C%20Tanimoto%20GPR%2FSVR%20%7C%20Conformal%20CI-QSAR-F7931E?style=for-the-badge)
![React](https://img.shields.io/badge/React%2019-TypeScript-61DAFB?style=for-the-badge&logo=react&logoColor=14171A)
![Docker](https://img.shields.io/badge/Docker-Reproducible-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Live](https://img.shields.io/badge/Live-medic.cinnamonroll.ir-0D7A5F?style=for-the-badge)

**An open-source computational medicinal chemistry workbench combining In-Silico $\mathrm{IC}_{50}$ recovery (with Adaptive Conformal 95% intervals and simulated Hill dose–response curves), 7-family Scaffold-CV QSAR modeling (`ExtraTrees`, `RandomForest`, `XGBoost`, `LightGBM`, `TanimotoSVR`, `TanimotoGPR`, `StackingEnsemble`), continuous Champion/Challenger retraining, and four-way benchmarking against `Boltz-2` and `AutoDock Vina`.**

[Live Workbench (`medic.cinnamonroll.ir`)](https://medic.cinnamonroll.ir) · **[Full Scientific Paper](docs/MANUSCRIPT.md)** · [Wiki](https://github.com/farniaarian/molbench-qsar/wiki) · [Methods](docs/METHODOLOGY.md) · [Lipase Case Study](docs/CASE_STUDY_PANCREATIC_LIPASE.md) · [Boltz-2 Protocol](docs/BOLTZ2_AND_BENCHMARK.md) · [API & Architecture](docs/ARCHITECTURE_AND_API.md) · [مستندات فارسی](docs/README.fa.md)

</div>

---

## Abstract

**Background:** Experimental enzyme inhibition assays ($\mathrm{IC}_{50}$) can fail or yield inconclusive readouts when enzyme preparations degrade, lose catalytic activity, or experience spectrophotometric interference from natural-product extracts. Meanwhile, conventional QSAR pipelines suffer from optimistic random-split evaluation, uncalibrated uncertainty estimates on novel scaffolds, and disconnection from physics-based molecular docking (**AutoDock Vina**) and biomolecular co-folding models (**Boltz-2**).

**Implementation:** We present **MolBench**, a reproducible multi-target cheminformatics web platform organized into two complementary workspaces: (1) **In-Silico $\mathrm{IC}_{50}$ Recovery**, which estimates missing $\mathrm{IC}_{50}$ values, calibrated **95% Adaptive Conformal prediction intervals**, relative potency ratios against a reference inhibitor, and simulated **Hill–Langmuir dose–response curves** strictly from `SMILES` plus optional `AutoDock` $\Delta G$ and `Boltz-2` inputs; and (2) **QSAR Training & Validation Lab**, which curates exact-relation bioactivity from **ChEMBL**, **BindingDB**, **PubChem BioAssay**, and in-house assays, encodes molecules as **2227-dimensional hybrid vectors** (`ECFP4` + `MACCS` structural keys + 12 physicochemical descriptors), tunes **7 model families** (`RandomForest`, `ExtraTrees`, `XGBoost`, `LightGBM`, `TanimotoSVR`, Bayesian `TanimotoGPR`, and `StackingEnsemble`) under **Bemis–Murcko Scaffold-Grouped CV**, and calibrates uncertainty via **Scaffold-OOF Locally Adaptive Conformal Prediction**.

**Results:** Across three curated mammalian pancreatic triacylglycerol lipase corpora — **Porcine PPL (`P00591`, $N = 323$)**, **Human Lipase (`P16233`, $N = 135$)**, and **Pan-Mammalian Consensus (`P16233 + P00591`, $N = 403$)** (enriched with 291 explicit colorimetric `pNP`/`pNPP`/`pNPB` assay records and hydroxycinnamic literature references) — the 7-family Scaffold-Grouped CV engine achieves **Porcine PPL Murcko Scaffold $R^2 = 0.485$, $\mathrm{RMSE} = 0.533$** (`ExtraTrees v3`; `TanimotoSVR` $R^2 = 0.435$, `LightGBM` $R^2 = 0.419$, `TanimotoGPR` $R^2 = 0.401$) with **95.7% empirical OOF conformal coverage** ($q_{0.95} = 3.42$). Without requiring wet-lab $\mathrm{IC}_{50}$ input, the active Porcine PPL model recovers gold-standard **Orlistat** at $\hat{\mathrm{IC}}_{50} = 47.3\;\mathrm{nM}$ (95% CI: `12.7–176.9 nM`) versus cinnamon phenylpropanoids **Cinnamaldehyde** ($152.3\;\mu\mathrm{M}$) and **Ethyl cinnamate** ($155.7\;\mu\mathrm{M}$).

**Availability:** Live web workbench at [https://medic.cinnamonroll.ir](https://medic.cinnamonroll.ir); full source code, tests, and Docker deployment files in this repository.

---

## System Overview & Two-Mode Scientific Architecture

```mermaid
flowchart TD
    A["Target Resolution<br/>(UniProtKB Search · ChEMBL ID · FASTA)"] --> B["Bioactivity Curation<br/>(ChEMBL · BindingDB · PubChem · Wet-Lab)"]
    B --> C["RDKit Standardization<br/>(Canonical Isomeric SMILES · Median pIC50 · Holdout Guard)"]
    C --> D["2227-D Hybrid Featurization<br/>(2048 ECFP4 + 167 MACCS Keys + 12 Physicochemical Descriptors)"]
    D --> E["7-Family Arena via Murcko Scaffold-Grouped CV<br/>(ExtraTrees · RandomForest · XGBoost · LightGBM · TanimotoSVR · TanimotoGPR · Stacking)"]
    E --> F["Locally Adaptive Conformal Calibration<br/>(Scaffold-OOF Residuals / Bayesian TanimotoGPR sigma -> q95)"]
    F --> G{"Champion / Challenger Gate<br/>(Minimum Murcko Scaffold RMSE)"}
    G --> H["Active Versioned Model Bundle (.joblib)"]
    H --> I["Tab 1: In-Silico IC50 Recovery (No Wet-Lab IC50 Needed)<br/>(Consensus IC50, 95% Conformal CI, Hill Curves, AD Fusion)"]
    H --> J["Tab 2: QSAR Lab & 4-Way Validation<br/>(Data Registry, Auto-Retrain, Boltz-2 Colab Pack, Wet-Lab MAE)"]
```

---

## Methods

> Detailed derivations, hyperparameter search grids, and thermodynamic conversions are documented in [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md).

### 1. Hybrid Molecular Representation ($\mathbf{x} \in \mathbb{R}^{2227}$)
Each canonicalized SMILES $\tilde{s}$ is encoded as $\mathbf{x}(\tilde{s}) = [\mathbf{f}_{\mathrm{ECFP4}} \;\|\; \mathbf{f}_{\mathrm{MACCS}} \;\|\; \mathbf{d}]$:
- **ECFP4 Morgan Fingerprints (2048 bits, $r = 2$):** Radial substructural environments (Rogers & Hahn, 2010).
- **MACCS Structural Keys (167 bits):** Explicit medicinal-chemistry pharmacophores (lactones, conjugated carbonyls, aromatic esters, heterocycles).
- **12 Physicochemical Descriptors:** $\mathrm{MW}$, Wildman–Crippen $\mathrm{LogP}$, $\mathrm{HBD}$, $\mathrm{HBA}$, $\mathrm{TPSA}$, $\mathrm{RotB}$, $\mathrm{QED}$, $\mathrm{FractionCSP3}$, aromatic/aliphatic ring counts, heavy-atom count, and molar refractivity ($\mathrm{MolMR}$).

### 2. Seven-Family Regression Arena & Scaffold-Grouped CV Tuning
Hyperparameters are tuned via `RandomizedSearchCV` using **`GroupKFold` grouped strictly by Bemis–Murcko scaffold** (Bemis & Murcko, 1996) across six diverse base families plus a positive-constrained `Ridge` stacking meta-learner trained on Scaffold-OOF predictions:
- **Tree Ensembles:** `ExtraTrees`, `RandomForest`, `XGBoost (hist)`, `LightGBM`
- **Chemical Kernel Models (`backend/app/services/kernels.py`):**
  - **`TanimotoSVR`:** Support Vector Regression over a convex hybrid of exact positive-definite Tanimoto similarity on `[ECFP4 + MACCS]` and RBF kernel on standardized continuous descriptors.
  - **`TanimotoGPR`:** Closed-form Bayesian Gaussian Process Regressor with the same hybrid chemical kernel, yielding both posterior mean and predictive standard deviation $\sigma_{\mathrm{GPR}}(x)$.
- **`StackingEnsemble`:** Non-negative `Ridge` meta-learner tuned via Scaffold-Grouped CV over out-of-fold base predictions.

### 3. Locally Adaptive Conformal 95% Prediction Intervals
For the selected Champion model, we collect **Scaffold-Grouped Out-of-Fold (OOF)** residuals $r_i = |y_i - \hat{y}_i^{\mathrm{oof}}|$ normalized by out-of-fold Bayesian `TanimotoGPR` uncertainty $\sigma_{\mathrm{GPR}}^{\mathrm{oof}}(x_i)$:

$$
s_i = \frac{|y_i - \hat{y}_i^{\mathrm{oof}}|}{\sigma_{\mathrm{GPR}}^{\mathrm{oof}}(x_i)}, \qquad
q_{0.95} = \mathrm{Quantile}\!\left(\{s_i\},\, \frac{\lceil (n + 1)(1 - 0.05) \rceil}{n}\right)
$$

At inference time, $\mathrm{CI}_{95\%}(x) = \hat{y}(x) \pm q_{0.95}\,\sigma_{\mathrm{GPR}}(x)$ automatically produces tight intervals for well-represented analogs and wider intervals for structurally distant scaffolds, with finite-sample empirical coverage verified on OOF scaffolds.

### 4. In-Silico $\mathrm{IC}_{50}$ Recovery, Configurable Enzymatic Assay Environment & Raw OD QC
When wet-lab $\mathrm{IC}_{50}$ measurements are unavailable or compromised, Tab 1 couples multi-modal recovery (`QSAR ML` + optional **AutoDock Vina** and **Boltz-2**) with a per-target **Configurable Assay Protocol** (`AssayProtocol`):
- **Temperature-Dependent Gibbs & Cheng–Prusoff Conversion:** Converts `AutoDock` $\Delta G$ at the configured assay temperature $T$ and applies competitive shift $\mathrm{pIC}_{50} = -\Delta G / (RT\ln 10) - \log_{10}(1 + [S]/K_m)$ whenever substrate concentration $[S]$ and $K_m$ are specified (Cheng & Prusoff, 1973).
- **Virtual Spectrophotometer Plate Readout & Dilution Planning:** Simulates continuous **Hill–Langmuir dose–response curves** ($\%\,\mathrm{Inhibition}(C) = 100 / [1 + (\mathrm{IC}_{50}/C)^{n_H}]$), expected optical densities $A_\lambda(C)$ at the assay detection wavelength $\lambda$ (e.g., `405 nm` for *p*-nitrophenol from `pNPP`) with 95% confidence bounds, and a 7-point fresh-enzyme serial dilution series.
- **Dynamic $N \times M$ Microplate Kinetics Lab & Raw OD QC ($Z'$-Factor):** Supports interactive multi-concentration plates (e.g., 6 or 8 inhibitor concentrations × 4 replicates or kinetic time points = 32 live `OD @ λ nm` readings) responding dynamically to enzyme concentration/activity (`0–100%`), substrate `[S]`, `$K_m$`, inhibition mechanism, and temperature, paired with a multi-well raw OD matrix fitter ($\Delta A$, $\mathrm{S/B}$, Zhang's $Z'$-factor, nonlinear Hill $\mathrm{IC}_{50}$ ± 95% CI) and RDKit `PAINS`/`Brenk` assay-interference alerts.

---

## Empirical Results: Pancreatic Lipase Benchmark

> For the complete peer-reviewed-format manuscript with verified RDKit stereochemical/PAINS profiling, full 19-DOI bibliography, and 32-well `pNPP @ 405 nm` microplate kinetics analysis, see **[`docs/MANUSCRIPT.md`](docs/MANUSCRIPT.md)**.

![Seven-Family Murcko Scaffold vs. Random Split Benchmark and v1-to-v3 Progression](docs/figures/fig2_7model_scaffold_benchmark.png)

![Prospective In-Silico IC50 Recovery and Dynamic 32-Well pNPP @ 405 nm Microplate Kinetics](docs/figures/fig3_ic50_recovery_and_32od_plate.png)

### 1. Seven-Model Murcko Scaffold & Random Split Leaderboards

#### Porcine Pancreatic Lipase (`P00591` / `CHEMBL1687677`, $N = 323$ unique molecules from 423 records)
- **Adaptive Conformal 95% CI:** Empirical OOF coverage **`95.7%`** ($n = 323$, $q_{0.95} = 3.42$).

| Algorithm | Murcko $R^2$ | Murcko RMSE | Murcko MAE | Random $R^2$ | Random RMSE | Random MAE |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **`ExtraTrees` (Champion `v3`)** | **0.4848** | **0.5332** | **0.3994** | 0.7361 | 0.4819 | 0.3039 |
| `TanimotoSVR` | 0.4350 | 0.5584 | 0.4152 | 0.7823 | 0.4376 | **0.2792** |
| `LightGBM` | 0.4190 | 0.5663 | 0.4272 | 0.7265 | 0.4905 | 0.3022 |
| `StackingEnsemble` | 0.4015 | 0.5748 | 0.4278 | 0.6741 | 0.5355 | 0.3381 |
| `TanimotoGPR` | 0.4013 | 0.5748 | 0.4311 | **0.7991** | **0.4204** | 0.2998 |
| `RandomForest` | 0.3820 | 0.5840 | 0.4382 | 0.7273 | 0.4898 | 0.3530 |
| `XGBoost` | 0.3582 | 0.5951 | 0.4363 | 0.7419 | 0.4765 | 0.2953 |

*(Progression across versions: `v1` 3-model baseline $R^2 = 0.1922$, $\mathrm{RMSE} = 0.6480$ $\to$ `v2` 7-model $N=278$ $R^2 = 0.4005$, $\mathrm{RMSE} = 0.5582$ $\to$ **`v3` `pNP`/phenolic-enriched $N=323$ $R^2 = 0.4848$, $\mathrm{RMSE} = 0.5332$**.)*

#### Pan-Mammalian Consensus (`P16233 + P00591`, $N = 403$ unique molecules from 727 records)
- **Adaptive Conformal 95% CI:** Empirical OOF coverage **`95.5%`** ($n = 403$, $q_{0.95} = 3.65$).

| Algorithm | Murcko $R^2$ | Murcko RMSE | Murcko MAE | Random $R^2$ | Random RMSE | Random MAE |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **`LightGBM` (Champion `v2`)** | **0.2997** | **0.6360** | 0.4632 | 0.8114 | 0.4360 | 0.2465 |
| `ExtraTrees` | 0.2934 | 0.6389 | **0.4430** | **0.8293** | **0.4148** | 0.2391 |
| `StackingEnsemble` | 0.2435 | 0.6610 | 0.4759 | 0.7979 | 0.4513 | 0.2823 |
| `RandomForest` | 0.2417 | 0.6618 | 0.4935 | 0.8194 | 0.4266 | 0.2779 |
| `TanimotoGPR` | 0.2259 | 0.6687 | 0.4848 | 0.8189 | 0.4271 | 0.2681 |
| `XGBoost` | 0.2235 | 0.6697 | 0.4713 | 0.8160 | 0.4306 | **0.2275** |
| `TanimotoSVR` | 0.2092 | 0.6759 | 0.4789 | 0.7801 | 0.4708 | 0.2941 |

*(On Human-only `P16233`, $N = 109\text{–}135$, `StackingEnsemble v3` remains active Champion at Murcko $\mathrm{RMSE} = 0.5182$, while `TanimotoSVR v4` reached Murcko $R^2 = 0.1129$; see [`docs/CASE_STUDY_PANCREATIC_LIPASE.md`](docs/CASE_STUDY_PANCREATIC_LIPASE.md) for the complete 3-target breakdown.)*

### 2. Live In-Silico $\mathrm{IC}_{50}$ Recovery on Reference Panel (Porcine PPL `v3`, `N = 323`, No Wet-Lab $\mathrm{IC}_{50}$ Input)

| Compound | Role | Recovered $\mathrm{pIC}_{50}$ | Recovered $\mathrm{IC}_{50}$ | Adaptive Conformal 95% CI | $\sigma_{\mathrm{GPR}}$ | Relative Potency | $T_{\max}$ (AD) |
| :--- | :--- | ---: | ---: | :--- | ---: | ---: | :--- |
| **Orlistat** | Gold Standard | `7.325` | `47.3 nM` | `12.7 – 176.9 nM` | `0.167` | `1.0×` | `1.00` (High) |
| **Cinnamaldehyde** | Natural Aldehyde | `3.817` | `152.3 µM` | `1.97 µM – 11.76 mM` | `0.552` | `3217×` | `0.43` (Moderate) |
| **Ethyl cinnamate** | Natural Ester | `3.808` | `155.7 µM` | `2.58 µM – 9.39 mM` | `0.521` | `3287×` | `0.49` (Moderate) |

---

## Deployment & Verification

```bash
# Production deployment (Docker Compose + Nginx TLS)
cp .env.example .env
mkdir -p data && chown -R 1000:1000 data
docker compose up -d --build

# Backend test suite (13 unit & end-to-end integration tests)
cd backend && .venv/bin/pytest -v
```

---

## References

1. **Rogers, D., & Hahn, M. (2010).** Extended-Connectivity Fingerprints. *J. Chem. Inf. Model.*, 50(5), 742–754.
2. **Durant, J. L., Leland, B. A., Henry, D. R., & Nourse, J. G. (2002).** Reoptimization of MDL Keys for Use in Drug Discovery (MACCS Keys). *J. Chem. Inf. Comput. Sci.*, 42(6), 1273–1280.
3. **Bemis, G. W., & Murcko, M. A. (1996).** The Properties of Known Drugs. 1. Molecular Frameworks. *J. Med. Chem.*, 39(15), 2887–2893.
4. **Ralaivola, L., Swamidass, S. J., Saigo, H., & Baldi, P. (2005).** Graph kernels for chemical informatics (Tanimoto Kernel). *Neural Networks*, 18(8), 1093–1110.
5. **Papadopoulos, H., Vovk, V., & Gammerman, A. (2011).** Regression Conformal Prediction with Nearest Neighbours / Locally Adaptive Conformal Prediction. *J. Artif. Intell. Res.*, 40, 815–840.
6. **Lipinski, C. A., et al. (2001).** *Adv. Drug Deliv. Rev.*, 46(1–3), 3–26; **Bickerton, G. R., et al. (2012).** *Nature Chemistry*, 4(2), 90–98.
7. **Zdrazil, B., et al. (2024).** ChEMBL; **Gilson, M. K., et al. (2016).** BindingDB; **Kim, S., et al. (2023).** PubChem. *Nucleic Acids Research*.
8. **Eberhardt, J., et al. (2021).** AutoDock Vina 1.2.0. *J. Chem. Inf. Model.*, 61(8), 3891–3898.
9. **Passaro, S., et al. (2025).** Boltz-2: Towards Accurate and Fast Binding Affinity Prediction. *MIT CSAIL / Recursion*.
10. **Cheng, Y., & Prusoff, W. H. (1973).** Relationship between the inhibition constant ($K_I$) and the concentration of inhibitor which causes 50 per cent inhibition ($I_{50}$) of an enzymatic reaction. *Biochem. Pharmacol.*, 22(23), 3099–3108.
11. **Landrum, G. et al.** RDKit: Open-Source Cheminformatics Software. [https://www.rdkit.org](https://www.rdkit.org).
