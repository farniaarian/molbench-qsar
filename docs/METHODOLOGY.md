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

### 1.3 RDKit Standardization, Structural Alerts & Replicate Aggregation
Every input SMILES $s$ undergoes RDKit chemical standardization (`rdMolStandardize.Cleanup`, largest-fragment salt/solvent stripping via `LargestFragmentChooser`, and charge neutralization via `Uncharger`) before canonical isomeric SMILES $\tilde{s} = \mathrm{Canon}(s)$ and `InChIKey` generation. Each standardized molecule is also screened against RDKit **`PAINS` (A+B+C)** and **`Brenk`** structural alert catalogs to flag potential optical or reactive assay-interference liabilities (e.g., Michael acceptors or catechols in colorimetric assays). When multiple measurements share $\tilde{s}$ for the same biological target:

1. If verified researcher wet-lab measurements exist for $\tilde{s}$, those measurements take precedence over historical database replicates.
2. Replicate $\mathrm{pIC}_{50}$ values are aggregated using the **median** (corresponding to the robust geometric-median $\mathrm{IC}_{50}$), minimizing sensitivity to single-lab transcription outliers.

---

## 2. Hybrid Molecular Feature Engineering ($\mathbf{x} \in \mathbb{R}^{2227}$)

Each canonical molecule $\tilde{s}$ is represented by a 2227-dimensional hybrid descriptor vector:

$$
\mathbf{x}(\tilde{s}) = \begin{bmatrix} \mathbf{f}_{\mathrm{ECFP4}}(\tilde{s}) \\ \mathbf{f}_{\mathrm{MACCS}}(\tilde{s}) \\ \mathbf{d}(\tilde{s}) \end{bmatrix} \in \mathbb{R}^{2227}
$$

- **Morgan Circular Fingerprint ($\mathbf{f}_{\mathrm{ECFP4}} \in \{0,1\}^{2048}$):** Generated via RDKit's `GetMorganGenerator(radius=2, fpSize=2048)` (ECFP4 equivalent, Rogers & Hahn, 2010), encoding radial atom-environment hashes up to 2 bonds from each heavy atom.
- **MACCS Structural Keys ($\mathbf{f}_{\mathrm{MACCS}} \in \{0,1\}^{167}$):** Explicit medicinal-chemistry pharmacophore keys (Durant et al., 2002) capturing functional motifs such as $\beta$-lactones, conjugated carbonyls, aromatic esters, and heterocycles.
- **Physicochemical Descriptor Vector ($\mathbf{d} \in \mathbb{R}^{12}$):**
  1. Molecular Weight ($\mathrm{MW}$, Da)
  2. Wildman–Crippen Partition Coefficient ($\mathrm{LogP}$)
  3. Hydrogen-Bond Donors ($\mathrm{HBD}$)
  4. Hydrogen-Bond Acceptors ($\mathrm{HBA}$)
  5. Topological Polar Surface Area ($\mathrm{TPSA}$, $\text{\AA}^2$)
  6. Rotatable Bond Count ($\mathrm{RotB}$)
  7. Quantitative Estimate of Drug-likeness ($\mathrm{QED} \in [0,1]$, Bickerton et al., *Nature Chemistry* 2012)
  8. Fraction of $sp^3$ Hybridized Carbons ($\mathrm{FractionCSP3}$)
  9. Aromatic Ring Count
  10. Aliphatic Ring Count
  11. Heavy Atom Count
  12. Wildman–Crippen Molar Refractivity ($\mathrm{MolMR}$)

Additionally, **Lipinski's Rule of 5** flags violations of $\mathrm{MW} > 500$, $\mathrm{LogP} > 5$, $\mathrm{HBD} > 5$, and $\mathrm{HBA} > 10$ (passing when violations $\le 1$).

---

## 3. Data Partitioning & Anti-Leakage Controls

### 3.1 Bemis–Murcko Scaffold Split
Random splitting overestimates real-world QSAR performance because closely related structural analogs frequently appear in both training and test partitions. MolBench extracts each molecule's Bemis–Murcko core framework $M(\tilde{s})$ (preserving ring systems and inter-ring linkers while stripping side chains), groups molecules by $M(\tilde{s})$, sorts groups by descending cardinality, and greedily populates the $80\%$ training partition before placing remaining unseen scaffold families into the $20\%$ test partition.

### 3.2 Benchmark Holdout Guard
Compounds marked `is_benchmark_compound = true` are filtered out by canonical SMILES before training and hyperparameter tuning whenever `exclude_benchmark_from_training = true`. This ensures zero leakage when comparing QSAR predictions against external wet-lab or thesis measurements.

---

