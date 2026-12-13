# MolBench: A Multi-Target QSAR, Continuous-Learning, and Co-Folding Affinity Benchmarking Workbench

<div align="center">

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![RDKit](https://img.shields.io/badge/RDKit-2024.9-1B5E20?style=for-the-badge)
![ML](https://img.shields.io/badge/RF%20%7C%20XGBoost%20%7C%20LightGBM-QSAR-F7931E?style=for-the-badge)
![React](https://img.shields.io/badge/React%2019-TypeScript-61DAFB?style=for-the-badge&logo=react&logoColor=14171A)
![Docker](https://img.shields.io/badge/Docker-Reproducible-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Live](https://img.shields.io/badge/Live-medic.cinnamonroll.ir-0D7A5F?style=for-the-badge)

**An open-source computational medicinal chemistry workbench combining automated bioactivity curation, Bemis–Murcko scaffold-validated QSAR modeling, Tanimoto Applicability Domain diagnostics, Champion/Challenger active retraining, and four-way benchmarking against Boltz-2 co-folding and AutoDock Vina.**

[Live Workbench (`medic.cinnamonroll.ir`)](https://medic.cinnamonroll.ir) · [Wiki](https://github.com/farniaarian/molbench-qsar/wiki) · [Methods](docs/METHODOLOGY.md) · [Lipase Case Study](docs/CASE_STUDY_PANCREATIC_LIPASE.md) · [Boltz-2 Protocol](docs/BOLTZ2_AND_BENCHMARK.md) · [API & Architecture](docs/ARCHITECTURE_AND_API.md) · [مستندات فارسی](docs/README.fa.md)

</div>

---

## Abstract

**Background:** Quantitative Structure–Activity Relationship (QSAR) modeling in early-stage inhibitor discovery commonly suffers from three methodological limitations: (1) optimistic generalization estimates caused by random data splitting across congeneric chemical series, (2) uncalibrated extrapolation onto structurally novel natural-product scaffolds without explicit Applicability Domain (AD) boundaries, and (3) static offline models isolated from ongoing wet-lab assays, physics-based molecular docking (**AutoDock Vina**), and deep biomolecular co-folding affinity predictors (**Boltz-2**).

**Implementation:** We present **MolBench**, a reproducible multi-target cheminformatics web workbench engineered with FastAPI, RDKit, scikit-learn, XGBoost, LightGBM, and React/TypeScript. For any protein target resolved via **UniProtKB** and **ChEMBL**, MolBench curates exact-relation $\mathrm{IC}_{50}$ bioactivities, constructs 2055-dimensional hybrid molecular representations (ECFP4 circular fingerprints concatenated with physicochemical and drug-likeness descriptors), optimizes three tree-ensemble families under **Bemis–Murcko scaffold splitting**, and serves real-time $\mathrm{pIC}_{50}$ inference paired with maximum Tanimoto similarity ($T_{\max}$) and cross-model epistemic disagreement ($\sigma_{\mathrm{ens}}$). Newly acquired experimental assays trigger automated **Champion/Challenger** retraining, while an integrated **Colab GPU export/import bridge** harmonizes **Boltz-2** predictions onto the same molar potency scale for unified four-way method comparison.

**Results:** Applied to orthologous mammalian pancreatic triacylglycerol lipases — **Porcine Pancreatic Lipase (`P00591`, $N = 278$)** and **Human Pancreatic Lipase (`P16233`, $N = 109$)** — empirical evaluation demonstrates a consistent **Random-vs-Scaffold selection reversal**: gradient boosting achieves higher random-split $R^2$ (`XGBoost` $0.891$; `LightGBM` $0.757$), whereas bagged `RandomForest` consistently minimizes Bemis–Murcko scaffold RMSE (`0.648` vs. `0.672/0.678` on `P00591`; `0.716` vs. `0.732/0.760` on `P16233`). On a reference inhibition panel, the trained PPL model cleanly separates clinical gold-standard **Orlistat** ($\hat{\mathrm{pIC}}_{50} = 7.300$, $\hat{\mathrm{IC}}_{50} = 50.1\;\mathrm{nM}$, $T_{\max} = 1.00$) from low-potency cinnamon phenylpropanoids **Ethyl cinnamate** ($\hat{\mathrm{pIC}}_{50} = 4.006$, $98.5\;\mu\mathrm{M}$) and **Cinnamaldehyde** ($\hat{\mathrm{pIC}}_{50} = 3.855$, $139.6\;\mu\mathrm{M}$).

**Availability:** Live web workbench at [https://medic.cinnamonroll.ir](https://medic.cinnamonroll.ir); source code and Docker deployment files under this repository.

---

## System Overview & Computational Pipeline

```mermaid
flowchart TD
    A["Target Resolution<br/>(UniProtKB Search · ChEMBL ID · FASTA)"] --> B["Public Bioactivity Curation<br/>(ChEMBL · BindingDB · PubChem BioAssay)"]
    A --> C["Experimental & Docking Registry<br/>(Wet-Lab IC50 · AutoDock kcal/mol · Candidates)"]
    B & C --> D["Chemical Standardization<br/>(RDKit Canonical Isomeric SMILES · Median pIC50 · Holdout Guard)"]
    D --> E["Hybrid Featurization (2055-D)<br/>(ECFP4 2048-bit Morgan FP + 7 Physicochemical Descriptors)"]
    E --> F["Dual Validation & 3-Fold CV Tuning<br/>(Bemis-Murcko Scaffold Split + Random Split)"]
    F --> G["Multi-Family Regression Arena<br/>(RandomForest · XGBoost · LightGBM)"]
    G --> H{"Champion / Challenger Gate<br/>(Minimum Murcko Scaffold RMSE)"}
    H -->|"Promoted"| I["Versioned Model Artifact (.joblib)<br/>(Champion + Ensemble + Training BitVectors)"]
    I --> J["Real-Time Inference Workbench<br/>(pIC50, IC50, Ensemble SD, Tanimoto AD, Lipinski, 2D SVG)"]
    J -->|"Experimental Feedback"| C
    C -->|"New Lab Assays >= Threshold"| F
    C --> K["Boltz-2 Colab GPU Bridge (.zip)<br/>(v1 YAML Specs + Executable Notebook)"]
    K -->|"affinity_*.json"| L["Four-Way Method Benchmark<br/>(Wet-Lab vs. QSAR vs. Boltz-2 vs. AutoDock)"]
    I --> L
```

---

## Methods

> Complete derivations, hyperparameter search spaces, and thermodynamic formulations are provided in [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md).

### 1. Bioactivity Curation & Potency Normalization
To prevent least-squares bias from right- or left-censored measurements (`>`, `<`), training curation retains only exact-relation (`=`) positive $\mathrm{IC}_{50}$ values standardized to nanomolar and transformed to the molar negative-logarithmic potency scale:

$$
\mathrm{pIC}_{50} = -\log_{10}\!\left(\mathrm{IC}_{50,\mathrm{nM}} \times 10^{-9}\right) = 9 - \log_{10}\!\left(\mathrm{IC}_{50,\mathrm{nM}}\right)
$$

All structures are parsed and canonicalized via RDKit (`isomericSmiles=True`). Replicate records sharing identical canonical SMILES are aggregated by **median $\mathrm{pIC}_{50}$** for robustness to inter-laboratory outliers, prioritizing curated in-house wet-lab measurements over historical literature replicates.

### 2. Hybrid Molecular Representation ($\mathbf{x} \in \mathbb{R}^{2055}$)
Each canonical molecule $\tilde{s}$ is mapped to $\mathbf{x}(\tilde{s}) = [\mathbf{f}_{\mathrm{ECFP4}}(\tilde{s}) \;\|\; \mathbf{d}(\tilde{s})]$:
- **Topological Fingerprint ($\mathbf{f}_{\mathrm{ECFP4}} \in \{0,1\}^{2048}$):** Morgan circular fingerprint of radius $r = 2$ (Rogers & Hahn, 2010) capturing local atomic environments and pharmacophoric motifs.
- **Physicochemical & Drug-Likeness Descriptors ($\mathbf{d} \in \mathbb{R}^{7}$):** Molecular weight ($\mathrm{MW}$), Wildman–Crippen $\mathrm{LogP}$, hydrogen-bond donors ($\mathrm{HBD}$), hydrogen-bond acceptors ($\mathrm{HBA}$), topological polar surface area ($\mathrm{TPSA}$), rotatable bonds ($\mathrm{RotB}$), and Quantitative Estimate of Drug-likeness ($\mathrm{QED}$; Bickerton et al., 2012), accompanied by **Lipinski's Rule of 5** evaluation (Lipinski et al., 2001).

### 3. Leak-Free Validation, Tuning & Champion Selection
Every training cycle partitions the deduplicated corpus under two complementary $80/20$ splits:
1. **Bemis–Murcko Scaffold Split (Primary Selection Criterion):** Molecules are grouped by their ring–linker core framework (Bemis & Murcko, 1996) so that no scaffold family overlaps between training and evaluation folds.
2. **Random Split (Baseline Reference):** Standard $80/20$ holdout reported alongside scaffold metrics to quantify scaffold-shift degradation.
3. **Benchmark Holdout Guard:** Compounds designated as external benchmark references (`is_benchmark_compound = true`) are excluded by canonical SMILES prior to training and hyperparameter search.

Within the Murcko training partition, **Random Forest**, **XGBoost (`hist`)**, and **LightGBM** undergo 3-fold `RandomizedSearchCV` minimizing RMSE. The estimator achieving the lowest **Murcko Scaffold RMSE** is promoted as the active Champion; all three tuned estimators are refitted on the full eligible corpus to support cross-family uncertainty estimation.

### 4. Applicability Domain & Epistemic Uncertainty
Each prediction reports two quantitative reliability diagnostics:
- **Applicability Domain ($T_{\max}$):** Maximum Tanimoto similarity between query fingerprint $\mathbf{f}_q$ and training fingerprints $\{\mathbf{f}_i\}_{i=1}^{N_{\text{train}}}$:
  $$
  T_{\max}(\mathbf{f}_q) = \max_{1 \le i \le N_{\text{train}}} \frac{\mathbf{f}_q \cdot \mathbf{f}_i}{\|\mathbf{f}_q\|_1 + \|\mathbf{f}_i\|_1 - \mathbf{f}_q \cdot \mathbf{f}_i}
  $$
  stratified into **High Confidence** ($T_{\max} \ge 0.55$), **Moderate Confidence** ($0.30 \le T_{\max} < 0.55$), and **Extrapolation Warning** ($T_{\max} < 0.30$).
- **Cross-Family Disagreement ($\sigma_{\mathrm{ens}}$):** Standard deviation of $\mathrm{pIC}_{50}$ predictions across `RandomForest`, `XGBoost`, and `LightGBM`.

### 5. In-Silico $\mathrm{IC}_{50}$ Recovery, Multi-Modal Fusion & Hill Curve Simulation
When wet-lab $\mathrm{IC}_{50}$ measurements are unavailable or compromised (e.g., degraded enzyme batches or assay interference), MolBench recovers missing $\mathrm{IC}_{50}$ values from `SMILES` alone or by fusing `QSAR ML` with optional **AutoDock Vina** ($\Delta G$) and **Boltz-2** scores:

- **Thermodynamic Docking Conversion ($298.15\;\mathrm{K}$):** $\mathrm{p}K_i = -\Delta G / (RT \ln 10) \approx -\Delta G / 1.3643$ (under Cheng–Prusoff competitive conditions, $\mathrm{IC}_{50} \approx K_i$).
- **Boltz-2 Thermodynamic Harmonization:** For $y = \texttt{affinity\_pred\_value} = \log_{10}(\mathrm{IC}_{50,\mu\mathrm{M}})$,
  $$
  \mathrm{pIC}_{50}^{\text{Boltz-2}} = 6 - y, \qquad
  \mathrm{IC}_{50,\mathrm{nM}}^{\text{Boltz-2}} = 10^{y + 3}, \qquad
  \Delta G_{\text{est}} \approx -(6 - y) \times 1.364\;\mathrm{kcal/mol}
  $$
- **AD-Weighted Consensus & Hill Dose–Response Curves:** Modality weights adapt dynamically to $T_{\max}$, producing a calibrated **95% Prediction Interval**, **Relative Potency Fold-Ratio** against a designated Gold Standard reference, and simulated Hill–Langmuir inhibition curves ($\%\,\mathrm{Inhibition}(C) = 100 / [1 + (\mathrm{IC}_{50}/C)^{n_H}]$).

---

## Empirical Results: Pancreatic Lipase Case Study

We evaluated MolBench on two orthologous pancreatic triacylglycerol lipase datasets curated from **ChEMBL**, **BindingDB**, and **PubChem BioAssay** (detailed analysis in [`docs/CASE_STUDY_PANCREATIC_LIPASE.md`](docs/CASE_STUDY_PANCREATIC_LIPASE.md)).

### 1. Multi-Model Benchmark & Selection Reversal

#### Porcine Pancreatic Lipase (`P00591` / `CHEMBL1687677`, $N = 278$ unique molecules from 369 records)

| Algorithm | Murcko $R^2$ | Murcko RMSE | Murcko MAE | Random $R^2$ | Random RMSE | Random MAE | Selected Tuned Parameters |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| **`RandomForest` (Champion)** | **0.192** | **0.648** | **0.510** | 0.878 | 0.341 | 0.224 | `n_estimators=400, max_depth=12, max_features=0.5` |
| `XGBoost` | 0.131 | 0.672 | 0.531 | **0.891** | **0.321** | **0.165** | `n_estimators=400, max_depth=6, lr=0.06, reg_lambda=10` |
| `LightGBM` | 0.117 | 0.678 | 0.543 | 0.869 | 0.353 | 0.209 | `n_estimators=150, num_leaves=15, lr=0.06, min_child_samples=5` |

#### Human Pancreatic Lipase (`P16233` / `CHEMBL1812`, `v2`: $N = 109$ unique molecules from 229 records)

| Algorithm | Murcko $R^2$ | Murcko RMSE | Murcko MAE | Random $R^2$ | Random RMSE | Random MAE | Continuous-Learning Status |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| **`RandomForest` (Champion `v2`)** | **-0.860** | **0.716** | **0.543** | 0.604 | 0.374 | 0.262 | Auto-promoted over `v1` ($N=68$, Murcko RMSE `0.766` $\to$ `0.716`) |
| `LightGBM` | -0.944 | 0.732 | 0.585 | **0.757** | **0.293** | **0.170** | Challenger |
| `XGBoost` | -1.096 | 0.760 | 0.558 | 0.674 | 0.339 | 0.183 | Challenger |

**Discussion:** Across all training runs, gradient-boosted trees (`XGBoost`, `LightGBM`) outperform `RandomForest` under random splitting, whereas bagged `RandomForest` achieves the lowest prediction error under Bemis–Murcko scaffold splitting. In the high-dimensional, moderate-sample fingerprint regime ($p = 2055 \gg N$), sequential residual boosting fits fine-grained congeneric bit combinations that interpolate well within known chemical series (Random Split) but exhibit higher variance under scaffold shift. Enforcing **Murcko Scaffold RMSE** as the promotion criterion guards against over-optimistic model selection.

### 2. Reference Inhibitor Inference (Porcine PPL `P00591`, $N = 278$)

| Compound | Pharmacological Role | Predicted $\mathrm{pIC}_{50}$ | Predicted $\mathrm{IC}_{50}$ | Potency Tier | $T_{\max}$ | Domain Status |
| :--- | :--- | ---: | ---: | :--- | ---: | :--- |
| **Orlistat** | Clinical Gold-Standard Inhibitor | `7.300` | `50.1 nM` | High | `1.00` | High Confidence |
| **Ethyl cinnamate** | Natural Cinnamon Ester | `4.006` | `98.5 µM` | Low | `0.48` | Moderate Confidence |
| **Cinnamaldehyde** | Natural Cinnamon Aldehyde | `3.855` | `139.6 µM` | Low | `0.43` | Moderate Confidence |

On the smaller human dataset (`P16233`, $N = 109$), both cinnamon phenylpropanoids yield $T_{\max} \in [0.22, 0.24]$ and automatically trigger `Extrapolation Warning`, signaling the need for orthogonal structural verification via **Boltz-2** or **AutoDock Vina**.

---

## Software Architecture & Deployment

### Quick Deployment (Docker Compose)

```bash
cp .env.example .env
mkdir -p data && chown -R 1000:1000 data
docker compose up -d --build
```

The unified multi-stage container serves both the REST API (`/api/*`, OpenAPI `/docs`) and the built React workbench on `127.0.0.1:8005` with SQLite WAL persistence in `./data` (configurable to PostgreSQL via `DATABASE_URL`). Reverse-proxy configuration for Nginx + Certbot TLS is documented in [`docs/ARCHITECTURE_AND_API.md`](docs/ARCHITECTURE_AND_API.md).

### Local Development & Test Suite

```bash
# Backend unit & end-to-end integration tests
cd backend
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/pytest -v
.venv/bin/uvicorn app.main:app --reload --port 8000

# Frontend development server
cd frontend
npm install
npm run dev
```

---

## References

1. **Rogers, D., & Hahn, M. (2010).** Extended-Connectivity Fingerprints. *Journal of Chemical Information and Modeling*, 50(5), 742–754.
2. **Bemis, G. W., & Murcko, M. A. (1996).** The Properties of Known Drugs. 1. Molecular Frameworks. *Journal of Medicinal Chemistry*, 39(15), 2887–2893.
3. **Lipinski, C. A., Lombardo, F., Dominy, B. W., & Feeney, P. J. (2001).** Experimental and computational approaches to estimate solubility and permeability in drug discovery and development settings. *Advanced Drug Delivery Reviews*, 46(1–3), 3–26.
4. **Bickerton, G. R., Paolini, G. V., Besnard, J., Muresan, S., & Hopkins, A. L. (2012).** Quantifying the chemical beauty of drugs. *Nature Chemistry*, 4(2), 90–98.
5. **Zdrazil, B., et al. (2024).** The ChEMBL Database in 2023: a drug discovery platform spanning multiple bioactivity data types and time periods. *Nucleic Acids Research*, 52(D1), D1180–D1192.
6. **Gilson, M. K., et al. (2016).** BindingDB in 2015: A public database for medicinal chemistry, computational chemistry and systems pharmacology. *Nucleic Acids Research*, 44(D1), D1045–D1053.
7. **Kim, S., et al. (2023).** PubChem 2023 update. *Nucleic Acids Research*, 51(D1), D1373–D1380.
8. **Eberhardt, J., Santos-Martins, D., Tillack, A. F., & Forli, S. (2021).** AutoDock Vina 1.2.0: New Docking Methods, Expanded Force Field, and Python Bindings. *Journal of Chemical Information and Modeling*, 61(8), 3891–3898.
9. **Passaro, S., Corso, G., Wohlwend, J., Reveiz, M., Thaler, S., Somnath, V. R., Getz, N., Portnoi, T., Roy, J., Stark, H., Kwabi-Addo, D., Beaini, D., Jaakkola, T., & Barzilay, R. (2025).** Boltz-2: Towards Accurate and Fast Binding Affinity Prediction. *MIT CSAIL / Recursion*.
10. **Landrum, G. et al.** RDKit: Open-Source Cheminformatics Software. [https://www.rdkit.org](https://www.rdkit.org).
