# Document 3 — Synthetic Data Generator Specification

> **Document class:** Software Requirements Specification + Technical Design Document (build spec).
> **Standard:** Internal Amazon/Microsoft engineering design-doc quality. Implementation-ready: a senior engineer must be able to build the generator (Module 1) from this document without unstated architectural decisions.
> **Constraint:** Specification only — no source code, SQL, or literal pseudocode. Algorithms are expressed as ordered, natural-language steps.

| | |
|---|---|
| **Project** | Intelligent Demand Forecasting & Inventory Optimization Platform (`DemandForecastingAI`) |
| **Document** | 3 of N — Synthetic Data Generator Specification |
| **Depends on** | Document 1 (Blueprint v1.1) · Document 2 (Synthetic Enterprise Design v2.0) |
| **Implements** | Module 1 (Synthetic ERP Data Generator); milestone **v0.3** (§30 of Doc 2) |
| **Version** | 3.0 (spec frozen) |
| **Status** | Phase B/C — Generator build spec |
| **Date** | 2026-07-25 |

---

## 1. Purpose, Scope, and Position

**Purpose.** Specify exactly how the synthetic ERP data is produced: the generator's architecture, configuration, deterministic seeding, stage ordering, per-stage algorithms, output contract, performance plan, validation hooks, and acceptance criteria. This document turns the *enterprise design* (Document 2) into a *build specification*.

**Scope (in).** The synthetic data generator only — everything from a config file to a validated set of Parquet tables matching the Document 2 §14 contract, plus a defect log, event log, and run manifest.

**Scope (out).** Data validation as a scored gate (that is Module 2 / v0.4, a separate document — this doc only defines the *in-generator invariant checks* and the hand-off). EDA, features, models, optimization, dashboard, API — all downstream.

**Position in pipeline.**

> Config → **[This: Generator / Module 1]** → Parquet tables (Doc 2 §14) + logs + manifest → Data Validation (Module 2, v0.4) → EDA (v0.5) → …

**Definition of Done (v0.3).** Running the generator with a fixed seed and the default config produces the full dataset at Document 2 §16 volumes (±10%), passes every in-generator hard invariant (Doc 2 §27 V1–V12), emits the ground-truth, defect, and event logs, is byte-for-byte reproducible across two runs on the same machine, and completes within the performance budget (§9).

---

## 2. Generator Architecture

### 2.1 Design stance

The generator is a **configuration-driven process simulator** (Doc 2 §3.2), not an independent-sampler. Master data is sampled first; then transactional data **emerges** from a day-by-day simulation of the operating processes (demand → fulfillment → replenishment → transport → returns), so realistic imperfections (stockouts, lost sales, supply gaps) are *consequences*, not sprinkled artifacts. This is the single most important architectural commitment and everything below serves it.

### 2.2 Component map (sub-generators)

The generator is decomposed into cohesive sub-generators, each a pure function of its inputs + a derived sub-seed. Ownership maps to Document 2 sections.

| # | Sub-generator | Produces | Doc 2 ref |
|---|---|---|---|
| G0 | **Config loader & validator** | Validated, versioned config object | §0.5, this doc §3 |
| G1 | **Seed manager** | Master seed → deterministic per-stage/entity sub-seeds | this doc §4 |
| G2 | **Master data generator** | `dim_category`, `dim_subcategory`, `dim_product`, `dim_warehouse`, `dim_supplier`, `dim_customer_segment` | §4, §5, §6 |
| G3 | **Calendar engine** | `dim_calendar` | §14.2 |
| G4 | **Holiday engine** | `dim_holiday_calendar` | §9 |
| G5 | **Weather engine** | `dim_weather` | §10 |
| G6 | **Promotion planner** | `dim_promotion` (calendar, known in advance) | §8 |
| G7 | **Event scheduler** | Event log + overlay parameters | §18 |
| G8 | **Demand + Fulfillment simulator** (core) | `fact_demand_truth`, `fact_sales`, `fact_inventory_snapshot`; raises replenishment signals | §7, §11, §19 |
| G9 | **Procurement generator** | `fact_purchase_order`, `fact_po_line` (from G8 signals) | §3.2, §6 |
| G10 | **Transportation generator** | `fact_shipment` (from POs) | §12 |
| G11 | **Returns/loss generator** | `fact_returns`; damage/shrinkage/spoilage adjustments | §11.4 |
| G12 | **Classification pass** | ABC/XYZ labels back-written to `dim_product` | §4.4 |
| G13 | **Defect injector** | Corrupted *observable* tables + defect log | §17 |
| G14 | **Invariant checker** | In-generator hard-gate report (fail-fast) | §27 |
| G15 | **Writer & manifest** | Partitioned Parquet + run manifest | this doc §7 |

