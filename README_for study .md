<div align="center">

# 📦 DemandForecastingAI

### Intelligent Demand Forecasting & Inventory Optimization Platform for Retail Supply Chains

*Forecasts demand, converts forecasts into inventory decisions, and quantifies their impact in rupees — on a controlled synthetic enterprise with known ground‑truth demand.*

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![LightGBM](https://img.shields.io/badge/LightGBM-global%20model-9ACD32?logo=leaflet&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-serving-009688?logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)
![MLflow](https://img.shields.io/badge/MLflow-tracking-0194E2?logo=mlflow&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-containerized-2496ED?logo=docker&logoColor=white)
![CI](https://img.shields.io/badge/CI-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)
![Tests](https://img.shields.io/badge/tests-102%20passing-brightgreen)
![Ruff](https://img.shields.io/badge/lint-ruff-261230?logo=ruff&logoColor=white)
![License](https://img.shields.io/badge/license-see%20§19-lightgrey)

</div>

> **Executive summary.** DemandForecastingAI is an end‑to‑end retail supply‑chain platform that predicts SKU‑level demand and turns those forecasts into concrete inventory actions — reorder quantities, safety‑stock levels, and prioritized recommendations — with the business impact measured in currency. Because it runs on a **configurable synthetic retail enterprise whose true demand is known by construction**, every model claim is falsifiable and every KPI is auditable. The system spans the full lifecycle: data generation, a scored validation gate, EDA, leakage‑safe feature engineering, a benchmarked LightGBM forecaster (Optuna‑tuned, SHAP‑explained, MLflow‑tracked), forecast‑driven inventory optimization, a recommendation engine, a FastAPI service, and a Streamlit executive dashboard — all tested (102 tests) and containerized.

---

## 📑 Table of Contents

1. [Business Problem](#1--business-problem) ·
2. [Solution Overview](#2--solution-overview) ·
3. [Key Features](#3--key-features) ·
4. [Architecture](#4--architecture) ·
5. [Project Structure](#5--project-structure) ·
6. [Pipeline Walkthrough](#6--pipeline-walkthrough) ·
7. [Results](#7--results) ·
8. [Dashboard](#8--dashboard) ·
9. [API](#9--api) ·
10. [Installation & Quickstart](#10--installation--quickstart) ·
11. [MLOps](#11--mlops) ·
12. [Why Synthetic Data?](#12--why-synthetic-data) ·
13. [Generalization](#13--generalization) ·
14. [Engineering Decisions](#14--engineering-decisions) ·
15. [Future Work](#15--future-work) ·
16. [Interview Talking Points](#16--interview-talking-points) ·
17. [Acknowledgements](#17--acknowledgements) ·
18. [License](#18--license)

---

## 1. 💼 Business Problem

Retailers live and die by a single question: **how much of each product should sit in each location, and when should it be replenished?** Getting it wrong is expensive in two directions at once:

| Failure mode | Consequence |
|---|---|
| 📉 **Under‑stocking** | Stockouts → lost sales, eroded service level, customer churn |
| 📦 **Over‑stocking** | Excess holding cost, tied‑up working capital, obsolescence and spoilage |

Most planning teams still react with spreadsheets and rules of thumb ("reorder when stock drops below two weeks of average sales"). Those heuristics ignore seasonality, promotions, weather, supplier lead‑time variability, and demand volatility that differs wildly from one SKU to the next. The result is **capital trapped in the wrong inventory and revenue leaking through the wrong stockouts** — simultaneously.

A modern supply chain needs demand forecasts that are *accurate at the SKU × location grain* and, crucially, a way to **translate those forecasts into inventory decisions and measure the money saved.** That is the gap this project closes.

---

## 2. 🧭 Solution Overview

DemandForecastingAI is a full forecast‑to‑decision pipeline built around one deliberate idea: **design the data‑generating process so the ground truth is known.**

- **Synthetic enterprise, known truth.** A configurable fictional retailer (300 SKUs × 15 warehouses × 3 years) is simulated as an operating business — demand, censored fulfillment, replenishment, transport, returns — so imperfections like stockouts and lost sales *emerge* rather than being sprinkled in. Latent demand is stored **separately** from stockout‑censored sales, so models train on what a retailer actually observes and are evaluated against true demand.
- **Forecast → decision → rupees.** Forecasts don't stop at an error metric. They size safety stock from the *forecast‑error* distribution, feed a reorder policy, and are scored by a business KPI simulation in currency (holding cost, working capital, fill rate).
- **Auditable end‑to‑end.** A scored validation gate, a fail‑fast invariant checker, and a reproducibility manifest make every stage inspectable; a recommendation engine and dashboard make the output actionable.

> **Why this is different from "train XGBoost on a Kaggle CSV":** the benchmark is *designed*, the truth is *known*, the pipeline is *frozen and re‑runnable*, and the deliverable is *inventory actions with a rupee impact* — not just a MAPE.

---

## 3. ✨ Key Features

| Area | What it does |
|---|---|
| 🏭 **Synthetic Enterprise** | 16‑stage process simulator → full ERP dataset (~4.9M inventory & demand‑truth rows, ~3M sales, ~210k POs), invariant‑gated with a reproducibility manifest |
| ✅ **Data Validation** | 6‑layer scored gate that **measures its own detection precision/recall** against a logged defect ground truth |
| 🔎 **EDA** | Reproducible profiler that confirms intended effects (seasonality, promo uplift, sparsity, ABC/XYZ) are present |
| 🧱 **Feature Engineering** | Leakage‑safe calendar + lag + rolling + holiday/weather features (all strictly past‑only) |
| 📈 **Forecasting** | Baseline ladder → **LightGBM global model** with per‑ABC/XYZ evaluation and improvement‑vs‑baseline reporting |
| 🎛️ **Hyperparameter Tuning** | Optuna (WAPE‑minimizing, after the baseline exists) |
| 🔬 **Explainability** | SHAP global feature importance |
| 📊 **Experiment Tracking** | MLflow (params, metrics, importances, git/seed reproducibility tags) |
| 📦 **Inventory Optimization** | EOQ / reorder point / safety stock from forecast error; baseline‑vs‑optimized KPIs **in INR** |
| 🧾 **Recommendation Engine** | Prioritized Order / Hold / Reduce actions ranked by rupee impact |
| ⚡ **FastAPI** | REST endpoints serving forecasts, recommendations, and KPIs |
| 🖥️ **Dashboard** | Streamlit + Plotly executive/forecast/inventory/recommendation views |
| 🔁 **Generalization** | Frozen pipeline re‑run on an independently generated dataset instance; external‑data adapter |
| 🧪 **Testing** | 102 tests (unit + property‑style invariants + smoke) |
| 🚀 **CI/CD** | GitHub Actions (ruff + pytest); Docker image serving the API |

---

## 4. 🏗️ Architecture

```mermaid
flowchart TD
    A["⚙️ Configuration<br/>(YAML, single source of truth)"] --> B["🏭 Synthetic Enterprise Generator<br/>Module 1 · 16 sub-generators"]
    B --> C["✅ Data Validation<br/>Module 2 · 6-layer scored gate"]
    C --> D["🔎 EDA<br/>Module 3 · effect confirmation"]
    D --> E["🧱 Feature Engineering<br/>Module 4 · leakage-safe"]
    E --> F["📈 Forecasting<br/>Module 5 · baselines → LightGBM"]
    F --> G["📦 Inventory Optimization<br/>Module 6 · EOQ / ROP / safety stock"]
    G --> H["🧾 Recommendation Engine<br/>Module 7 · ranked by ₹ impact"]
    H --> I["⚡ FastAPI<br/>Module 9 · REST serving"]
    H --> J["🖥️ Streamlit Dashboard<br/>Module 8 · exec views"]
    I --> K["👤 End User<br/>planner / CXO"]
    J --> K

    subgraph X ["Cross-cutting: MLOps (Module 11)"]
        M1["🎛️ Optuna tuning"]
        M2["🔬 SHAP explainability"]
        M3["📊 MLflow tracking"]
    end
    F -.-> X
    B -.->|"different seed / external adapter"| R["🔁 Generalization (Phase F)<br/>frozen pipeline, new data instance"]
    R -.-> F
```

**Design stance.** The generator is a *process simulator*, not an independent sampler — so the data layer is a **contract** shared by the synthetic generator and a real‑data adapter, which is exactly what lets the pipeline "swap only the data source" later.

---

## 5. 📁 Project Structure

```
DemandForecastingAI/
├── configs/
│   └── base.yaml                # Frozen defaults — the single source of variability
├── docs/                        # Design-first specifications (written before code)
│   ├── 00_Project_Design_Blueprint.md
│   ├── 02_Synthetic_Enterprise_Design.md
│   ├── 03_Synthetic_Data_Generator_Spec.md
│   └── 04_Data_Validation_Spec.md
├── src/dfai/
│   ├── config.py, seeds.py      # Typed config + deterministic, path-keyed RNG
│   ├── generator/               # Module 1 — 16 sub-generators (G0–G15)
│   ├── validation/              # Module 2 — 6-layer scored validation gate
│   ├── eda/                     # Module 3 — dataset profiler
│   ├── features/                # Module 4 — leakage-safe feature builder
│   ├── forecasting/             # Module 5 — baselines, LightGBM, tune, SHAP, metrics
│   ├── inventory/               # Module 6 — forecast-driven optimization
│   ├── recommend/               # Module 7 — prioritized recommendations
│   ├── dashboard/               # Module 8 — Streamlit app (+ testable data helpers)
│   ├── api/                     # Module 9 — FastAPI service
│   ├── mlops/                   # Module 11 — MLflow experiment tracking
│   └── realdata/                # Phase F — generalization harness + external adapter
├── tests/                       # 102 tests (unit, property, smoke)
├── synthetic_data/              # Generated artifacts (git-ignored, DVC-style)
├── Dockerfile                   # Serves the FastAPI app
├── .github/workflows/ci.yml     # Lint + test on push/PR
├── pyproject.toml               # Packaging, extras ([dev]/[ml]/[api]/[dashboard])
└── README.md
```

---

## 6. 🔧 Pipeline Walkthrough

<details open>
<summary><b>Click to expand / collapse module details</b></summary>

| Module | Purpose | Input → Output | Business value | Engineering value | Approx. runtime* |
|---|---|---|---|---|---|
| **1 · Generator** | Simulate the whole enterprise | Config → 10 dims + 7 fact tables + logs + manifest | A realistic, controllable benchmark | Deterministic, seeded, invariant‑gated process simulator | ~2.5 min (full) |
| **2 · Validation** | Prove data is trustworthy | Dataset → verdict + report | Data you can act on | Scores its **own** precision/recall vs a defect log | seconds–minutes |
| **3 · EDA** | Confirm intended effects exist | Dataset → JSON profile | Sanity for stakeholders | Statistical acceptance before modeling | seconds |
| **4 · Features** | Build model inputs | Dataset → feature matrix | — | Strictly past‑only (no leakage) | ~1–2 min |
| **5 · Forecasting** | Predict demand | Features → forecasts + metrics | Accurate SKU‑level demand | Global model beats honest baselines | ~2 min |
| **6 · Inventory Opt** | Turn forecasts into stock policy | Forecasts → KPIs in ₹ | Lower holding cost & working capital | Forecast‑error‑driven safety stock | ~1–2 min |
| **7 · Recommendations** | Tell planners what to do | Forecasts + stock → ranked actions | Prioritized, ₹‑quantified decisions | Reorder‑point logic + impact ranking | seconds |
| **8 · Dashboard** | Make it visible | Artifacts → interactive UI | Executive visibility | Testable data layer + Plotly UI | interactive |
| **9 · API** | Make it consumable | Artifacts → REST JSON | Integration surface | Cached, typed FastAPI service | interactive |
| **11 · MLOps** | Make it reproducible | Run → tracked experiment | Trust in numbers | Optuna + SHAP + MLflow | scales w/ trials |

\* *Measured on a developer laptop, Python 3.14. Full generation targets the Document 1 non‑functional budget of < 5 minutes.*

</details>

---

## 7. 📊 Results

> All figures below are **measured outputs** from actual runs on the full dataset (300 SKUs × 15 warehouses × 3 years). Test window = final 6 months (~828k series‑days).

### A) 🤖 Machine Learning Results

| Model | WAPE ↓ | RMSE ↓ | Note |
|---|---:|---:|---|
| Seasonal‑naive (baseline reference) | 0.510 | 869 | The bar every model must beat |
| Naive | 0.460 | 781 | |
| Moving average | 0.387 | 655 | |
| **🏆 LightGBM (global, tweedie)** | **0.332** | **560** | **−34.8% WAPE / −35.6% RMSE vs seasonal‑naive** |
| LightGBM + Optuna (8 trials) | 0.336 | — | −34.2% vs seasonal‑naive (tuning confirms the default is strong) |

- **Bias** ≈ 0 (no systematic over/under‑forecasting).
- **WAPE is the primary metric** (robust to intermittent zeros that break MAPE); results are also computed **per ABC × XYZ segment**.
- **Top SHAP features:** `roll_mean_28`, `roll_std_28`, `roll_mean_7`, `lag_1`, `is_weekend`, `xyz_code`, `holiday_hint`, `day_of_week` — recent‑demand dynamics plus calendar/holiday signal.

### B) 💰 Business Results

| KPI | Baseline | Optimized | Δ |
|---|---:|---:|---:|
| Holding cost | ₹12.94 Cr | ₹11.79 Cr | **−8.9%** |
| Working capital | ₹100.96 Cr | ₹92.40 Cr | **−8.5%** |
| Fill rate | 95.78% | 96.01% | **+0.23 pts** |

*Both policies target the same 97% service level; the optimized policy sizes safety stock from the (smaller) forecast‑error distribution, so it holds less inventory at equal‑or‑better service.*

| Data / operations metric | Value |
|---|---:|
| Revenue reconciliation | **₹6,651 Cr/yr** (within ±5% of the ₹6,500 Cr target) |
| Inventory & demand‑truth rows | ~4.93M each |
| Sales rows | ~3.08M |
| Purchase orders / lines / shipments | ~210k / ~318k / ~210k |
| Recommendations generated | 212 Order / 241 Reduce / 4,047 Hold (top action ≈ ₹2.4 Cr revenue‑at‑risk) |
| Data‑validation verdict | **PASS** · defect recovery **precision 1.00 / recall 0.996** |
| ABC / XYZ distribution | 17 / 33 / 250 · 30 / 105 / 165 |

> ⚠️ **Honest caveat (kept, not hidden):** the inventory win is stated as **holding cost & working capital at matched service** — *not* a total‑cost claim. Total cost is dominated by margin‑weighted stockout opportunity cost that both policies incur at a fixed service level; a per‑SKU newsvendor service optimization is listed as future work.

---

## 8. 🖥️ Dashboard

A Streamlit + Plotly executive dashboard renders the platform's artifacts across four tabs: **Executive KPIs**, **Forecast vs Actual**, **Inventory (baseline vs optimized)**, and **Recommendations**.

```bash
streamlit run src/dfai/dashboard/app.py    # serves at http://localhost:8501
```

> Screenshots below are of the live app. To reproduce, run the command above and open `http://localhost:8501`.

**Executive** — revenue reconciliation, forecast WAPE (with improvement vs baseline), holding‑cost reduction, validation verdict, and ABC/XYZ class distributions:

![Executive dashboard](docs/images/dashboard_home.png)

**Forecast** — actual vs. LightGBM forecast for a selected `product × warehouse` series:

![Forecast vs actual](docs/images/forecast.png)

**Inventory** — baseline vs. optimized holding cost, working capital, and fill rate:

![Inventory comparison](docs/images/inventory.png)

**Recommendations** — prioritized Order / Hold / Reduce actions ranked by rupee impact:

![Recommendations](docs/images/recommendations.png)

---

## 9. ⚡ API

The FastAPI service (`dfai.api.main`) exposes **read/serving** endpoints over the precomputed artifacts. Launch with `uvicorn dfai.api.main:app --reload` and browse interactive docs at `http://localhost:8000/docs`.

| Method & Path | Purpose | Response (abridged) |
|---|---|---|
| `GET /health` | Liveness + active data directory | `{ "status": "ok", "data_dir": "..." }` |
| `GET /kpis` | Forecast + inventory business KPIs | `{ "forecast": {...}, "inventory": {...} }` |
| `GET /recommendations?limit=N&action=Order` | Ranked action list (optionally filtered) | `[ { "sku": ..., "action": ..., "rupee_impact": ... }, ... ]` |
| `GET /forecast/{product_id}/{warehouse_id}` | Forecast vs actual for one series | `{ "dates": [...], "forecast": [...], "actual_sold": [...], "latent_demand": [...] }` |

> The data directory is configurable via the `DFAI_DATA` environment variable (default `synthetic_data/v0.3`).

---

## 10. 🚀 Installation & Quickstart

```bash
# 1) Clone
git clone <your-repo-url> DemandForecastingAI && cd DemandForecastingAI

# 2) Create & activate a virtual environment (Python 3.11+)
python -m venv .venv
# Windows:  .venv\Scripts\activate       # Unix:  source .venv/bin/activate

# 3) Install (extras: dev = tooling, ml = forecasting, api = serving, dashboard = UI)
pip install -e ".[dev,ml,api,dashboard]"

# 4) Generate the synthetic enterprise dataset
python -m dfai.generator.run

# 5) Run the scored validation gate
python -m dfai.validation.validate --data synthetic_data/v0.3

# 6) EDA profile
python -m dfai.eda.profile --data synthetic_data/v0.3

# 7) Forecasting benchmark (and the tuned/SHAP/MLflow variant)
python -m dfai.forecasting.run --data synthetic_data/v0.3
python -m dfai.forecasting.advanced --trials 15 --track

# 8) Inventory optimization + recommendations
python -m dfai.inventory.run --data synthetic_data/v0.3
python -m dfai.recommend.run --data synthetic_data/v0.3

# 9) Serve the API and the dashboard
uvicorn dfai.api.main:app --reload
streamlit run src/dfai/dashboard/app.py

# 10) Run the test suite (102 tests)
pytest
```

**Docker (serves the API):**

```bash
docker build -t dfai .
docker run -p 8000:8000 -v "$PWD/synthetic_data:/app/synthetic_data" dfai
```

> **Note:** the generator produces multi‑million‑row datasets under `synthetic_data/` (git‑ignored). Steps 5–9 assume step 4 has been run.

---

## 11. 🛠️ MLOps

| Concern | Implementation |
|---|---|
| 🎛️ **Hyperparameter tuning** | **Optuna** minimizes validation WAPE (only *after* the baseline ladder exists — a deliberate discipline rule) |
| 🔬 **Explainability** | **SHAP** global feature importance on the tree model |
| 📊 **Experiment tracking** | **MLflow** (sqlite backend) logs params, metrics, SHAP importances, and reproducibility tags (git commit, seed) |
| 🔁 **Reproducibility** | Single master seed → deterministic, path‑keyed RNG; a run **manifest** records config version, seed, git commit, and library versions |
| 🧪 **Testing** | 102 tests: unit, **property‑style invariants** (inventory identity, censoring, non‑negativity), and smoke tests |
| 🚀 **CI/CD** | **GitHub Actions** runs ruff + pytest on push/PR |
| 🐳 **Containerization** | **Docker** image installs the package and serves the FastAPI app |

---

## 12. 🧪 Why Synthetic Data?

<details>
<summary><b>The interviewer's favorite question — answered.</b></summary>

- **No public enterprise ERP dataset exists.** Real end‑to‑end retail ERP data (demand, inventory, POs, shipments, returns, promotions, weather) is proprietary and rarely released.
- **Ground truth is known by construction.** Because the data‑generating process is *designed*, true (latent) demand is stored separately from stockout‑censored sales — so forecast quality and the cost of censoring are both directly measurable.
- **Controlled benchmarking.** Every effect (seasonality, promotions, supplier delays, events) can be toggled, enabling honest ablations and sensitivity analysis.
- **Safe, reproducible experimentation.** No PII, no licensing constraints; a single seed reproduces the entire dataset.
- **Generalization strategy.** The same pipeline runs on an independently generated instance today, and — via the external‑data adapter — on a real retail dataset in future work (see §13).

</details>

### 🔀 Synthetic vs. Real Data — what actually differs

This project is built and evaluated on the **synthetic** dataset. A **real** retail dataset is the intended future validation target (via the adapter). The distinction matters, so it is stated plainly:

| Dimension | 🧪 Synthetic enterprise (used here) | 🏬 Real retail dataset (future work) |
|---|---|---|
| **Ground‑truth demand** | **Known** — true latent demand is stored separately from stockout‑censored sales | **Unknown** — only observed (censored) sales exist; no demand oracle |
| **Reproducibility** | Fully regenerable from a single master seed | A fixed historical snapshot; not regenerable |
| **Coverage** | Complete ERP — demand, inventory, POs, shipments, returns, promotions, holidays, weather | Usually **partial** (often sales only); covariates missing or siloed |
| **Effect control** | Every driver (seasonality, promo, weather, events) is toggleable → clean ablations & sensitivity | Effects are **entangled** and uncontrolled |
| **Data quality** | Imperfections are **injected and logged**, so validation can be scored | Messiness is real but **unlabeled** — no defect ground truth |
| **Distribution** | **Designed** and calibrated to targets (e.g. revenue reconciled to ±5%) | Whatever the market produced — drift, shocks, regime changes |
| **Availability / legal** | No PII, no licensing constraints, generated on demand | Proprietary; privacy and licensing constraints |
| **Role in this project** | The controlled **benchmark** the platform is built and tested on | The **generalization target** consumed through `dfai.realdata.adapter` |

**How the two are bridged.** The data layer is **contract‑first**: the synthetic generator and the real‑data adapter emit the *same schema*, so the identical feature/forecasting/optimization pipeline runs on either — "swap only the data source." Today that swap is demonstrated across independent **synthetic** instances (§13); the adapter (`dfai.realdata.adapter`) maps an external sales frame onto the schema, filling covariates the real source lacks (holiday/weather) with neutral stubs and computing ABC/XYZ.

> ⚠️ **Honest scope:** results reported in this README are on synthetic data. Because real data has *no latent‑demand oracle*, the censoring‑aware evaluation (train on observed, score against true demand) is only fully possible on synthetic data — on real data the target becomes observed sales. **Validation on an actual external retail dataset remains future work (§15).**

---

## 13. 🔁 Generalization

The forecasting pipeline was **validated across independently generated synthetic enterprise instances using frozen models** — the identical, unchanged pipeline was re‑run on a second dataset produced with a different master seed:

| Instance | LightGBM WAPE | Improvement vs seasonal‑naive |
|---|---:|---:|
| `v0.3` (primary) | 0.332 | **34.8%** |
| Independent instance (seed 777) | 0.354 | **35.0%** |

The improvement over the baseline is **stable across independently generated instances**, indicating the *architecture* is not overfit to a single data realization.

> ⚠️ **Scope of this claim.** This is generalization across **synthetic** instances of the same designed schema — *not* a claim of generalization to real‑world data. **Validation on an external, real retail dataset is future work** (§15). An adapter (`dfai.realdata.adapter`) that maps a raw external sales frame onto the platform schema is provided so the identical pipeline can consume real data ("swap only the data source").

---

## 14. 🧠 Engineering Decisions

<details>
<summary><b>Why these choices (expand)</b></summary>

- **Why a synthetic enterprise?** Known ground truth + controllability + reproducibility, with a real‑data adapter as the bridge to production data.
- **Why LightGBM (global model)?** Dominant on tabular retail demand (M5‑style), fast, handles categoricals and missing values, scales to millions of rows on a laptop, and pairs cleanly with SHAP. A tweedie objective suits over‑dispersed, intermittent count demand.
- **Why a process simulator (not independent sampling)?** So imperfections (stockouts, lost sales, supplier delays) *emerge* from interacting operating policies and satisfy hard invariants like the inventory‑balance identity.
- **Why forecast‑error‑driven safety stock?** Because a good forecast shrinks the error distribution below raw demand variability — the textbook mechanism by which forecasting reduces inventory at equal service.
- **Why FastAPI?** Typed, async, auto‑generated OpenAPI docs, minimal boilerplate — an ideal thin serving layer over precomputed artifacts.
- **Why Streamlit + Plotly?** Fastest path to an interactive executive dashboard without a separate frontend stack.
- **Why Optuna / SHAP / MLflow?** Standard, interoperable OSS for tuning, explainability, and tracking — the reproducibility trio.
- **Why a modular `src/` package + config‑driven design?** Clean module boundaries, testability, and "config over code" (no magic numbers) so the enterprise is fully described by `configs/base.yaml`.
- **Why Python 3.11+?** Built and tested on Python 3.14 (numpy 2.5 / pandas 3.0 / pyarrow 25); `requires-python >= 3.11` for broad wheel compatibility.

</details>

---

## 15. 🗺️ Future Work

- [ ] Validate on an **external, real retail dataset** through the provided adapter (Phase F production)
- [ ] **DVC** for data/artifact versioning
- [ ] **Model registry** + automated promotion in MLflow
- [ ] **Prophet** statistical benchmark in the ladder
- [ ] **LSTM / Temporal Fusion Transformer** deep‑learning benchmarks
- [ ] **Per‑SKU newsvendor** service‑level optimization (total‑cost minimization)
- [ ] Explicit **promotion / cross‑product** features in the feature store
- [ ] **Kubernetes / cloud** deployment of the API and dashboard

---

## 16. 🎤 Interview Talking Points

**What this project demonstrates**

- **Machine Learning** — a benchmarked global gradient‑boosted forecaster (−34.8% WAPE vs a strong baseline), tuned and explained.
- **Time Series** — leakage‑safe lag/rolling features, temporal hold‑out evaluation, per‑ABC/XYZ segmentation, intermittent‑demand awareness (WAPE > MAPE).
- **Inventory Optimization** — EOQ / reorder point / safety stock, forecast‑error‑driven policy, KPI simulation in currency.
- **Simulation** — an operating‑process generator with known ground truth and hard invariants (inventory identity, censoring).
- **Software Engineering** — modular `src/` package, config‑driven design, deterministic seeding, clean CLIs, ruff‑linted.
- **Testing** — 102 tests including property‑style invariants and defect‑recovery scoring.
- **MLOps** — Optuna, SHAP, MLflow, reproducibility manifest, GitHub Actions CI, Docker.
- **Serving & Visualization** — FastAPI service and a Streamlit executive dashboard.
- **Data & Product Sense** — the deliverable is *prioritized inventory actions with rupee impact*, not just an error metric.

> *"I designed a synthetic retail enterprise with known ground‑truth demand, built a validation gate that scores its own precision/recall, trained a LightGBM forecaster that beats baselines by ~35%, and used it to drive inventory optimization that cuts working capital ~9% at equal service — then re‑ran the frozen pipeline on an independently generated instance and reproduced the gain."*

---

## 17. 🙏 Acknowledgements

Built as a design‑first flagship engineering project. Standard open‑source tooling gratefully used: **NumPy, pandas, PyArrow, pydantic, scikit‑learn, LightGBM, Optuna, SHAP, MLflow, FastAPI, Streamlit, Plotly, pytest, ruff**. The four design specifications in [`docs/`](docs/) were authored before implementation and drive the system.

---

## 18. 📄 License

This repository does **not** yet include a `LICENSE` file. Before any public release, add one — **MIT** is recommended for a portfolio project:

```text
MIT License — add a LICENSE file at the repository root.
```

Until then, all rights are reserved by the author.

---

<div align="center">

**⭐ If this project is useful or interesting, consider starring the repository.**

*Designed before it was coded. Every number ties to a reproducible run.*

</div>
