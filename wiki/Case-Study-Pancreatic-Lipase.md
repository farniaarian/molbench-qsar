# Case Study: Pancreatic Triacylglycerol Lipase — QSAR Training, Tuning & Model Selection

## 1. Biological & Pharmacological Background

**Pancreatic triacylglycerol lipase** (EC `3.1.1.3`) hydrolyzes dietary triglycerides in the gastrointestinal tract and represents a validated therapeutic target for anti-obesity drug development. **Orlistat** (tetrahydrolipstatin) is the clinical gold-standard covalent inhibitor used as a reference control in enzyme inhibition assays. In natural-product medicinal chemistry, phenylpropanoids derived from *Cinnamomum* species—specifically **Cinnamaldehyde** and **Ethyl cinnamate**—are frequently investigated as alternative lipase inhibitors through *in-vitro* $\mathrm{IC}_{50}$ measurements and **AutoDock** molecular docking.

Because *in-vitro* screening campaigns predominantly employ **Porcine Pancreatic Lipase (PPL, *Sus scrofa*, UniProt `P00591`)** owing to commercial availability and high catalytic-triad homology with **Human Pancreatic Lipase (*Homo sapiens*, UniProt `P16233`)**, we evaluated both orthologous corpora side by side.

---

## 2. Training & Evaluation Protocol