### 2.3 Key architectural decisions

**D1 — Per-series independence of the fulfillment simulation.** Each series `s=(product, warehouse)` holds its own inventory and is simulated independently over time. Consequence: G8 is **embarrassingly parallel** across 4,500 series, satisfying the performance budget, and each series is independently testable. Cross-series coupling (cannibalization `f_cross`, shared supplier capacity) is handled at well-defined seams (§6.4, §6.9), not inside the per-series loop.

- *Business:* a DC holds stock per SKU independently; replenishment is per SKU-location. *ML:* preserves the series as the atomic forecasting unit. *Software:* parallelism + isolation. *Interview:* "series-independent simulation makes generation parallel and each series a unit test."

**D2 — Online, coupled demand↔fulfillment loop.** Because latent demand includes a stockout-history decay factor (`f_stockout_history`, Doc 2 §7.2 #15) that depends on *past* realized stockouts, demand and fulfillment cannot be generated in fully separate passes. G8 runs an **online day-by-day loop**: on each day it (1) computes latent demand using state through `t−1`, (2) fulfills against on-hand stock, (3) updates inventory, (4) evaluates the replenishment policy. This makes the feedback loop first-class and correct, while the loop is bounded (decay is capped) so series never collapse to zero.

- *Interview:* "demand and inventory co-evolve online, so stockout-driven demand erosion is emergent and causal, not post-hoc."

**D3 — Two-pass classification.** ABC/XYZ classes are *emergent* (Doc 2 §4.4): G8 must run before G12 can compute revenue/CoV and back-write classes. Inventory *policy parameters* that depend on class (service-level z, review period) therefore use a **bootstrap class estimate** during simulation (from an initial warm-up window), then G12 finalizes the reported classes. The bootstrap-vs-final distinction is documented so it is not mistaken for a bug (§6.9).

**D4 — Separation of truth and observation.** `fact_demand_truth` is written by G8 and is **never** passed to G13 (defect injector) or to any downstream feature path (Doc 2 §27 V12). Defects live only on observable tables. Enforced structurally: G13's input allow-list excludes truth tables.

**D5 — Fail-fast invariants.** G14 runs hard-gate checks (Doc 2 §27 V1–V12) *before* G15 writes final outputs; any violation aborts the run with a diagnostic. Generation never emits data that violates the inventory identity or censoring.

---

## 3. Configuration System

**Purpose.** A single, versioned configuration object is the *only* source of variability. No magic numbers in code (Doc 1 NFR "config over code"). The same config + same seed ⇒ identical dataset.

### 3.1 Config format and structure

- **Format:** a hierarchical, human-readable config (YAML recommended) loaded into a typed, validated object (e.g., Pydantic-style schema) at G0. Invalid or out-of-range values fail loudly at load, before any generation.
- **Versioning:** the config carries `config_version` (e.g., `"doc2-v2.0"`) recorded in the run manifest (§7.3) and in every experiment record (Doc 2 §26).
- **Layering:** a `base` config holds Document 2's frozen defaults; optional `override` files express scenarios (Doc 2 §24 sensitivity runs) by patching keys, never by editing base.

### 3.2 Config namespaces (spec, not code)

| Namespace | Key parameters (illustrative) | Source of defaults |
|---|---|---|
| `meta` | `master_seed`, `config_version`, `horizon_start=2023-01-01`, `horizon_end=2025-12-31`, `timezone=Asia/Kolkata`, `currency=INR` | Doc 2 §0.5 |
| `scale` | `n_products=300`, `n_categories=10`, `n_subcategories=50`, `n_warehouses=15`, `n_suppliers=30`, `n_regions=5`, `n_segments=4` | Doc 2 §16 |
| `products` | cost/price/margin distributions, weight/volume params, storage-regime mix, shelf-life bands, MOQ/max-order scaling, return-rate by category, launch-date policy, base-demand velocity tiers, elasticity bands | Doc 2 §4 |
| `warehouses` | region assignment, mother-DC index, capacity sizing rule, storage-type mix, cost indices, holding-rate bands, throughput caps | Doc 2 §5 |
| `suppliers` | country mix, lead-time bands (domestic/import), std scaling, reliability/quality bands, delay/cancel probabilities, mode mapping, risk tiers, payment terms | Doc 2 §6 |
| `demand` | per-driver parameters (trend growth bands, weekly/yearly harmonics per category, monthly pay-cycle, elasticity, cross-effect magnitude, region multipliers, marketing schedule, econ index, lifecycle logistic params, stockout-decay γ and cap, NegBin dispersion `r` by velocity), global λ cap | Doc 2 §7, §19 |
| `promotions` | type frequencies, discount-depth ranges, uplift bases, caps, pull-forward fraction, festival alignment | Doc 2 §8 |
| `holidays` | national/regional calendars, ramp windows, category×region multipliers | Doc 2 §9 |
| `weather` | regional climate baselines, seasonal amplitudes, extreme-regime probabilities/durations, category sensitivities | Doc 2 §10 |
| `inventory` | service-level z by ABC, review periods, EOQ ordering cost `A`, safety-stock method, spoilage rule, damage/shrinkage rates, warm-up length | Doc 2 §11, §19 |
| `transport` | mode base rates, circuity factor, emission factors, failure probabilities | Doc 2 §12 |
| `finance` | fixed cost per order, goodwill penalty, holding-rate derivation, reconciliation tolerance ±5% | Doc 2 §13 |
| `events` | scheduled events: type, start, duration, scope, magnitude, seed | Doc 2 §18 |
| `defects` | per-type rates/caps for missing/duplicate/price-error/inventory-mismatch, logging on | Doc 2 §17 |
| `output` | target dir, Parquet partition scheme, compression, manifest options | this doc §7 |

### 3.3 Acceptance criteria (config)
- Every Document 2 frozen number appears as a config default; no such number is hard-coded elsewhere.
- Config schema rejects out-of-range/invalid values at load with a clear error.
- A scenario override changes only intended keys; base defaults are immutable.

---

## 4. Determinism & Seeding Strategy

**Purpose.** Guarantee bit-level reproducibility (Doc 1 NFR; Doc 2 §26) while keeping sub-generators independent and parallelizable.

### 4.1 Seed hierarchy

- A single `master_seed` (in `meta`) seeds a root sequence.
- The root deterministically **spawns independent child seeds** per stage and per entity via a hierarchical seed-sequence mechanism (e.g., NumPy `SeedSequence.spawn`), keyed by a stable path such as `("demand", product_id, warehouse_id)`.
- **Rule:** a sub-generator derives its randomness *only* from its assigned child seed — never from a shared global RNG. This makes each series/stage reproducible in isolation and order-independent under parallelism.

### 4.2 Consequences and rules
- **Parallel-safe:** running G8 across series in any order or thread count yields identical results, because each series' seed is a pure function of its keys, not of execution order.
- **Locally reproducible:** a single series can be regenerated for debugging by re-deriving its seed path — without regenerating the dataset.
- **Stability:** seed paths are stable strings/keys; renumbering entities must preserve mapping or the change is a documented version bump.
- **No wall-clock/OS entropy** anywhere in generation.

### 4.3 Acceptance criteria (determinism)
- Two full runs, same machine, same config+seed ⇒ identical file hashes for all outputs.
- Regenerating any single series in isolation reproduces its rows from the full run exactly.
- Changing `master_seed` changes the data but not its statistical properties (distributions within tolerance).

---

## 5. Generation Pipeline (Execution Order / DAG)

**Purpose.** Fix the stage ordering. The DAG is dictated by data dependencies and the two-pass classification (D3).

### 5.1 Stage order (topological)

1. **G0 Config load & validate** → validated config.
2. **G1 Seed manager init** → seed tree.
3. **G2 Master data** (categories → subcategories → products → warehouses → suppliers → segments; product↔supplier & product↔warehouse-compatibility resolved here).
4. **G3 Calendar** → daily date dimension for the horizon.
5. **G4 Holiday** and **G5 Weather** (both depend only on calendar + regions; independent of each other → parallelizable).
6. **G6 Promotion planner** (depends on products, calendar, holidays for festival alignment).
7. **G7 Event scheduler** (depends on config; produces overlays consumed by G8/G9/G10).
8. **G8 Demand + Fulfillment simulator** (core online loop; consumes G2–G7; produces demand_truth, sales, inventory; emits replenishment signals). *Parallel across series.*
9. **G9 Procurement** (consumes G8 signals + suppliers; produces POs/lines; groups per-series orders into supplier-warehouse POs).
10. **G10 Transportation** (consumes POs + warehouse/supplier geo; produces shipments; feeds realized inbound lead times back as the receipts G8 consumed — see §5.2 on the ordering subtlety).
11. **G11 Returns/loss** (consumes sales; produces returns and applies damage/shrinkage/spoilage already reflected in inventory identity).
12. **G12 Classification pass** (consumes full demand/sales; computes ABC/XYZ; back-writes to `dim_product`).
13. **G13 Defect injector** (consumes *observable* tables only; produces corrupted copies + defect log).
14. **G14 Invariant checker** (hard gates on the pre-defect canonical data; and structural checks on final tables).
15. **G15 Writer & manifest** (partitioned Parquet + logs + manifest).

### 5.2 Resolving the receipts/lead-time ordering subtlety

Replenishment *decisions* are made inside G8 (when inventory position ≤ reorder point), but the *realized inbound lead time* (supplier + transport, Doc 2 §6/§12/§19.4) determines *when* stock is received — which G8 needs to advance inventory. To keep G8 self-contained and online, **lead-time realization is computed inside the G8 loop at order time** using the supplier's and mode's distributions (seeded per order), and the resulting receipt date schedules a future `received` event on that series' timeline. G9/G10 then **materialize** the PO/shipment records from the order+lead-time facts G8 already produced (they serialize decisions into tables; they do not re-sample lead times). This avoids a circular dependency: G8 owns the stochastic lead time; G9/G10 record it.

- *Interview:* "the simulator owns lead-time realization so inventory is causal; the PO/shipment tables are a faithful serialization of decisions the simulator already made."

### 5.3 Acceptance criteria (pipeline)
- The DAG runs to completion with no stage reading an unproduced input.
- G12 runs strictly after G8; bootstrap vs. final class handling documented in the manifest.
- Receipts consumed by G8 exactly match shipment arrivals materialized by G10 (cross-check in G14).

---

## 6. Per-Stage Generation Algorithms

Each stage below is specified as ordered steps + the invariants it must preserve. Formulae are in Doc 2 §19 (not repeated).

### 6.1 G2 — Master data
1. Create 10 categories with storage-regime defaults, weather sensitivity, seasonality profile, return-rate default.
2. Create 50 subcategories, exactly 5 per category (FK to category).
3. Create 300 products: assign category/subcategory (target ~30/category with 20–45 imbalance); draw `unit_cost` (log-normal by category), `profit_margin` (category band), derive `selling_price = unit_cost×(1+margin)`; draw `weight_kg`/`volume_m3` (correlated log-normals); set `storage_condition` from category; draw `shelf_life_days` by regime; assign primary supplier (category-aligned) and, for prospective A-class velocity tiers, a distinct secondary supplier; scale `moq`/`max_order_qty` to velocity; set `base_demand_level` (velocity tier), `price_elasticity` (category band), `return_rate`, `launch_date` (~10% post-horizon-start), `reorder_policy` (by intended class).
4. Create 15 warehouses: assign regions (~3/region), designate exactly 1 mother DC; draw geo coordinates from real Indian city set; size `capacity_units`/`capacity_volume_m3` to regional demand (≥ P99 target inventory, §9); set storage types (all Ambient; ~60% Chilled; ~40% Frozen); set cost indices, holding rates (cold premium), throughput caps.
5. Create 4 customer segments with elasticity/promo-sensitivity/channel-mix; define per-region segment mix (used by G8 to modulate effective elasticity and promo response).
6. **Invariants:** all FKs resolve; `unit_cost < selling_price`; exactly 1 mother DC; every product storage-compatible with at least the warehouses that will stock it; A-class-intent products have a secondary supplier.

### 6.2 G3 — Calendar engine
1. Enumerate every date from `horizon_start` to `horizon_end` inclusive (1,096 days — 2024 is a leap year).
2. Derive day-of-week, week, month, quarter, year, weekend flag, month-start/end flags, season.
3. **Invariant:** contiguous daily coverage, no gaps/dupes.

### 6.3 G4 — Holiday engine / G5 — Weather engine
- **Holiday:** for each (date, region), set national holidays everywhere; place major/regional festivals on their real dates with region weighting; apply pre-event ramp and post decay windows; store a `demand_multiplier_hint` for diagnostics. Invariant: regional festivals affect only their regions.
- **Weather:** for each (date, region), generate `temp_c` (annual sinusoid by region + noise) and `precip_mm` (monsoon-seasonal, zero-inflated); run a regime state process (Normal/Rain/Winter/Summer/Storm/HeatWave/Flood) with season/region-conditioned transitions; derive `weather_index`. Extreme regimes are rare, bounded, and (for Storm/Flood) linked to G7 transport-disruption overlays. Invariant: ranges per Doc 2 §10.1; staples weather-inelastic downstream.

### 6.4 G6 — Promotion planner
1. For each promo type, schedule instances per config frequency; align Festival/Regional promos to G4 festivals; assign target scope (SKU / category / region), window, `discount_pct`, and `demand_multiplier` (bounded by category cap).
2. Enforce: no overlapping *price* promos on the same SKU; net price ≥ cost×(1+floor) except flagged loss-leaders (BOGO/Clearance).
3. Emit `dim_promotion`; also emit a per-(series, day) **active-promo lookup** and a **cross-effect map** (which substitute SKUs get `f_cross<1` when a SKU is promoted) consumed by G8.
4. Invariant: `end_date ≥ start_date`; discounts within caps; pull-forward windows registered so G8 can apply post-promo dip.

### 6.5 G7 — Event scheduler
1. Read scheduled events from config; for each, record type/start/duration/scope/magnitude/seed into the **event log**.
2. Produce overlay functions consumed downstream: demand multipliers (`f_event` per affected series/day), cost/lead-time inflators (suppliers/transport), and inventory shocks (e.g., warehouse-fire write-off at a node/day).
3. Invariant: every event logged with scope+seed; overlays are bounded; event windows tagged for evaluation carve-outs.

### 6.6 G8 — Demand + Fulfillment simulator (core)
Runs per series, online, day by day. For series `s=(p,w)` initialize warm-up inventory, bootstrap class estimate, empty in-transit schedule. For each day `t` in horizon:
1. **Compute effect multipliers** for `t` from G3–G7 lookups and series state through `t−1`: trend, weekly, yearly, monthly, promo (+pull-forward dip), holiday, weather, own-price, cross-effect, region, marketing, econ, lifecycle (from `launch_date`), **stockout-history decay** (from realized stockouts in `[t−τ, t−1]`), event.
2. **Compose intensity** `λ = base(p,w) × ∏ factors`, clip to `λ_max(p)`.
3. **Draw latent demand** `D ~ NegBin(mean=λ, dispersion=r(p))`; write `fact_demand_truth` row (with optional factor decomposition columns for diagnostics).
4. **Receive** any in-transit orders scheduled to arrive on `t` (partial per supplier quality) → increment on-hand.
5. **Fulfill:** `U = min(D, on_hand)`; `lost = D − U`; decrement on-hand by `U`; set `stockout_flag = (U < D)`.
6. **Apply losses:** damage/shrinkage daily rates; perishable spoilage for stock older than shelf life (FIFO age tracking) → write off.
7. **Write** `fact_sales` (only if `U>0` or config keeps zeros; effective price from promo state; revenue) and `fact_inventory_snapshot` (all state fields; enforce identity Doc 2 §19.3).
8. **Replenish:** compute inventory position (on-hand + in-transit); if ≤ reorder point (ROP from bootstrap class + demand/lead-time stats), create an order for quantity `Q=clip(EOQ, MOQ, min(max_order, supplier_max))`; **realize lead time** `L` (supplier Gamma + transport component + possible delay; or cancellation → no receipt, re-evaluate next review) seeded per order; schedule receipt at `t+L`; record the order decision (for G9/G10 to serialize).
9. Advance to `t+1` (opening = today's closing).
- **Invariants (every day):** inventory identity holds; on-hand ≥ 0 and ≤ capacity (normal periods); `0 ≤ U ≤ D`; `lost ≥ 0`; MOQ/max/supplier-cap on `Q`.

### 6.7 G9 — Procurement generator
1. Collect all order decisions G8 emitted (per series, with supplier, warehouse, order_date, qty, realized lead time, mode).
2. **Group** same-day orders sharing (supplier, warehouse) into a single `fact_purchase_order` header with multiple `fact_po_line` rows (2–3 lines/PO typical), setting `expected_date` (order+planned lead) and `received_date` (order+realized lead, or null if cancelled), `status`.
3. Invariant: line quantities within MOQ/max; `received_qty ≤ order_qty`; header dates ordered.

### 6.8 G10 — Transportation generator
1. For each PO (and internal mother-DC→regional transfers), create `fact_shipment` legs: compute great-circle `distance_km` from coordinates × circuity, `transport_cost` (mode base rate × distance × chargeable + fixed), `carbon_kg` (emission factor × distance × chargeable), `dispatch_date`/`arrival_date` consistent with the realized lead time G8 used, and `delay_days` from event/weather overlays.
2. Invariant: arrival ≥ dispatch; arrival matches the receipt date G8 consumed (cross-checked in G14); cost/carbon ≥ 0.

### 6.9 G11 — Returns/loss & G12 — Classification
- **Returns:** for each series, apply category `return_rate` to sales after a lag; split returned units into restocked (within shelf life → inventory increment already reflected) vs. scrapped; write `fact_returns`. Invariant: returns ≤ prior-window sales; restocked+scrapped = returned.
- **Classification (two-pass finalization):** compute annualized revenue per SKU → ABC via Pareto cut (A≈20%/B≈30%/C≈50% of SKUs); compute CoV of latent demand per series, aggregate to SKU → XYZ (X<0.5, Y 0.5–1.0, Z>1.0); back-write `abc_class`/`xyz_class` to `dim_product`. Record in the manifest the mapping between the **bootstrap** class G8 used for policy and the **final** class, so any small policy/label divergence is explained, not mistaken for a defect.

### 6.10 G13 — Defect injector
1. Operate only on **observable** tables (never `fact_demand_truth`). Per config rates, inject: missing values (non-key cells), duplicate rows, price outliers, and small inventory *report* mismatches (on a "reported" variant, keeping the canonical identity intact per Doc 2 §17.1 note).
2. Log every injection (type, table, row key, original value, seed) to the **defect log** so Module 2's precision/recall is measurable.
3. Invariant: total defect rate ≤ caps; keys/core identities preserved; demand spikes/collapse (real signal) are *not* injected here.

### 6.11 G14 — Invariant checker (fail-fast)
Run Document 2 §27 hard gates V1–V12 on the canonical (pre-defect) data and structural gates on final tables: inventory conservation, censoring, price, lead-time, capacity, MOQ/supplier-cap, referential integrity, domain/enum/range, derived-column consistency, temporal ordering, storage compatibility, ground-truth purity, and the receipts↔shipments cross-check (§5.2). Any hard failure aborts before G15 writes final outputs, printing the offending keys.

---

## 7. Output Contract

**Purpose.** Define exactly what the generator writes, so downstream modules (and the real-data adapter, Doc 1 §7.2) bind to a stable contract.

### 7.1 Tables and format
- All Document 2 §14 tables, as **Parquet**, snappy-compressed.
- **Partitioning:** large facts (`fact_demand_truth`, `fact_inventory_snapshot`, `fact_sales`) partitioned by `year` (and `warehouse_id` where it aids scan pruning). Dimensions unpartitioned.
- **Layout (under `output.dir`):** `dim/…`, `fact/…`, `logs/defect_log.parquet`, `logs/event_log.parquet`, `manifest.json`.
- Ground truth (`fact_demand_truth`) written under a clearly separated path (e.g., `fact/_truth/`) to reinforce the "not a training input" boundary (Doc 2 §27 V12).

### 7.2 Schema conformance
- Column names, types, nullability, and keys exactly match Document 2 §14. A schema descriptor is emitted alongside data for downstream contract-testing.

### 7.3 Run manifest (`manifest.json`)
Records, at minimum: `config_version`, `master_seed`, generator code version + git commit, library versions, generation timestamp, per-table row counts vs. targets (§ Doc 2 §16), defect-rate summary, event summary, ABC/XYZ final distribution, revenue-reconciliation result (±5% gate), and pass/fail of every G14 gate. The manifest is the reproducibility record consumed by MLOps (Doc 2 §26).

### 7.4 Acceptance criteria (output)
- All tables present, schema-conformant, within ±10% of §16 volumes.
- Manifest complete; reconciliation within ±5%; all hard gates green.
- Ground truth physically separated; defect + event logs present and non-empty.

---

## 8. Data Volume & 9. Performance Plan

### 8.1 Volume targets (from Doc 2 §16)
~3.0M sales, ~4.93M inventory-snapshot, ~4.93M demand-truth, ~200k POs, ~400–600k PO lines, ~500k shipments, ~300–500k returns, ~5,475 holiday & weather rows each, ~8–15k promotions.

### 9.1 Performance budget (Doc 1 NFR)
- Full generation **< 5 minutes** on a developer laptop; total compressed footprint **< ~2 GB**.
- Memory: never materialize all facts at once; stream per-series or per-partition and write incrementally.

### 9.2 Techniques (normative)
- **Parallelize G8 across the 4,500 series** (process/thread pool), exploiting per-series independence (D1) and per-series seeds (§4). Merge outputs by partition.
- **Vectorize** master-data and calendar/weather/holiday generation (array operations over dates/entities) rather than Python-level row loops.
- The per-series online loop (G8) is inherently sequential in `t` but tiny (1,095 days); vectorize within-day factor computation where possible and keep per-series state compact.
- Write incrementally to Parquet partitions to bound memory.

### 9.3 Acceptance criteria (performance)
- End-to-end run within the time and memory budget on the reference machine, recorded in the manifest.
- Parallel and serial runs produce identical outputs (determinism, §4).

---

## 10. Testing Strategy

**Purpose.** Make correctness verifiable, not assumed (Doc 1 NFR testability).

| Test class | What it checks | Examples |
|---|---|---|
| **Unit** | Each factor/sub-generator in isolation | Every demand factor returns 1.0 at neutral input; EOQ/ROP/SS match textbook cases; Gamma lead-time mean/var match params. |
| **Property-based** | Invariants over random inputs | Inventory identity holds for any seed; `0 ≤ U ≤ D`; on-hand ≥ 0; `Q∈[MOQ,max]`; FKs resolve; arrival ≥ dispatch. |
| **Golden / seed** | Reproducibility | Fixed small seed+config produces a checked-in golden hash; single-series regeneration matches full-run rows. |
| **Statistical acceptance** | Emergent structure matches intent (Doc 2 §23 "data generation" row) | Recoverable weekly/yearly seasonality; promo uplift within configured band; XYZ CoV distribution near target; sparsity ~ target (~3M non-zero sales); ABC Pareto shape. |
| **Contract** | Schema conformance | Output schema equals Doc 2 §14 descriptor; partitions present. |
| **Defect-recovery harness** | Injected-defect log usable | Defect log rows correspond to actual corruptions; ground truth uncorrupted. |

**Acceptance:** all unit/property/contract tests pass in CI (Doc 1 Module 11); statistical-acceptance report generated and within tolerances; golden-hash test guards against silent regressions.

---

## 11. Reproducibility, Versioning & 12. Risks

### 11.1 Reproducibility
Every generation run is defined by (`config_version`, `master_seed`, generator git commit, library lockfile). The manifest (§7.3) captures all of these. Re-running reproduces byte-identical outputs (§4.3). Scenario/sensitivity datasets (Doc 2 §24) are new (config-override, seed) pairs — never manual edits.

### 11.2 Versioning
- This spec: **Doc3 v3.0**. The generator implementing it targets milestone **v0.3** (Doc 2 §30). Datasets are versioned via DVC (Doc 1 Module 11); the manifest ties a dataset hash to its config+seed+code.
- A change to seed-path keys, schema, or a formula is a **breaking** version bump (documented amendment), because it changes reproducibility.

### 12.1 Risks & mitigations
| Risk | Mitigation |
|---|---|
| Demand-fulfillment feedback collapses a series to zero | Stockout-decay capped + recoverable (D2); statistical test flags dead series. |
| Multiplicative λ explodes | Per-factor lower bounds + global `λ_max` clip; range test. |
| Capacity clipping masquerades as demand stockouts | Size capacity ≥ P99 inventory in normal periods (Doc 2 §5.3); event windows exempted + tagged. |
| Generator↔optimizer leakage | Optimizer (future) never reads config/params; only observable Parquet + defect-free schema. Structural allow-lists. |
| Lead-time ordering circularity | G8 owns lead-time realization; G9/G10 serialize (§5.2); G14 cross-check. |
| Ground-truth leaks into features | Physical path separation + G13 allow-list + Doc 2 §27 V12 gate. |
| Non-reproducible parallelism | Per-key seed derivation, no shared RNG, no wall-clock entropy (§4). |
| Runtime/memory blowup | Parallel series + vectorization + incremental Parquet writes (§9). |

---

## 13. Acceptance Criteria (v0.3 Definition of Done)

The generator is **done** for v0.3 when all hold on the reference machine with default config:
1. Produces every Doc 2 §14 table at §16 volumes (±10%), plus defect log, event log, manifest.
2. Passes all Doc 2 §27 hard gates (V1–V12) via G14 before writing final outputs.
3. Ground truth physically separated and never in the observable/defect path.
4. Byte-for-byte reproducible across two runs (same config+seed); single-series regeneration matches.
5. Revenue reconciliation within ±5% (else base-demand rescaled and re-run).
6. Statistical-acceptance report shows intended seasonality/promo/ABC/XYZ/sparsity within tolerance.
7. Completes within the performance budget (<5 min, <~2 GB), recorded in the manifest.
8. All unit/property/contract/golden tests pass in CI.

---

## 14. Open Decisions (to confirm before build)

These choices were left for confirmation; defaults were proposed so silence is safe.

1. **Config format:** **YAML — CONFIRMED** (2026-07-25).
2. **Parallelism backend:** process pool via `joblib`/`concurrent.futures` (proposed) vs. Dask. *Default: `joblib` (laptop-simple); unconfirmed — safe default stands.* Dask is a §29 scale option.
3. **Zero-sales rows in `fact_sales`:** **Omit / sparse — CONFIRMED** (2026-07-25). Zeros are reconstructable from the dense series×day grid; **downstream feature code must densify per series** before computing lags/rolling stats (a leakage-safe densification note carried into Document 4/feature docs).
4. **Reported-inventory mismatch modeling (Doc 2 §17.1):** separate `reported` column/table vs. flagged rows. *Default: a `reported_closing_stock` column on a copy, canonical identity kept in the true column; unconfirmed — safe default stands.*

---

## Change log
| Version | Date | Change |
|---|---|---|
| 3.0 | 2026-07-25 | Initial Synthetic Data Generator Specification (Module 1 / v0.3). Spec frozen pending §14 confirmations. |

*End of Document 3 — Synthetic Data Generator Specification.*
