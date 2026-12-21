# System Architecture, Data Model & REST API Reference

## 1. Relational Data Model

MolBench uses SQLAlchemy 2.0 ORM with **SQLite WAL mode** by default (zero-ops single-server persistence) and full compatibility with **PostgreSQL** via `DATABASE_URL`.

```mermaid
erDiagram
    TARGET ||--o| ASSAY_PROTOCOL : defines
    TARGET ||--o{ MEASUREMENT : contains
    TARGET ||--o{ MODEL_RUN : versions
    TARGET ||--o{ BOLTZ_PREDICTION : benchmarks
    TARGET ||--o{ BACKGROUND_JOB : tracks

    ASSAY_PROTOCOL {
        int id PK
        int target_id FK
        string protocol_name
        string substrate_name
        string substrate_smiles
        float substrate_conc_um
        float km_um
        string readout_type
        int wavelength_nm
        string chromophore_product
        string buffer_name
        float buffer_ph
        float temperature_c
        float incubation_min
        string gold_standard_name
        string gold_standard_smiles
        float blank_absorbance
        float control_absorbance
        json default_concentrations_um
    }

    TARGET {
        int id PK
        string name
        string organism
        string uniprot_id
        string chembl_target_id
        text protein_sequence
        int auto_retrain_threshold
        datetime last_chembl_sync_at
    }

    MEASUREMENT {
        int id PK
        int target_id FK
        string compound_name
        string canonical_smiles
        string source
        bool is_benchmark_compound
        bool include_in_training
        float ic50_nm
        float pic50
        float autodock_affinity_kcal
    }

    MODEL_RUN {
        int id PK
        int target_id FK
        string version_tag
        string best_algorithm
        bool is_active
        int n_total_molecules
        float random_r2
        float random_rmse
        float scaffold_r2
        float scaffold_rmse
        json leaderboard
        string artifact_path
    }

    BOLTZ_PREDICTION {
        int id PK
        int target_id FK
        string canonical_smiles
        float affinity_pred_value
        float affinity_probability_binary
        float predicted_pic50
        float predicted_ic50_nm
        float estimated_delta_g_kcal
    }

    BACKGROUND_JOB {
        int id PK
        int target_id FK
        string job_type
        string status
        string progress_message
        json result_summary
        text error_message
    }
```

---

## 2. REST API Endpoints

Interactive OpenAPI/Swagger documentation is available at `/docs`.

### System & Chemistry Utilities
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service liveness & environment status |
| `GET` | `/api/chemistry/pubchem-lookup?name=...` | Resolve canonical SMILES, CID & formula by compound name via PubChem |

### Targets & Historical Bioactivity Sync
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/targets/search?q=...` | Free-text keyword search over reviewed Swiss-Prot proteins in UniProtKB (e.g., `tyrosine kinase`, `EGFR`, `pancreatic lipase`) |
| `GET` | `/api/targets/resolve?uniprot_id=...&chembl_target_id=...` | Live metadata + FASTA sequence lookup from ChEMBL / UniProt |
| `GET` | `/api/targets` | List all targets with record counts, active model metrics & pending lab counts |
| `POST` | `/api/targets` | Create a new biological target |
| `PATCH` | `/api/targets/{target_id}` | Update target metadata, FASTA sequence, or `auto_retrain_threshold` |
| `DELETE` | `/api/targets/{target_id}` | Delete target and cascade associated records |
| `POST` | `/api/targets/{target_id}/sync-chembl` | Enqueue asynchronous exact-`IC50` (nM) sync from ChEMBL REST API |

### Active Data Collection (Measurements)
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/targets/{target_id}/measurements` | Paginated, searchable list filtered by `source` (`researcher`, `chembl`, `wet_lab`) |
| `POST` | `/api/targets/{target_id}/measurements` | Register compound with RDKit validation, wet-lab `ic50_nm`, and/or `autodock_affinity_kcal` |
| `PATCH` | `/api/targets/{target_id}/measurements/{id}` | Edit experimental values or benchmark/training flags |
| `DELETE` | `/api/targets/{target_id}/measurements/{id}` | Remove measurement record |
| `POST` | `/api/targets/{target_id}/measurements/import-csv` | Batch CSV ingestion (5 MB cap) with automatic retrain threshold check |
| `GET` | `/api/targets/{target_id}/measurements/export-csv` | Formula-injection-safe CSV export |

