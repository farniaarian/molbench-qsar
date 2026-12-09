# Case Study: Pancreatic Triacylglycerol Lipase Inhibitor Benchmarking

## Biological Motivation

**Pancreatic triacylglycerol lipase** catalyzes dietary triglyceride hydrolysis in the gastrointestinal lumen. Pharmacological inhibition of this enzyme reduces lipid absorption and serves as the mechanism of action for **Orlistat**, the clinical gold-standard anti-obesity drug. In pharmaceutical sciences research, natural cinnamon-derived phenylpropanoids — notably **Cinnamaldehyde** and **Ethyl cinnamate** — are evaluated against Orlistat via *in-vitro* $\mathrm{IC}_{50}$ assays and **AutoDock** molecular docking.

---

## Live Server Dataset Curation (Zero Hardcoded Data)

Two orthologous lipase targets were registered dynamically on [medic.cinnamonroll.ir](https://medic.cinnamonroll.ir) and populated via official public APIs (`ChEMBL`, `BindingDB`, and `PubChem BioAssay`) filtering strictly for exact-relation (`=`) $\mathrm{IC}_{50}$ measurements:

| Target | UniProt / ChEMBL | Sources | Exact $\mathrm{IC}_{50}$ Records | Unique Molecules | Winning Algorithm | Random $R^2$ / RMSE | Murcko Scaffold $R^2$ / RMSE |
| :--- | :--- | :--- | ---: | ---: | :--- | ---: | ---: |
| **Porcine Pancreatic Lipase (PPL)** | `P00591` / `CHEMBL1687677` | BindingDB + PubChem BioAssay | 369 | 278 | `RandomForest` (`v1`) | `0.878` / `0.341` | `0.192` / `0.648` |
| **Human Pancreatic Lipase** | `P16233` / `CHEMBL1812` | ChEMBL + BindingDB + PubChem | 229 | 109 | `RandomForest` (`v2`) | `0.604` / `0.374` | `-0.860` / `0.716` |

### Key Scientific Observations

1. **Ortholog Corpus Density:** Most published *in-vitro* lipase inhibition assays employ **Porcine Pancreatic Lipase (PPL, `P00591`)** due to commercial enzyme availability and high active-site homology with human lipase (`P16233`). Consequently, PPL provides $2.55\times$ more unique training scaffolds ($278$ vs. $109$), yielding substantially stronger generalization ($R^2 = 0.878$, Murcko RMSE $= 0.648$).
2. **Closed-Loop Auto-Retraining Verification:** Adding `BindingDB` + `PubChem` records on top of the initial 68-molecule `ChEMBL1812` snapshot automatically triggered background retraining (`v1` $\to$ `v2`), reducing Murcko Scaffold RMSE from `0.7664` to `0.7162` and promoting `v2` automatically via the Champion/Challenger gate.

---

## Real-Time Inference on Thesis Reference Compounds

### Porcine Pancreatic Lipase (`P00591`, $N = 278$)

| Compound | Canonical SMILES | Predicted $\mathrm{pIC}_{50}$ | Predicted $\mathrm{IC}_{50}$ | Potency Tier | $T_{\max}$ | Domain Status |
| :--- | :--- | ---: | ---: | :--- | ---: | :--- |
| **Orlistat** | `CCCCCCCCCCC[C@@H](C[C@@H]1OC(=O)[C@H]1CCCCCC)OC(=O)[C@H](CC(C)C)NC=O` | `7.300` | `50.1 nM` | High | `1.00` | High Confidence |
| **Ethyl cinnamate** | `CCOC(=O)/C=C/c1ccccc1` | `4.006` | `98.5 µM` | Low | `0.48` | Moderate Confidence |
| **Cinnamaldehyde** | `O=C/C=C/c1ccccc1` | `3.855` | `139.6 µM` | Low | `0.43` | Moderate Confidence |

### Human Pancreatic Lipase (`P16233`, $N = 109$)

| Compound | Predicted $\mathrm{pIC}_{50}$ | Predicted $\mathrm{IC}_{50}$ | Potency Tier | $T_{\max}$ | Domain Status |
| :--- | ---: | ---: | :--- | ---: | :--- |
| **Orlistat** | `7.030` | `93.3 nM` | High | `1.00` | High Confidence |
| **Ethyl cinnamate** | `4.713` | `19.4 µM` | Low | `0.22` | Extrapolation Warning |
| **Cinnamaldehyde** | `4.654` | `22.2 µM` | Low | `0.24` | Extrapolation Warning |

Notice how the **Applicability Domain** filter protects the researcher from false confidence: on the smaller human dataset, cinnamon phenylpropanoids trigger an explicit `Extrapolation Warning` ($T_{\max} \le 0.24$), prompting validation via **Boltz-2 co-folding**, **AutoDock Vina**, and **wet-lab assays**.
