# MolBench Scientific Wiki

Welcome to the technical and scientific reference for **MolBench** (`molbench-qsar`) — a multi-target **Quantitative Structure–Activity Relationship (QSAR)**, **continuous wet-lab learning**, and **Boltz-2 / AutoDock Vina benchmarking** platform deployed live at [https://medic.cinnamonroll.ir](https://medic.cinnamonroll.ir).

---

## Research Scope & Design Principles

1. **Zero Hardcoded Scientific Data:** Biological targets, historical bioactivity corpora (`ChEMBL`, `BindingDB`, `PubChem BioAssay`), researcher wet-lab measurements, `AutoDock` scores, and `Boltz-2` outputs are managed exclusively through the database and API.
2. **Leak-Free Structural Generalization:** Every training run evaluates **Random Forest**, **XGBoost**, and **LightGBM** under both **Bemis–Murcko Scaffold Split** and **Random Split**, with an explicit benchmark holdout guard preventing test compounds from leaking into training folds.
3. **Calibrated Real-Time Decision Support:** Every live prediction couples $\mathrm{pIC}_{50}$ / $\mathrm{IC}_{50}$ with **Tanimoto Applicability Domain** similarity ($T_{\max}$), **cross-model ensemble standard deviation** ($\sigma_{\mathrm{ens}}$), **Lipinski Rule of 5 / QED**, and native RDKit 2D SVG renderings.
4. **Closed-Loop Active Learning:** Newly recorded researcher measurements automatically trigger versioned **Champion/Challenger** retraining once the per-target threshold is met.
5. **CPU Server $\leftrightarrow$ Colab GPU Bridge:** Generates ready-to-run `Boltz-2` YAML + Colab `.ipynb` bundles and parses `affinity_*.json` outputs onto a unified four-way benchmark scale.

---

## Wiki Navigation

| Page | Contents |
| :--- | :--- |
| [[Mathematical Methodology\|Mathematical-Methodology]] | $\mathrm{pIC}_{50}$ curation, 2055-D ECFP4 + descriptor representation, Murcko scaffold split, hyperparameter tuning, Tanimoto AD & Champion/Challenger promotion rules |
| [[Boltz-2 & Docking Benchmark\|Boltz-2-and-Docking-Benchmark]] | Four-way experimental benchmark design, Boltz-2 $\log_{10}(\mathrm{IC}_{50,\mu\mathrm{M}}) \to \mathrm{pIC}_{50}$ / $\Delta G$ conversions & Google Colab T4 GPU workflow |
| [[Case Study: Pancreatic Lipase\|Case-Study-Pancreatic-Lipase]] | Empirical results on Human (`P16233`) & Porcine (`P00591`) Pancreatic Lipase and real-time inference on Orlistat vs. Cinnamaldehyde / Ethyl cinnamate |
| [[Architecture & REST API\|Architecture-and-REST-API]] | Entity-relationship diagram, full REST API reference, security hardening & Docker/Nginx deployment |
| [[Persian Documentation (مستندات فارسی)\|Persian-Documentation]] | Complete scholarly Persian documentation |