### Configurable Assay Environment & Raw Spectrophotometer QC
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/targets/{target_id}/assay-protocol` | Fetch the active enzymatic assay protocol (substrate, $[S]$, $K_m$, $\lambda\;\mathrm{nm}$, buffer, temperature, Gold Standard, baseline OD) |
| `PUT` | `/api/targets/{target_id}/assay-protocol` | Create or update the target's enzymatic assay protocol with RDKit SMILES canonicalization and Cheng–Prusoff factor computation |
| `DELETE` | `/api/targets/{target_id}/assay-protocol` | Remove the configured assay protocol for the target |
| `POST` | `/api/targets/{target_id}/assay/simulate-plate` | Dynamically simulate an $N \times M$ spectrophotometer microplate (e.g., 6 or 8 concentrations × 4 replicates or kinetic time points = 32 ODs) via active QSAR ML + Michaelis–Menten / Cheng–Prusoff kinetics |
| `POST` | `/api/targets/{target_id}/assay/analyze-raw` | Evaluate single-well or multi-replicate raw spectrophotometer `OD` matrices (e.g., 32 ODs) for enzyme QC ($\Delta A$, $\mathrm{S/B}$, $Z'$-factor), fit nonlinear Hill $\mathrm{IC}_{50}$ with 95% CI, and compare with active ML |

### Real-Time QSAR Inference & In-Silico IC50 Recovery
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/targets/{target_id}/estimate-ic50` | Recover missing `IC50`, Adaptive Conformal 95% CI, Cheng–Prusoff multi-modal consensus (`QSAR` + `AutoDock` + `Boltz-2`), Hill curve & simulated `OD @ λ nm` table |
| `POST` | `/api/targets/{target_id}/estimate-ic50/panel` | Multi-compound recovery panel with overlaid Hill curves, virtual spectrophotometer plate readouts, recommended serial dilutions & relative potency vs. Gold Standard |
| `POST` | `/api/targets/{target_id}/predict` | Single-compound QSAR `pIC50`, `IC50`, uncertainty SD, Tanimoto AD, Lipinski/QED & 2D SVG |
| `POST` | `/api/targets/{target_id}/predict/batch` | Screen up to 100 candidate SMILES in a single call |

### Training, Tuning & Model Registry
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/targets/{target_id}/train` | Enqueue 7-family Scaffold-Grouped CV training (`ExtraTrees`, `RF`, `XGB`, `LGBM`, `TanimotoSVR`, `TanimotoGPR`, `Stacking`) + Adaptive Conformal calibration + Champion/Challenger gate |
| `GET` | `/api/targets/{target_id}/models` | List versioned `ModelRun` history & per-algorithm leaderboards |
| `POST` | `/api/targets/{target_id}/models/{run_id}/promote` | Manually promote or roll back any model version to active Champion |
| `GET` | `/api/targets/{target_id}/jobs` | List recent background sync/training jobs |
| `GET` | `/api/jobs/{job_id}` | Poll job progress and summary |

### Boltz-2 & Unified Benchmark
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/targets/{target_id}/boltz/colab-bundle` | Download ZIP with Boltz-2 `YAML` inputs, manifest, and Colab `.ipynb` |
| `POST` | `/api/targets/{target_id}/boltz/upload-json` | Parse and persist Boltz-2 `affinity_*.json` output |
| `POST` | `/api/targets/{target_id}/boltz/import-manual` | Save Boltz-2 `affinity_pred_value` and binding probability manually |
| `GET` | `/api/targets/{target_id}/benchmark` | Unified 4-way benchmark table + QSAR vs. Boltz-2 MAE against Wet-Lab |
| `GET` | `/api/targets/{target_id}/benchmark/export-csv` | Export benchmark table to CSV |

---

## 3. Production Nginx Reverse Proxy Template

```nginx
server {
    listen 80;
    server_name medic.cinnamonroll.ir;

    client_max_body_size 25M;

    location / {
        proxy_pass http://127.0.0.1:8005;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 180;
        proxy_send_timeout 180;
    }
}
```

Enable TLS with Certbot:

```bash
certbot --nginx -d medic.cinnamonroll.ir --non-interactive --agree-tos --redirect
```
