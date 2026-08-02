# Project Design & Architecture Blueprint — v1.0

> **Master design document.** Every implementation phase references this file. If code and this document disagree, either the code is wrong or this document must be revised through a deliberate change — never silently.

| | |
|---|---|
| **Project** | Intelligent Demand Forecasting & Inventory Optimization Platform |
| **Codename** | `DemandForecastingAI` |
| **Domain** | Retail Supply Chain |
| **Version** | 1.1 (design frozen; scale reconciled with Document 2) |
| **Status** | Phase A — Design |
| **Author** | Project owner |
| **Last updated** | 2026-07-25 |

---

## Table of Contents

1. [Project Vision](#1-project-vision)
2. [Business Problem](#2-business-problem)
3. [Success Criteria](#3-success-criteria)
4. [Scope](#4-scope)
5. [Functional Requirements](#5-functional-requirements)
6. [Non-Functional Requirements](#6-non-functional-requirements)
7. [System Architecture](#7-system-architecture)
8. [Enterprise Data Model](#8-enterprise-data-model)
9. [Synthetic Company Specification](#9-synthetic-company-specification)
10. [Technology Stack](#10-technology-stack)
11. [Phase-wise Roadmap](#11-phase-wise-roadmap)
12. [Evaluation Framework](#12-evaluation-framework)
13. [Resume Outcomes](#13-resume-outcomes)

---

## 1. Project Vision

Build a **configurable synthetic retail enterprise** as a controlled benchmark, then run a full demand-forecasting and inventory-optimization pipeline on it. The same pipeline is later re-pointed at a **real retail dataset** to prove it generalizes. The platform does not merely predict demand — it **recommends inventory actions and quantifies their business impact in currency**.

**One-sentence pitch (interview version):**

> "I designed a configurable synthetic retail enterprise to benchmark forecasting and inventory policies under controlled conditions, validated the pipeline, then applied the identical architecture to a real retail dataset and compared both forecasting accuracy and operational KPIs. The system recommends inventory actions and quantifies their cost impact — it doesn't just predict."

**Why this is a flagship, not an assignment:**

- It starts from a **designed data-generating process**, so ground truth is known and every model claim is falsifiable.
- It closes the loop from **forecast → decision → business KPI in dollars**, not just error metrics.
- It demonstrates **generalization** (synthetic → real) with a frozen pipeline.
- It is **production-shaped**: data validation, MLOps, API, dashboard, containerization.

---

## 2. Business Problem

A mid-size omni-channel retailer holds inventory across multiple warehouses for hundreds of SKUs. Two failure modes cost money:

- **Under-stocking** → stockouts → lost sales + eroded service level + customer churn.
- **Over-stocking** → excess holding cost + tied-up working capital + obsolescence.

The planning team currently reacts with spreadsheets and rules of thumb (e.g., "reorder when stock < 2 weeks of average sales"). This ignores seasonality, promotions, weather, supplier lead-time variability, and demand volatility per SKU.

**The problem to solve:** produce **accurate, SKU-×-warehouse-level daily demand forecasts**, and convert them into **optimal inventory decisions** (how much to hold, when to reorder, how much safety stock) that minimize total cost subject to a target service level.

**Stakeholders / users:**

| User | Primary need from the platform |
|---|---|
| Supply Chain Planner | Accurate forecasts + reorder recommendations |
| Inventory Manager | Safety stock, reorder points, stock health per SKU |
| Warehouse Manager | Warehouse-level demand + inbound POs |
| Procurement Team | Supplier lead times, order quantities (EOQ), PO timing |
| Operations Head | Service level, fill rate, stockout trends |
| CXO Dashboard | Working capital, holding cost, inventory turns, $ impact |

---

## 3. Success Criteria

Two tiers: **model quality** and **business impact**. Targets are *defensible goals*, not guaranteed results — final results get compared against them.

### 3.1 Model quality targets

| Metric | Target | Notes |
|---|---|---|
| Forecast MAPE (aggregate) | < 10% | On top-volume SKUs; report weighted MAPE |
| Forecast WAPE | < 12% | More robust than MAPE for intermittent demand |
| RMSE (per SKU class) | Baseline − ≥ 20% | Improvement over naïve baseline |
| Bias (mean error) | within ±5% | No systematic over/under-forecasting |

### 3.2 Business impact targets

| KPI | Target |
|---|---|
| Service Level | > 97% |
| Fill Rate | > 98% |
| Stockout reduction vs. baseline policy | > 20% |
| Holding-cost reduction vs. baseline policy | > 15% |
| Inventory turns | > 5 |
| Working-capital reduction | quantified in currency |

### 3.3 The governing comparison

Every result is reported as **Baseline vs. Optimized**, on **both** synthetic and real data:

| Metric | Synthetic (baseline) | Synthetic (optimized) | Real (baseline) | Real (optimized) |
|---|---|---|---|---|
| MAPE | ✓ | ✓ | ✓ | ✓ |
| RMSE | ✓ | ✓ | ✓ | ✓ |
| Service Level | ✓ | ✓ | ✓ | ✓ |
| Holding Cost ($) | ✓ | ✓ | ✓ | ✓ |
| Stockout Rate | ✓ | ✓ | ✓ | ✓ |

The **baseline** is a simple, honest policy (naïve/seasonal-naïve forecast + fixed reorder rule). Beating a real baseline is the whole point; a project with no baseline can't defend its numbers.

---

## 4. Scope

### 4.1 In scope

- Synthetic retail enterprise (entities + relationships).
- 3 years of daily, SKU-×-warehouse demand with realistic effects (seasonality, promotions, holidays, weather, supplier delays, demand spikes, stockouts).
- Data validation as an enterprise data-engineering task.
- EDA + feature engineering.
- Baseline + advanced forecasting models with explainability and error analysis.
- Inventory optimization: EOQ, reorder point, safety stock, ABC/XYZ.
- Recommendation engine translating forecasts → actions → $ impact.
- Evaluation framework (model + business KPIs).
- Dashboard (executive + forecast + inventory + scenario simulator).
- FastAPI backend + Docker deployment.
- MLOps: experiment tracking, data/model versioning, CI.
- Validation on one real public retail dataset with the **frozen** pipeline.

### 4.2 Out of scope (v1)

- Real-time streaming ingestion (batch/daily only).
- Multi-echelon network optimization across DCs → stores (single-echelon: warehouse ↔ demand).
- Price optimization / markdown optimization (demand is modeled, price is an input, not optimized).
- Live procurement integration with external ERP/supplier APIs.
- Deep-learning sequence models (LSTM/Transformers) — deferred to a stretch phase; gradient-boosting + statistical models cover v1.

### 4.3 Scope guardrails

- **No Kaggle dataset first.** The synthetic company is built before any real data touches the pipeline.
- **No jumping to XGBoost.** A baseline is established before advanced models.
- **No Streamlit before the model.** Dashboard consumes a working pipeline.
- **No FastAPI before the model.**
- **No hyperparameter tuning before a baseline exists.**

---

## 5. Functional Requirements

Grouped by the 11 modules. `FR-<module>.<n>`.

### Module 1 — Synthetic ERP Data Generator
- FR-1.1 Generate all master-data entities (warehouses, products, categories, suppliers, customers) from a **single config file** (seeded, reproducible).
- FR-1.2 Generate 3 years of daily transactional demand per SKU × warehouse.
- FR-1.3 Inject configurable effects: trend, weekly/yearly seasonality, promotions, holidays, weather, supplier lead-time variability, demand spikes, and resulting stockouts.
- FR-1.4 Emit **latent ground-truth demand** separately from **observed sales** (censored by stockouts) — this is what makes the benchmark honest.
- FR-1.5 Deterministic given a seed; fully re-runnable.

### Module 2 — Data Validation
- FR-2.1 Schema validation (types, ranges, non-null constraints).
- FR-2.2 Referential integrity across foreign keys.
- FR-2.3 Business-rule checks: inventory balance identity, non-negative stock, demand ≥ 0, sales ≤ demand when in stock.
- FR-2.4 Duplicate / invalid-date detection.
- FR-2.5 A validation report artifact (pass/fail + row-level diagnostics).

### Module 3 — EDA
- FR-3.1 Demand distributions per SKU class, seasonality decomposition, ADF stationarity, autocorrelation.
- FR-3.2 Promotion uplift, holiday effects, weather correlation, stockout frequency.
- FR-3.3 ABC (revenue) and XYZ (variability) segmentation profile.

### Module 4 — Feature Engineering
- FR-4.1 Calendar features (day-of-week, month, holiday flags, promo flags).
- FR-4.2 Lag features and rolling statistics (mean/std over 7/14/28/91 days).
- FR-4.3 Exogenous features (weather, price, promotion depth, lead time).
- FR-4.4 **Leakage-safe**: all features computed with strictly past information; time-ordered splits.

### Module 5 — Forecasting
- FR-5.1 Baseline models: naïve, seasonal-naïve, moving average.
- FR-5.2 Statistical: ETS / Prophet.
- FR-5.3 ML: LightGBM / XGBoost / CatBoost global models.
- FR-5.4 Multi-horizon forecast (e.g., 1–28 days) with prediction intervals.
- FR-5.5 Hyperparameter tuning (Optuna) **after** baseline.
- FR-5.6 Explainability (SHAP) + structured error analysis by SKU class.

### Module 6 — Inventory Optimization
- FR-6.1 EOQ per SKU × warehouse.
- FR-6.2 Reorder point using forecast + lead-time demand.
- FR-6.3 Safety stock from forecast-error distribution + target service level (z-based and/or empirical).
- FR-6.4 ABC/XYZ-driven differentiated policies.
- FR-6.5 Total-cost model: holding + ordering + stockout.

### Module 7 — Recommendation Engine
- FR-7.1 Per-SKU action: order / hold / reduce, with quantity and timing.
- FR-7.2 Quantify expected **$ impact** and service-level effect of each recommendation.
- FR-7.3 Prioritized action list (by $ impact) for planners.

### Module 8 — Dashboard
- FR-8.1 Executive view (KPIs, working capital, turns, $ impact).
- FR-8.2 Forecast view (per SKU/warehouse, actual vs. forecast, intervals).
- FR-8.3 Inventory view (stock health, reorder alerts, ABC/XYZ).
- FR-8.4 Scenario simulator (change lead time / service target / promo, see KPI deltas).

### Module 9 — FastAPI
- FR-9.1 `/forecast` endpoint (SKU, warehouse, horizon → forecast + interval).
- FR-9.2 `/recommend` endpoint (SKU/warehouse → inventory action + $ impact).
- FR-9.3 `/kpis` endpoint (aggregate business metrics).
- FR-9.4 OpenAPI docs, input validation (Pydantic), health check.

### Module 10 — Evaluation
- FR-10.1 Backtesting harness (rolling-origin / expanding window).
- FR-10.2 Model metrics + business-KPI simulation from forecasts.
- FR-10.3 Baseline-vs-optimized comparison tables (synthetic + real).

### Module 11 — MLOps
- FR-11.1 Experiment tracking (MLflow).
- FR-11.2 Data + model versioning (DVC).
- FR-11.3 Reproducible pipeline (config-driven, seeded).
- FR-11.4 CI (GitHub Actions): lint + tests + validation on PR.

---

## 6. Non-Functional Requirements

| Category | Requirement |
|---|---|
| **Reproducibility** | Every run deterministic given a seed + config. Same input → same output. |
| **Configurability** | Synthetic company fully described by config; no magic numbers in code. |
| **Performance** | Full 3-year data generation < 5 min on a laptop; batch forecast for all SKUs < 10 min. |
| **Scalability** | Global models (one model, many series) to handle 100s–1000s of SKUs without per-SKU model sprawl. |
| **Testability** | Unit tests for generators, validators, feature transforms, inventory math; property-based tests for invariants (e.g., inventory identity). |
| **Explainability** | SHAP for models; every recommendation traceable to inputs. |
| **Maintainability** | Clear module boundaries, typed interfaces, docstrings, no notebook-only logic in production path. |
| **Portability** | Runs identically via Docker; no OS-specific assumptions. |
| **Data integrity** | Validation gate must pass before modeling; failing data blocks the pipeline. |
| **Documentation** | This blueprint + data dictionary + ER diagram + architecture kept in sync with code. |

---

## 7. System Architecture

### 7.1 Layered view

```
                    ┌─────────────────────────────────────────────┐
                    │              PRESENTATION LAYER              │
                    │   Streamlit Dashboard   │   FastAPI (REST)   │
                    │  exec / forecast /      │  /forecast         │
                    │  inventory / scenario   │  /recommend /kpis  │
                    └───────────────┬─────────────────┬───────────┘
                                    │                 │
                    ┌───────────────▼─────────────────▼───────────┐
                    │              APPLICATION LAYER               │
                    │  Recommendation Engine  │  Scenario Simulator│
                    └───────────────┬──────────────────────────────┘
                                    │
       ┌────────────────────────────▼────────────────────────────┐
       │                     ML / OPTIMIZATION LAYER               │
       │  Forecasting service   │   Inventory optimizer            │
       │  (baseline→ML+tuning)  │   (EOQ / ROP / safety stock)     │
       │  Evaluation & backtest │   ABC-XYZ segmentation           │
       └────────────────────────────┬────────────────────────────┘
                                    │
       ┌────────────────────────────▼────────────────────────────┐
       │                    FEATURE / DATA LAYER                   │
       │  Feature store (engineered)  │  Validation gate           │
       │  EDA artifacts               │  Data contracts            │
       └────────────────────────────┬────────────────────────────┘
                                    │
       ┌────────────────────────────▼────────────────────────────┐
       │                        SOURCE LAYER                       │
       │  Synthetic ERP Generator (config-driven)  ──►  Parquet    │
       │  Real dataset adapter (same schema)       ──►  Parquet    │
       └───────────────────────────────────────────────────────────┘

       Cross-cutting: MLOps (MLflow tracking, DVC versioning, config, seeds, CI)
```

### 7.2 Key architectural decisions

- **Contract-first data layer.** The synthetic generator and the real-data adapter both emit the **same schema** (the tables in §8). This is what lets Phase F swap *only the data source* and keep everything else frozen.
- **Global forecasting models.** One model over all series with SKU/warehouse as features — scales to 100s–1000s of series and shares statistical strength across SKUs.
- **Forecast → simulation → KPI.** Business KPIs are produced by *simulating an inventory policy* driven by the forecast, not asserted. This is how we get honest $ numbers.
- **Latent demand vs. observed sales.** The generator records true demand and censored sales separately; models train to recover latent demand, and we can measure how well.
- **Config over code.** Every entity count, effect size, and policy parameter lives in config; code is generic.

### 7.3 Repository structure

```
DemandForecastingAI/
├── docs/
│   ├── 00_Project_Design_Blueprint.md   ← this file (master)
│   ├── Project_Charter.md
│   ├── Business_Requirements.md
│   └── Scope.md
├── design/
│   ├── Architecture.md
│   ├── Database.md
│   ├── Data_Dictionary.md
│   └── ER_Diagram.md
├── synthetic_data/          ← generator config + outputs
├── data/                    ← real-dataset landing (Phase F)
├── src/
│   ├── generator/           ← Module 1
│   ├── validation/          ← Module 2
│   ├── eda/                 ← Module 3
│   ├── features/            ← Module 4
│   ├── forecasting/         ← Module 5
│   ├── inventory/           ← Module 6
│   ├── recommend/           ← Module 7
│   ├── evaluation/          ← Module 10
│   ├── api/                 ← Module 9
│   └── dashboard/           ← Module 8
├── tests/
├── configs/
├── notebooks/               ← exploration only, never production logic
├── .github/workflows/       ← CI (Module 11)
├── dvc.yaml                 ← data/model versioning (Module 11)
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
└── README.md
```

> Note: there is **no `models/` folder yet** at design time — trained artifacts are produced and versioned by the pipeline (DVC/MLflow), not hand-placed.

---

## 8. Enterprise Data Model

> **ℹ Elaborated in Document 2 §14–§15.** The schema below is the original high-level contract. [Document 2 — Synthetic Enterprise Design](02_Synthetic_Enterprise_Design.md) §14–§15 defines the **full, authoritative** star schema (dimension + fact tables, keys, indexes, cardinalities, expected row counts, per-column validation), adding `dim_subcategory`, `dim_customer_segment`, `dim_holiday_calendar`, `dim_weather`, `fact_shipment`, `fact_returns`, and richer columns. Where the two differ, **Document 2 governs.**

### 8.1 ER diagram (logical)

```
  CATEGORY 1───∞ PRODUCT ∞───1 SUPPLIER
                   │
                   │ 1
                   │
                   ∞
  WAREHOUSE 1───∞ INVENTORY_SNAPSHOT
       │            
       │ 1          
       ├──────────∞ SALES  ∞───1 PRODUCT
       │                       (+ CUSTOMER, PROMOTION, CALENDAR)
       │ 1
       └──────────∞ PURCHASE_ORDER ∞───1 SUPPLIER
                         │
                         ∞
                    PO_LINE ∞───1 PRODUCT

  CALENDAR 1───∞ SALES        (date dimension: holiday, weekday, season)
  WEATHER  1───∞ SALES        (date × warehouse region)
  PROMOTION 1──∞ SALES
  CUSTOMER 1───∞ SALES
```

### 8.2 Tables (contract shared by synthetic + real)

**Dimension / master tables**

- **`category`** — `category_id (PK)`, `name`, `abc_default`, `shelf_life_days`
- **`supplier`** — `supplier_id (PK)`, `name`, `region`, `avg_lead_time_days`, `lead_time_std_days`, `reliability` (on-time %)
- **`product`** — `product_id (PK)`, `sku`, `category_id (FK)`, `supplier_id (FK)`, `unit_cost`, `unit_price`, `weight_kg`, `abc_class`, `xyz_class`, `launch_date`
- **`warehouse`** — `warehouse_id (PK)`, `name`, `region`, `capacity_units`, `holding_cost_rate` (annual % of unit cost)
- **`customer`** — `customer_id (PK)`, `segment`, `region`, `channel` (online/store)
- **`calendar`** — `date (PK)`, `weekday`, `week`, `month`, `year`, `is_holiday`, `holiday_name`, `season`
- **`weather`** — `date (FK)`, `region`, `temp_c`, `precip_mm`, `weather_index` (PK = date+region)
- **`promotion`** — `promo_id (PK)`, `product_id (FK)`, `start_date`, `end_date`, `discount_pct`, `channel`

**Fact / transactional tables**

- **`demand_truth`** — `date`, `product_id`, `warehouse_id`, `latent_demand` — *ground truth, hidden from models* (PK = date+product+warehouse)
- **`sales`** — `date`, `product_id`, `warehouse_id`, `customer_id (FK)`, `units_sold`, `unit_price`, `promo_id (FK, nullable)`, `channel` — *observed, censored by stock*
- **`inventory_snapshot`** — `date`, `product_id`, `warehouse_id`, `opening_stock`, `received`, `sold`, `closing_stock`, `stockout_flag`
- **`purchase_order`** — `po_id (PK)`, `supplier_id (FK)`, `warehouse_id (FK)`, `order_date`, `expected_date`, `received_date`, `status`
- **`po_line`** — `po_id (FK)`, `product_id (FK)`, `order_qty`, `received_qty` (PK = po_id+product_id)

### 8.3 Core invariants (enforced by Module 2)

1. **Inventory identity:** `closing_stock = opening_stock + received − sold` (per SKU × warehouse × day).
2. **Non-negativity:** stock ≥ 0, demand ≥ 0, prices/costs > 0.
3. **Censoring:** `units_sold ≤ latent_demand`; when `stockout_flag = 1`, `units_sold ≤ available_stock`.
4. **Referential integrity:** every FK resolves.
5. **Temporal:** `order_date ≤ expected_date`, `received_date ≥ order_date`, sales dates within launch_date..end-of-horizon.

---

## 9. Synthetic Company Specification

> **⚠ Superseded by Document 2 (§0.2).** This section's original v1.0 figures (200 SKUs / 10 warehouses / 20 suppliers / 5 categories) were **scaled up** and are now defined authoritatively in [Document 2 — Synthetic Enterprise Design](02_Synthetic_Enterprise_Design.md). The figures below are updated to match. Where any detail conflicts, **Document 2 is the single source of truth.**

The modeled enterprise is **BharatMart Retail Corporation** — a fictional pan-India omni-channel retailer (group revenue ~₹52,000 Cr); this project models its **General Merchandise & Packaged Foods business unit** (~₹6,500 Cr/yr). All numbers are **config defaults** (tunable). Full company/strategy detail: Document 2 §1.

```
                        RETAIL COMPANY
                              │
        ┌─────────────┬───────┼────────┬──────────────┐
        │             │       │        │              │
   15 WAREHOUSES  300 PRODUCTS  30 SUPPLIERS   5 REGIONS / 4 SEGMENTS
        │  10 CATEGORIES / 50 SUBCATEGORIES  │        │
        └───────────────┬──────────┴────────────────┘
                        │
              3 YEARS DAILY DEMAND
     (300 SKUs × 15 warehouses × 1,096 days = 4,500 series)
                        │
     ┌──────────┬───────┼────────┬───────────┬──────────┐
  seasonality  promos  holidays  weather   supplier   demand
   + trend                              lead-time var  spikes → stockouts
```

### 9.1 Dimensions (defaults)

| Entity | Count | Notes |
|---|---:|---|
| Warehouses | **15** | 1 national mother DC + 14 regional; differ in capacity, cold capability, holding-cost rate (Doc 2 §5) |
| Regions | **5** | North, South, East, West, Central India (Doc 2 §1) |
| Categories | **10** | Span ambient/chilled/frozen, fast/slow movers, high/low seasonality (Doc 2 §4.2) |
| Subcategories | **50** | 5 per category |
| Products (SKUs) | **300** | ~30 per category; mixed price/velocity; ABC×XYZ emergent (Doc 2 §4) |
| Suppliers | **30** | 8 countries (domestic + import); differ in lead time, reliability, risk (Doc 2 §6) |
| Customer segments | **4** | Urban Premium / Urban Value / Semi-Urban / Rural; aggregated to warehouse grain (Doc 2 §7.4) |
| Time span | **3 years** | Daily granularity; 1,096 days (2023-01-01 … 2025-12-31; 2024 leap year) |
| Series (SKU×WH) | **4,500** | 300 × 15 |

Approximate data volumes (Doc 2 §16): ~3.0M sales rows, ~4.93M inventory-snapshot rows, ~4.93M ground-truth demand rows, ~200k purchase orders, ~500k shipments.

### 9.2 Demand-generating process (per SKU × warehouse × day)

Summarized here; **fully specified in Document 2 §7 and formalized in §19.** Expected demand is a **multiplicative composition** of a base level and dimensionless effect multipliers, realized via an **over-dispersed Negative Binomial** count draw (chosen over Poisson to match real retail over-dispersion, which also makes XYZ classes emerge):

`λ = base × trend × weekly × yearly × monthly × promo × holiday × weather × price × cross × region × marketing × econ × lifecycle × stockout_history × event`, then `latent_demand ~ NegBinomial(mean=λ, dispersion=r)`.

| Effect | How it's modeled |
|---|---|
| **Base level** | Per-SKU intercept; category- and velocity-dependent (fast/medium/slow movers) |
| **Trend** | Mild long-term growth/decline per SKU; some SKUs launched mid-horizon |
| **Weekly seasonality** | Day-of-week multipliers (weekend lift for some categories) |
| **Yearly seasonality** | Category-specific annual curve (Seasonal + Apparel strongest) |
| **Promotions** | Discount → demand uplift with diminishing returns; scheduled per SKU |
| **Holidays** | Country holiday calendar; category-specific lift/dip |
| **Weather** | Temp/precip index shifts demand for weather-sensitive categories |
| **Demand spikes** | Rare stochastic shocks (viral/bulk buys) |
| **Noise** | Overdispersed count noise → XYZ variability classes emerge naturally |

### 9.3 Supply / inventory process

- Each warehouse starts with seeded stock; a **baseline reorder policy** drives POs during generation so stockouts arise organically.
- Supplier **lead time** is random (`avg ± std`), with occasional **delays** → late receipts → stockouts.
- **Stockouts censor sales:** observed `units_sold = min(latent_demand, available_stock)`. The gap (lost sales) is recoverable only from `demand_truth`.

### 9.4 Why record latent demand separately

Real retailers only see censored sales and mistake stockouts for low demand. By storing `demand_truth`, we can (a) train/evaluate against real demand, (b) demonstrate the cost of censoring, and (c) show our recommendations reduce lost sales — a genuinely sophisticated, interview-worthy detail.

---

## 10. Technology Stack

**Frozen for v1.** Changing this later requires a documented decision.

| Layer | Tools |
|---|---|
| Language | Python 3.11 |
| Data | Pandas, NumPy, PyArrow/Parquet |
| Validation | Pandera (schema) + custom business-rule checks |
| Statistical models | Prophet, statsmodels (ETS/ARIMA) |
| ML models | LightGBM, XGBoost, CatBoost, scikit-learn |
| Tuning | Optuna |
| Explainability | SHAP |
| Experiment tracking | MLflow |
| Data/model versioning | DVC |
| API | FastAPI + Pydantic + Uvicorn |
| Dashboard | Streamlit + Plotly |
| Storage | Parquet on disk (v1); PostgreSQL optional for serving |
| Packaging / deploy | Docker + docker-compose |
| CI | GitHub Actions |
| Testing | pytest + hypothesis (property-based) |
| Quality | ruff (lint) + black (format) + mypy (types) |

---

## 11. Phase-wise Roadmap

Mapped to your 6-week milestone plan. Each phase produces a concrete, reviewable artifact.

| Phase | Focus | Key deliverables | Modules | Week |
|---|---|---|---|---|
| **A — Design** | This blueprint | Blueprint v1.0, ER, data dictionary, eval plan | — | 1 |
| **B — Synthetic Enterprise** | Master data | Entities + config; `product/warehouse/supplier/...` tables | 1 | 2 |
| **C — Synthetic Data Generator** | Transactions | 3-yr demand/sales/inventory/PO; latent-demand ground truth | 1 | 2 |
| **— Validation** | Trust the data | Validation gate + report; all invariants pass | 2 | 2 |
| **D — ML Pipeline** | Modeling | EDA → features → baseline → advanced → tuning → SHAP → error analysis | 3,4,5 | 3–4 |
| **E — Inventory Optimization** | Decisions | EOQ, ROP, safety stock, ABC/XYZ, total-cost model | 6,7 | 5 |
| **— Evaluation** | Prove it | Backtest harness, baseline-vs-optimized KPIs ($) | 10 | 4–5 |
| **F — Real-data Validation** | Generalize | Real-dataset adapter; frozen-pipeline comparison table | (data layer) | 5–6 |
| **G — Dashboard & Deploy** | Ship | Streamlit app, FastAPI, Docker, MLflow/DVC, CI, docs | 8,9,11 | 6 |

**Discipline rule:** no phase starts until the previous phase's artifact is reviewed. Data must pass validation before any model is trained.

---

## 12. Evaluation Framework

### 12.1 Forecast evaluation

- **Backtesting:** rolling-origin (expanding window). Multiple origins, multi-horizon (1–28 days). No future leakage — features strictly past.
- **Metrics:** MAPE, WAPE, RMSE, MAE, bias (mean error), pinball loss for intervals. Report **per SKU class (ABC/XYZ)** and aggregate (volume-weighted).
- **Baselines:** naïve, seasonal-naïve, moving average. Every advanced model must beat these, reported as % improvement.

### 12.2 Business-KPI evaluation (the differentiator)

Forecasts feed an **inventory simulation** over a hold-out period. The simulator applies the recommended policy (ROP + safety stock from forecast error), processes daily demand, triggers POs with realistic lead times, and books stockouts. From the simulation we compute:

| KPI | Definition |
|---|---|
| Service Level (cycle) | % of replenishment cycles with no stockout |
| Fill Rate | units served ÷ units demanded |
| Stockout Rate | % of SKU-days in stockout |
| Holding Cost ($) | Σ avg inventory × unit cost × holding rate |
| Ordering Cost ($) | # orders × cost per order |
| Stockout Cost ($) | lost-sales units × margin |
| **Total Cost ($)** | holding + ordering + stockout |
| Inventory Turns | COGS ÷ avg inventory |
| Working Capital ($) | avg inventory value |

### 12.3 The verdict table

Because the synthetic world has known ground truth, we can prove the pipeline works there, then repeat on real data:

| Metric | Synth Baseline | Synth Optimized | Real Baseline | Real Optimized |
|---|---|---|---|---|
| MAPE / WAPE | ✓ | ✓ | ✓ | ✓ |
| RMSE | ✓ | ✓ | ✓ | ✓ |
| Service Level | ✓ | ✓ | ✓ | ✓ |
| Fill Rate | ✓ | ✓ | ✓ | ✓ |
| Stockout Rate | ✓ | ✓ | ✓ | ✓ |
| Total Cost ($) | ✓ | ✓ | ✓ | ✓ |
| Inventory Turns | ✓ | ✓ | ✓ | ✓ |

The **story** the table tells: optimized beats baseline on both worlds → the framework generalizes.

---

## 13. Resume Outcomes

What this project lets you claim — each backed by an artifact in the repo.

- **Designed a configurable synthetic retail enterprise** (15 warehouses, 300 SKUs, 30 suppliers, 10 categories, 5 regions, 3 years daily → 4,500 series) as a controlled forecasting benchmark with **known ground-truth demand**, separating latent demand from stockout-censored sales.
- **Built an end-to-end forecasting pipeline** (baseline → LightGBM/XGBoost/CatBoost global models → Optuna tuning → SHAP explainability → structured error analysis), improving RMSE **≥ 20%** over naïve baselines and reaching **< 10% MAPE** on top-volume SKUs.
- **Converted forecasts into inventory decisions** (EOQ, reorder points, safety stock, ABC/XYZ policies) and **quantified business impact in dollars** via inventory simulation — targeting **> 97% service level**, **> 20% stockout reduction**, **> 15% holding-cost reduction**, **> 5 inventory turns**.
- **Proved generalization** by re-pointing the *frozen* pipeline at a real public retail dataset and comparing forecasting accuracy and operational KPIs (baseline vs. optimized, synthetic vs. real).
- **Shipped it production-shaped:** data-validation gate (Pandera + business invariants), MLflow experiment tracking, DVC data/model versioning, FastAPI service, Streamlit executive/forecast/inventory/scenario dashboards, Dockerized, with GitHub Actions CI.

**Interview headline:**

> "The project doesn't just predict demand — it recommends inventory actions and quantifies their business impact, and I proved the same architecture works on both a controlled synthetic enterprise and a real retail dataset."

---

## Change log

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-07-25 | Initial blueprint. Design frozen. |
| 1.1 | 2026-07-25 | Reconciled with Document 2: §8–§9 and §13 updated to authoritative enterprise scale (300 SKUs / 15 warehouses / 30 suppliers / 10 categories / 50 subcategories / 5 regions / 4 segments → 4,500 series). Document 2 §14–§15 is now the authoritative data contract. |
