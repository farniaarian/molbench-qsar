# Mathematical & Cheminformatics Methodology

This document details the quantitative formulations, molecular featurization, data splitting protocols, uncertainty quantification, and continuous-learning promotion rules implemented in `backend/app/services/chemistry.py`, `backend/app/services/ml_pipeline.py`, and `backend/app/services/boltz.py`.

---

## 1. Bioactivity Curation & Potency Transformation

### 1.1 Exact-Relation Filtering
Public bioactivity databases mix censored measurements (`>`, `<`, `>=`, `<=`) with exact dose–response estimates. Including censored records directly in least-squares regression biases predicted potency toward assay upper limits. Therefore, historical ingestion filters strictly for:

- `standard_type == "IC50"`
- `standard_units == "nM"` (or PubChem `Activity Value [uM]` scaled by $10^3$)
- `standard_relation == "="`
- Finite numeric value $\mathrm{IC}_{50,\mathrm{nM}} > 0$

### 1.2 Logarithmic Potency Scale ($\mathrm{pIC}_{50}$)
Because binding free energy $\Delta G^\circ$ scales linearly with $\ln K_i \approx \ln \mathrm{IC}_{50}$ (under Cheng–Prusoff conditions for competitive inhibition), modeling in logarithmic space stabilizes variance and aligns regression error with thermodynamic error:

$$
\mathrm{pIC}_{50} = -\log_{10}\!\left(\mathrm{IC}_{50,\mathrm{nM}} \times 10^{-9}\right) = 9 - \log_{10}\!\left(\mathrm{IC}_{50,\mathrm{nM}}\right)
$$

$$
\mathrm{IC}_{50,\mathrm{nM}} = 10^{9 - \mathrm{pIC}_{50}}, \qquad \mathrm{IC}_{50,\mu\mathrm{M}} = 10^{6 - \mathrm{pIC}_{50}}
$$

Potency classification tiers reported in the UI follow medicinal chemistry conventions:
- **High Potency:** $\mathrm{pIC}_{50} \ge 7.0$ ($\mathrm{IC}_{50} \le 100\;\mathrm{nM}$)
- **Moderate Potency:** $5.5 \le \mathrm{pIC}_{50} < 7.0$ ($100\;\mathrm{nM} < \mathrm{IC}_{50} \le 3.16\;\mu\mathrm{M}$)
- **Low Potency:** $\mathrm{pIC}_{50} < 5.5$ ($\mathrm{IC}_{50} > 3.16\;\mu\mathrm{M}$)

### 1.3 Canonicalization & Replicate Aggregation
Every input SMILES $s$ is parsed by RDKit and canonicalized to its isomeric canonical representation $\tilde{s} = \mathrm{Canon}(s)$. When multiple measurements share $\tilde{s}$ for the same biological target:

1. If verified researcher wet-lab measurements exist for $\tilde{s}$, those measurements take precedence over historical database replicates.
2. Replicate $\mathrm{pIC}_{50}$ values are aggregated using the **median** (corresponding to the robust geometric-median $\mathrm{IC}_{50}$), minimizing sensitivity to single-lab transcription outliers.

---

## 2. Molecular Feature Engineering

Each canonical molecule $\tilde{s}$ is represented by a 2055-dimensional vector:

$$
\mathbf{x}(\tilde{s}) = \begin{bmatrix} \mathbf{f}_{\mathrm{ECFP4}}(\tilde{s}) \\ \mathbf{d}(\tilde{s}) \end{bmatrix} \in \mathbb{R}^{2055}
$$

- **Morgan Circular Fingerprint ($\mathbf{f}_{\mathrm{ECFP4}} \in \{0,1\}^{2048}$):** Generated via RDKit's `GetMorganGenerator(radius=2, fpSize=2048)` (ECFP4 equivalent), encoding radial atom-environment hashes up to 2 bonds from each heavy atom.
- **Physicochemical Descriptor Vector ($\mathbf{d} \in \mathbb{R}^{7}$):**
  1. Molecular Weight ($\mathrm{MW}$, Da)
  2. Wildman–Crippen Partition Coefficient ($\mathrm{LogP}$)
  3. Hydrogen-Bond Donors ($\mathrm{HBD}$)
  4. Hydrogen-Bond Acceptors ($\mathrm{HBA}$)
  5. Topological Polar Surface Area ($\mathrm{TPSA}$, $\text{\AA}^2$)
  6. Rotatable Bond Count ($\mathrm{RotB}$)
  7. Quantitative Estimate of Drug-likeness ($\mathrm{QED} \in [0,1]$, Bickerton et al., *Nature Chemistry* 2012)

