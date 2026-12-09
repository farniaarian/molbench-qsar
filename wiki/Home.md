# MolBench Scientific Wiki

Welcome to the methodological and architectural documentation for **MolBench** (`molbench-qsar`) — a multi-target **Quantitative Structure–Activity Relationship (QSAR)**, **continuous active-learning**, and **Boltz-2 / AutoDock Vina benchmarking** workbench deployed at [https://medic.cinnamonroll.ir](https://medic.cinnamonroll.ir).

---

## Core Scientific Capabilities

1. **Multi-Target Bioactivity Integration:** Live target search and sequence retrieval via **UniProtKB** and **ChEMBL**, coupled with exact-relation $\mathrm{IC}_{50}$ ingestion from **ChEMBL**, **BindingDB**, **PubChem BioAssay**, and researcher wet-lab assays.
2. **Leak-Free Structural Generalization:** Simultaneous evaluation of **Random Forest**, **XGBoost**, and **LightGBM** under **Bemis–Murcko Scaffold Split** and **Random Split**, with an explicit benchmark holdout guard to prevent test-set leakage.
3. **Calibrated Real-Time Decision Support:** Low-latency $\mathrm{pIC}_{50}$ / $\mathrm{IC}_{50}$ prediction paired with **Tanimoto Applicability Domain** ($T_{\max}$), **cross-family ensemble disagreement** ($\sigma_{\mathrm{ens}}$), **Lipinski Rule of 5 / QED**, and RDKit 2D structure depictions.
4. **Closed-Loop Champion/Challenger Retraining:** Automated background retraining and versioned model promotion triggered when new curated wet-lab assays accumulate beyond a configurable threshold.
5. **Four-Way Experimental & Co-Folding Benchmark:** Standardized molar potency and free-energy comparison across **Wet-Lab $\mathrm{IC}_{50}$**, **QSAR ML**, **Boltz-2** (via an automated Google Colab T4 GPU workflow), and **AutoDock Vina**.

---

## Documentation Index

| Page | Scope |
| :--- | :--- |
| [[Mathematical Methodology\|Mathematical-Methodology]] | $\mathrm{pIC}_{50}$ curation, 2055-D ECFP4 + physicochemical representation, Bemis–Murcko scaffold splitting, hyperparameter search grids, Tanimoto AD & Champion/Challenger promotion criteria |
| [[Case Study: Pancreatic Lipase\|Case-Study-Pancreatic-Lipase]] | Empirical 3-model leaderboards on Porcine (`P00591`, $N=278$) and Human (`P16233`, $N=109$) Pancreatic Lipase, Random-vs-Scaffold selection reversal analysis & prospective inference on Orlistat, Ethyl cinnamate, and Cinnamaldehyde |
| [[Boltz-2 & Docking Benchmark\|Boltz-2-and-Docking-Benchmark]] | Four-way benchmarking framework, Boltz-2 thermodynamic conversions ($\mathrm{pIC}_{50} = 6 - y$, $\Delta G_{\text{est}}$) & Colab GPU execution protocol |
| [[Architecture & REST API\|Architecture-and-REST-API]] | Relational ER diagram, REST API specification, security controls & Docker / Nginx deployment |
| [[Persian Documentation (مستندات فارسی)\|Persian-Documentation]] | Complete scholarly documentation in Persian |
