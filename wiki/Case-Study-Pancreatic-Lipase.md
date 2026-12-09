# Case Study: Pancreatic Triacylglycerol Lipase — Training, Tuning & Model Selection

## 1. Biological & Pharmaceutical Context

**Pancreatic triacylglycerol lipase** catalyzes the hydrolysis of dietary triglycerides in the gastrointestinal lumen. Inhibiting this enzyme suppresses lipid absorption and underlies the clinical efficacy of **Orlistat** (Xenical / Alli), the gold-standard anti-obesity reference compound. In natural-product drug discovery and pharmacy theses, cinnamon-derived phenylpropanoids—particularly **Cinnamaldehyde** and **Ethyl cinnamate**—are evaluated against Orlistat via *in-vitro* $\mathrm{IC}_{50}$ enzyme inhibition assays and **AutoDock** molecular docking.

---

## 2. How the Models Were Trained (Step-by-Step Pipeline)

All training runs on [https://medic.cinnamonroll.ir](https://medic.cinnamonroll.ir) executed the identical automated, zero-hardcoded-data server pipeline:

1. **Dynamic Target Registration & Sequence Retrieval:** Both human (`P16233` / `CHEMBL1812`, 465 aa) and porcine (`P00591` / `CHEMBL1687677`, 450 aa) orthologs were registered via the live API.
2. **Exact-Relation Bioactivity Curation:** Only exact-relation (`=`) positive $\mathrm{IC}_{50}$ measurements from **ChEMBL**, **BindingDB**, and **PubChem BioAssay** were ingested (`>` / `<` censored records excluded). Values were standardized to nanomolar and transformed to $\mathrm{pIC}_{50} = 9 - \log_{10}(\mathrm{IC}_{50,\mathrm{nM}})$.
3. **RDKit Canonicalization & Replicate Deduplication:** All SMILES strings were validated and canonicalized (`isomericSmiles=True`). Duplicate canonical structures were collapsed by **median $\mathrm{pIC}_{50}$**.
4. **2055-Dimensional Featurization:** Each molecule was encoded as `ECFP4` (2048-bit Morgan fingerprint, radius 2) concatenated with 7 continuous physicochemical descriptors (`MolWt`, `LogP`, `HBD`, `HBA`, `TPSA`, `RotatableBonds`, `QED`).
5. **Leak-Free Dual Partitioning & CV Hyperparameter Tuning:**
   - Primary evaluation used **80/20 Bemis–Murcko Scaffold Split** (grouping molecules by ring–linker core framework so no scaffold family spans train and test).
   - Inside the Murcko training partition, each of the three candidate families (**Random Forest**, **XGBoost**, **LightGBM**) underwent **3-fold `RandomizedSearchCV`** (`n_iter=12`, minimizing negative RMSE).
   - The resulting tuned hyperparameters were evaluated on both the held-out **Murcko Scaffold test set** and an independent **80/20 Random Split**.
6. **Champion Selection & Full-Corpus Refit:** The algorithm achieving the **lowest Murcko Scaffold RMSE** was promoted as the primary Champion predictor, and all three tuned estimators were refitted on $100\%$ of unique training molecules to provide both primary inference and cross-family ensemble uncertainty ($\sigma_{\mathrm{ens}}$), alongside stored training bit-vectors for real-time Tanimoto Applicability Domain scoring.

---

## 3. Full Empirical Leaderboards & Winning Hyperparameters

### 3.1 Porcine Pancreatic Lipase (`P00591` / `CHEMBL1687677`, Version `v1-20261209153102`)
- **Dataset:** 369 exact $\mathrm{IC}_{50}$ records (`BindingDB` 163 + `PubChem BioAssay` 206) $\to$ **278 unique canonical molecules**.

| Algorithm | Scaffold $R^2$ | Scaffold RMSE | Scaffold MAE | Random $R^2$ | Random RMSE | Random MAE | Tuned Hyperparameters |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| **`RandomForest` (Selected)** | **0.1922** | **0.6480** | **0.5099** | 0.8776 | 0.3406 | 0.2237 | `n_estimators=400`, `max_depth=12`, `max_features=0.5`, `min_samples_split=2`, `min_samples_leaf=1` |
| `XGBoost` | 0.1309 | 0.6722 | 0.5306 | **0.8910** | **0.3214** | **0.1647** | `n_estimators=400`, `max_depth=6`, `learning_rate=0.06`, `subsample=0.85`, `colsample_bytree=0.4`, `reg_lambda=10.0` |
| `LightGBM` | 0.1168 | 0.6776 | 0.5426 | 0.8685 | 0.3531 | 0.2087 | `n_estimators=150`, `num_leaves=15`, `learning_rate=0.06`, `subsample=0.75`, `colsample_bytree=0.4`, `min_child_samples=5` |

### 3.2 Human Pancreatic Lipase (`P16233` / `CHEMBL1812`) — Continuous-Learning Evolution (`v1` $\to$ `v2`)

#### Run `v1-20261209151350` (ChEMBL-Only Baseline: 73 records $\to$ 68 unique molecules)
| Algorithm | Scaffold $R^2$ | Scaffold RMSE | Scaffold MAE | Random $R^2$ | Random RMSE | Random MAE |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **`RandomForest` (Initial Champion)** | **-0.0631** | **0.7664** | **0.5179** | 0.3398 | 0.6847 | 0.4517 |
| `XGBoost` | -0.0888 | 0.7756 | 0.5344 | 0.3950 | 0.6554 | 0.4322 |
| `LightGBM` | -0.1885 | 0.8103 | 0.6061 | **0.4336** | **0.6342** | **0.4184** |

#### Run `v2-20261209153043` (Auto-Retrained after BindingDB + PubChem Ingestion: 229 records $\to$ 109 unique molecules)
- **Promotion Outcome:** Automatically promoted (`Improved Murcko scaffold RMSE: 0.7162 <= 0.7664`).

| Algorithm | Scaffold $R^2$ | Scaffold RMSE | Scaffold MAE | Random $R^2$ | Random RMSE | Random MAE | Tuned Hyperparameters |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| **`RandomForest` (Promoted Champion)** | **-0.8604** | **0.7162** | **0.5434** | 0.6039 | 0.3735 | 0.2618 | `n_estimators=400`, `max_depth=12`, `max_features=0.5`, `min_samples_split=2`, `min_samples_leaf=1` |
| `LightGBM` | -0.9444 | 0.7322 | 0.5853 | **0.7569** | **0.2926** | **0.1696** | `n_estimators=400`, `num_leaves=63`, `learning_rate=0.06`, `subsample=0.9`, `colsample_bytree=0.4`, `min_child_samples=10` |
| `XGBoost` | -1.0955 | 0.7601 | 0.5581 | 0.6738 | 0.3389 | 0.1825 | `n_estimators=250`, `max_depth=8`, `learning_rate=0.06`, `subsample=0.85`, `colsample_bytree=0.4`, `reg_lambda=3.0` |

---

## 4. Why `RandomForest` Won Despite Higher Boosting Scores on Random Split

Notice a striking, reproducible pattern across **all three training runs (`P16233 v1`, `P16233 v2`, and `P00591 v1`)**:

1. **Under Random Split**, `XGBoost` (`R² = 0.891` on PPL) and `LightGBM` (`R² = 0.757` on Human) always beat `RandomForest`.
2. **Under Bemis–Murcko Scaffold Split**, **`RandomForest` won every single run** (`0.6480` vs `0.6722/0.6776` on PPL; `0.7162` vs `0.7322/0.7601` on Human `v2`; `0.7664` vs `0.7756/0.8103` on Human `v1`).

### Mechanistic Explanation
- With $p = 2055$ sparse binary fingerprint features and $N \in [68, 278]$ molecules ($p \gg N$), gradient-boosted trees sequentially fit residuals on narrow combinations of substructural bits. When a random split places close analogs of the same chemical series in both train and test, boosting interpolates those series with exceptional precision (low Random MAE `0.165–0.170`).
- However, when evaluated on **genuinely unseen Murcko scaffolds** (such as screening novel plant-derived phenylpropanoids like Cinnamaldehyde or Ethyl cinnamate), sequential residual corrections overfit training-series quirks and degrade faster than variance-reduced bootstrap averaging (`RandomForest`, `n_estimators=400`, `max_depth=12`, `max_features=0.5`).
- Selecting the Champion strictly by **Murcko Scaffold RMSE** therefore prevents over-optimistic model selection and delivers better-calibrated predictions on novel scaffolds.

---

## 5. Real-Time QSAR Predictions on Thesis Reference Panel

### Porcine Pancreatic Lipase (`P00591`, $N = 278$, Recommended *in-vitro* Model)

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

The Applicability Domain detector behaves exactly as desired scientifically: on the smaller human dataset, novel cinnamon scaffolds trigger `Extrapolation Warning` ($T_{\max} \le 0.24$), alerting the researcher to validate predictions with **Boltz-2 co-folding**, **AutoDock Vina**, and wet-lab assays.
