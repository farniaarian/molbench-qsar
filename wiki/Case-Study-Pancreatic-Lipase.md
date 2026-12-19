# Case Study: Pancreatic Triacylglycerol Lipase — 7-Model Scaffold-CV Benchmark & Conformal $\mathrm{IC}_{50}$ Recovery

## 1. Biological Context & Ortholog Strategy

**Pancreatic triacylglycerol lipase** (EC `3.1.1.3`) hydrolyzes dietary triglycerides in the gastrointestinal lumen and is the clinical target of **Orlistat**. Natural cinnamon phenylpropanoids—**Cinnamaldehyde** and **Ethyl cinnamate**—are frequently benchmarked against Orlistat in *in-vitro* inhibition assays.

Because **Porcine Pancreatic Lipase (`P00591`, $N = 278$)** is the primary commercial *in-vitro* screening ortholog and shares high active-site conservation with **Human Pancreatic Lipase (`P16233`, $N = 109$)**, we trained and compared three curated targets on [https://medic.cinnamonroll.ir](https://medic.cinnamonroll.ir):
1. **Porcine PPL (`P00591` / `CHEMBL1687677`):** 369 records $\to$ 278 unique molecules (`BindingDB` + `PubChem BioAssay`).
2. **Human Lipase (`P16233` / `CHEMBL1812`):** 229 records $\to$ 109 unique molecules (`ChEMBL` + `BindingDB` + `PubChem BioAssay`).
3. **Pan-Mammalian Consensus (`P16233 + P00591`):** 598 combined records $\to$ **356 unique canonical molecules** with Human `P16233` FASTA sequence for `Boltz-2`.

---

## 2. Empirical 7-Model Leaderboards (`ECFP4 + MACCS + 12 Descriptors`, Scaffold-Grouped CV)

### 2.1 Porcine Pancreatic Lipase (`P00591`, $N = 278$, `v2-20261213033434`)
- **Conformal Calibration:** `q95 = 3.8656`, empirical OOF 95% coverage = **`96.04%`**, Scaffold-OOF $R^2 = 0.4749$, MAE $= 0.3175$.
- **Improvement over `v1` (ECFP4-only 3-model baseline):** Murcko Scaffold $R^2$ jumped from `0.1922` $\to$ **`0.4005`** ($+108\%$), and Scaffold RMSE dropped from `0.6480` $\to$ **`0.5582`** ($-13.9\%$).

| Algorithm | Murcko $R^2$ | Murcko RMSE | Murcko MAE | Random $R^2$ | Random RMSE | Random MAE |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **`ExtraTrees` (Champion)** | **0.4005** | **0.5582** | **0.4090** | **0.9275** | **0.2621** | **0.1210** |
| `TanimotoSVR` | 0.3747 | 0.5701 | 0.4247 | 0.8885 | 0.3251 | 0.1831 |
| `TanimotoGPR` | 0.3660 | 0.5741 | 0.4311 | 0.8908 | 0.3218 | 0.1979 |
| `RandomForest` | 0.2383 | 0.6293 | 0.4748 | 0.8772 | 0.3413 | 0.2166 |
| `XGBoost` | 0.2135 | 0.6394 | 0.4706 | 0.8986 | 0.3100 | 0.1516 |
| `StackingEnsemble` | 0.1156 | 0.6781 | 0.4943 | 0.8950 | 0.3156 | 0.2031 |
| `LightGBM` | 0.0876 | 0.6887 | 0.5174 | 0.8941 | 0.3169 | 0.1732 |

### 2.2 Pan-Mammalian Consensus (`P16233 + P00591`, $N = 356$, `v1-20261213032929`)
- **Conformal Calibration:** `q95 = 4.3946`, empirical OOF 95% coverage = **`95.79%`**, Scaffold-OOF $R^2 = 0.4542$, MAE $= 0.3477$.

| Algorithm | Murcko $R^2$ | Murcko RMSE | Murcko MAE | Random $R^2$ | Random RMSE | Random MAE |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **`ExtraTrees` (Champion)** | **0.3560** | **0.5965** | **0.4374** | 0.8651 | 0.3052 | **0.1738** |
| `XGBoost` | 0.2872 | 0.6276 | 0.4763 | 0.8631 | 0.3076 | 0.1768 |
| `RandomForest` | 0.2762 | 0.6324 | 0.4851 | 0.8243 | 0.3483 | 0.2398 |
| `LightGBM` | 0.2683 | 0.6358 | 0.4867 | **0.8668** | **0.3033** | 0.1799 |
| `TanimotoGPR` | 0.2655 | 0.6371 | 0.4754 | 0.8287 | 0.3440 | 0.2213 |
| `TanimotoSVR` | 0.2645 | 0.6375 | 0.4738 | 0.8110 | 0.3613 | 0.2244 |
| `StackingEnsemble` | 0.2102 | 0.6606 | 0.4937 | 0.7999 | 0.3718 | 0.2756 |

### 2.3 Human-Only Lipase (`P16233`, $N = 109$, `v3-20261213033144`)
- **Improvement over `v2` (3-model baseline):** Murcko Scaffold RMSE dropped **27.7%** from `0.7162` $\to$ **`0.5182`** and Murcko $R^2$ improved from `-0.8604` $\to$ **`+0.0263`** (`StackingEnsemble` beating every individual base model, followed closely by `TanimotoSVR` at `0.5481`).
- **Methodological Note:** Because $N = 109$ spans sparse chemical space (`OOF R² = -0.024`), heavy Ridge shrinkage in `StackingEnsemble` pulls extreme potency predictions toward the corpus mean. Consequently, the **356-molecule Pan-Mammalian Consensus (`ExtraTrees`, `OOF R² = 0.454`)** is recommended for prospective human lipase $\mathrm{IC}_{50}$ recovery.

---

## 3. Prospective In-Silico $\mathrm{IC}_{50}$ Recovery (No Wet-Lab $\mathrm{IC}_{50}$ Input)

### Pan-Mammalian Consensus (`N = 356`, `ExtraTrees` + Adaptive Conformal 95% CI)

| Compound | Recovered $\mathrm{pIC}_{50}$ | Recovered $\mathrm{IC}_{50}$ | Adaptive Conformal 95% CI | $\sigma_{\mathrm{GPR}}$ | Relative Potency | $T_{\max}$ | Domain Status |
| :--- | ---: | ---: | :--- | ---: | ---: | ---: | :--- |
| **Orlistat** | `7.343` | `45.3 nM` | `9.2 – 222.9 nM` | `0.157` | `1.0×` | `1.00` | High Confidence |
| **Ethyl cinnamate** | `3.856` | `139.3 µM` | `1.16 µM – 16.7 mM` | `0.473` | `3073×` | `0.48` | Moderate Confidence |
| **Cinnamaldehyde** | `3.631` | `233.8 µM` | `1.41 µM – 38.8 mM` | `0.505` | `5157×` | `0.43` | Moderate Confidence |

Notice how Bayesian `TanimotoGPR` $\sigma(x)$ adapts automatically to chemical distance: $\sigma_{\mathrm{GPR}} = 0.157$ for Orlistat (tight 95% CI) versus $\sigma_{\mathrm{GPR}} \in [0.473, 0.505]$ for distant cinnamon scaffolds (appropriately wider interval, signaling the value of adding `AutoDock Vina` $\Delta G$ or `Boltz-2` co-folding in Tab 1).

---

## 4. Virtual Spectrophotometer Simulation (`pNPP @ 405 nm`, `37 °C`, `pH 7.4`)

Configuring the target's `AssayProtocol` for colorimetric hydrolysis of *p*-nitrophenyl palmitate (`pNPP`, `500 µM`) to *p*-nitrophenol (`405 nm`, $A_{\mathrm{blank}} = 0.050\;\mathrm{AU}$, $A_{\mathrm{control}} = 0.850\;\mathrm{AU}$, `Orlistat` Gold Standard) produces predicted optical densities and recommended fresh-enzyme serial dilutions:

| Compound | `0.1 µM` OD (`% Inh`) | `10 µM` OD (`% Inh`) | `100 µM` OD (`% Inh`) | `500 µM` OD (`% Inh`) | Recommended 7-Point Dilution (`µM`) |
| :--- | ---: | ---: | ---: | ---: | :--- |
| **Orlistat** | `0.300` (`68.8%`) | `0.054` (`99.6%`) | `0.050` (`100%`) | `0.050` (`100%`) | `0.0014, 0.0045, 0.014, 0.045, 0.14, 0.45, 1.36` |
| **Ethyl cinnamate** | `0.849` (`0.1%`) | `0.796` (`6.7%`) | `0.516` (`41.8%`) | `0.224` (`78.2%`) | `4.18, 13.9, 41.8, 139, 418, 1393, 4180` |
| **Cinnamaldehyde** | `0.850` (`0.0%`) | `0.817` (`4.1%`) | `0.610` (`30.0%`) | `0.305` (`68.1%`) | `7.01, 23.4, 70.1, 234, 701, 2338, 7014` |