## 4. Seven-Family Regression Arena & Scaffold-Grouped CV Tuning

Seven diverse model families suited to sparse molecular fingerprints combined with continuous descriptors are tuned via `RandomizedSearchCV` using **`GroupKFold` grouped strictly by Bemis–Murcko scaffold** inside the training partition:

| Estimator | Architecture & Key Tuned Hyperparameters |
| :--- | :--- |
| **`ExtraTreesRegressor`** | Extremely Randomized Trees: `n_estimators` $\in \{250, 400, 600\}$, `max_depth` $\in \{\text{None}, 14, 24\}$, `min_samples_leaf` $\in \{1, 2, 3\}$, `max_features` $\in \{\text{sqrt}, 0.25, 0.45\}$ |
| **`RandomForestRegressor`** | Bootstrap Tree Ensemble: `n_estimators` $\in \{200, 350, 500\}$, `max_depth` $\in \{\text{None}, 12, 20, 30\}$, `min_samples_leaf` $\in \{1, 2, 4\}$, `max_features` $\in \{\text{sqrt}, 0.3, 0.5\}$ |
| **`XGBRegressor (hist)`** | Regularized Gradient Boosting: `n_estimators` $\in \{200, 350, 500\}$, `max_depth` $\in \{3, 5, 7\}$, `learning_rate` $\in \{0.02, 0.05, 0.08\}$, `colsample_bytree` $\in \{0.3, 0.5, 0.7\}$, `reg_lambda` $\in \{2, 5, 15\}$ |
| **`LGBMRegressor`** | Leaf-Wise Gradient Boosting: `n_estimators` $\in \{200, 350, 500\}$, `num_leaves` $\in \{15, 31, 63\}$, `learning_rate` $\in \{0.02, 0.05, 0.08\}$, `min_child_samples` $\in \{5, 10, 20\}$ |
| **`TanimotoSVR`** | Support Vector Regression with a convex positive-definite hybrid kernel $K(x, x') = \alpha\,K_{\text{Tanimoto}}(\mathbf{f}, \mathbf{f}') + (1 - \alpha)\,K_{\text{RBF}}(\tilde{\mathbf{d}}, \tilde{\mathbf{d}}')$, tuning $C$, $\varepsilon$, $\alpha$, and $\gamma$ |
| **`TanimotoGPR`** | Closed-form Bayesian Gaussian Process Regressor over the same hybrid Tanimoto–RBF kernel, tuning signal variance $\sigma_f^2$, observation noise $\sigma_n^2$, $\alpha$, and $\gamma$; yields posterior mean and predictive SD $\sigma_{\mathrm{GPR}}(x)$ |
| **`StackingEnsemble`** | Positive-constrained `Ridge(positive=True)` meta-learner tuned via Scaffold-Grouped CV over out-of-fold base predictions |

Each tuned configuration is evaluated on both the **Murcko Scaffold test fold** and an independent **Random $80/20$ test fold** using:

$$
\mathrm{RMSE} = \sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i - \hat{y}_i)^2}, \qquad
\mathrm{MAE} = \frac{1}{n}\sum_{i=1}^{n}|y_i - \hat{y}_i|, \qquad
R^2 = 1 - \frac{\sum_{i=1}^{n}(y_i - \hat{y}_i)^2}{\sum_{i=1}^{n}(y_i - \bar{y})^2}
$$

The algorithm achieving the lowest **Murcko Scaffold RMSE** is selected as the primary Champion predictor, and all tuned estimators are refitted on $100\%$ of eligible training molecules to form the immutable inference artifact.

---

## 5. Applicability Domain & Locally Adaptive Conformal 95% Intervals

For any query molecule $\mathbf{f}_q$ at inference time:

1. **Tanimoto Applicability Domain:**
   $$
   T_{\max}(\mathbf{f}_q) = \max_{i \in \{1,\dots,N_{\text{train}}\}} \frac{|\mathbf{f}_q \cap \mathbf{f}_i|}{|\mathbf{f}_q \cup \mathbf{f}_i|}
   $$
   - $T_{\max} \ge 0.55$: **High Confidence** (close structural analog present in training set)
   - $0.30 \le T_{\max} < 0.55$: **Moderate Confidence** (partial scaffold overlap)
   - $T_{\max} < 0.30$: **Extrapolation Warning** (novel chemical space; verify via docking / Boltz-2 / wet-lab assay)

