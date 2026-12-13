# MolBench Scientific Wiki

Welcome to the methodological and architectural documentation for **MolBench** (`molbench-qsar`) — a multi-target **Quantitative Structure–Activity Relationship (QSAR)**, **continuous active-learning**, and **Boltz-2 / AutoDock Vina benchmarking** workbench deployed at [https://medic.cinnamonroll.ir](https://medic.cinnamonroll.ir).

---

## Core Scientific Capabilities

1. **In-Silico $\mathrm{IC}_{50}$ Recovery (No Wet-Lab $\mathrm{IC}_{50}$ Required):** Recovers missing $\mathrm{IC}_{50}$ potency estimates with calibrated **95% prediction intervals**, **simulated Hill–Langmuir dose–response curves**, and **relative potency ratios vs. a Gold Standard** when wet-lab enzyme assays fail (e.g., degraded enzyme batches) by fusing `QSAR ML` with thermodynamic `AutoDock` ($\mathrm{p}K_i = -\Delta G / 1.3643$) and `Boltz-2` predictions.
2. **Multi-Target Bioactivity Integration:** Live target search and sequence retrieval via **UniProtKB** and **ChEMBL**, coupled with exact-relation $\mathrm{IC}_{50}$ ingestion from **ChEMBL**, **BindingDB**, **PubChem BioAssay**, and researcher wet-lab assays.
3. **Leak-Free Structural Generalization:** Simultaneous evaluation of **Random Forest**, **XGBoost**, and **LightGBM** under **Bemis–Murcko Scaffold Split** and **Random Split**, with an explicit benchmark holdout guard to prevent test-set leakage.
4. **Calibrated Real-Time Decision Support:** Low-latency $\mathrm{pIC}_{50}$ / $\mathrm{IC}_{50}$ prediction paired with **Tanimoto Applicability Domain** ($T_{\max}$), **cross-family ensemble disagreement** ($\sigma_{\mathrm{ens}}$), **Lipinski Rule of 5 / QED**, and RDKit 2D structure depictions.
5. **Closed-Loop Champion/Challenger Retraining & Boltz-2 Benchmark:** Automated background retraining from new experimental assays and standardized molar comparison across **Wet-Lab**, **QSAR ML**, **Boltz-2** (Google Colab T4 GPU bridge), and **AutoDock Vina**.

---

## Documentation Index

| Page | Scope |
| :--- | :--- |
| [[Mathematical Methodology\|Mathematical-Methodology]] | $\mathrm{pIC}_{50}$ curation, 2055-D ECFP4 + physicochemical representation, Bemis–Murcko scaffold splitting, hyperparameter search grids, Tanimoto AD & Champion/Challenger promotion criteria |
| [[Case Study: Pancreatic Lipase\|Case-Study-Pancreatic-Lipase]] | Empirical 3-model leaderboards on Porcine (`P00591`, $N=278$) and Human (`P16233`, $N=109$) Pancreatic Lipase, Random-vs-Scaffold selection reversal analysis & prospective inference on Orlistat, Ethyl cinnamate, and Cinnamaldehyde |
| [[Boltz-2 & Docking Benchmark\|Boltz-2-and-Docking-Benchmark]] | Four-way benchmarking framework, Boltz-2 thermodynamic conversions ($\mathrm{pIC}_{50} = 6 - y$, $\Delta G_{\text{est}}$) & Colab GPU execution protocol |
| [[Architecture & REST API\|Architecture-and-REST-API]] | Relational ER diagram, REST API specification, security controls & Docker / Nginx deployment |
| [[Persian Documentation (مستندات فارسی)\|Persian-Documentation]] | Complete scholarly documentation in Persian |