Additionally, **Lipinski's Rule of 5** flags violations of $\mathrm{MW} > 500$, $\mathrm{LogP} > 5$, $\mathrm{HBD} > 5$, and $\mathrm{HBA} > 10$ (passing when violations $\le 1$).

---

## 3. Data Partitioning & Anti-Leakage Controls

### 3.1 Bemis–Murcko Scaffold Split
Random splitting overestimates real-world QSAR performance because closely related structural analogs frequently appear in both training and test partitions. MolBench extracts each molecule's Bemis–Murcko core framework $M(\tilde{s})$ (preserving ring systems and inter-ring linkers while stripping side chains), groups molecules by $M(\tilde{s})$, sorts groups by descending cardinality, and greedily populates the $80\%$ training partition before placing remaining unseen scaffold families into the $20\%$ test partition.

### 3.2 Benchmark Holdout Guard
Compounds marked `is_benchmark_compound = true` are filtered out by canonical SMILES before training and hyperparameter tuning whenever `exclude_benchmark_from_training = true`. This ensures zero leakage when comparing QSAR predictions against external wet-lab or thesis measurements.

---

## 4. Multi-Family Regression & Hyperparameter Optimization

Three tree-ensemble regressors suited to high-dimensional sparse binary fingerprints concatenated with continuous descriptors are tuned via 3-fold `RandomizedSearchCV` optimizing negative RMSE strictly inside the Murcko training split:

| Estimator | Key Tuned Hyperparameters |
| :--- | :--- |
| **RandomForestRegressor** | `n_estimators` $\in \{150, 250, 400\}$, `max_depth` $\in \{\text{None}, 12, 20, 30\}$, `min_samples_split` $\in \{2, 5, 8\}$, `min_samples_leaf` $\in \{1, 2, 4\}$, `max_features` $\in \{\text{sqrt}, 0.3, 0.5\}$ |
| **XGBRegressor (`hist`)** | `n_estimators` $\in \{150, 250, 400\}$, `max_depth` $\in \{4, 6, 8\}$, `learning_rate` $\in \{0.03, 0.06, 0.1\}$, `subsample` $\in \{0.7, 0.85, 1.0\}$, `colsample_bytree` $\in \{0.4, 0.6, 0.8\}$, `reg_lambda` $\in \{1, 3, 10\}$ |
| **LGBMRegressor** | `n_estimators` $\in \{150, 250, 400\}$, `num_leaves` $\in \{15, 31, 63\}$, `learning_rate` $\in \{0.03, 0.06, 0.1\}$, `subsample` $\in \{0.75, 0.9, 1.0\}$, `colsample_bytree` $\in \{0.4, 0.6, 0.8\}$, `min_child_samples` $\in \{5, 10, 20\}$ |

Each tuned configuration is evaluated on both the **Murcko Scaffold test fold** and an independent **Random $80/20$ test fold** using:

$$
\mathrm{RMSE} = \sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i - \hat{y}_i)^2}, \qquad
\mathrm{MAE} = \frac{1}{n}\sum_{i=1}^{n}|y_i - \hat{y}_i|, \qquad
R^2 = 1 - \frac{\sum_{i=1}^{n}(y_i - \hat{y}_i)^2}{\sum_{i=1}^{n}(y_i - \bar{y})^2}
$$

The algorithm achieving the lowest **Murcko Scaffold RMSE** is selected as the primary predictor, and all three tuned estimators are refitted on $100\%$ of the eligible training molecules to form the persisted inference artifact.

---

## 5. Applicability Domain & Epistemic Uncertainty

For any query molecule $\mathbf{f}_q$ at inference time:

1. **Tanimoto Applicability Domain:**
   $$
   T_{\max}(\mathbf{f}_q) = \max_{i \in \{1,\dots,N_{\text{train}}\}} \frac{|\mathbf{f}_q \cap \mathbf{f}_i|}{|\mathbf{f}_q \cup \mathbf{f}_i|}
   $$
   - $T_{\max} \ge 0.55$: **High Confidence** (close structural analog present in training set)
   - $0.30 \le T_{\max} < 0.55$: **Moderate Confidence** (partial scaffold overlap)
   - $T_{\max} < 0.30$: **Extrapolation Warning** (novel chemical space; verify via docking / Boltz-2 / wet-lab assay)