2. **Scaffold-OOF Locally Adaptive Conformal Calibration:**
   Rather than relying on uncalibrated ensemble spread alone, MolBench computes **Scaffold-Grouped Out-of-Fold (OOF)** nonconformity scores normalized by out-of-fold Bayesian `TanimotoGPR` uncertainty $\sigma_{\mathrm{GPR}}^{\mathrm{oof}}(x_i)$ (Papadopoulos et al., 2011):

   $$
   s_i = \frac{|y_i - \hat{y}_i^{\mathrm{oof}}|}{\sigma_{\mathrm{GPR}}^{\mathrm{oof}}(x_i)}, \qquad
   q_{0.95} = \mathrm{Quantile}\!\left(\{s_i\},\, \frac{\lceil (n + 1)(1 - 0.05) \rceil}{n}\right)
   $$

   At inference time, $\mathrm{CI}_{95\%}(x) = \hat{y}(x) \pm q_{0.95}\,\sigma_{\mathrm{GPR}}(x)$ yields narrow intervals for well-represented chemotypes and automatically widened intervals for structurally distant scaffolds.

3. **Cross-Family Ensemble Standard Deviation:**
   $$
   \sigma_{\mathrm{ens}}(s) = \sqrt{\frac{1}{M}\sum_{m=1}^{M} \left(\hat{y}_m(s) - \bar{\hat{y}}(s)\right)^2}
   $$
   computed across all $M$ trained base families.

---

## 6. In-Silico $\mathrm{IC}_{50}$ Recovery, Configurable Assay Environment & Raw OD QC

When wet-lab enzyme assays fail (e.g., degraded or inactive enzyme preparations, spectrophotometric interference from natural-product extracts) or during pre-assay planning, MolBench combines multi-modal $\mathrm{IC}_{50}$ recovery with a target-specific **Configurable Enzymatic Assay Protocol** (`AssayProtocol`, implemented in `backend/app/services/assay_simulator.py`).

### 6.1 Temperature-Dependent Gibbs & Cheng–Prusoff Competitive Conversion
When an `AutoDock` / `AutoDock Vina` binding free energy $\Delta G$ ($\mathrm{kcal/mol}$) is provided, MolBench converts it to molar dissociation potency using the target assay's configured incubation temperature $T = T_{\mathrm{assay}}(^\circ\mathrm{C}) + 273.15\;\mathrm{K}$ (default $298.15\;\mathrm{K}$ when unspecified, $R = 1.9872 \times 10^{-3}\;\mathrm{kcal\cdot mol^{-1}\cdot K^{-1}}$):

$$
\mathrm{p}K_i = -\frac{\Delta G}{R T \ln 10}
$$

When the researcher specifies both substrate concentration $[S]$ and Michaelis–Menten constant $K_m$ in the target's `AssayProtocol`, MolBench applies the **Cheng–Prusoff equation** for competitive inhibition (Cheng & Prusoff, 1973):

$$
\mathrm{IC}_{50} = K_i \left(1 + \frac{[S]}{K_m}\right)
\quad \Longleftrightarrow \quad
\mathrm{pIC}_{50}^{\mathrm{dock}} = \mathrm{p}K_i - \log_{10}\!\left(1 + \frac{[S]}{K_m}\right)
$$

When $\ge 8$ paired docked + experimental $\mathrm{IC}_{50}$ measurements exist for the target, a pocket-specific regularized linear calibration ($\mathrm{pIC}_{50} = a\,\Delta G + b$) can supersede the ideal thermodynamic slope.

### 6.2 Applicability-Domain-Weighted Multi-Modal Consensus
Relative modality weights adapt to the query molecule's Tanimoto Applicability Domain ($T_{\max}$):
- **High Confidence ($T_{\max} \ge 0.55$):** QSAR receives high prior weight (`0.70`) relative to docking (`0.35`).
- **Moderate Confidence ($0.30 \le T_{\max} < 0.55$):** Balanced fusion (`0.55` vs. `0.35`).
- **Extrapolation Warning ($T_{\max} < 0.30$):** Structural methods (`AutoDock` `0.50`, `Boltz-2` `0.65`) receive higher weight than extrapolating QSAR (`0.35`).

Weights are normalized to sum to $1.0$, and conformal uncertainty propagates directly into molar $\mathrm{IC}_{50}$ 95% confidence bounds.

### 6.3 Simulated Hill–Langmuir Dose–Response & Virtual Spectrophotometer Plate Readout
For each recovered compound, MolBench simulates both the continuous inhibition curve (Hill slope $n_H = 1.0$) across $C \in [10^{-1}, 10^{7}]\;\mathrm{nM}$ and discrete **virtual spectrophotometer absorbance readouts** at the configured detection wavelength $\lambda$ (e.g., `405 nm` for *p*-nitrophenol released from *p*-nitrophenyl palmitate):

