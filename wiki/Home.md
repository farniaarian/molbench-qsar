# MolBench Scientific Wiki

Welcome to the methodological and architectural documentation for **MolBench** (`molbench-qsar`) — a multi-target **Quantitative Structure–Activity Relationship (QSAR)**, **In-Silico $\mathrm{IC}_{50}$ Recovery**, **Configurable Enzymatic Assay Simulation**, and **Boltz-2 / AutoDock Vina benchmarking** workbench deployed at [https://medic.cinnamonroll.ir](https://medic.cinnamonroll.ir).

---

## Core Scientific Capabilities

1. **In-Silico $\mathrm{IC}_{50}$ Recovery & Configurable Enzymatic Assay Environment:** Recovers missing $\mathrm{IC}_{50}$ potency estimates with **Scaffold-OOF Locally Adaptive Conformal 95% intervals**, **simulated Hill–Langmuir dose–response curves**, **virtual spectrophotometer plate readouts (`OD @ λ nm`)**, **temperature-dependent Gibbs & Cheng–Prusoff competitive kinetics**, **recommended serial dilutions**, and **raw spectrophotometer enzyme activity QC ($\Delta A$, $\mathrm{S/B}$) + nonlinear Hill regression**.
2. **Multi-Target Bioactivity Integration:** Live target search and sequence retrieval via **UniProtKB** and **ChEMBL**, coupled with exact-relation $\mathrm{IC}_{50}$ ingestion from **ChEMBL**, **BindingDB**, **PubChem BioAssay**, and researcher wet-lab assays.
3. **7-Family Leak-Free Structural Generalization:** Simultaneous Scaffold-Grouped CV tuning of **`ExtraTrees`**, **`RandomForest`**, **`XGBoost`**, **`LightGBM`**, **`TanimotoSVR`**, Bayesian **`TanimotoGPR`**, and **`StackingEnsemble`** over **2227-D hybrid descriptors** (`ECFP4 + MACCS + 12 physicochemical descriptors`) under **Bemis–Murcko Scaffold Split** and **Random Split**, with an explicit benchmark holdout guard.
4. **Calibrated Real-Time Decision Support:** Low-latency $\mathrm{pIC}_{50}$ / $\mathrm{IC}_{50}$ prediction paired with **Tanimoto Applicability Domain** ($T_{\max}$), **Bayesian `TanimotoGPR` uncertainty** ($\sigma_{\mathrm{GPR}}$), **cross-family ensemble disagreement** ($\sigma_{\mathrm{ens}}$), **Lipinski Rule of 5 / QED**, and RDKit 2D structure depictions.
5. **Closed-Loop Champion/Challenger Retraining & Boltz-2 Benchmark:** Automated background retraining from new experimental assays and standardized molar comparison across **Wet-Lab**, **QSAR ML**, **Boltz-2** (Google Colab T4 GPU bridge), and **AutoDock Vina**.

---

## Documentation Index

| Page | Scope |
| :--- | :--- |
| **[[Full Scientific Manuscript\|Scientific-Manuscript]]** | Complete publication-format paper with 300-DPI figures, RDKit `PAINS`/`Brenk` profiling, 7-family Scaffold-CV benchmark, 32-well `pNPP @ 405 nm` microplate kinetics, and 19 CrossRef-verified DOIs |
| [[Mathematical Methodology\|Mathematical-Methodology]] | $\mathrm{pIC}_{50}$ curation, 2227-D hybrid representation, 7-family Scaffold-Grouped CV, Locally Adaptive Conformal 95% CI, Cheng–Prusoff kinetics, virtual spectrophotometer simulation & raw OD QC |
| [[Case Study: Pancreatic Lipase\|Case-Study-Pancreatic-Lipase]] | Empirical 7-model leaderboards on Porcine (`P00591`, $N=278$), Human (`P16233`, $N=109$), and Pan-Mammalian (`N=356`) Pancreatic Lipase & prospective `pNPP @ 405 nm / Orlistat` recovery |
| [[Boltz-2 & Docking Benchmark\|Boltz-2-and-Docking-Benchmark]] | Four-way benchmarking framework, Boltz-2 thermodynamic conversions ($\mathrm{pIC}_{50} = 6 - y$, $\Delta G_{\text{est}}$) & Colab GPU execution protocol |
| [[Architecture & REST API\|Architecture-and-REST-API]] | Relational ER diagram (including `ASSAY_PROTOCOL`), REST API specification, security controls & Docker / Nginx deployment |
| [[Persian Documentation (مستندات فارسی)\|Persian-Documentation]] | Complete scholarly documentation in Persian |
