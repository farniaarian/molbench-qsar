# Case Study: Pancreatic Triacylglycerol Lipase — 7-Model Scaffold-CV Benchmark & Conformal $\mathrm{IC}_{50}$ Recovery

## 1. Biological Context & Ortholog Strategy

**Pancreatic triacylglycerol lipase** (EC `3.1.1.3`) hydrolyzes dietary triglycerides in the gastrointestinal lumen and is the clinical target of **Orlistat**. Natural cinnamon phenylpropanoids—**Cinnamaldehyde** and **Ethyl cinnamate**—are frequently benchmarked against Orlistat in *in-vitro* inhibition assays.

Because **Porcine Pancreatic Lipase (`P00591`, $N = 323$)** is the primary commercial *in-vitro* screening ortholog and shares high active-site conservation with **Human Pancreatic Lipase (`P16233`, $N = 135$)**, we trained and compared three curated targets on [https://medic.cinnamonroll.ir](https://medic.cinnamonroll.ir):
1. **Porcine PPL (`P00591` / `CHEMBL1687677`):** 423 records $\to$ **323 unique molecules** (`ChEMBL`, `BindingDB`, `PubChem BioAssay` including colorimetric `pNP`/`pNPP`/`pNPB` panels, and molar literature references `PMID:29540986`).
2. **Human Lipase (`P16233` / `CHEMBL1812`):** 256 records $\to$ **135 unique molecules** (`ChEMBL`, `BindingDB`, `PubChem BioAssay`).
3. **Pan-Mammalian Consensus (`P16233 + P00591`):** 727 combined records $\to$ **403 unique canonical molecules** with Human `P16233` FASTA sequence for `Boltz-2`.

---

## 2. Empirical 7-Model Leaderboards (`ECFP4 + MACCS + 12 Descriptors`, Scaffold-Grouped CV)

### 2.1 Porcine Pancreatic Lipase (`P00591`, $N = 323$, `v3-20261219151851`)
- **Conformal Calibration:** `q95 = 3.42`, empirical OOF 95% coverage = **`95.7%`** on $n = 323$.
- **Progression across corpus & architecture generations:**
  - `v1` (3-model ECFP4 baseline, $N=278$): Murcko $R^2 = 0.1922$, $\mathrm{RMSE} = 0.6480$
  - `v2` (7-model `2227-D` hybrid, $N=278$): Murcko $R^2 = 0.4005$, $\mathrm{RMSE} = 0.5582$
  - **`v3` (7-model + `pNP`/`pNPP` & phenolic enrichment, $N=323$): Murcko $R^2 = 0.4848$, $\mathrm{RMSE} = 0.5332$, $\mathrm{MAE} = 0.3994$**

| Algorithm | Murcko $R^2$ | Murcko RMSE | Murcko MAE | Random $R^2$ | Random RMSE | Random MAE |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **`ExtraTrees` (Champion `v3`)** | **0.4848** | **0.5332** | **0.3994** | 0.7361 | 0.4819 | 0.3039 |
| `TanimotoSVR` | 0.4350 | 0.5584 | 0.4152 | 0.7823 | 0.4376 | **0.2792** |
| `LightGBM` | 0.4190 | 0.5663 | 0.4272 | 0.7265 | 0.4905 | 0.3022 |
| `StackingEnsemble` | 0.4015 | 0.5748 | 0.4278 | 0.6741 | 0.5355 | 0.3381 |
| `TanimotoGPR` | 0.4013 | 0.5748 | 0.4311 | **0.7991** | **0.4204** | 0.2998 |
| `RandomForest` | 0.3820 | 0.5840 | 0.4382 | 0.7273 | 0.4898 | 0.3530 |
| `XGBoost` | 0.3582 | 0.5951 | 0.4363 | 0.7419 | 0.4765 | 0.2953 |

### 2.2 Pan-Mammalian Consensus (`P16233 + P00591`, $N = 403$, `v2-20261219151956`)
- **Conformal Calibration:** `q95 = 3.65`, empirical OOF 95% coverage = **`95.5%`** on $n = 403$ (tightened from `q95 = 4.39` on `v1`).

| Algorithm | Murcko $R^2$ | Murcko RMSE | Murcko MAE | Random $R^2$ | Random RMSE | Random MAE |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **`LightGBM` (Champion `v2`)** | **0.2997** | **0.6360** | 0.4632 | 0.8114 | 0.4360 | 0.2465 |
| `ExtraTrees` | 0.2934 | 0.6389 | **0.4430** | **0.8293** | **0.4148** | 0.2391 |
| `StackingEnsemble` | 0.2435 | 0.6610 | 0.4759 | 0.7979 | 0.4513 | 0.2823 |
| `RandomForest` | 0.2417 | 0.6618 | 0.4935 | 0.8194 | 0.4266 | 0.2779 |
| `TanimotoGPR` | 0.2259 | 0.6687 | 0.4848 | 0.8189 | 0.4271 | 0.2681 |
| `XGBoost` | 0.2235 | 0.6697 | 0.4713 | 0.8160 | 0.4306 | **0.2275** |
| `TanimotoSVR` | 0.2092 | 0.6759 | 0.4789 | 0.7801 | 0.4708 | 0.2941 |

### 2.3 Human-Only Lipase (`P16233`, $N = 109\text{–}135$)
- `v3` (`StackingEnsemble`, $N = 109$) remains active Champion at Murcko $\mathrm{RMSE} = 0.5182$; `v4` (`TanimotoSVR`, $N = 135$) improved Murcko $R^2$ to `0.1129` (`Random R² = 0.3538`) at $\mathrm{RMSE} = 0.6096$ and is retained as a versioned Challenger in the Model Registry.

---

## 3. Prospective In-Silico $\mathrm{IC}_{50}$ Recovery (No Wet-Lab $\mathrm{IC}_{50}$ Input)

### Porcine PPL (`N = 323`, `ExtraTrees v3` + Adaptive Conformal 95% CI, $q_{0.95} = 3.42$)

| Compound | Recovered $\mathrm{pIC}_{50}$ | Recovered $\mathrm{IC}_{50}$ | Adaptive Conformal 95% CI | $\sigma_{\mathrm{GPR}}$ | Relative Potency | $T_{\max}$ | Domain Status |
| :--- | ---: | ---: | :--- | ---: | ---: | ---: | :--- |
| **Orlistat** | `7.325` | `47.3 nM` | `12.7 – 176.9 nM` | `0.167` | `1.0×` | `1.00` | High Confidence |
| **Cinnamaldehyde** | `3.817` | `152.3 µM` | `1.97 µM – 11.76 mM` | `0.552` | `3217×` | `0.43` | Moderate Confidence |
| **Ethyl cinnamate** | `3.808` | `155.7 µM` | `2.58 µM – 9.39 mM` | `0.521` | `3287×` | `0.49` | Moderate Confidence |

Notice how Bayesian `TanimotoGPR` $\sigma(x)$ adapts automatically to chemical distance: $\sigma_{\mathrm{GPR}} = 0.157$ for Orlistat (tight 95% CI) versus $\sigma_{\mathrm{GPR}} \in [0.473, 0.505]$ for distant cinnamon scaffolds (appropriately wider interval, signaling the value of adding `AutoDock Vina` $\Delta G$ or `Boltz-2` co-folding in Tab 1).

---

## 4. Virtual Spectrophotometer Simulation (`pNPP @ 405 nm`, `37 °C`, `pH 7.4`)

Configuring the target's `AssayProtocol` for colorimetric hydrolysis of *p*-nitrophenyl palmitate (`pNPP`, `500 µM`) to *p*-nitrophenol (`405 nm`, $A_{\mathrm{blank}} = 0.050\;\mathrm{AU}$, $A_{\mathrm{control}} = 0.850\;\mathrm{AU}$, `Orlistat` Gold Standard) produces predicted optical densities and recommended fresh-enzyme serial dilutions:

| Compound | `0.1 µM` OD (`% Inh`) | `10 µM` OD (`% Inh`) | `100 µM` OD (`% Inh`) | `500 µM` OD (`% Inh`) |
| :--- | ---: | ---: | ---: | ---: |
| **Orlistat** | `0.307` (`67.9%`) | `0.054` (`99.5%`) | `0.050` (`100%`) | `0.050` (`100%`) |
| **Cinnamaldehyde** | `0.850` (`0.1%`) | `0.801` (`6.2%`) | `0.533` (`39.6%`) | `0.237` (`76.7%`) |
| **Ethyl cinnamate** | `0.850` (`0.1%`) | `0.802` (`6.0%`) | `0.537` (`39.1%`) | `0.240` (`76.3%`) |