$$
\%\,\mathrm{Inhibition}(C) = \frac{100}{1 + \left(\dfrac{\mathrm{IC}_{50}}{C}\right)^{n_H}}, \qquad
A_{\lambda}(C) = A_{\mathrm{blank}} + (A_{\mathrm{control}} - A_{\mathrm{blank}})\!\left(1 - \frac{\%\,\mathrm{Inhibition}(C)}{100}\right)
$$

Conformal 95% bounds on $\mathrm{IC}_{50}$ propagate directly to expected optical density bounds $[A_{\lambda,\mathrm{low}}, A_{\lambda,\mathrm{high}}]$ at every concentration in the plate series, alongside a recommended 7-point fresh-enzyme serial dilution spanning $[0.03\times, 30\times]\,\hat{\mathrm{IC}}_{50}$. When a reference Gold Standard inhibitor is designated (e.g., Orlistat), the **Relative Potency Ratio** $\mathrm{IC}_{50,\text{candidate}} / \mathrm{IC}_{50,\text{reference}}$ is computed across the panel.

### 6.4 Dynamic $N \times M$ Microplate Kinetics Simulator & Multi-Well Raw OD QC ($Z'$-Factor)
In addition to single-curve recovery, `POST /api/targets/{target_id}/assay/simulate-plate` simulates a full interactive $N \times M$ spectrophotometer microplate (e.g., 6 or 8 inhibitor concentrations × 4 replicates or 4 kinetic time points = 32 sample absorbances) driven by the active QSAR model's reference $\mathrm{IC}_{50}$, real **Michaelis–Menten substrate saturation** ($[S]/(K_m + [S])$), **Cheng–Prusoff competitive/mixed/non-competitive inhibition scaling**, enzyme concentration/health scaling (`% active enzyme`), thermal activity scaling, and Beer–Lambert exponential product accumulation.

To objectively diagnose compromised wet-lab runs or fit real multi-well plates (e.g., 32 raw ODs across 8 concentrations × 4 replicates), `POST /api/targets/{target_id}/assay/analyze-raw` evaluates the uninhibited catalytic window and Zhang's **$Z'$-factor** (Zhang et al., 1999):

$$
\Delta A = \mu_{\mathrm{control}} - \mu_{\mathrm{blank}}, \qquad
\mathrm{S/B} = \frac{\mu_{\mathrm{control}}}{\max(\mu_{\mathrm{blank}}, 10^{-4})}, \qquad
Z' = 1 - \frac{3(\sigma_{\mathrm{control}} + \sigma_{\mathrm{blank}})}{|\mu_{\mathrm{control}} - \mu_{\mathrm{blank}}|}
$$

- **Degraded / Inactive Enzyme:** $\Delta A < 0.12\;\mathrm{AU}$, $\mathrm{S/B} < 1.8\times$, or $Z' < 0$ — nonlinear fitting is blocked and the run is flagged as unsuitable for reliable $\mathrm{IC}_{50}$ extraction.
- **Weak Signal:** $0.12 \le \Delta A < 0.25\;\mathrm{AU}$, $1.8 \le \mathrm{S/B} < 3.0\times$, or $0 \le Z' < 0.50$ — marginal assay quality warning.
- **Healthy ($Z' \ge 0.50$):** converts raw multi-replicate absorbances via $\%\,\mathrm{Inh}(C) = 100 \times (\mu_{\mathrm{control}} - A_{\lambda}(C)) / \Delta A$ and performs bounded nonlinear least-squares Hill fitting (`scipy.optimize.curve_fit`) in $\log_{10}(\mathrm{IC}_{50})$ space to report $\mathrm{IC}_{50}$ with Jacobian **95% CI**, $\mathrm{pIC}_{50}$, Hill slope $n_H$, and goodness-of-fit $R^2$ alongside active ML predictions.

---

## 7. Continuous-Learning & Champion/Challenger Promotion

Every target maintains an `auto_retrain_threshold` $K$ (default $K = 5$). Whenever new training-eligible, non-benchmark wet-lab records added since the latest `ModelRun` reach $\ge K$, the server dispatches a background retraining job.

A newly trained Challenger model replaces the active Champion automatically when:
1. No active Champion exists yet, **or**
2. $\mathrm{RMSE}_{\text{scaffold}}^{\text{challenger}} \le \mathrm{RMSE}_{\text{scaffold}}^{\text{champion}}$, **or**
3. The Challenger incorporates strictly more verified lab records ($N_{\text{lab}}^{\text{challenger}} > N_{\text{lab}}^{\text{champion}}$) while remaining within a $+0.05\;\mathrm{pIC}_{50}$ RMSE tolerance.

All historical artifacts remain immutable on disk, enabling one-click manual promotion or rollback from the Model Registry UI.