All models on [https://medic.cinnamonroll.ir](https://medic.cinnamonroll.ir) were trained under an identical, reproducible cheminformatics protocol:

1. **Target Metadata & Sequence Retrieval:** Protein metadata and FASTA sequences were resolved via UniProtKB and ChEMBL (`P16233` / `CHEMBL1812`, 465 aa; `P00591` / `CHEMBL1687677`, 450 aa).
2. **Exact-Relation Bioactivity Curation:** Positive $\mathrm{IC}_{50}$ measurements with exact relation (`=`) were aggregated from **ChEMBL**, **BindingDB**, and **PubChem BioAssay** (excluding right/left-censored `>` and `<` records), normalized to nanomolar, and transformed via $\mathrm{pIC}_{50} = 9 - \log_{10}(\mathrm{IC}_{50,\mathrm{nM}})$.
3. **Chemical Standardization & Deduplication:** Structures were validated and converted to canonical isomeric SMILES using RDKit (`2024.9`). Duplicate canonical structures were collapsed by **median $\mathrm{pIC}_{50}$**.
4. **Molecular Representation ($d = 2055$):** Concatenation of 2048-bit Morgan circular fingerprints (`ECFP4`, radius 2) with 7 continuous descriptors (`MolWt`, `LogP`, `HBD`, `HBA`, `TPSA`, `RotatableBonds`, `QED`).
5. **Dual Partitioning & Cross-Validated Hyperparameter Optimization:**
   - Primary evaluation partitioned unique compounds $80/20$ by **Bemis–Murcko core scaffold** so that no ring–linker framework spanned train and test folds.
   - Inside the Murcko training partition, **Random Forest**, **XGBoost (`hist`)**, and **LightGBM** each underwent 3-fold `RandomizedSearchCV` (`n_iter=12`, minimizing RMSE).
   - Each tuned estimator was evaluated on both the held-out **Murcko Scaffold test set** and an independent **$80/20$ Random Split**.
6. **Champion Selection & Artifact Persistence:** The estimator with the lowest **Murcko Scaffold RMSE** was promoted as the active Champion. All three tuned estimators were refitted on $100\%$ of training molecules to provide both primary inference and cross-family epistemic standard deviation ($\sigma_{\mathrm{ens}}$), alongside training bit-vectors for real-time Tanimoto Applicability Domain ($T_{\max}$) computation.

---

## 3. Empirical Results & Hyperparameter Tables

### 3.1 Porcine Pancreatic Lipase (`P00591` / `CHEMBL1687677`, Run `v1-20261209153102`)
- **Corpus:** 369 exact $\mathrm{IC}_{50}$ measurements (`BindingDB`: 163; `PubChem BioAssay`: 206) $\to$ **278 unique canonical molecules**.

| Algorithm | Murcko $R^2$ | Murcko RMSE | Murcko MAE | Random $R^2$ | Random RMSE | Random MAE | Selected Tuned Hyperparameters |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| **`RandomForest` (Champion)** | **0.1922** | **0.6480** | **0.5099** | 0.8776 | 0.3406 | 0.2237 | `n_estimators=400`, `max_depth=12`, `max_features=0.5`, `min_samples_split=2`, `min_samples_leaf=1` |
| `XGBoost` | 0.1309 | 0.6722 | 0.5306 | **0.8910** | **0.3214** | **0.1647** | `n_estimators=400`, `max_depth=6`, `learning_rate=0.06`, `subsample=0.85`, `colsample_bytree=0.4`, `reg_lambda=10.0` |
| `LightGBM` | 0.1168 | 0.6776 | 0.5426 | 0.8685 | 0.3531 | 0.2087 | `n_estimators=150`, `num_leaves=15`, `learning_rate=0.06`, `subsample=0.75`, `colsample_bytree=0.4`, `min_child_samples=5` |

### 3.2 Human Pancreatic Lipase (`P16233` / `CHEMBL1812`) — Corpus Expansion (`v1` $\to$ `v2`)

#### Run `v1-20261209151350` (ChEMBL Baseline: 73 records $\to$ 68 unique molecules)
| Algorithm | Murcko $R^2$ | Murcko RMSE | Murcko MAE | Random $R^2$ | Random RMSE | Random MAE |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **`RandomForest` (Initial Champion)** | **-0.0631** | **0.7664** | **0.5179** | 0.3398 | 0.6847 | 0.4517 |
| `XGBoost` | -0.0888 | 0.7756 | 0.5344 | 0.3950 | 0.6554 | 0.4322 |
| `LightGBM` | -0.1885 | 0.8103 | 0.6061 | **0.4336** | **0.6342** | **0.4184** |

#### Run `v2-20261209153043` (Expanded ChEMBL + BindingDB + PubChem Corpus: 229 records $\to$ 109 unique molecules)
- **Champion/Challenger Decision:** Automatically promoted (`Murcko scaffold RMSE improved from 0.7664 to 0.7162`).

| Algorithm | Murcko $R^2$ | Murcko RMSE | Murcko MAE | Random $R^2$ | Random RMSE | Random MAE | Selected Tuned Hyperparameters |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| **`RandomForest` (Promoted Champion)** | **-0.8604** | **0.7162** | **0.5434** | 0.6039 | 0.3735 | 0.2618 | `n_estimators=400`, `max_depth=12`, `max_features=0.5`, `min_samples_split=2`, `min_samples_leaf=1` |
| `LightGBM` | -0.9444 | 0.7322 | 0.5853 | **0.7569** | **0.2926** | **0.1696** | `n_estimators=400`, `num_leaves=63`, `learning_rate=0.06`, `subsample=0.9`, `colsample_bytree=0.4`, `min_child_samples=10` |
| `XGBoost` | -1.0955 | 0.7601 | 0.5581 | 0.6738 | 0.3389 | 0.1825 | `n_estimators=250`, `max_depth=8`, `learning_rate=0.06`, `subsample=0.85`, `colsample_bytree=0.4`, `reg_lambda=3.0` |

---

## 4. Analysis of Model Selection: The Random-vs-Scaffold Reversal

Across all three independent runs (`P16233 v1`, `P16233 v2`, and `P00591 v1`), a reproducible selection reversal emerges:

1. **Random Split:** Gradient-boosted ensembles (`XGBoost` reaching $R^2 = 0.891$ on PPL; `LightGBM` reaching $R^2 = 0.757$ on Human) consistently outperform `RandomForest`.
2. **Bemis–Murcko Scaffold Split:** **`RandomForest` consistently achieves the lowest RMSE and MAE** (`0.6480` vs. `0.6722/0.6776` on PPL; `0.7162` vs. `0.7322/0.7601` on Human `v2`; `0.7664` vs. `0.7756/0.8103` on Human `v1`).

**Statistical Interpretation:** In the sparse high-dimensional regime ($p = 2055 \gg N \in [68, 278]$), sequential residual boosting constructs deep additive interactions across specific substructure bits that accurately interpolate within congeneric training series (yielding low Random Split MAE of `0.165–0.170`) but increase variance when confronted with unseen Murcko core scaffolds. Bootstrap aggregation with feature subsampling (`RandomForest`, `max_depth=12`, `max_features=0.5`) regularizes variance under structural shift. Consequently, selecting the Champion via **Murcko Scaffold RMSE** rather than Random Split $R^2$ directly improves prospective reliability on novel candidate scaffolds.

---

## 5. Prospective Inference on Reference Lipase Inhibitors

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

The **Applicability Domain** metric operates as a principled safeguard: while the 278-molecule porcine PPL corpus covers natural phenylpropanoid analogs with moderate similarity ($T_{\max} \in [0.43, 0.48]$), the smaller 109-molecule human corpus flags both cinnamon derivatives with `Extrapolation Warning` ($T_{\max} \le 0.24$), signaling that orthogonal 3D evaluation (**Boltz-2** co-folding and **AutoDock Vina**) and wet-lab validation are required.
