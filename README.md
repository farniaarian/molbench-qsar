# MolBench — Multi-Target QSAR, Continuous Learning & Boltz-2 Benchmarking Workbench

<div align="center">

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![RDKit](https://img.shields.io/badge/RDKit-Cheminformatics-1B5E20?style=for-the-badge)
![ML](https://img.shields.io/badge/RF%20%7C%20XGBoost%20%7C%20LightGBM-QSAR-F7931E?style=for-the-badge)
![React](https://img.shields.io/badge/React%2019-TypeScript-61DAFB?style=for-the-badge&logo=react&logoColor=14171A)
![Docker](https://img.shields.io/badge/Docker-CPU%20Server-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Live](https://img.shields.io/badge/Live-medic.cinnamonroll.ir-0D7A5F?style=for-the-badge)

**A leak-free, multi-target cheminformatics and active-learning web platform that integrates historical bioactivity ingestion (`ChEMBL`, `BindingDB`, `PubChem`), Murcko-scaffold-validated `QSAR` modeling, Tanimoto Applicability Domain estimation, continuous wet-lab feedback retraining, and four-way benchmarking against `Boltz-2` co-folding and `AutoDock Vina`.**

[Live Research Workbench (`medic.cinnamonroll.ir`)](https://medic.cinnamonroll.ir) · [Scientific Wiki](wiki/Home.md) · [Mathematical Methodology](docs/METHODOLOGY.md) · [Case Study: Pancreatic Lipase](docs/CASE_STUDY_PANCREATIC_LIPASE.md) · [Boltz-2 & Benchmark Protocol](docs/BOLTZ2_AND_BENCHMARK.md) · [Architecture & REST API](docs/ARCHITECTURE_AND_API.md) · [مستندات فارسی (Persian Guide)](docs/README.fa.md)

</div>

---

## Abstract

Quantitative Structure–Activity Relationship (**QSAR**) modeling in academic drug discovery frequently suffers from three methodological failures: (i) **structural data leakage** caused by evaluating random splits over congeneric series, (ii) **silent out-of-distribution extrapolation** when screening novel natural-product scaffolds without an Applicability Domain (AD) check, and (iii) **static, non-updating artifacts** disconnected from ongoing wet-lab assays, classical docking (**AutoDock Vina**), and modern deep co-folding affinity foundation models (**Boltz-2**).

**MolBench** (`molbench-qsar`) addresses these gaps as a self-hosted, zero-hardcoded-data computational medicinal chemistry server. Researchers register any biological protein target dynamically via live **UniProt** and **ChEMBL** resolution, synchronize historical exact-relation $\mathrm{IC}_{50}$ bioactivity records, train and hyperparameter-tune **Random Forest**, **XGBoost**, and **LightGBM** regressors under both **Bemis–Murcko Scaffold** and **Random** splits, and obtain real-time $\mathrm{pIC}_{50}$ inference with cross-model uncertainty, Tanimoto AD similarity, Lipinski Rule of 5 / QED profiling, and RDKit 2D SVG depictions. Newly recorded wet-lab measurements feed a **Champion/Challenger continuous-learning loop** with automatic background retraining, while an exportable **Google Colab GPU bundle** bridges CPU-only web servers with **Boltz-2** affinity predictions for rigorous four-way experimental benchmarking.

---

## System & Continuous-Learning Architecture

```mermaid
flowchart TD
    A["Biological Target Registration<br/>(UniProt Accession / ChEMBL Target ID / FASTA)"] --> B["Historical Bioactivity Ingestion<br/>(ChEMBL REST API + BindingDB / PubChem CSV)"]
    A --> C["Researcher Data Registry<br/>(Wet-Lab IC50, AutoDock kcal/mol, Candidates)"]
    B & C --> D["RDKit Curation & Deduplication<br/>(Canonical Isomeric SMILES, Median pIC50, Benchmark Holdout Guard)"]
    D --> E["Molecular Featurization (2055-D)<br/>(ECFP4 2048-bit Morgan FP + 7 Physicochemical Descriptors)"]
    E --> F["Dual Evaluation & CV Tuning<br/>(Bemis-Murcko Scaffold Split + Random Split)"]
    F --> G["Multi-Family Arena<br/>(RandomForest · XGBoost · LightGBM)"]
    G --> H{"Champion / Challenger Gate<br/>(Lowest Murcko Scaffold RMSE)"}
    H -->|"Promoted"| I["Active Versioned Model Bundle (.joblib)<br/>(+ Training Fingerprints for Tanimoto AD)"]
    I --> J["Real-Time Researcher Predictor<br/>(pIC50, IC50, Ensemble SD, AD, Lipinski, 2D SVG)"]
    J -->|"Log Wet-Lab Result"| C
    C -->|"New Lab Records >= Threshold"| F
    C --> K["Boltz-2 Colab GPU Pack (.zip)<br/>(Valid v1 YAMLs + run_boltz2_colab.ipynb)"]
    K -->|"Upload affinity_*.json"| L["Unified 4-Way Benchmark<br/>(Wet-Lab vs QSAR vs Boltz-2 vs AutoDock)"]
    I --> L
```

---

## Mathematical & Cheminformatics Methodology

> Full derivations, hyperparameter grids, and thermodynamic conversions are documented in [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md).

### 1. Standardized Potency Target ($\mathrm{pIC}_{50}$)

Experimental half-maximal inhibitory concentrations span several orders of magnitude (nanomolar to millimolar). All exact-relation (`=`) nanomolar measurements $\mathrm{IC}_{50,\mathrm{nM}} > 0$ are transformed to the molar negative-logarithmic potency scale:

$$
\mathrm{pIC}_{50} = -\log_{10}\!\left(\mathrm{IC}_{50,\mathrm{nM}} \times 10^{-9}\right) = 9 - \log_{10}\!\left(\mathrm{IC}_{50,\mathrm{nM}}\right)
$$

Inverse conversion for researcher reporting recovers $\mathrm{IC}_{50,\mathrm{nM}} = 10^{9 - \mathrm{pIC}_{50}}$ and $\mathrm{IC}_{50,\mu\mathrm{M}} = 10^{6 - \mathrm{pIC}_{50}}$. Replicate records sharing an identical canonical isomeric SMILES are aggregated by **median $\mathrm{pIC}_{50}$** for robustness against inter-assay outliers, with verified in-house wet-lab measurements taking precedence over historical replicates.

### 2. Molecular Representation ($\mathbf{x} \in \mathbb{R}^{2055}$)

Each RDKit-validated canonical SMILES $s$ is mapped into a hybrid topological–physicochemical vector $\mathbf{x}(s) = [\mathbf{f}_{\mathrm{ECFP4}}(s) \;\|\; \mathbf{d}(s)]$:

1. **Extended-Connectivity Fingerprint ($\mathbf{f}_{\mathrm{ECFP4}} \in \{0,1\}^{2048}$):** Circular Morgan fingerprint of radius $r = 2$ (diameter 4 bonds) capturing local atomic neighborhoods and pharmacophoric substructures.
2. **Physicochemical & Drug-Likeness Vector ($\mathbf{d} \in \mathbb{R}^{7}$):** Molecular weight ($\mathrm{MW}$), Wildman–Crippen octanol–water partition coefficient ($\mathrm{LogP}$), hydrogen-bond donors ($\mathrm{HBD}$), hydrogen-bond acceptors ($\mathrm{HBA}$), topological polar surface area ($\mathrm{TPSA}$), rotatable bond count ($\mathrm{RotB}$), and Quantitative Estimate of Drug-likeness ($\mathrm{QED} \in [0,1]$), paired with **Lipinski's Rule of 5** violation counts.

### 3. Leak-Free Validation & Benchmark Holdout Guard

To estimate realistic generalization to unseen chemical series, every training run evaluates each algorithm under two complementary $80/20$ partitions:

- **Bemis–Murcko Scaffold Split (Primary Selection Criterion):** Molecules are grouped by their ring–linker Bemis–Murcko framework $M(s)$; entire scaffold families are assigned exclusively to train or test, preventing congeneric analogs from leaking across folds.
- **Random Split (Baseline Reference):** Stratified-free random holdout reported alongside scaffold metrics to expose scaffold-shift gaps.
- **Explicit Benchmark Holdout Guard:** Any compound flagged `is_benchmark_compound = true` (e.g., thesis reference inhibitors) is excluded from all training and tuning folds by canonical SMILES prior to fitting.

### 4. Applicability Domain (AD) & Cross-Model Uncertainty

Every real-time prediction reports two reliability indicators:

- **Maximum Tanimoto Similarity ($T_{\max}$):** Computed against all training fingerprints $\{\mathbf{f}_i\}_{i=1}^{N_{\text{train}}}$ stored in the active model artifact:
  $$
  T_{\max}(\mathbf{f}_q) = \max_{1 \le i \le N_{\text{train}}} \frac{\mathbf{f}_q \cdot \mathbf{f}_i}{\|\mathbf{f}_q\|_1 + \|\mathbf{f}_i\|_1 - \mathbf{f}_q \cdot \mathbf{f}_i}
  $$
  Predictions are stratified into **High Confidence** ($T_{\max} \ge 0.55$), **Moderate Confidence** ($0.30 \le T_{\max} < 0.55$), and **Extrapolation Warning** ($T_{\max} < 0.30$).
- **Ensemble Disagreement ($\sigma_{\mathrm{ens}}$):** Standard deviation of $\mathrm{pIC}_{50}$ predictions across the refitted **Random Forest**, **XGBoost**, and **LightGBM** models, surfacing epistemic uncertainty across distinct tree-induction biases.

### 5. Boltz-2 Co-Folding Affinity Integration

**Boltz-2** outputs a regression score $y = \texttt{affinity\_pred\_value} = \log_{10}(\mathrm{IC}_{50,\mu\mathrm{M}})$ alongside binary binding probability $P(\text{bind}) \in [0,1]$. MolBench standardizes Boltz-2 outputs onto the exact same molar scale as QSAR and wet-lab assays:

$$
\mathrm{pIC}_{50}^{\text{Boltz-2}} = 6 - y, \qquad
\mathrm{IC}_{50,\mathrm{nM}}^{\text{Boltz-2}} = 10^{y + 3}, \qquad
\Delta G_{\text{est}} \approx -(6 - y) \times 1.364\;\mathrm{kcal/mol}
$$

---

## Live Case Study: Pancreatic Lipase Inhibitor Benchmarking

As an applied demonstration on [`medic.cinnamonroll.ir`](https://medic.cinnamonroll.ir), two pancreatic triacylglycerol lipase targets were populated dynamically from public bioactivity repositories (**ChEMBL**, **BindingDB**, and **PubChem BioAssay** — zero hardcoded compounds in source code) and evaluated on the cinnamon-derived thesis panel (**Cinnamaldehyde** and **Ethyl cinnamate**) versus gold-standard **Orlistat**:

### Empirical Multi-Model Arena & Why `RandomForest` Was Selected

Every training run tunes **Random Forest**, **XGBoost**, and **LightGBM** via 3-fold `RandomizedSearchCV` inside the Bemis–Murcko training fold and evaluates each tuned estimator on both **Murcko Scaffold Split** (unseen chemical scaffolds) and **Random Split**:

#### Target A — Porcine Pancreatic Lipase (`P00591` / `CHEMBL1687677`, $N = 278$ unique molecules from 369 BindingDB + PubChem BioAssay records)

| Algorithm | Murcko Scaffold $R^2$ | Murcko Scaffold RMSE | Murcko Scaffold MAE | Random $R^2$ | Random RMSE | Random MAE | Selected Tuned Hyperparameters |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| **`RandomForest` (Champion)** | **0.192** | **0.648** | **0.510** | 0.878 | 0.341 | 0.224 | `n_estimators=400, max_depth=12, max_features=0.5, min_samples_split=2, min_samples_leaf=1` |
| `XGBoost` | 0.131 | 0.672 | 0.531 | **0.891** | **0.321** | **0.165** | `n_estimators=400, max_depth=6, lr=0.06, subsample=0.85, colsample_bytree=0.4, reg_lambda=10` |
| `LightGBM` | 0.117 | 0.678 | 0.543 | 0.869 | 0.353 | 0.209 | `n_estimators=150, num_leaves=15, lr=0.06, subsample=0.75, colsample_bytree=0.4, min_child_samples=5` |

#### Target B — Human Pancreatic Lipase (`P16233` / `CHEMBL1812`, `v2`: $N = 109$ unique molecules from 229 ChEMBL + BindingDB + PubChem records)

| Algorithm | Murcko Scaffold $R^2$ | Murcko Scaffold RMSE | Murcko Scaffold MAE | Random $R^2$ | Random RMSE | Random MAE | Promotion Progression |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| **`RandomForest` (Champion `v2`)** | **-0.860** | **0.716** | **0.543** | 0.604 | 0.374 | 0.262 | Auto-promoted over `v1` ($N=68$, Scaffold RMSE `0.7664` $\to$ `0.7162`) |
| `LightGBM` | -0.944 | 0.732 | 0.585 | **0.757** | **0.293** | **0.170** | Challenger |
| `XGBoost` | -1.096 | 0.760 | 0.558 | 0.674 | 0.339 | 0.183 | Challenger |

#### Scientific Rationale: The Random-vs-Scaffold Selection Reversal

A critical empirical finding across **both** lipase targets is that **boosting models (`XGBoost` / `LightGBM`) appear superior under Random Split** ($R^2 = 0.891$ and $0.757$), yet **bagged `RandomForest` consistently achieves the lowest error under Bemis–Murcko Scaffold Split** (`RMSE = 0.648` vs `0.672/0.678` on `P00591`, and `0.716` vs `0.732/0.760` on `P16233`). In the high-dimensional, sparse-fingerprint small-sample regime ($p = 2055 \gg N \in [109, 278]$), sequential residual boosting fits fine-grained congeneric scaffold bit interactions that excel at interpolating within known chemical series (Random Split) but exhibit higher variance under scaffold shift. Bootstrap aggregation (`RandomForest` with `max_depth=12` and `max_features=0.5`) dampens this variance, which is precisely why **MolBench enforces Murcko Scaffold RMSE — not Random Split $R^2$ — as the Champion promotion gate**. Full run-by-run evolution (`v1` $\to$ `v2`) is detailed in [`docs/CASE_STUDY_PANCREATIC_LIPASE.md`](docs/CASE_STUDY_PANCREATIC_LIPASE.md).

### Real-Time QSAR Inference on Reference Panel (Porcine PPL `P00591`, $N = 278$)

| Compound | Role | Predicted $\mathrm{pIC}_{50}$ | Predicted $\mathrm{IC}_{50}$ | Potency Tier | Max Tanimoto ($T_{\max}$) | Domain Status |
| :--- | :--- | ---: | ---: | :--- | ---: | :--- |
| **Orlistat** | Gold Standard Inhibitor | `7.300` | `50.1 nM` (`0.050 µM`) | High | `1.00` | High Confidence |
| **Ethyl cinnamate** | Natural Cinnamon Ester | `4.006` | `98.5 µM` | Low | `0.48` | Moderate Confidence |
| **Cinnamaldehyde** | Natural Cinnamon Aldehyde | `3.855` | `139.6 µM` | Low | `0.43` | Moderate Confidence |

---

## Repository Structure

```text
medic/
├── Dockerfile                      # Multi-stage unified build (Node 22 SPA -> Python 3.12 FastAPI)
├── docker-compose.yml              # Single-container CPU deployment (127.0.0.1:8005 -> /data)
├── .env.example                    # Environment configuration template (zero secrets committed)
├── docs/
│   ├── METHODOLOGY.md              # Mathematical & cheminformatics derivations
│   ├── BOLTZ2_AND_BENCHMARK.md     # Boltz-2 Colab GPU bridge & 4-way benchmark protocol
│   ├── ARCHITECTURE_AND_API.md     # Database schema, security controls & REST API specification
│   └── README.fa.md                # Full scholarly Persian documentation
├── backend/
│   ├── requirements.txt            # Pinned Python 3.12 dependencies
│   ├── pyproject.toml              # Pytest configuration
│   ├── app/
│   │   ├── main.py                 # FastAPI app, security headers, CORS & unified SPA serving
│   │   ├── config.py               # Pydantic Settings (.env)
│   │   ├── database.py             # SQLAlchemy 2.0 engine (SQLite WAL / PostgreSQL ready)
│   │   ├── models.py               # Target, Measurement, BoltzPrediction, ModelRun, BackgroundJob
│   │   ├── schemas.py              # Strict Pydantic v2 validators
│   │   ├── routers/                # targets, measurements, predict, models_router, boltz_router
│   │   └── services/               # chemistry, external_apis, ml_pipeline, boltz, jobs
│   └── tests/
│       ├── conftest.py
│       ├── test_chemistry.py       # RDKit, pIC50, Boltz-2 math, CSV sanitization tests
│       └── test_api.py             # End-to-end API, training, prediction, ZIP & benchmark tests
└── frontend/
    ├── package.json                # React 19, TypeScript 5.8, Vite 6, Tailwind CSS 4, Lucide
    └── src/
        ├── api/client.ts           # Typed REST client
        ├── components/             # Native <dialog> ModalDialog & live UniProt/ChEMBL TargetModal
        └── pages/                  # PredictorPage, DataRegistryPage, ModelsPage, BenchmarkPage
```

---

## Security & Engineering Hardening

- **Zero Hardcoded Credentials or Domain Data:** Runtime secrets and CORS origins load solely from `.env`; the database initializes empty.
- **SSRF Protection:** Upstream HTTP requests are strictly allowlisted to `www.ebi.ac.uk`, `rest.uniprot.org`, and `pubchem.ncbi.nlm.nih.gov` with accession regex validation and bounded timeouts.
- **Injection & Upload Controls:** Exclusively parameterized SQLAlchemy ORM queries, 5 MB upload limits on CSV/JSON endpoints, strict RDKit SMILES parsing, path-traversal guards on static/uploaded filenames, and CSV formula-injection neutralization (`=`, `+`, `-`, `@`) on all exports.
- **Container & HTTP Hardening:** Non-root container execution (`appuser`, UID 1000), localhost-only port binding (`127.0.0.1:8005`) behind TLS-terminating Nginx, and hardened headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`).

---

## Deployment & Local Development

### Production Server (Docker Compose + Nginx)

```bash
cp .env.example .env
# Edit CORS_ORIGINS and MEDIC_PORT in .env
mkdir -p data && chown -R 1000:1000 data
docker compose up -d --build
```

The unified container binds to `127.0.0.1:8005`, persists SQLite + `.joblib` artifacts in `./data`, and exposes `/api/health` for container healthchecks. Place behind Nginx + Certbot TLS termination (see [`docs/ARCHITECTURE_AND_API.md`](docs/ARCHITECTURE_AND_API.md)).

### Local Development & Verification

```bash
# Backend (Python 3.12)
cd backend
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/pytest -v
.venv/bin/uvicorn app.main:app --reload --port 8000

# Frontend (Node 22+)
cd frontend
npm install
npm run dev
```

---

## Citation & License

If you adapt **MolBench** for academic research, thesis benchmarking, or QSAR method comparisons, please cite this repository alongside the upstream tools **RDKit**, **ChEMBL**, **BindingDB**, **PubChem BioAssay**, **AutoDock Vina**, and **Boltz-2** (MIT).
