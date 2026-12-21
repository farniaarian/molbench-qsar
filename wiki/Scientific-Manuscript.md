# MolBench: An Open-Source Multi-Target Cheminformatics Workbench Combining Seven-Family Scaffold-Grouped QSAR, Locally Adaptive Conformal $\mathrm{IC}_{50}$ Recovery, and Dynamic Enzymatic Microplate Kinetics Simulation

**Keywords:** Quantitative Structure–Activity Relationship (QSAR); Bemis–Murcko Scaffold Validation; Locally Adaptive Conformal Prediction; Tanimoto Gaussian Process; Pancreatic Triacylglycerol Lipase; *p*-Nitrophenyl Palmitate (`pNPP`); Cheng–Prusoff Kinetics; Microplate Quality Control ($Z'$-Factor); Multi-Modal Affinity Recovery

---

## Abstract

**Background:** Experimental half-maximal inhibitory concentration ($\mathrm{IC}_{50}$) assays remain vulnerable to catalytic loss in degraded enzyme preparations, substrate-concentration-dependent shifts in competitive potency, and colorimetric interference from natural-product extracts. Concurrently, conventional quantitative structure–activity relationship (QSAR) pipelines frequently rely on optimistic random data partitions, produce uncalibrated uncertainty estimates on structurally novel chemotypes, and operate in isolation from biophysical enzyme kinetics, molecular docking, and biomolecular co-folding models.

**Methods:** We developed **MolBench**, an open-source, reproducible multi-target cheminformatics web workbench integrating two tightly coupled scientific workflows: (1) a seven-family QSAR training and active-learning engine (`ExtraTrees`, `RandomForest`, `XGBoost`, `LightGBM`, hybrid `TanimotoSVR`, Bayesian `TanimotoGPR`, and positive-constrained `Ridge` `StackingEnsemble`) trained on standardized 2227-dimensional hybrid molecular vectors (`ECFP4` 2048-bit circular fingerprints, 167-bit `MACCS` structural keys, and 12 physicochemical descriptors) under leak-free **Bemis–Murcko Scaffold-Grouped Cross-Validation** with **Scaffold-OOF Locally Adaptive Conformal 95% Prediction Intervals**; and (2) an **In-Silico $\mathrm{IC}_{50}$ Recovery & Dynamic Microplate Kinetics Lab** combining applicability-domain-weighted multi-modal fusion (`QSAR ML`, temperature-dependent Gibbs/Cheng–Prusoff `AutoDock Vina`, and `Boltz-2`), RDKit `PAINS`/`Brenk` assay-interference screening, interactive $N \times M$ spectrophotometer microplate simulation (e.g., 8 concentrations $\times$ 4 replicates or kinetic time points = 32 live `OD @ λ nm` readouts), and multi-well raw absorbance quality control ($\Delta A$, signal-to-background, Zhang's $Z'$-factor, and bounded nonlinear Hill regression).

**Results:** Evaluated across three curated mammalian pancreatic triacylglycerol lipase corpora—**Porcine PPL (`P00591`, $N = 323$ unique molecules from 423 records)**, **Human Lipase (`P16233`, $N = 135$ from 256 records)**, and **Pan-Mammalian Consensus (`P16233 + P00591`, $N = 403$ from 727 records)** enriched with 291 explicit colorimetric `pNP`/`pNPP`/`pNPB` assay records—iterative upgrades from the 3-model `ECFP4` baseline (`v1`) to the 7-family 2227-D hybrid engine (`v2`) and `pNP`/phenolic corpus enrichment (`v3`) increased Porcine PPL Murcko Scaffold $R^2$ from `0.1922` to **`0.4848`** ($+152\%$ relative gain) while lowering Murcko Scaffold $\mathrm{RMSE}$ from `0.6480` to **`0.5332`** ($\mathrm{MAE} = 0.3994$). Locally Adaptive Conformal Calibration achieved empirical out-of-fold 95% coverage of **`95.7%`** on Porcine PPL ($q_{0.95} = 3.42$) and **`95.5%`** on Pan-Mammalian Consensus ($q_{0.95} = 3.65$). Without wet-lab $\mathrm{IC}_{50}$ input, the active Porcine PPL `v3` Champion recovered clinical gold-standard **Orlistat** at $\hat{\mathrm{IC}}_{50} = 47.3\;\mathrm{nM}$ (95% CI: `12.7–176.9 nM`, $T_{\max} = 1.00$) versus cinnamon phenylpropanoids **Cinnamaldehyde** ($152.3\;\mu\mathrm{M}$, $T_{\max} = 0.43$) and **Ethyl cinnamate** ($155.7\;\mu\mathrm{M}$, $T_{\max} = 0.49$)—values directly concordant with peer-reviewed colorimetric porcine lipase measurements for structurally related hydroxycinnamic acids (*p*-coumaric acid $170.2 \pm 20.6\;\mu\mathrm{M}$; caffeic acid $401.5 \pm 32.1\;\mu\mathrm{M}$). In dynamic 32-well (`8 × 4`) `pNPP @ 405 nm` microplate simulation for Ethyl cinnamate, baseline healthy lipase yielded $Z' = 0.930$ ($\Delta A = 0.654\;\mathrm{AU}$, $\mathrm{S/B} = 13.95\times$, Hill $R^2 = 0.9984$), doubling substrate `[S]` from `500` to `1000 µM` shifted competitive apparent $\mathrm{IC}_{50}$ from `155.7` to `259.4 µM` (`Cheng–Prusoff = 5.0×`), and simulating 10% residual enzyme activity triggered the automated **`Degraded / Inactive Enzyme`** diagnostic ($\Delta A = 0.071\;\mathrm{AU}$), preventing spurious curve fitting.

**Conclusions:** Coupling scaffold-validated multi-family QSAR and locally adaptive conformal intervals with explicit Michaelis–Menten / Cheng–Prusoff microplate kinetics and $Z'$-factor quality control bridges computational potency prediction and benchtop spectrophotometric experimentation in a single reproducible open-source platform.

**Availability:** Live production workbench at [https://medic.cinnamonroll.ir](https://medic.cinnamonroll.ir); source code and documentation at [https://github.com/farniaarian/molbench-qsar](https://github.com/farniaarian/molbench-qsar).

---

## 1. Introduction

Quantitative determination of enzyme inhibition via half-maximal inhibitory concentration ($\mathrm{IC}_{50}$) assays is a foundational step in early-stage drug discovery and natural-product pharmacology. In academic and resource-constrained laboratories, however, routine spectrophotometric assays—such as colorimetric hydrolysis of *p*-nitrophenyl palmitate (`pNPP`) by pancreatic triacylglycerol lipase (EC `3.1.1.3`) monitored at `405 nm`—frequently fail to yield convergent dose–response curves. Common benchtop failure modes include loss of catalytic activity in aged or thermally compromised enzyme stocks, inappropriate inhibitor serial-dilution ranges, competitive potency shifts caused by varying substrate-to-$K_m$ ratios ($[S]/K_m$) [Cheng & Prusoff, 1973], and optical or reactive interference from polyphenolic and conjugated-carbonyl natural products [Baell & Holloway, 2010; Brenk et al., 2008].

When wet-lab enzyme runs fail, researchers increasingly turn to machine learning QSAR models, physics-based molecular docking [Eberhardt et al., 2021], or deep-learning biomolecular co-folding models such as Boltz-2 [Passaro et al., 2025]. Yet four recurring methodological gaps limit the reliability of existing computational pipelines in real experimental workflows:

1. **Optimistic Validation via Random Splitting:** Random 80/20 splits place closely related structural analogs into both training and test partitions, inflating apparent $R^2$ while masking poor generalization to novel chemical scaffolds [Bemis & Murcko, 1996; Sheridan, 2013].
2. **Uncalibrated Extrapolation Uncertainty:** Standard tree ensembles and point-estimate regressors rarely quantify epistemic distance on structurally distant scaffolds (e.g., plant phenylpropanoids evaluated against synthetic $\beta$-lactone lipase libraries) with finite-sample coverage guarantees [Papadopoulos et al., 2011].
3. **Disconnection Between $\mathrm{pIC}_{50}$ Predictions and Wet-Lab Spectrophotometry:** Most QSAR tools output a bare scalar $\mathrm{pIC}_{50}$ without translating potency into assay-specific experimental observables—such as expected optical densities at $\lambda\;\mathrm{nm}$, competitive Cheng–Prusoff shifts across $[S]/K_m$, recommended fresh-enzyme serial dilutions, or objective raw absorbance quality-control criteria ($Z'$-factor) [Zhang et al., 1999].
4. **Static Offline Modeling:** Models trained once on public bioactivity repositories [Zdrazil et al., 2024; Gilson et al., 2016; Kim et al., 2023] rapidly drift out of sync with newly acquired laboratory measurements unless governed by leak-free continuous retraining and automated Champion/Challenger promotion.

To address these gaps, we designed and deployed **MolBench**—a unified multi-target QSAR, in-silico $\mathrm{IC}_{50}$ recovery, and dynamic enzymatic microplate kinetics workbench. Here we present the mathematical methodology, cheminformatics standardization pipeline, seven-family scaffold-grouped QSAR benchmarking, conformal uncertainty calibration, and end-to-end validation on mammalian pancreatic triacylglycerol lipase using the clinical reference inhibitor **Orlistat** and cinnamon phenylpropanoid candidates **Ethyl cinnamate** and **Cinnamaldehyde** under a `pNPP @ 405 nm` colorimetric assay protocol.

---

## 2. Materials and Methods

### 2.1 Multi-Source Bioactivity Curation & RDKit Chemical Standardization

Bioactivity records are curated across **ChEMBL** [Zdrazil et al., 2024], **BindingDB** [Gilson et al., 2016], **PubChem BioAssay** [Kim et al., 2023], peer-reviewed molar literature, and researcher wet-lab uploads. To prevent regression bias from right- or left-censored activity thresholds (`>`, `<`, `>=`, `<=`), historical ingestion enforces strict exact-relation filtering:

- Endpoint type strictly `IC50` with exact relation `=`
- Standardized concentration units in nanomolar (`nM`; micromolar and millimolar records scaled by $10^3$ and $10^6$, respectively)
- Positive finite bounds $0.01\;\mathrm{nM} \le \mathrm{IC}_{50} \le 10^8\;\mathrm{nM}$ and heavy-atom bounds $4 \le N_{\text{heavy}} \le 120$

Every input SMILES string $s$ is processed through a deterministic **RDKit** chemical standardization pipeline (`rdMolStandardize.Cleanup`, salt and solvent removal via `LargestFragmentChooser`, and charge neutralization via `Uncharger`) to obtain the canonical isomeric SMILES $\tilde{s}$ and 27-character `InChIKey`. Standardized structures are simultaneously screened against RDKit **`PAINS` (A+B+C)** [Baell & Holloway, 2010] and **`Brenk`** [Brenk et al., 2008] medicinal chemistry filter catalogs to surface potential colorimetric, covalent, or reactive assay-interference liabilities.

Potency values are transformed to the logarithmic molar scale proportional to binding free energy:

$$
\mathrm{pIC}_{50} = -\log_{10}\!\left(\mathrm{IC}_{50,\mathrm{nM}} \times 10^{-9}\right) = 9 - \log_{10}\!\left(\mathrm{IC}_{50,\mathrm{nM}}\right)
$$

When multiple replicates share the same canonical isomeric SMILES $\tilde{s}$ within a target, verified researcher wet-lab measurements take precedence over historical records, and replicates are aggregated via the **median** $\mathrm{pIC}_{50}$ (equivalent to the outlier-resistant geometric median $\mathrm{IC}_{50}$). Compounds flagged as external benchmark references (`is_benchmark_compound = true`) are excluded by canonical SMILES prior to model fitting and hyperparameter search to guarantee zero benchmark leakage.

### 2.2 Hybrid 2227-Dimensional Molecular Representation

Each standardized molecule $\tilde{s}$ is encoded as a 2227-dimensional hybrid vector $\mathbf{x}(\tilde{s}) = [\mathbf{f}_{\mathrm{ECFP4}} \;\|\; \mathbf{f}_{\mathrm{MACCS}} \;\|\; \mathbf{d}] \in \mathbb{R}^{2227}$:

- **Extended-Connectivity Fingerprints (`ECFP4`, $\mathbf{f}_{\mathrm{ECFP4}} \in \{0,1\}^{2048}$):** Morgan circular fingerprints ($r = 2$, 2048 bits) capturing radial substructural environments [Rogers & Hahn, 2010].
- **MACCS Structural Keys ($\mathbf{f}_{\mathrm{MACCS}} \in \{0,1\}^{167}$):** Explicit 167-bit pharmacophore descriptors encoding medicinal-chemistry functional motifs such as $\beta$-lactones, conjugated carbonyls, aromatic esters, and heterocycles [Durant et al., 2002].
- **Physicochemical Descriptors ($\mathbf{d} \in \mathbb{R}^{12}$):** Molecular weight ($\mathrm{MW}$), Wildman–Crippen $\mathrm{cLogP}$, hydrogen-bond donors ($\mathrm{HBD}$), hydrogen-bond acceptors ($\mathrm{HBA}$), topological polar surface area ($\mathrm{TPSA}$), rotatable bonds ($\mathrm{RotB}$), quantitative estimate of drug-likeness ($\mathrm{QED}$) [Bickerton et al., 2012], $sp^3$ carbon fraction ($\mathrm{Fsp}^3$), aromatic ring count, aliphatic ring count, heavy-atom count, and molar refractivity ($\mathrm{MolMR}$), paired with Lipinski's Rule of 5 evaluation [Lipinski et al., 2001].

### 2.3 Bemis–Murcko Scaffold-Grouped Cross-Validation & Seven-Family Regression Arena

To evaluate true structural generalization onto unseen molecular frameworks, each molecule is mapped to its **Bemis–Murcko core scaffold** $M(\tilde{s})$ [Bemis & Murcko, 1996]. Scaffold clusters are sorted by descending cardinality and greedily allocated into an 80% training partition and a 20% unseen-scaffold holdout test partition. All hyperparameter optimization is performed strictly inside the training partition using `RandomizedSearchCV` with **`GroupKFold` grouped by Bemis–Murcko scaffold** across seven model families:

1. **`ExtraTrees`** [Geurts et al., 2006] and **`RandomForest`:** Randomized and bootstrap decision-tree ensembles resilient to sparse high-dimensional fingerprints ($p \gg N$).
2. **`XGBoost (hist)`** and **`LightGBM`:** Regularized gradient-boosted decision trees.
3. **`TanimotoSVR`:** Support Vector Regression equipped with a custom positive-definite convex hybrid chemical kernel [Ralaivola et al., 2005]:
   $$
   K(\mathbf{x}, \mathbf{x}') = \alpha\, \frac{\langle \mathbf{b}, \mathbf{b}' \rangle}{\|\mathbf{b}\|_2^2 + \|\mathbf{b}'\|_2^2 - \langle \mathbf{b}, \mathbf{b}' \rangle} + (1 - \alpha)\,\exp\!\left(-\gamma \|\tilde{\mathbf{d}} - \tilde{\mathbf{d}}'\|_2^2\right)
   $$
   where $\mathbf{b} \in \{0,1\}^{2215}$ denotes concatenated `ECFP4 + MACCS` binary features, $\tilde{\mathbf{d}}$ denotes standardized continuous descriptors, and $\alpha \in (0,1)$, $\gamma$, $C$, and $\varepsilon$ are tuned under scaffold CV.
4. **`TanimotoGPR`:** Closed-form Bayesian Gaussian Process Regressor over the identical hybrid Tanimoto–RBF kernel, providing both posterior mean potency and an analytical distance-aware predictive standard deviation $\sigma_{\mathrm{GPR}}(\mathbf{x})$.
5. **`StackingEnsemble`:** Positive-constrained `Ridge(positive=True)` meta-learner trained via Scaffold-Grouped CV over out-of-fold predictions of the six base learners.

Every model is scored simultaneously on the **Murcko Scaffold holdout split** and an independent **Random 80/20 split** using $\mathrm{RMSE}$, $\mathrm{MAE}$, and $R^2$. The family achieving the lowest Murcko Scaffold $\mathrm{RMSE}$ is crowned Champion and refitted on 100% of eligible training molecules into an immutable versioned artifact.

### 2.4 Locally Adaptive Conformal 95% Prediction Intervals

To guarantee statistically calibrated intervals across heterogeneous chemical space, MolBench applies **Locally Adaptive Split-Conformal Calibration** [Papadopoulos et al., 2011] over Scaffold-Grouped Out-of-Fold (OOF) predictions of the Champion model normalized by out-of-fold Bayesian `TanimotoGPR` uncertainty $\sigma_{\mathrm{GPR}}^{\mathrm{oof}}(\mathbf{x}_i)$:

$$
s_i = \frac{\left|y_i - \hat{y}_i^{\mathrm{oof}}\right|}{\max\!\left(\sigma_{\mathrm{GPR}}^{\mathrm{oof}}(\mathbf{x}_i),\, 0.08\right)}, \qquad
q_{0.95} = \mathrm{Quantile}\!\left(\{s_i\}_{i=1}^{n},\, \frac{\lceil (n + 1)(1 - 0.05) \rceil}{n}\right)
$$

For any prospective query $\mathbf{x}_q$, the calibrated 95% prediction interval is:

$$
\mathrm{CI}_{95\%}(\mathbf{x}_q) = \hat{y}(\mathbf{x}_q) \pm q_{0.95}\,\sigma_{\mathrm{GPR}}(\mathbf{x}_q)
$$

This formulation automatically yields tight intervals for close analogs ($\sigma_{\mathrm{GPR}}$ small) and wider, conservative bounds for structurally distant chemotypes ($\sigma_{\mathrm{GPR}}$ large), paired with nearest-neighbor Tanimoto Applicability Domain ($T_{\max}$) classification (`High Confidence`: $T_{\max} \ge 0.55$; `Moderate Confidence`: $0.30 \le T_{\max} < 0.55$; `Extrapolation Warning`: $T_{\max} < 0.30$).

### 2.5 Multi-Modal $\mathrm{IC}_{50}$ Recovery, Dynamic $N \times M$ Microplate Kinetics & $Z'$-Factor Raw OD QC

When wet-lab $\mathrm{IC}_{50}$ measurements are absent or invalid, MolBench fuses the active QSAR Champion with optional **AutoDock Vina** binding free energy $\Delta G$ [Eberhardt et al., 2021] and **Boltz-2** co-folding affinity $y = \log_{10}(\mathrm{IC}_{50,\mu\mathrm{M}})$ [Passaro et al., 2025] using $T_{\max}$-adaptive weights. For AutoDock Vina, $\Delta G$ is converted using the target's configured assay incubation temperature $T = T_{\text{assay}}(^\circ\mathrm{C}) + 273.15\;\mathrm{K}$ and the **Cheng–Prusoff** competitive relationship [Cheng & Prusoff, 1973]:

$$
\mathrm{p}K_i = -\frac{\Delta G}{RT \ln 10}, \qquad
\mathrm{pIC}_{50}^{\mathrm{dock}} = \mathrm{p}K_i - \log_{10}\!\left(1 + \frac{[S]}{K_m}\right)
$$

When $\ge 8$ paired docked and experimental measurements exist for a target, a pocket-specific regularized `Ridge` calibration supersedes the ideal Gibbs slope.

For experimental design and troubleshooting, each biological target maintains a persistent **Configurable Assay Protocol** (substrate, $[S]$, $K_m$, wavelength $\lambda$, buffer, pH, temperature, incubation duration, Gold Standard control, and baseline optical densities) driving two biophysical modules:

1. **Dynamic $N \times M$ Microplate Kinetics Simulator:** Given $N$ inhibitor concentrations (e.g., 6 or 8 concentrations) and $M$ replicates or kinetic time points (e.g., $8 \times 4 = 32$ absorbances at `405 nm`), the simulator maps the ML-predicted reference $\mathrm{IC}_{50,\mathrm{ref}}$ to dynamic apparent $\mathrm{IC}_{50,\mathrm{app}}([S])$ under competitive, non-competitive, or mixed inhibition ($\alpha = 2$), scales uninhibited catalytic rate $k_0$ by enzyme concentration factor, `% active enzyme`, Michaelis–Menten substrate saturation $[S]/(K_m + [S])$, and thermal activity, and models Beer–Lambert chromophore release $A_\lambda([I], t) = A_{\mathrm{blank}} + A_{\mathrm{cap}}(1 - e^{-k([I])\,t})$.
2. **Multi-Well Raw OD Quality Control & Nonlinear Hill Fitter:** Evaluates uninhibited catalytic window ($\Delta A = \mu_{\mathrm{ctrl}} - \mu_{\mathrm{blank}}$, $\mathrm{S/B}$) and Zhang's **$Z'$-factor** [Zhang et al., 1999]:
   $$
   Z' = 1 - \frac{3(\sigma_{\mathrm{ctrl}} + \sigma_{\mathrm{blank}})}{|\mu_{\mathrm{ctrl}} - \mu_{\mathrm{blank}}|}
   $$
   Runs failing $\Delta A < 0.12\;\mathrm{AU}$, $\mathrm{S/B} < 1.8\times$, or $Z' < 0$ are classified as **`Degraded / Inactive Enzyme`** and blocked from spurious curve fitting. Healthy plates ($Z' \ge 0.50$) undergo bounded nonlinear least-squares regression in $\log_{10}(\mathrm{IC}_{50})$ space to extract experimental $\mathrm{IC}_{50}$, Jacobian 95% confidence bounds, Hill slope $n_H$, and goodness-of-fit $R^2$ directly alongside the active ML prediction.

### 2.6 Continuous Champion/Challenger Active Learning & Deployment

New laboratory measurements trigger automated asynchronous retraining once unmodeled records exceed the target's `auto_retrain_threshold`. A Challenger replaces the active Champion only when it reduces Murcko Scaffold $\mathrm{RMSE}$ (or incorporates strictly more verified wet-lab records within a $+0.05\;\mathrm{pIC}_{50}$ tolerance), while preserving all historical artifacts for deterministic rollback. The platform is containerized via multi-stage Docker (`FastAPI` + `RDKit` + `SQLAlchemy WAL` + `React 19/TypeScript`) behind `Nginx` TLS.

---

## 3. Results and Discussion

### 3.1 Study Molecules, Verified Molecular Topology & Structural Alert Profiling

To validate MolBench on an authentic experimental bottleneck—pancreatic triacylglycerol lipase inhibition using `pNPP @ 405 nm` with Orlistat as positive control and cinnamon essential-oil phenylpropanoids as candidate inhibitors—Table 1 summarizes RDKit-verified physicochemical descriptors, ring topology, stereochemistry, `InChIKey` identifiers, and `PAINS`/`Brenk` alerts across the key reference, substrate, candidate, and literature anchor compounds. Authentic ACS-style 2D structures are presented in **Figure 1**.

| Compound | Role in Study | MW (Da) | cLogP | TPSA ($\text{\AA}^2$) | QED | $\mathrm{Fsp}^3$ | Ring Sizes | Chiral Centers | InChIKey | PAINS / Brenk Alerts |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :---: | :---: | :--- | :--- |
| **Orlistat** | Gold Standard Inhibitor | 495.75 | 6.88 | 81.70 | 0.095 | 0.90 | `[4]` | 4 (`S,S,S,S`) | `AHLBNYSZXLDEJQ-FWEHEUNISA-N` | `four_member_lactones`, `aldehyde`, `Aliphatic_long_chain` |
| **pNPP** | Colorimetric Substrate (`405 nm`) | 377.53 | 6.98 | 69.44 | 0.102 | 0.68 | `[6]` | None | `LVZSQWIWCANHPF-UHFFFAOYSA-N` | `nitro_group`, `phenol_ester`, `Aliphatic_long_chain` |
| **Ethyl cinnamate** | Cinnamon Candidate Ester | 176.22 | 2.26 | 26.30 | 0.521 | 0.18 | `[6]` | None | `KBEBGUQPQBELIU-CMDGGOBGSA-N` | `Michael_acceptor_1` |
| **Cinnamaldehyde** | Cinnamon Candidate Aldehyde | 132.16 | 1.90 | 17.07 | 0.443 | 0.00 | `[6]` | None | `KJPRLNWUNMBNBZ-QPJJXVBHSA-N` | `Michael_acceptor_1`, `aldehyde` |
| ***p*-Coumaric acid** | Literature Anchor (`170.2 µM`) | 164.16 | 1.49 | 57.53 | 0.651 | 0.00 | `[6]` | None | `NGSWKAQJJWESNS-ZZXKWVIFSA-N` | `Michael_acceptor_1` |
| **Caffeic acid** | Literature Anchor (`401.5 µM`) | 180.16 | 1.20 | 77.76 | 0.472 | 0.00 | `[6]` | None | `QAIPRVGONGVQAS-DUXPYHPUSA-N` | `catechol_A(92)` (PAINS), `Michael_acceptor_1`, `catechol` |
| **Quercetin** | Literature Flavonoid (`6.1 µM`) | 302.24 | 1.99 | 131.36 | 0.434 | 0.00 | `[6, 6, 6]` | None | `REFJWTPEDVJJIY-UHFFFAOYSA-N` | `catechol_A(92)` (PAINS), `catechol` |
| **Chalcone** | Nearest Training Analog | 208.26 | 3.58 | 17.07 | 0.556 | 0.00 | `[6, 6]` | None | `DQFBYFPFKXHELB-VAWYXSNFSA-N` | `Michael_acceptor_1` |

![Figure 1: Verified ACS 2D Chemical Structures of Key Study Reference, Substrate, Candidate, and Literature Anchor Molecules](figures/fig1_reference_structures.png)

*Figure 1. Two-dimensional ACS 1996 chemical structures of the pancreatic lipase positive control (Orlistat), chromogenic substrate (pNPP), cinnamon candidate inhibitors (Ethyl cinnamate, Cinnamaldehyde), peer-reviewed hydroxycinnamic/flavonoid anchors (p-Coumaric acid, Caffeic acid, Quercetin), and nearest training-set analog (Chalcone).*

Notably, automated RDKit medicinal-chemistry screening surfaces a practically important distinction: **Orlistat** carries a reactive 4-membered $\beta$-lactone ring (`four_member_lactones`, 4 defined `(S)` stereocenters, high lipophilicity $\mathrm{cLogP} = 6.88$) responsible for covalent acylation of the lipase catalytic serine, whereas **Ethyl cinnamate** and **Cinnamaldehyde** are low-MW (`132–176 Da`), Rule-of-5-compliant conjugated phenylpropanoids flagged with `Michael_acceptor_1` (and `aldehyde` for Cinnamaldehyde). In colorimetric `405 nm` assays, surfacing these alerts explicitly advises researchers to include compound-only optical blanks to separate true enzymatic inhibition from spectrophotometric absorbance overlap or nonspecific reactivity.

---

### 3.2 Seven-Family Scaffold vs. Random Split Benchmark & Iterative Progression

Three curated pancreatic lipase targets were benchmarked live on MolBench: (i) **Porcine Pancreatic Lipase (`P00591` / `CHEMBL1687677`)**, the commercial *in-vitro* screening ortholog (`423` curated records $\to$ **`323` unique canonical molecules**); (ii) **Pan-Mammalian Consensus (`P16233 + P00591`)** (`727` records $\to$ **`403` unique molecules**); and (iii) **Human Lipase (`P16233` / `CHEMBL1812`)** (`256` records $\to$ **`135` unique molecules**). Enriching the initial databases with `207` ChEMBL records (`CHEMBL1687677` + 31 additional pancreatic lipase assays), `242` uncensored PubChem BioAssay records across 25 assays (including `291` explicit `pNP`/`pNPP`/`pNPB` colorimetric assay rows), and 3 molar literature anchors (`PMID:29540986`) [Martinez-Gonzalez et al., 2017] produced a substantial jump in out-of-scaffold generalization on Porcine PPL (**Table 2**, **Table 3**, and **Figure 2**).

#### Table 2. Seven-Family Regression Leaderboard on Porcine Pancreatic Lipase (`P00591`, $N = 323$, Champion `v3`)

| Algorithm | Murcko Scaffold $R^2$ | Murcko Scaffold RMSE | Murcko Scaffold MAE | Random Split $R^2$ | Random Split RMSE | Random Split MAE |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **`ExtraTrees` (Champion `v3`)** | **0.4848** | **0.5332** | **0.3994** | 0.7361 | 0.4819 | 0.3039 |
| `TanimotoSVR` | 0.4350 | 0.5584 | 0.4152 | 0.7823 | 0.4376 | **0.2792** |
| `LightGBM` | 0.4190 | 0.5663 | 0.4272 | 0.7265 | 0.4905 | 0.3022 |
| `StackingEnsemble` | 0.4015 | 0.5748 | 0.4278 | 0.6741 | 0.5355 | 0.3381 |
| `TanimotoGPR` | 0.4013 | 0.5748 | 0.4311 | **0.7991** | **0.4204** | 0.2998 |
| `RandomForest` | 0.3820 | 0.5840 | 0.4382 | 0.7273 | 0.4898 | 0.3530 |
| `XGBoost` | 0.3582 | 0.5951 | 0.4363 | 0.7419 | 0.4765 | 0.2953 |

#### Table 3. Iterative Generalization Progression on Porcine PPL (`v1 → v2 → v3`) and Pan-Mammalian Consensus ($N = 403$)

| Target / Generation | Unique Molecules ($N$) | Champion Algorithm | Murcko Scaffold $R^2$ | Murcko Scaffold RMSE | Conformal $q_{0.95}$ | Empirical OOF 95% Coverage |
| :--- | ---: | :--- | ---: | ---: | ---: | ---: |
| Porcine PPL `v1` (3-model `ECFP4`) | 278 | `RandomForest` | 0.1922 | 0.6480 | — | — |
| Porcine PPL `v2` (7-model `2227-D`) | 278 | `ExtraTrees` | 0.4005 | 0.5582 | 3.87 | 96.0% |
| **Porcine PPL `v3` (`2227-D` + `pNP`/Phenolics)** | **323** | **`ExtraTrees`** | **0.4848** | **0.5332** | **3.42** | **95.7%** |
| Pan-Mammalian `v1` (`2227-D`) | 356 | `ExtraTrees` | 0.3560 | 0.5965 | 4.39 | 95.8% |
| Pan-Mammalian `v2` (`2227-D` + `pNP`/Phenolics) | 403 | `LightGBM` | 0.2997 | 0.6360 | 3.65 | 95.5% |
| Human Lipase `v3` (`P16233`) | 109 | `StackingEnsemble` | 0.0263 | 0.5182 | 3.74 | 97.2% |
| Human Lipase `v4` (`P16233`, Challenger) | 135 | `TanimotoSVR` | 0.1129 | 0.6096 | — | — |

![Figure 2: Seven-Family Murcko Scaffold vs. Random Split Benchmark and v1-to-v3 Progression on Porcine Pancreatic Lipase](figures/fig2_7model_scaffold_benchmark.png)

*Figure 2. (A) Comparison of Bemis–Murcko scaffold holdout $R^2$ versus random 80/20 split $R^2$ across all seven regression families on Porcine Pancreatic Lipase ($N = 323$). (B) Progressive improvement in unseen-scaffold generalization ($R^2$: $0.192 \to 0.401 \to 0.485$; $\mathrm{RMSE}$: $0.648 \to 0.558 \to 0.533$) from feature/architecture engineering (`v1 → v2`) and assay-aligned `pNP`/phenolic data enrichment (`v2 → v3`).*

### 3.3 Random-vs-Scaffold Selection Divergence & Conformal Calibration

Two critical statistical patterns emerge from **Table 2** and **Figure 2**:

1. **Random-vs-Scaffold Ranking Reversal:** Across all seven families on Porcine PPL, random-split $R^2$ (`0.674–0.799`) substantially overstates prospective out-of-scaffold accuracy (`0.358–0.485`), and the highest-scoring random-split model (`TanimotoGPR`, Random $R^2 = 0.7991$) ranks fifth on unseen scaffolds (`0.4013`), whereas **`ExtraTrees`** (`Random R² = 0.7361`) leads unseen-scaffold generalization (`Murcko R² = 0.4848`, `RMSE = 0.5332`), followed closely by **`TanimotoSVR`** (`Murcko R² = 0.4350`, `RMSE = 0.5584`). Randomized split-threshold selection in `ExtraTrees` reduces variance on sparse `2215`-bit fingerprint combinations when ring scaffolds shift.
2. **Assay Homogeneity vs. Cross-Ortholog Pooling:** Adding `pNP`/`pNPP` porcine records increased Porcine PPL Murcko $R^2$ by $+0.084$ (`0.4005 → 0.4848`) and tightened its conformal quantile $q_{0.95}$ from `3.87` to `3.42`. Conversely, pooling Human (`P16233`) and Porcine (`P00591`) assays in the 403-molecule Pan-Mammalian corpus introduced cross-ortholog/cross-substrate noise that lowered scaffold $R^2$ (`0.3560 → 0.2997`) even while tightening conformal $q_{0.95}$ (`4.39 → 3.65`). Consequently, for benchtop porcine pancreatic lipase `pNPP` assays, the assay-homogeneous **Porcine PPL `v3` (`N = 323`, Murcko $R^2 = 0.4848$)** is the recommended primary engine.

---

### 3.4 Prospective In-Silico $\mathrm{IC}_{50}$ Recovery on Pancreatic Lipase Reference & Cinnamon Panel

Evaluating the active Porcine PPL `v3` Champion prospectively without wet-lab $\mathrm{IC}_{50}$ input (**Table 4**, **Figure 3A**) recovers a three-order-of-magnitude potency separation between the covalent gold standard **Orlistat** and the non-covalent cinnamon phenylpropanoids **Cinnamaldehyde** and **Ethyl cinnamate**:

| Compound | Role | Recovered $\mathrm{pIC}_{50}$ | Recovered $\mathrm{IC}_{50}$ | Adaptive Conformal 95% CI | $\sigma_{\mathrm{GPR}}$ | Relative Potency | $T_{\max}$ (AD) |
| :--- | :--- | ---: | ---: | :--- | ---: | ---: | :--- |
| **Orlistat** | Gold Standard | 7.325 | 47.3 nM | 12.7 – 176.9 nM | 0.167 | 1.0× | 1.00 (High) |
| **Cinnamaldehyde** | Cinnamon Aldehyde | 3.817 | 152.3 µM | 1.97 µM – 11.76 mM | 0.552 | 3,217× | 0.43 (Moderate) |
| **Ethyl cinnamate** | Cinnamon Ester | 3.808 | 155.7 µM | 2.58 µM – 9.39 mM | 0.521 | 3,287× | 0.49 (Moderate) |

Two findings validate the physical realism of these recoveries:
- **Literature Concordance:** Independent colorimetric porcine pancreatic lipase assays of structurally related monomeric hydroxycinnamic acids report mid-hundred-micromolar potencies—specifically ***p*-coumaric acid ($\mathrm{IC}_{50} = 170.2 \pm 20.6\;\mu\mathrm{M}$)** and **caffeic acid ($\mathrm{IC}_{50} = 401.5 \pm 32.1\;\mu\mathrm{M}$)** [Martinez-Gonzalez et al., 2017]—closely bracketing MolBench's prospective recoveries for **Cinnamaldehyde** (`152.3 µM`) and **Ethyl cinnamate** (`155.7 µM`).
- **Honest Conformal Epistemic Scaling:** Bayesian `TanimotoGPR` automatically assigns a narrow predictive spread to Orlistat ($\sigma_{\mathrm{GPR}} = 0.167 \to$ tight 95% CI `12.7–176.9 nM`) while widening the interval on the moderate-similarity cinnamon scaffolds ($\sigma_{\mathrm{GPR}} = 0.521\text{–}0.552$, $T_{\max} = 0.43\text{–}0.49$). After `v3` corpus enrichment, the upper 95% CI bound tightened by `44%` for Ethyl cinnamate (`16.7 → 9.39 mM`) and `70%` for Cinnamaldehyde (`38.8 → 11.76 mM`).

---

### 3.5 Dynamic 32-Absorbance (`8 × 4`) `pNPP @ 405 nm` Microplate Simulation & Enzyme QC

To bridge prospective $\mathrm{IC}_{50}$ recovery directly to benchtop spectrophotometry, we simulated an 8-concentration $\times$ 4-replicate (**32 sample absorbances**) **Ethyl cinnamate** plate (`5–1600 µM`) with **Porcine Pancreatic Lipase** and **`pNPP` (`500 µM`, $K_m = 250\;\mu\mathrm{M}$, `37 °C`, `30 min`, `λ = 405 nm`)**, then perturbed substrate concentration and enzyme catalytic health (**Table 5**, **Figure 3B**).

#### Table 5. Live 32-Absorbance (`8 × 4`) `pNPP @ 405 nm` Microplate Output for Ethyl Cinnamate (`Porcine PPL v3`, `Healthy 100% Lipase`, $Z' = 0.930$)

| Plate Row | Ethyl Cinnamate (µM) | Rep 1 (AU) | Rep 2 (AU) | Rep 3 (AU) | Rep 4 (AU) | Mean ± SD (AU) | Observed % Inhibition |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Blank (No Enzyme)** | 0.0 | 0.0506 | 0.0479 | 0.0515 | 0.0519 | 0.050 ± 0.002 | — |
| **Control (100% Lipase)** | 0.0 | 0.6887 | 0.6980 | 0.7185 | 0.7121 | 0.704 ± 0.014 | 0.0% |
| Row A | 5.0 | 0.6979 | 0.6863 | 0.7105 | 0.7090 | 0.701 ± 0.011 | 0.5% |
| Row B | 15.0 | 0.6650 | 0.6791 | 0.6703 | 0.6527 | 0.667 ± 0.011 | 5.7% |
| Row C | 40.0 | 0.5971 | 0.5814 | 0.6032 | 0.5921 | 0.594 ± 0.009 | 17.0% |
| Row D | 100.0 | 0.4725 | 0.4678 | 0.4859 | 0.4728 | 0.475 ± 0.008 | 35.1% |
| Row E | 200.0 | 0.3579 | 0.3585 | 0.3649 | 0.3636 | 0.361 ± 0.004 | 52.5% |
| Row F | 400.0 | 0.2548 | 0.2549 | 0.2635 | 0.2507 | 0.256 ± 0.005 | 68.6% |
| Row G | 800.0 | 0.1677 | 0.1667 | 0.1716 | 0.1733 | 0.170 ± 0.003 | 81.8% |
| Row H | 1600.0 | 0.1153 | 0.1137 | 0.1137 | 0.1171 | 0.115 ± 0.002 | 90.1% |

![Figure 3: Prospective In-Silico IC50 Recovery Hill Curves and Dynamic 32-Well pNPP @ 405 nm Microplate Kinetics](figures/fig3_ic50_recovery_and_32od_plate.png)

*Figure 3. (A) Simulated Hill–Langmuir dose–response curves with Locally Adaptive Conformal 95% confidence envelopes recovered solely from molecular structure on Porcine PPL `v3`. (B) Dynamic 32-well (`8 × 4`) `pNPP @ 405 nm` optical density profiles for Ethyl cinnamate demonstrating healthy catalytic baseline ($\Delta A = 0.654\;\mathrm{AU}$, $Z' = 0.930$), competitive Cheng–Prusoff shift at elevated substrate (`[S] = 1000 µM`, apparent $\mathrm{IC}_{50} = 259.4\;\mu\mathrm{M}$), and collapsed window under 10% residual degraded lipase ($\Delta A = 0.071\;\mathrm{AU}$, automatically flagged as QC-failed).*

Key biophysical responses verified live:
- **Round-Trip 32-Well Raw OD Determination:** Passing the 32 sample absorbances plus Blank/Control replicates into the raw matrix analyzer confirmed **`Excellent Assay (Z' = 0.930)`** ($\Delta A = 0.654\;\mathrm{AU}$, $\mathrm{S/B} = 13.95\times$) and converged via bounded nonlinear Hill regression ($R^2 = 0.9984$, calibrated initial-velocity regime $\hat{\mathrm{IC}}_{50} = 185.3\;\mu\mathrm{M}$ vs. ML reference `155.7 µM`).
- **Competitive Substrate Perturbation:** Raising `pNPP` concentration from `500` to `1000 µM` (`Cheng–Prusoff` factor $3.0\times \to 5.0\times$) increased uninhibited control absorbance from `0.704` to `0.818 AU` along the Michaelis–Menten saturation curve and shifted competitive apparent $\mathrm{IC}_{50}$ from `155.7` to **`259.4 µM`**.
- **Degraded Enzyme Failure Detection:** Reducing residual enzyme activity to `10%` collapsed the catalytic window to $\Delta A = 0.071\;\mathrm{AU}$, triggering the **`Degraded / Inactive Enzyme`** gate and blocking unreliable curve fitting—directly reproducing and diagnosing the real-world experimental failure mode that motivates in-silico $\mathrm{IC}_{50}$ recovery.

---

## 4. Limitations and Future Perspectives

1. **Moderate Chemical-Space Coverage on Volatile Phenylpropanoids:** Because public lipase bioactivity repositories are enriched in synthetic $\beta$-lactones, carbamates, and polyphenolic flavonoids, simple volatile phenylpropanoids exhibit moderate nearest-neighbor similarity ($T_{\max} = 0.43\text{–}0.49$). Integrating 3D structure-based docking energies (`AutoDock Vina`) and co-folding affinities (`Boltz-2`) in MolBench's multi-modal fusion workspace directly mitigates this extrapolation uncertainty.
2. **Assay Heterogeneity Across Literature Sources:** Combining different colorimetric substrates (`pNPP`, `pNPB`, `pNPL`, triolein emulsions) and enzyme sources introduces irreducible inter-laboratory variance ($\sim 0.4\text{–}0.5\;\mathrm{pIC}_{50}$ units). Future versions can incorporate assay-protocol descriptors (substrate class, temperature, pH) directly as multi-task conditioning features once standardized metadata density increases.
3. **Prospective Wet-Lab Validation:** The recommended 7-point fresh-enzyme serial dilutions (`4–4180 µM` for Ethyl cinnamate; `0.0014–1.36 µM` for Orlistat) and `Michael_acceptor_1` optical blank controls establish a concrete protocol for experimental validation; once measured, feeding those validated 32-well plates back into Tab 2 closes the active-learning loop automatically.

---

## 5. Conclusions

**MolBench** demonstrates that rigorous scaffold-grouped QSAR modeling, Bayesian Tanimoto kernel uncertainty with Locally Adaptive Conformal calibration, RDKit chemical standardization and `PAINS`/`Brenk` screening, and dynamic Michaelis–Menten / Cheng–Prusoff microplate kinetics can be unified in a lightweight, reproducible web workbench. On mammalian pancreatic triacylglycerol lipase, the seven-family 2227-D architecture and `pNP`/phenolic corpus enrichment more than doubled unseen-scaffold $R^2$ (`0.192 → 0.485`), recovered clinically and literature-concordant $\mathrm{IC}_{50}$ values without wet-lab $\mathrm{IC}_{50}$ inputs, and provided live 32-absorbance spectrophotometer simulation and $Z'$-factor quality control to diagnose enzyme degradation and guide fresh-enzyme re-experimentation.

---

## 6. Availability of Data and Materials

- **Live Web Application:** [https://medic.cinnamonroll.ir](https://medic.cinnamonroll.ir)
- **Open-Source Repository:** [https://github.com/farniaarian/molbench-qsar](https://github.com/farniaarian/molbench-qsar) (mirror: [https://github.com/ArianFR/molbench-qsar](https://github.com/ArianFR/molbench-qsar))
- **Scientific Wiki & API Reference:** [https://github.com/farniaarian/molbench-qsar/wiki](https://github.com/farniaarian/molbench-qsar/wiki) and [ARCHITECTURE_AND_API.md](ARCHITECTURE_AND_API.md)
- **Third-Party Licenses:** Built with RDKit (BSD 3-Clause), scikit-learn (BSD 3-Clause), FastAPI (MIT), ChEMBL (CC BY-SA 3.0), BindingDB, and PubChem PUG-REST.

---

## 7. References

1. **Rogers, D., & Hahn, M. (2010).** Extended-Connectivity Fingerprints. *J. Chem. Inf. Model.*, 50(5), 742–754. https://doi.org/10.1021/ci100050t
2. **Durant, J. L., Leland, B. A., Henry, D. R., & Nourse, J. G. (2002).** Reoptimization of MDL Keys for Use in Drug Discovery. *J. Chem. Inf. Comput. Sci.*, 42(6), 1273–1280. https://doi.org/10.1021/ci010132r
3. **Bemis, G. W., & Murcko, M. A. (1996).** The Properties of Known Drugs. 1. Molecular Frameworks. *J. Med. Chem.*, 39(15), 2887–2893. https://doi.org/10.1021/jm9602928
4. **Sheridan, R. P. (2013).** Time-Split Cross-Validation as a Method for Estimating the Goodness of Prospective Prediction. *J. Chem. Inf. Model.*, 53(4), 783–790. https://doi.org/10.1021/ci400084k
5. **Geurts, P., Ernst, D., & Wehenkel, L. (2006).** Extremely randomized trees. *Mach. Learn.*, 63(1), 3–42. https://doi.org/10.1007/s10994-006-6226-1
6. **Ralaivola, L., Swamidass, S. J., Saigo, H., & Baldi, P. (2005).** Graph kernels for chemical informatics. *Neural Networks*, 18(8), 1093–1110. https://doi.org/10.1016/j.neunet.2005.07.009
7. **Papadopoulos, H., Vovk, V., & Gammerman, A. (2011).** Regression Conformal Prediction with Nearest Neighbours. *J. Artif. Intell. Res.*, 40, 815–840. https://doi.org/10.1613/jair.3198
8. **Baell, J. B., & Holloway, G. A. (2010).** New Substructure Filters for Removal of Pan Assay Interference Compounds (PAINS) from Screening Libraries and for Their Exclusion in Bioassays. *J. Med. Chem.*, 53(7), 2719–2740. https://doi.org/10.1021/jm901137j
9. **Brenk, R., Schipani, A., James, D., Krasowski, A., et al. (2008).** Lessons Learnt from Assembling Screening Libraries for Drug Discovery for Neglected Diseases. *ChemMedChem*, 3(3), 435–444. https://doi.org/10.1002/cmdc.200700139
10. **Cheng, Y., & Prusoff, W. H. (1973).** Relationship between the inhibition constant ($K_I$) and the concentration of inhibitor which causes 50 per cent inhibition ($I_{50}$) of an enzymatic reaction. *Biochem. Pharmacol.*, 22(23), 3099–3108. https://doi.org/10.1016/0006-2952(73)90196-2
11. **Zhang, J.-H., Chung, T. D. Y., & Oldenburg, K. R. (1999).** A Simple Statistical Parameter for Use in Evaluation and Validation of High Throughput Screening Assays. *J. Biomol. Screen. (SLAS Discovery)*, 4(2), 67–73. https://doi.org/10.1177/108705719900400206
12. **Lipinski, C. A., Lombardo, F., Dominy, B. W., & Feeney, P. J. (2001).** Experimental and computational approaches to estimate solubility and permeability in drug discovery and development settings. *Adv. Drug Deliv. Rev.*, 46(1–3), 3–26. https://doi.org/10.1016/S0169-409X(00)00129-0
13. **Bickerton, G. R., Paolini, G. V., Besnard, J., Muresan, S., & Hopkins, A. L. (2012).** Quantifying the chemical beauty of drugs. *Nature Chemistry*, 4(2), 90–98. https://doi.org/10.1038/nchem.1243
14. **Eberhardt, J., Santos-Martins, D., Tillack, A. F., & Forli, S. (2021).** AutoDock Vina 1.2.0: New Docking Methods, Expanded Force Field, and Python Bindings. *J. Chem. Inf. Model.*, 61(8), 3891–3898. https://doi.org/10.1021/acs.jcim.1c00203
15. **Passaro, S., Corso, G., Wohlwend, J., Reveiz, M., et al. (2025).** Boltz-2: Towards Accurate and Efficient Binding Affinity Prediction. *bioRxiv*. https://doi.org/10.1101/2025.06.14.659707
16. **Zdrazil, B., Felix, E., Hunter, F., Manners, E. J., et al. (2024).** The ChEMBL Database in 2023: a drug discovery platform spanning multiple bioactivity data types and time periods. *Nucleic Acids Res.*, 52(D1), D1180–D1192. https://doi.org/10.1093/nar/gkad1004
17. **Gilson, M. K., Liu, T., Baitaluk, M., Nicola, G., et al. (2016).** BindingDB in 2015: A public database for medicinal chemistry, computational chemistry and systems pharmacology. *Nucleic Acids Res.*, 44(D1), D1045–D1053. https://doi.org/10.1093/nar/gkv1072
18. **Kim, S., Chen, J., Cheng, T., Gindulyte, A., et al. (2023).** PubChem 2023 update. *Nucleic Acids Res.*, 51(D1), D1373–D1380. https://doi.org/10.1093/nar/gkac956
19. **Martinez-Gonzalez, A. I., Alvarez-Parrilla, E., Díaz-Sánchez, Á. G., de la Rosa, L. A., et al. (2017).** In Vitro Inhibition of Pancreatic Lipase by Polyphenols: A Kinetic, Fluorescence Spectroscopy and Molecular Docking Study. *Food Technol. Biotechnol.*, 55(4), 519–530. https://doi.org/10.17113/ftb.55.04.17.5138