2. **Cross-Family Ensemble Standard Deviation:**
   $$
   \sigma_{\mathrm{ens}}(s) = \sqrt{\frac{1}{3}\sum_{m \in \{\mathrm{RF}, \mathrm{XGB}, \mathrm{LGBM}\}} \left(\hat{y}_m(s) - \bar{\hat{y}}(s)\right)^2}
   $$

---

## 6. In-Silico $\mathrm{IC}_{50}$ Recovery, Multi-Modal Fusion & Hill Curve Simulation

When wet-lab enzyme assays fail (e.g., degraded or inactive enzyme batches, turbid/colored plant extracts interfering with spectrophotometric readouts) or during pre-assay screening, MolBench recovers missing $\mathrm{IC}_{50}$ estimates solely from molecular structure (`SMILES`) and any available in-silico scores (`AutoDock Vina` $\Delta G$, `Boltz-2` affinity):

### 6.1 Thermodynamic Docking Conversion ($\Delta G \to \mathrm{p}K_i$)
When an `AutoDock` / `AutoDock Vina` binding free energy $\Delta G$ ($\mathrm{kcal/mol}$) is provided, MolBench converts it to molar dissociation potency at standard temperature $T = 298.15\;\mathrm{K}$ ($R = 1.9872 \times 10^{-3}\;\mathrm{kcal\cdot mol^{-1}\cdot K^{-1}}$, $RT\ln 10 \approx 1.3643\;\mathrm{kcal/mol}$):

$$
\mathrm{p}K_i = -\frac{\Delta G}{RT \ln 10} \approx -\frac{\Delta G}{1.3643}
$$

Under Cheng–Prusoff competitive kinetics ($[S] \ll K_m$), $\mathrm{IC}_{50} \approx K_i$, allowing direct alignment on the $\mathrm{pIC}_{50}$ axis.

### 6.2 Applicability-Domain-Weighted Multi-Modal Consensus
Rather than assigning fixed heuristic weights, MolBench adapts the relative weight of `QSAR ML` to its Tanimoto Applicability Domain ($T_{\max}$):
- **High Confidence ($T_{\max} \ge 0.55$):** QSAR receives high prior weight (`0.70`) relative to docking (`0.35`).
- **Moderate Confidence ($0.30 \le T_{\max} < 0.55$):** Balanced fusion (`0.55` vs. `0.35`).
- **Extrapolation Warning ($T_{\max} < 0.30$):** Structural methods (`AutoDock` `0.50`, `Boltz-2` `0.65`) receive higher weight than extrapolating QSAR (`0.35`).

Weights are normalized to sum to $1.0$, and a **95% Prediction Interval** ($\hat{y} \pm 1.96\,\sigma_{\mathrm{cal}}$) combines internal Random Forest tree spread, cross-family ensemble SD, inter-modality disagreement, and a domain-scaled Murcko scaffold RMSE calibration floor.

### 6.3 Simulated Hill–Langmuir Dose–Response Curves
For each recovered compound, MolBench simulates the expected enzyme inhibition curve across concentrations $C \in [10^{-1}, 10^{7}]\;\mathrm{nM}$ (Hill slope $n_H = 1.0$) together with shaded 95% confidence envelopes:

$$
\%\,\mathrm{Inhibition}(C) = \frac{100}{1 + \left(\dfrac{\mathrm{IC}_{50}}{C}\right)^{n_H}}
$$

When a reference Gold Standard inhibitor is designated (e.g., Orlistat), the **Relative Potency Ratio** $\mathrm{IC}_{50,\text{candidate}} / \mathrm{IC}_{50,\text{reference}}$ is computed across the panel.

---

## 7. Continuous-Learning & Champion/Challenger Promotion

Every target maintains an `auto_retrain_threshold` $K$ (default $K = 5$). Whenever new training-eligible, non-benchmark wet-lab records added since the latest `ModelRun` reach $\ge K$, the server dispatches a background retraining job.

A newly trained Challenger model replaces the active Champion automatically when:
1. No active Champion exists yet, **or**
2. $\mathrm{RMSE}_{\text{scaffold}}^{\text{challenger}} \le \mathrm{RMSE}_{\text{scaffold}}^{\text{champion}}$, **or**
3. The Challenger incorporates strictly more verified lab records ($N_{\text{lab}}^{\text{challenger}} > N_{\text{lab}}^{\text{champion}}$) while remaining within a $+0.05\;\mathrm{pIC}_{50}$ RMSE tolerance.

All historical artifacts remain immutable on disk, enabling one-click manual promotion or rollback from the Model Registry UI.
