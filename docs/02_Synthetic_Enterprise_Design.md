# Document 2 — Synthetic Enterprise Design Specification

> **Document class:** Software Requirements Specification (SRS) + Technical Design Document
> **Authoring standard:** Internal Amazon/Microsoft engineering design-doc quality. Implementation-ready: a senior engineer must be able to implement the system from this document without making unstated architectural decisions.
> **Constraint:** This is a *design* document. It contains no source code, SQL, API definitions, or rendered diagrams — only specification prose and specification tables.

| | |
|---|---|
| **Project** | Intelligent Demand Forecasting & Inventory Optimization Platform (`DemandForecastingAI`) |
| **Document** | 2 of N — Synthetic Enterprise Design Specification |
| **Depends on** | Document 1 — Project Design & Architecture Blueprint v1.0 |
| **Version** | 2.0 (design frozen) |
| **Status** | Phase B — Synthetic Enterprise Design |
| **Date** | 2026-07-25 |

---

## 0. Preface, Scope, and Amendment to Document 1

### 0.1 Purpose of this document

Document 1 defined *what* we are building and *why*. Document 2 defines the **fictional enterprise the entire system operates on** — every entity, every business rule, every mathematical relationship that governs how data comes into existence. Every downstream module (EDA → Feature Engineering → Forecasting → Inventory Optimization → Simulation → Evaluation → Dashboard → Deployment) is *derived from* this specification and may not introduce business logic that is not defined here. If a downstream module needs a rule that this document does not contain, this document must be amended first.

This is deliberate. In real supply-chain ML systems, the **data-generating process is the contract**. When ground truth is known and specified, every model claim becomes falsifiable and every KPI becomes defensible. Ambiguity here propagates as silent bias everywhere downstream.

### 0.2 Formal amendment to Document 1 (scale reconciliation)

Document 1 froze an initial, deliberately conservative scale (200 SKUs, 10 warehouses, 20 suppliers, 5 categories). Document 2 **supersedes those figures** with an enterprise-grade scale, because the project's stated goal is to resemble organizations such as Amazon Retail, Walmart, Costco, Reliance Retail, D-Mart, Target, and Tesco — a scale at which "toy" cardinalities would undermine the interview narrative and the statistical realism of the forecasting problem.

| Parameter | Document 1 (v1.0) | Document 2 (v2.0 — **authoritative**) |
|---|---:|---:|
| Products (SKUs) | 200 | **300** |
| Categories | 5 | **10** |
| Subcategories | — | **50** |
| Warehouses | 10 | **15** |
| Suppliers | 20 | **30** |
| Regions | — | **5** |
| Time span | 3 years daily | **3 years daily** (unchanged) |

**Action item (RESOLVED — Document 1 v1.1, 2026-07-25):** Document 1 §8, §9, and §13 were revised to reference these figures and to defer to Document 2 §14–§15 for the full data contract. **Document 2 remains the single source of truth for enterprise scale and business rules;** the two documents are now consistent.

### 0.3 Modeling-grain clarification (single-echelon forecasting inside a multi-echelon enterprise)

The enterprise described here is a full multi-echelon network (Suppliers → Distribution Centers → Warehouses → Stores → Customers, §12). However — consistent with Document 1's stated v1 scope — **forecasting and inventory optimization operate at the `SKU × Warehouse × Day` grain.** Store- and customer-level demand is generated and then **aggregated up to the serving warehouse** to form the modeling series. Multi-echelon optimization across the full network is explicitly out of scope for v1 (a documented future extension, §29). This preserves Document 1's single-echelon commitment while allowing a realistic enterprise to sit behind it.

### 0.4 How to read the per-section design blocks

Every section carries a consistent structure so an implementer never has to guess intent:

- **Purpose / Scope / Dependencies / Inputs / Outputs** — what the section defines and what it needs.
- **Design Rationale**, expressed through four lenses for every *major* decision:
  - **Business Perspective** — why a real retailer would do this.
  - **ML Perspective** — how it affects learnability, signal, leakage, and evaluation.
  - **Software Engineering Perspective** — how it is represented, generated, and validated.
  - **Interview Perspective** — how to defend it under questioning.
- **Reason · Alternatives · Trade-offs · Future Improvements** — the decision economics.
- **Risks · Assumptions · Validation Strategy · Acceptance Criteria · Future Scalability** — the guardrails.

To keep the document implementable rather than merely voluminous, the four lenses and the decision-economics block are applied at the level of **major design decisions**, not mechanically to every scalar attribute. Attribute-level tables instead carry the six machine-checkable fields the generator and validator need: *Definition, Datatype, Allowed Values, Business Meaning, Generation Logic, Validation Rule, Expected Distribution*.

### 0.5 Global terminology and conventions (normative)

These terms are fixed for the entire project and must be used verbatim in code identifiers, column names, and documentation.

| Term | Definition |
|---|---|
| **SKU** | A single stock-keeping unit; one row of the Product Master. Identifier `product_id`. |
| **Series** | A `(product_id, warehouse_id)` pair tracked over time — the atomic forecasting unit. There are 300 × 15 = **4,500 series**. |
| **Latent demand** (`demand_truth`) | True underlying customer demand for a series on a day, *before* any stock constraint. Hidden from models. |
| **Observed sales** (`units_sold`) | Demand actually fulfilled; censored by on-hand stock. `units_sold ≤ latent_demand`. |
| **Lost sales** | `latent_demand − units_sold` during a stockout. Recoverable only from `demand_truth`. |
| **Day** | The atomic time grain. Calendar day in Asia/Kolkata (IST, UTC+05:30). |
| **Currency** | Indian Rupee (**INR, ₹**) is the base ledger currency. Multi-currency is a future extension (§29). |
| **Horizon** | The modeled span: **2023-01-01 to 2025-12-31 inclusive = 1,096 days** (2024 is a leap year, so the nominal 3×365 = 1,095 understates by one day). Other "1,095" mentions in these documents are approximations and defer to this **1,096-day** figure, which the calendar engine emits. |
| **Seed** | A single master random seed governs all stochastic generation; sub-seeds are derived deterministically per entity/table. Reproducibility is mandatory. |

**Units:** mass in kilograms (kg), volume in cubic metres (m³), distance in kilometres (km), temperature in Celsius (°C), money in INR. All rates (holding, interest, margin) are expressed as annualized decimals unless stated otherwise.

---

## Section 1 — Company Overview

**Purpose.** Establish the fictional enterprise's identity, scale, and strategy so that every downstream number is anchored to a believable business.
**Scope.** Company-level facts and strategy; not entity-level parameters (those are Sections 4–6).
**Dependencies.** §0 conventions. **Inputs.** None. **Outputs.** Company constants consumed by Financial Model (§13), Volume (§16), and Business Events (§18).

### 1.1 Company identity

| Attribute | Value |
|---|---|
| **Company name** | **BharatMart Retail Corporation** ("BharatMart") |
| **Business model** | Omni-channel retail — physical hypermarkets + e-commerce + quick-commerce, on a single unified inventory backbone. |
| **Industry** | Retail / General Merchandise & FMCG (Fast-Moving Consumer Goods). |
| **Headquarters** | Mumbai, Maharashtra, India. |
| **Countries of operation** | Primary market: India (single country of sale). International footprint appears on the **supply side** — 30 suppliers span 8 countries (§6). |
| **Regions (sales)** | **5 regions:** North, South, East, West, Central India. |
| **Total company annual revenue** | ~₹52,000 crore (~US$6.3B) — group-level, all business units. |
| **Modeled business unit** | **General Merchandise & Packaged Foods BU**, ~₹6,500 crore (~US$0.78B) annual revenue — the slice this dataset represents. |
| **Founded (fictional)** | 2009. Data horizon models FY2023–FY2025. |

> **Design decision — model a *business unit*, not the whole conglomerate.** A believable Amazon/Walmart-scale company sells millions of SKUs; modeling 300 SKUs at group scale would be internally inconsistent. We therefore model **one representative business unit** — a curated 300-SKU portfolio across 15 distribution warehouses — whose revenue (~₹6,500 Cr) is *arithmetically consistent* with 300 SKUs × 15 warehouses × realistic daily throughput (reconciled in §13.6). The parent company is large; the modeled slice is honest.

**Design Rationale (major decision: BU-scoped modeling)**
- **Business.** Real retailers run demand planning per merchandising division; a planner owns a category portfolio, not the entire company. Our scope mirrors an actual planning remit.
- **ML.** 4,500 series over 1,095 days is enough for global gradient-boosted models to learn cross-series structure while remaining trainable on a laptop (Document 1 NFR: full batch < 10 min).
- **Software.** A BU boundary gives a clean, closed dataset — no dangling references to unmodeled divisions.
- **Interview.** "I modeled a single merchandising business unit, exactly as a real demand planner's remit is scoped" is a stronger, more credible answer than "I invented a company with three SKUs."

**Reason.** Internal consistency between revenue, SKU count, and throughput. **Alternatives.** (a) Model the whole conglomerate at low fidelity — rejected, inconsistent; (b) model a single category — rejected, too narrow for cross-category effects like cannibalization. **Trade-offs.** We forgo enterprise-wide breadth for depth and consistency. **Future Improvements.** Add sibling BUs as independent datasets sharing the schema (§29).

### 1.2 Strategy stack

| Strategy dimension | BharatMart policy (fixed for this project) |
|---|---|
| **Distribution strategy** | Regional distribution-warehouse model: each of 5 regions served by ≥2 warehouses; a national mother DC replenishes regional warehouses (network detail §12). Forecasting grain = warehouse. |
| **Supply-chain strategy** | Hybrid **push-pull**: fast-movers (A-class) replenished on pull signals (reorder-point); slow/seasonal (C-class, high-XYZ) planned on push forecasts. |
| **Procurement strategy** | Multi-sourcing for A-class SKUs (≥2 suppliers) to de-risk; single-sourcing tolerated for C-class. MOQ- and lead-time-aware ordering. |
| **Inventory strategy** | Service-level-driven: target cycle service level differentiated by ABC class (A: 98%, B: 95%, C: 90%); safety stock sized from forecast-error distribution (§11, §19). |
| **Pricing** | Everyday-low-price base with promotional overlays (§8). Price is an **input** to demand, not optimized in v1. |
| **Customer segments** | 4 segments: **Urban Premium, Urban Value, Semi-Urban, Rural** — differing in basket size, price elasticity, channel mix, promo sensitivity (§7.4). |
| **Product portfolio** | 300 SKUs across 10 categories / 50 subcategories, spanning ambient, chilled, and frozen storage regimes (§4). |
| **Physical footprint** | 15 distribution warehouses (incl. 1 national mother DC), plus a store network abstracted as demand aggregation points; DCs are the modeled inventory-holding nodes. |

**Risks.** Over-specifying strategy can bias the "optimal" policy toward the generator's assumptions (a form of leakage between generator and optimizer). **Mitigation:** the generator's *baseline* replenishment policy (§11.6) is intentionally simple and suboptimal, so the optimizer has genuine room to improve; the optimizer never reads generator parameters, only observed data.
**Assumptions.** Single sales country; INR ledger; 3-year stationary macro backdrop except where §18 events intervene.
**Validation Strategy.** Revenue reconciliation check (§13.6) must tie modeled BU revenue to generated sales within ±5%.
**Acceptance Criteria.** All Section-1 constants are referenced by at least one downstream section; no orphan facts.
**Future Scalability.** Company constants live in a single config namespace so a second BU or a second country can be instantiated by cloning and overriding (§29).

---

## Section 2 — Organization Structure

**Purpose.** Define the human/organizational model so that **data ownership, decision rights, and KPI accountability** are unambiguous — this drives which team each table, metric, and dashboard view belongs to.
**Scope.** Roles, responsibilities, interactions, data ownership. Not physical processes (§3).
**Dependencies.** §1. **Inputs.** Strategy stack. **Outputs.** Data-ownership map consumed by ERP DB design (§14) and Dashboard personas (Document 1 §2 users).

### 2.1 Org chart (described, not drawn)

BharatMart's supply-chain organization is a hierarchy rooted at the **CEO**, under whom the **COO** owns end-to-end operations. Reporting to the COO is the **Supply Chain Director**, who owns the four operational pillars — **Inventory, Procurement, Warehouse, Operations** — while **Finance**, **Sales**, and **Data Science** are peer functions that interface horizontally.

### 2.2 Roles, responsibilities, interactions, and data ownership

| Role / Team | Core responsibility | Key decisions owned | Interacts with | **Data ownership (system-of-record tables)** |
|---|---|---|---|---|
| **CEO** | Enterprise P&L, strategy | Capital allocation, service-vs-cost posture | COO, Finance | Consumes CXO KPIs only (no write). |
| **COO** | End-to-end operations performance | Network design, service-level targets | CEO, Supply Chain Director, Finance | Consumes aggregate KPIs. |
| **Supply Chain Director** | Forecast-to-fulfill orchestration | Policy parameters (ABC targets, safety-stock posture) | All SC pillars, Data Science | Owns policy config. |
| **Inventory Team** | Stock health, replenishment | Reorder points, safety stock, ABC/XYZ policy | Procurement, Warehouse, Data Science | **Owns** `inventory_snapshot`, reorder policy. |
| **Procurement Team** | Supplier management, POs | Supplier selection, order qty/timing, MOQ | Suppliers, Inventory, Finance | **Owns** `supplier`, `purchase_order`, `po_line`. |
| **Warehouse Team** | Receiving, storage, dispatch | Slotting, receiving/dispatch capacity use | Transportation, Inventory | **Owns** `warehouse`, receiving/dispatch events. |
| **Finance Team** | Costing, working capital | Holding-cost rate, ordering-cost, margins | All | **Owns** cost parameters, financial ledger (§13). |
| **Sales Team** | Revenue, promotions, channel | Promotion calendar, price overlays | Marketing, Inventory | **Owns** `promotion`, price plan, `sales` (read-heavy). |
| **Operations Team** | Transportation, delivery SLAs | Carrier/mode selection, routing constraints | Warehouse, Suppliers | **Owns** `transportation`, `shipment`. |
| **Data Science Team** | Forecasting, optimization, analytics | Model selection, feature design, eval | All (consumes everything) | **Owns** feature store, model registry, eval; **reads** all facts, **writes** forecasts/recommendations. |

### 2.3 Why organization structure belongs in a data spec

**Business.** Ownership defines who is accountable for each KPI on the dashboard — the CXO view rolls up Finance + Ops metrics; the planner view is Inventory-owned.
**ML.** Ownership clarifies **label provenance and leakage boundaries**: e.g., the promotion calendar is a Sales-owned *plan* known in advance, so promo flags are legitimately available at forecast time; realized stockouts are Warehouse-owned *outcomes* and must not leak as future features.
**Software.** Each table maps to exactly one owning team → clean write-authority boundaries in the ERP schema (§14) and unambiguous data contracts.
**Interview.** Demonstrates you understand that a forecasting system lives inside an organization; "who owns this feature and is it known at prediction time?" is answered by the ownership map.

**Trade-offs.** Modeling org structure adds documentation with no code artifact — but it prevents leakage-through-ambiguity, the single most common cause of over-optimistic forecasting results.
**Risks.** If ownership is ignored, a well-meaning implementer may use a Warehouse-owned *outcome* (realized fill) as a *feature*, inflating accuracy. **Validation:** the leakage checklist (§27) cross-references this ownership table.
**Acceptance Criteria.** Every table in §14 has exactly one owning team from this section.
**Future Scalability.** Adds cleanly to role-based access control if the platform is ever multi-tenant (§29).

---

## Section 3 — Business Processes

**Purpose.** Specify the end-to-end operational workflows that *produce the data*. The generator (Module 1) is, in effect, a simulation of these processes; therefore each process is defined as a state machine with inputs, transformations, and emitted records.
**Scope.** Process logic and record emission. Mathematical formulae are consolidated in §19; policy parameters in §11.
**Dependencies.** §1, §2. **Inputs.** Masters (§4–§6), demand (§7). **Outputs.** Transactional records (`sales`, `inventory_snapshot`, `purchase_order`, `shipment`, `returns`).

### 3.1 Process catalog and workflow

Each process below is stated as: **trigger → steps → records emitted → owning team → invariants touched.**

1. **Demand Planning (weekly, forward-looking).** Trigger: weekly planning cycle. Steps: aggregate history → produce statistical baseline forecast → overlay known promotions/holidays → publish forecast. Emits: forecast records (Data Science). Invariant: forecast never uses future actuals (leakage boundary from §2).
2. **Procurement / Purchase Order creation.** Trigger: inventory position ≤ reorder point (pull) *or* planned push order. Steps: select supplier (multi-source rules §1.2) → compute order quantity (EOQ/MOQ-bounded, §11, §19) → issue PO. Emits: `purchase_order`, `po_line` (Procurement). Invariant: `order_qty ≥ MOQ`, `order_qty ≤ supplier_max_capacity`.
3. **Supplier Fulfillment & Transportation.** Trigger: PO accepted. Steps: supplier lead time sampled (§6, §19) → possible delay/cancellation → shipment dispatched via mode (§12). Emits: `shipment` (Operations). Invariant: `received_date ≥ order_date`; delayed/cancelled branches modeled explicitly.
4. **Receiving.** Trigger: shipment arrival. Steps: quantity/quality check → possible partial receipt (quality score §6) → stock increment. Emits: `inventory_snapshot.received` (Warehouse). Invariant: `received_qty ≤ order_qty`.
5. **Storage.** Constraint enforcement: storage regime (ambient/chilled/frozen §4) must match warehouse capability (§5); capacity not exceeded. Emits: on-hand position. Invariant: warehouse capacity (§5), storage-compatibility.
6. **Order Processing / Fulfillment (sales).** Trigger: daily customer demand realized (§7). Steps: `units_sold = min(latent_demand, available_stock)`; excess → lost sales; decrement stock. Emits: `sales`, updates `inventory_snapshot.sold`, sets `stockout_flag`. Invariant: censoring identity; non-negative stock.
7. **Replenishment.** Trigger: post-sales inventory review. Steps: recompute inventory position → fire Procurement if ≤ reorder point. Owning: Inventory. Invariant: reorder logic monotone in demand.
8. **Returns.** Trigger: stochastic fraction of sales (category-dependent, §4). Steps: units returned after a lag → restocked or scrapped. Emits: `returns`, possible `inventory_snapshot` increment (Sales/Warehouse). Invariant: `returns ≤ prior sales` for the SKU-window.
9. **Damages & Shrinkage.** Trigger: continuous small loss rate + event-driven spikes (§18). Steps: reduce on-hand without a sale. Emits: shrinkage adjustment (Warehouse). Invariant: appears in inventory identity as a loss term (§11, §19).
10. **Promotions.** Trigger: promotion calendar (§8). Steps: apply price discount + demand multiplier for window. Emits: `promotion` linkage on `sales` (Sales). Invariant: promo demand uplift bounded (§8).
11. **Transportation (inbound & inter-warehouse).** Trigger: shipments and rebalancing. Steps: mode/route → cost, lead time, carbon, failure probability (§12). Emits: `transportation`, `shipment`. Invariant: capacity and mode constraints.
12. **Customer Delivery (last mile).** For e-com/quick-com channels: aggregate to warehouse demand; last-mile SLA modeled as a service attribute, not a separate inventory node in v1. Emits: channel tag on `sales`.

### 3.2 Design Rationale (major decision: generator = process simulator)

- **Business.** Realistic data must be the *consequence* of operating policies, not sampled independently. Stockouts, lost sales, and supplier delays only look real when they *emerge* from interacting processes.
- **ML.** Emergent stockouts create **censored demand** — the central realism that lets us prove models can recover latent demand and that recommendations reduce lost sales.
- **Software.** Modeling processes as explicit state machines makes the generator testable: each invariant becomes a property-based test (Document 1 NFR).
- **Interview.** "My generator simulates the operating processes, so the imperfections are emergent, not hand-sprinkled" is a decisive differentiator over "I added random NaNs."

**Alternatives.** Independent sampling of each table — rejected: produces inconsistent, non-emergent data that fails the inventory identity. **Trade-offs.** A process simulator is more complex to build than independent sampling, but it is the only way to satisfy the inventory-conservation invariant (§27) honestly. **Future Improvements.** Promote the simulator to a full discrete-event engine for sub-daily granularity (§29).
**Risks.** Process coupling can create unintended feedback loops (e.g., stockouts suppressing observed demand suppressing future orders → death spiral). **Validation:** monitor for degenerate series; cap feedback with the demand model's latent (uncensored) signal remaining the planning target.
**Acceptance Criteria.** Every emitted table is produced by exactly one named process; every invariant in §27 is touched by ≥1 process here.
**Future Scalability.** Processes are parameterized, so higher SKU/warehouse counts change data volume but not process logic.

---

## Section 4 — Product Master

**Purpose.** Freeze every product-level parameter and its generation/validation logic. The Product Master is the backbone dimension; errors here corrupt every fact table.
**Scope.** 300 SKUs, their attributes, classifications, and generation distributions.
**Dependencies.** §1 (portfolio), §6 (supplier mapping). **Inputs.** Category taxonomy. **Outputs.** `product` dimension (§14), feeding demand (§7), inventory (§11), finance (§13).

### 4.1 Frozen structural parameters

| Parameter | Value | Note |
|---|---:|---|
| Products (SKUs) | **300** | Atomic merchandising unit. |
| Categories | **10** | Top taxonomy level. |
| Subcategories | **50** | 5 subcategories per category (even split for balance). |
| SKUs per category | **30** (avg) | Distributed 20–45 to create realistic imbalance. |
| Storage regimes | **3** | Ambient, Chilled, Frozen. |

### 4.2 Category taxonomy (fixed)

The 10 categories, chosen to span storage regimes, velocity classes, seasonality profiles, and margin bands: **1. Staple Foods & Grains, 2. Packaged & Processed Foods, 3. Beverages, 4. Dairy & Chilled, 5. Frozen Foods, 6. Personal Care, 7. Home Care, 8. Health & Wellness, 9. Home & Kitchen (General Merchandise), 10. Seasonal & Festive.** Each has 5 subcategories (50 total). This spread guarantees the presence of: fast-moving ambient staples, temperature-controlled perishables, high-seasonality festive goods, and slow-moving durable general merchandise — the full difficulty spectrum a forecasting system must handle.

### 4.3 Attribute specification

Each attribute below is machine-checkable by the generator and validator.

| Attribute | Definition | Datatype | Allowed values / range | Business meaning | Generation logic | Validation rule | Expected distribution |
|---|---|---|---|---|---|---|---|
| `product_id` | Surrogate key | int | 1–300 | Identity | Sequential | Unique, non-null | Uniform (identity) |
| `sku` | Business code | string | `BM-<CAT>-<NNNN>` | Human-readable code | Templated from category+seq | Unique, regex-valid | — |
| `product_name` | Display name | string | free text | UI/label | Category-appropriate synthetic name | Non-null | — |
| `category_id` | FK to category | int | 1–10 | Taxonomy | Assigned per portfolio plan | FK resolves | ~Uniform across 10 |
| `subcategory_id` | FK to subcategory | int | 1–50 | Finer taxonomy | Nested under category | FK resolves; child of category | 5 per category |
| `abc_class` | Value classification | enum | {A,B,C} | Revenue importance | Derived post-hoc from revenue Pareto (§4.4) | Exactly one class | A≈20%, B≈30%, C≈50% of SKUs |
| `xyz_class` | Variability class | enum | {X,Y,Z} | Demand predictability | Derived from CoV of demand (§4.4) | Exactly one class | X≈30%, Y≈40%, Z≈30% |
| `unit_cost` | Purchase cost | float ₹ | 8–4,000 | COGS input | Log-normal by category | > 0; < selling_price | Log-normal |
| `selling_price` | List price | float ₹ | derived | Revenue input | `unit_cost × (1+margin)` | > unit_cost | Derived |
| `profit_margin` | Gross margin | float | 0.05–0.45 | Profitability | Category-band + noise | 0<margin<1 | Category-dependent |
| `weight_kg` | Unit weight | float | 0.05–25 | Transport/holding | Log-normal by category | > 0 | Log-normal |
| `volume_m3` | Unit volume | float | 0.0005–0.15 | Storage capacity use | Correlated with weight | > 0 | Log-normal |
| `storage_condition` | Regime | enum | {Ambient,Chilled,Frozen} | Warehouse compatibility | By category (Dairy→Chilled, Frozen→Frozen) | Must match warehouse (§5) | Ambient≈70% |
| `shelf_life_days` | Perishability | int | 3–1,095 | Spoilage/returns | By storage regime | > 0; perishables ≤ 60 | Bimodal (perishable/durable) |
| `supplier_id_primary` | Primary source | int FK | 1–30 | Sourcing | Category-aligned supplier | FK resolves | — |
| `supplier_id_secondary` | Backup source | int FK / null | 1–30 or null | Multi-sourcing (A-class) | Present for A-class | Null allowed for C-class | ~A-class only |
| `moq` | Min order qty | int | 10–1,000 | Order constraint | Scaled to velocity | ≥ 1; ≤ max_order_qty | Right-skewed |
| `max_order_qty` | Max order qty | int | 500–50,000 | Order/capacity bound | Scaled to velocity + supplier cap | ≥ moq | Right-skewed |
| `reorder_policy` | Policy type | enum | {sQ, RS, TS} | Replenishment style | By ABC/XYZ (§11) | Valid enum | A→sQ heavy |
| `return_rate` | Return fraction | float | 0.0–0.15 | Returns process | By category (apparel-like higher) | 0≤r≤0.2 | Category-dependent |
| `launch_date` | Availability start | date | within/after horizon start | Cold-start / lifecycle | Some SKUs launched mid-horizon | ≥ 2023-01-01 | ~10% post-start |
| `base_demand_level` | Latent mean daily demand (per WH) | float | 0.2–500 | Demand scale | Velocity tier (fast/med/slow) | > 0 | Log-normal |
| `price_elasticity` | Own-price elasticity | float | −0.3 to −2.5 | Demand-price response | By category (staples inelastic) | < 0 | Category-dependent |

### 4.4 Classification logic (ABC / XYZ)

**ABC (value):** rank SKUs by annualized revenue contribution; cumulative Pareto cut — top ~80% of revenue → A (≈20% of SKUs), next ~15% → B (≈30%), last ~5% → C (≈50%). Derived **after** demand generation so classes reflect emergent revenue, not assumption.
**XYZ (variability):** compute coefficient of variation (CoV = σ/μ) of each series' latent demand; X = low CoV (< 0.5, highly forecastable), Y = medium (0.5–1.0), Z = high (> 1.0, erratic/intermittent). Combined **ABC×XYZ 9-box** drives differentiated inventory policy (§11) and per-segment evaluation (§23).

**Design Rationale (major decision: derive classifications from emergent data, not assign them)**
- **Business.** Real ABC/XYZ segmentation is computed from actuals quarterly, not decreed.
- **ML.** Per-segment evaluation (AX vs. CZ) is where honest forecasting stories live — CZ intermittent SKUs are genuinely hard and must not be hidden inside an aggregate.
- **Software.** Two-pass generation (generate demand → classify) is deterministic and testable.
- **Interview.** "My ABC/XYZ classes are emergent from generated revenue and variability, so my segment analysis is real" defends against "did you just label them?"

**Reason.** Emergent classes = defensible segmentation. **Alternatives.** Pre-assign classes — rejected, circular. **Trade-offs.** Requires two-pass generation. **Future Improvements.** Add lifecycle-aware reclassification over time.
**Risks.** Two-pass coupling must be seeded identically to stay reproducible. **Validation:** class proportions within tolerance of expected distribution; every SKU exactly one class.
**Acceptance Criteria.** 300 unique SKUs; all FKs resolve; `unit_cost < selling_price` for all; class distributions within ±5% of targets.
**Future Scalability.** Scales to 3,000/30,000 SKUs by re-parameterizing distributions, not logic (§29).

---

## Section 5 — Warehouse Master

**Purpose.** Freeze all 15 warehouse parameters, their capacity/cost structure, and constraints that bound inventory and transportation.
**Scope.** Warehouse dimension attributes and business rules.
**Dependencies.** §1 (network), §4 (storage regimes). **Inputs.** Region list. **Outputs.** `warehouse` dimension; constraints for §11, §12, §13.

### 5.1 Structural parameters

15 warehouses = **1 national mother DC** (Nagpur, Central — replenishes regional warehouses) + **14 regional distribution warehouses** distributed across the 5 regions (roughly 3 per region), sized to regional demand. Each is the modeled inventory-holding node for its serving area.

### 5.2 Attribute specification

| Attribute | Definition | Datatype | Range / values | Business meaning | Generation logic | Validation rule | Expected distribution |
|---|---|---|---|---|---|---|---|
| `warehouse_id` | Surrogate key | int | 1–15 | Identity | Sequential | Unique | Identity |
| `warehouse_name` | Display name | string | city-based | Label | City + "DC" | Non-null | — |
| `region` | Sales region | enum | {North,South,East,West,Central} | Geo grouping | Assigned by plan | Valid enum | ~3 per region |
| `latitude` | Geo lat | float | 8.0–35.0 | Distance/transport | Real Indian city coords | Valid range | Spatial |
| `longitude` | Geo lon | float | 68.0–97.0 | Distance/transport | Real Indian city coords | Valid range | Spatial |
| `warehouse_type` | Role | enum | {MotherDC, Regional} | Network role | 1 MotherDC | Exactly 1 MotherDC | 1 vs 14 |
| `capacity_units` | Max holding (equiv units) | int | 50k–2,000k | Storage constraint | Sized to regional demand | ≥ peak inventory | Right-skewed |
| `capacity_volume_m3` | Max volume | float | 2,000–120,000 | Physical constraint | Derived from unit mix | ≥ stored volume | — |
| `storage_types` | Supported regimes | set | subset of {Ambient,Chilled,Frozen} | Compatibility | All have Ambient; ~60% Chilled; ~40% Frozen | ⊇ regimes of stocked SKUs | — |
| `has_cold_storage` | Cold capability | bool | {true,false} | Perishable handling | Derived from storage_types | Consistent w/ storage_types | ~60% true |
| `handling_cost_per_unit` | Per-unit handling ₹ | float | 1.5–12 | Opex | Region cost index | > 0 | Region-dependent |
| `labour_cost_index` | Relative labour cost | float | 0.7–1.4 | Opex driver | Metro > rural | > 0 | — |
| `inbound_transport_cost_index` | Inbound cost factor | float | 0.8–1.5 | Transport (§12) | Distance-based | > 0 | — |
| `receiving_capacity_per_day` | Max inbound units/day | int | 5k–200k | Throughput cap | Sized to flow | > 0 | — |
| `dispatch_capacity_per_day` | Max outbound units/day | int | 5k–250k | Throughput cap | Sized to demand | ≥ peak daily demand | — |
| `holding_cost_rate_annual` | Annual holding rate | float | 0.15–0.30 | Carrying cost (§13) | Region + cold premium | 0<r<1 | Cold storage higher |
| `operational_since` | Open date | date | ≤ horizon start | Availability | All pre-2023 | ≤ 2023-01-01 | — |

### 5.3 Business & validation rules

- **Storage compatibility (hard):** a SKU may only be held in a warehouse whose `storage_types` includes the SKU's `storage_condition`. Frozen SKUs cannot be stocked in ambient-only warehouses.
- **Capacity (hard):** on-hand volume ≤ `capacity_volume_m3` and on-hand equiv-units ≤ `capacity_units` on every day. Violations are a generator bug, surfaced by §27 capacity validation.
- **Throughput (soft/warn):** daily received ≤ `receiving_capacity_per_day`; daily dispatched ≤ `dispatch_capacity_per_day`. Breaches during event spikes (§18) are allowed but flagged as backlog.
- **Cold premium:** cold/frozen warehouses carry higher `holding_cost_rate_annual` (energy) — a real cost driver that makes perishable inventory optimization non-trivial.

**Design Rationale (major decision: heterogeneous, geo-anchored warehouses)**
- **Business.** Real networks have asymmetric capacity/cost by geography; a planner optimizes against exactly this heterogeneity.
- **ML.** Warehouse becomes a meaningful categorical feature with genuine cost/lead-time signal, not a dummy.
- **Software.** Real coordinates let §12 compute real great-circle distances → consistent transport cost/lead time.
- **Interview.** "Warehouses differ in capacity, cold capability, and regional cost, so inventory policy is genuinely differentiated" beats "10 identical bins."

**Reason.** Heterogeneity creates a real optimization problem. **Alternatives.** Identical warehouses — rejected, trivializes optimization. **Trade-offs.** More parameters to validate. **Future Improvements.** Add slotting/zone-level capacity; multi-echelon holding.
**Risks.** Mis-sized capacity can make stockouts capacity-driven rather than demand-driven, confounding forecasting evaluation. **Validation:** capacity sized ≥ P99 inventory so stockouts are demand/lead-time driven, not artificial capacity clipping (except in §18 events).
**Acceptance Criteria.** 15 warehouses; exactly 1 MotherDC; every stocked SKU storage-compatible; capacity ≥ P99 inventory in normal periods.
**Future Scalability.** Warehouse count and geography are config; scales to national/global networks (§29).

---

## Section 6 — Supplier Master

**Purpose.** Freeze all 30 supplier parameters governing procurement lead time, reliability, and risk — the inputs that make replenishment and safety-stock sizing non-trivial.
**Scope.** Supplier dimension attributes, stochastic lead-time model parameters, risk categorization.
**Dependencies.** §4 (product-supplier mapping), §1 (procurement strategy). **Inputs.** Country list. **Outputs.** `supplier` dimension; lead-time distributions for §11, §12, §19.

### 6.1 Structural parameters

30 suppliers across **8 countries** (India-domestic majority + imports): India, China, Vietnam, Thailand, UAE, Germany, USA, Indonesia. Domestic suppliers → shorter, less variable lead times; import suppliers → longer lead times, higher variability and disruption risk (relevant to §18 events).

### 6.2 Attribute specification

| Attribute | Definition | Datatype | Range / values | Business meaning | Generation logic | Validation rule | Expected distribution |
|---|---|---|---|---|---|---|---|
| `supplier_id` | Surrogate key | int | 1–30 | Identity | Sequential | Unique | Identity |
| `supplier_name` | Display name | string | free text | Label | Synthetic | Non-null | — |
| `country` | Origin country | enum | 8 countries | Sourcing geo | Assigned by plan | Valid enum | India-heavy |
| `is_domestic` | Domestic flag | bool | {true,false} | Lead-time regime | country==India | Consistent | ~60% domestic |
| `avg_lead_time_days` | Mean lead time μ_L | int | 2–45 | Replenishment delay | Domestic 2–10; import 20–45 | > 0 | Bimodal |
| `lead_time_std_days` | Lead-time σ_L | float | 0.5–12 | Variability → safety stock | Scaled to mean | ≥ 0 | ∝ mean |
| `lead_time_distribution` | Family | enum | {Gamma, LogNormal} | Sampling model | Gamma default (§19) | Valid | — |
| `reliability_score` | On-time fraction | float | 0.70–0.99 | Service risk | Domestic higher | 0<s≤1 | Left-skewed |
| `quality_score` | Accept fraction | float | 0.90–0.999 | Partial-receipt rate | High | 0<q≤1 | Left-skewed |
| `delay_probability` | P(shipment delayed) | float | 0.02–0.30 | Delay events | 1−reliability-linked | 0≤p≤1 | Import higher |
| `avg_delay_days` | Mean extra delay | int | 1–20 | Delay severity | Import higher | ≥ 0 | — |
| `cancellation_probability` | P(order cancelled) | float | 0.0–0.05 | Supply risk | Low | 0≤p≤0.1 | Right-skewed |
| `moq_units` | Supplier MOQ | int | 10–2,000 | Order constraint | ≥ SKU MOQ | > 0 | — |
| `max_capacity_per_order` | Max fulfillable | int | 1,000–100,000 | Order ceiling | Scaled | ≥ moq | — |
| `transportation_mode` | Primary mode | enum | {Road,Rail,Sea,Air} | Cost/lead (§12) | Domestic→Road/Rail; import→Sea/Air | Valid | — |
| `risk_category` | Risk tier | enum | {Low,Medium,High} | Sourcing risk | From reliability+geo+cancel | Valid | ~Low 50/Med 35/High 15% |
| `payment_terms_days` | Credit period | int | 0–90 | Working capital (§13) | Standard terms | ≥ 0 | — |

### 6.3 Lead-time model (referenced; formalized in §19)

Actual realized lead time per order is a random draw: **L ~ Gamma(shape k, scale θ)** parameterized so mean = `avg_lead_time_days`, std = `lead_time_std_days` (Gamma chosen for non-negativity and right skew — late deliveries are fatter-tailed than early ones). With probability `delay_probability`, an additional delay ~ its own distribution is added (`avg_delay_days`). With `cancellation_probability`, the order is cancelled and must be re-issued (creating realistic supply gaps and stockouts). Quality below 1 yields partial receipts (`received_qty < order_qty`).

**Design Rationale (major decision: stochastic, right-skewed lead time with disruptions)**
- **Business.** Supplier lead-time variability *is* the reason safety stock exists; without it, inventory optimization is trivial.
- **ML.** Lead-time variability drives forecast-error → safety-stock coupling (§11, §19) that the optimizer must handle.
- **Software.** Gamma sampling with delay/cancel branches is deterministic under seed and property-testable (non-negativity).
- **Interview.** "Lead time is Gamma-distributed with explicit delay and cancellation events" answers "how did you model supply uncertainty?" precisely.

**Reason.** Right-skewed, disruption-prone supply is the realistic case. **Alternatives.** Constant lead time — rejected, removes the safety-stock rationale; Normal lead time — rejected, allows negatives and is too thin-tailed. **Trade-offs.** More parameters; harder to validate. **Future Improvements.** Correlated disruptions across suppliers (systemic shocks) tied to §18.
**Risks.** Extreme lead-time tails can starve a series indefinitely. **Validation:** cap effective lead time; ensure every A-class SKU has a secondary supplier so single-supplier failure is survivable.
**Acceptance Criteria.** 30 suppliers; every SKU's primary supplier resolves; A-class SKUs have a secondary; realized lead times non-negative; risk-tier proportions within tolerance.
**Future Scalability.** Supplier pool and geography are config-driven; supports global multi-country sourcing (§29).

---

## Section 7 — Customer Demand Model

> **The most important section in this document.** Every forecasting result is only as meaningful as the demand process it is trying to recover. This section defines that process **precisely**: every driver, why it exists, its functional form, and its assumptions. Consolidated formal notation for all equations appears in §19; this section is the *authoritative semantic definition*.

**Purpose.** Define the latent-demand generating function at `SKU × Warehouse × Day` grain, decomposed into interpretable, independently-toggleable drivers (so ablation, §25, is meaningful).
**Scope.** Latent demand generation only; censoring by stock happens in the fulfillment process (§3.6, §11).
**Dependencies.** §4 (base level, elasticity, lifecycle), §5 (region), §8–§10 (promo/holiday/weather), §18 (events). **Inputs.** Masters + calendars. **Outputs.** `demand_truth.latent_demand`; the target all forecasting recovers.

### 7.1 Design philosophy: multiplicative decomposition of a mean, then a count draw

Latent demand for series *s = (product p, warehouse w)* on day *t* is modeled in two stages:

**Stage 1 — expected demand** `λ(s,t)` is a **multiplicative composition** of a base level and a set of dimensionless **effect multipliers**, each ≥ 0 and centered near 1.0 when "neutral":

`λ(s,t) = base(p,w) × f_trend × f_weekly × f_yearly × f_monthly × f_promo × f_holiday × f_weather × f_price × f_cross × f_region × f_marketing × f_econ × f_lifecycle × f_stockout_history × f_event`

**Stage 2 — realized latent demand** is a **count draw** around that mean to inject realistic dispersion and integer counts:

`latent_demand(s,t) ~ NegativeBinomial(mean = λ(s,t), dispersion = r(p))`

Negative Binomial (not Poisson) is chosen because real retail demand is **over-dispersed** (variance > mean); the dispersion parameter `r(p)` is what produces the XYZ variability classes emergently (§4.4).

**Why multiplicative (major decision).**
- **Business.** Retail effects compound multiplicatively — a promotion during a festival on a weekend stacks; effects are proportional, not additive.
- **ML.** A multiplicative mean with a count draw matches the tree-friendly, log-additive structure gradient boosters exploit (log λ is additive in effects), and keeps demand non-negative by construction.
- **Software.** Each factor is an independent, unit-tested function returning a multiplier — cleanly toggleable for ablation (§25).
- **Interview.** "Demand is a multiplicative decomposition sampled through a Negative Binomial, so effects compound and dispersion is explicit" is a textbook-correct, defensible answer.

**Alternatives.** Additive demand (rejected: allows negatives, effects don't compound, unrealistic); pure Poisson (rejected: under-dispersed vs. real retail); direct simulation from a fitted real dataset (rejected: no known ground truth, defeats the benchmark purpose). **Trade-offs.** Multiplicative models can explode if a factor is mis-bounded → every factor is explicitly bounded below. **Future Improvements.** Hierarchical shrinkage of base levels across the category tree; state-space latent demand for autocorrelated shocks.

### 7.2 Driver-by-driver specification

Each driver: **what it is · why it exists · functional form (semantic) · assumptions.** Neutral value = 1.0 unless noted.

1. **Base level `base(p,w)`** — *What:* series-specific mean scale. *Why:* different SKUs and warehouses have fundamentally different volume. *Form:* product `base_demand_level` (§4) × warehouse regional size factor. *Assumption:* base is stable except via explicit drivers.
2. **Trend `f_trend(t)`** — *What:* slow multi-year drift. *Why:* categories grow/decline; new SKUs ramp. *Form:* gentle exponential per SKU (annual growth in roughly −10%..+20%). *Assumption:* smooth, non-oscillating.
3. **Weekly seasonality `f_weekly(t)`** — *What:* day-of-week multipliers. *Why:* weekend shopping lifts; midweek dips; category-specific (staples flatter, treats spikier). *Form:* 7 multipliers per category, mean 1. *Assumption:* stable weekly shape within a category.
4. **Yearly seasonality `f_yearly(t)`** — *What:* annual cycle. *Why:* summer beverages, winter frozen, festive spikes. *Form:* smooth periodic curve (harmonic) per category, mean 1 over the year. *Assumption:* phase stable year to year.
5. **Monthly / pay-cycle `f_monthly(t)`** — *What:* intra-month pattern. *Why:* salary-cycle demand bumps (month-start/month-end in India). *Form:* month-day multiplier. *Assumption:* consistent pay-cycle effect by segment.
6. **Promotion `f_promo(s,t)`** — *What:* uplift during active promotions. *Why:* discounts and campaigns raise demand with diminishing returns. *Form:* from Promotion Engine (§8); multiplier > 1 during window, magnitude tied to discount depth and elasticity, capped. *Assumption:* promo uplift bounded; post-promo dip (pull-forward) modeled.
7. **Holiday `f_holiday(t,region)`** — *What:* national/regional holiday effect. *Why:* festivals massively shift demand, regionally heterogeneous. *Form:* from Holiday Engine (§9); category- and region-specific multiplier. *Assumption:* holiday calendar known in advance (legitimate feature).
8. **Weather `f_weather(t,region)`** — *What:* weather-driven demand shift. *Why:* heat lifts beverages, cold lifts frozen/hot foods, storms suppress footfall. *Form:* from Weather Engine (§10); category-specific response to a weather index. *Assumption:* weather is exogenous; forecast-time weather is a *forecast* (uncertainty acknowledged in §25 ablation).
9. **Own-price `f_price(p,t)`** — *What:* response to own price. *Why:* price elasticity. *Form:* `(price_t / reference_price)^elasticity` with `elasticity < 0` (§4). *Assumption:* constant-elasticity locally; staples inelastic, discretionary elastic.
10. **Cross-product / cannibalization `f_cross(p,t)`** — *What:* substitution/complement effects. *Why:* promoting SKU A cannibalizes substitute B; complements co-move. *Form:* bounded multiplier from related SKUs' promo/price state within subcategory. *Assumption:* effects confined to same subcategory; small magnitude.
11. **Region `f_region(w)`** — *What:* regional demand-level differences. *Why:* North vs South consumption patterns differ (e.g., staples mix). *Form:* region × category multiplier. *Assumption:* stable regional preference.
12. **Marketing campaign `f_marketing(t)`** — *What:* brand/category ad pushes independent of price. *Why:* awareness lifts demand without discount. *Form:* campaign-window multiplier (§8). *Assumption:* campaigns scheduled, known.
13. **Economic indicators `f_econ(t)`** — *What:* macro backdrop (inflation, sentiment). *Why:* purchasing power shifts demand, especially value/rural segments. *Form:* slow index multiplier; interacts with §18 inflation events. *Assumption:* macro is slow and exogenous.
14. **Lifecycle stage `f_lifecycle(p,t)`** — *What:* introduction → growth → maturity → decline. *Why:* new SKUs ramp (cold start), old SKUs fade. *Form:* logistic ramp from `launch_date`, optional decline tail. *Assumption:* one dominant lifecycle per SKU in the horizon.
15. **Stockout-history / demand-decay `f_stockout_history(s,t)`** — *What:* persistent stockouts erode future demand (customers defect). *Why:* real churn from poor availability. *Form:* mild decay multiplier as a function of recent stockout frequency, with recovery when availability returns. *Assumption:* bounded, slow; **feedback loop capped** (§3.2 risk) so series don't collapse to zero.
16. **Event `f_event(t)`** — *What:* black-swan/business-event overlay. *Why:* COVID-like shocks, surges, collapses (§18). *Form:* event-specific multiplier over a window. *Assumption:* rare, explicitly logged for evaluation carve-outs.
17. **Random noise (dispersion `r(p)`)** — *What:* irreducible randomness. *Why:* no model can explain everything; sets the forecastability ceiling. *Form:* the Negative Binomial draw around λ. *Assumption:* over-dispersed; per-SKU dispersion drives XYZ classes.

### 7.3 Cold start, intermittency, and censoring interplay

- **Cold start:** SKUs with `launch_date` after horizon start have no history before launch — the forecasting system must handle new-SKU demand (a real, hard problem; evaluated separately in §23).
- **Intermittency:** slow C/Z SKUs will have many zero-demand days from the Negative Binomial with low λ — realistic intermittent demand (WAPE/pinball emphasized over MAPE for these, §12/§19 metrics).
- **Censoring:** the demand model outputs **latent** demand; the fulfillment process (§3.6) converts it to **observed** sales by clipping at available stock. Models train on observed sales but are *evaluated* against latent demand where available — the honest core of the benchmark.

### 7.4 Segment heterogeneity

The four customer segments (§1.2) modulate elasticity and promo sensitivity: **Urban Premium** (low price-elasticity, low promo-sensitivity, high base), **Urban Value** and **Semi-Urban** (moderate), **Rural** (high elasticity, high promo/festival sensitivity, macro-sensitive). Segment mix per warehouse (by region) shifts the effective elasticity and promo multipliers for that series. This makes the *same* SKU behave differently across warehouses — a rich, realistic signal.

**Reason.** A decomposed, interpretable, over-dispersed count process gives known ground truth with realistic difficulty. **Alternatives.** See §7.1. **Trade-offs.** Many interacting parameters demand careful bounding and validation. **Future Improvements.** Hierarchical Bayesian demand; learned cross-effects; regime-switching for events.
**Risks.** (1) Parameter explosion → unrealistic spikes: mitigated by per-factor bounds and a global λ cap. (2) Generator-optimizer leakage: the optimizer never sees demand parameters. (3) Feedback collapse via stockout decay: capped and recoverable.
**Assumptions.** Effects compound multiplicatively; weather/econ exogenous; holiday/promo calendars known in advance; one dominant lifecycle per SKU; dispersion constant per SKU.
**Validation Strategy.** (a) Every factor unit-tested to return 1.0 at neutral input; (b) aggregate generated demand reproduces intended seasonality/promo uplift within tolerance (spectral & uplift checks in EDA, §23); (c) XYZ CoV distribution matches target; (d) no series exhibits non-physical λ (> configurable ceiling); (e) latent ≥ observed always (§27 censoring invariant).
**Acceptance Criteria.** Latent demand generated for all 4,500 series × 1,095 days; every driver independently toggleable (ablation-ready); intended effects statistically recoverable in EDA; ground-truth `demand_truth` persisted separately from `sales`.
**Future Scalability.** Additional drivers (social trends, competitor stockouts) plug in as new multiplier functions without changing the composition law; grain can refine to store level (§29).

---

## Section 8 — Promotion Engine

**Purpose.** Define the mechanism that schedules promotions and translates them into the `f_promo` demand multiplier (§7.2) and the price overlay on `sales`.
**Scope.** Promotion types, scheduling probabilities, durations, uplift magnitudes, business rules. Consumes elasticity from §4; feeds §7 and §13.
**Dependencies.** §4 (elasticity, margin), §7 (demand), §9 (festival alignment). **Inputs.** Promotion calendar config. **Outputs.** `promotion` records; per-series active-promo state; discounted price on `sales`.

### 8.1 Promotion type catalog

| Promotion type | Mechanism | Typical discount | Demand-multiplier behavior | Scheduling |
|---|---|---|---|---|
| **Festival Sale** | Category-wide deep discount aligned to major festivals (§9) | 15–40% | High uplift (1.5×–4×), region-weighted | Calendar-locked to festivals |
| **Weekend Offer** | Recurring weekend discounts on select SKUs | 5–15% | Modest (1.1×–1.4×) | Weekly, subset of SKUs |
| **BOGO (Buy-One-Get-One)** | Effective ~50% unit price | equiv. 40–50% | Strong volume, low margin | Clearance/overstock triggered |
| **Coupon** | Segment-targeted % or flat off | 5–20% | Segment-dependent uplift | Random + campaign-driven |
| **Regional Campaign** | Region-specific push | 10–25% | Uplift in target region only | Regional calendar |
| **Clearance Sale** | End-of-life / short-shelf-life | 20–50% | High but demand-decaying | Triggered by shelf-life/overstock |
| **Flash Sale** | Short, deep, e-com channel | 20–40% | Sharp spike + post-dip | Rare, short (1–2 days) |
| **Marketing Campaign** | Awareness (often no/low discount) | 0–10% | `f_marketing` uplift (§7.2 #12) | Scheduled brand pushes |

### 8.2 Uplift model (semantic; formalized in §19)

Promo uplift combines a **base type multiplier** with a **discount-depth response** governed by the SKU's price elasticity, subject to **diminishing returns** and a **hard cap**:

`f_promo = 1 + type_base_uplift × saturating(discount_depth, elasticity)`, bounded to `[1, promo_cap(category)]`.

Two realism features are mandatory:
- **Pull-forward / post-promo dip:** a fraction of promo uplift is borrowed from future demand; the days following a promo carry a sub-1.0 multiplier so total demand is partially conserved (real consumer stockpiling).
- **Cannibalization coupling:** an active promo on SKU A raises A but applies `f_cross < 1` to substitute SKUs in the same subcategory (§7.2 #10).

### 8.3 Business rules

- Discount depth may not push net price below `unit_cost × (1 + min_margin_floor)` except explicitly loss-leading Clearance/BOGO (flagged).
- No SKU may be on more than one *price* promotion simultaneously (marketing/awareness may overlay).
- Festival promos are region-weighted by festival relevance (§9).
- Promotion calendar is **published in advance** → promo flags are legitimate, leakage-free features at forecast time (contrast with realized stockouts).

**Design Rationale (major decision: calendar-known, capped, pull-forward-aware promotions)**
- **Business.** Promotions are the single largest controllable demand lever; realistic retail data is unusable without them.
- **ML.** Promo features are the highest-value exogenous predictors; pull-forward and cannibalization prevent the model (and the story) from being naively over-optimistic about promo ROI.
- **Software.** Each promo type is a parameterized generator; the calendar is a first-class table enabling clean joins.
- **Interview.** "I model pull-forward and cannibalization, not just naive uplift" signals genuine retail sophistication.

**Reason.** Controllable, known-in-advance, bounded demand lever. **Alternatives.** Uncapped uplift (rejected: unrealistic spikes); no pull-forward (rejected: overstates promo value). **Trade-offs.** Adds inter-SKU coupling complexity. **Future Improvements.** Optimize promotions (price/markdown optimization) — deferred to future (Document 1 out-of-scope).
**Risks.** Overlapping promos double-counting uplift → enforced single-price-promo rule. **Validation:** measured promo uplift in EDA matches configured ranges; net price ≥ floor except flagged loss-leaders.
**Acceptance Criteria.** Every `sales` row during a promo links to a `promotion`; uplift within configured caps; post-promo dips present.
**Future Scalability.** New promo mechanics register as new types without touching demand composition.

---

## Section 9 — Holiday Engine

**Purpose.** Provide the holiday/event calendar and translate it into `f_holiday` (§7.2 #7), with regional heterogeneity.
**Scope.** Holiday taxonomy, regional applicability, demand impact. Feeds §7, §8 (festival promos).
**Dependencies.** §1 (regions), §7. **Inputs.** India holiday calendar (national + regional). **Outputs.** `holiday_calendar` table; per-day-per-region holiday multipliers.

### 9.1 Holiday taxonomy

| Class | Examples (illustrative) | Applicability | Demand impact profile |
|---|---|---|---|
| **National holidays** | Republic Day, Independence Day, Gandhi Jayanti | All regions | Moderate lift on staples/treats; store-hour dips possible |
| **Major festivals** | Diwali, Holi, Eid, Christmas, Dussehra | National w/ regional weighting | Large multi-week ramp; category-specific (Seasonal/Festive, Sweets, Home) |
| **Regional festivals** | Pongal (South), Durga Puja (East), Ganesh Chaturthi (West), Baisakhi (North), Onam (South) | Region-specific | Strong lift in specific region only |
| **School vacations** | Summer, winter breaks | Regional | Sustained lift on family/leisure categories |
| **Long weekends** | Holiday-adjacent bridges | National | Short lift (travel/leisure/stock-up) |
| **Special events** | Sporting finals, national events | National | Beverages/snacks spike |

### 9.2 Impact model

Holiday effect is a **category × region × proximity** function: multipliers ramp **before** the festival (stock-up), peak on/just before the day, and decay after. Magnitude depends on category relevance (e.g., Seasonal & Festive and Beverages peak at Diwali; Frozen peaks in summer vacations). Regional festivals apply `f_holiday > 1` only in relevant regions and ≈ 1 elsewhere. Holidays and festival promotions (§8) are **aligned** — promos cluster around festivals, compounding multiplicatively with holiday demand (realistic peak stacking).

**Design Rationale (major decision: regionally-heterogeneous, ramped holiday effects)**
- **Business.** Indian retail demand is dominated by festival cycles; ignoring them makes seasonality meaningless.
- **ML.** Holidays are strong, *known-in-advance* features; pre-ramp structure rewards lag/lead feature engineering (§ features).
- **Software.** A calendar table with region flags enables clean temporal joins and reproducibility.
- **Interview.** "Regional festivals lift only their regions, with pre-event ramps" shows domain realism beyond a generic `is_holiday` flag.

**Reason.** Festivals are the dominant seasonal driver in-market. **Alternatives.** Single national `is_holiday` bool (rejected: loses regional and ramp structure). **Trade-offs.** Requires a curated calendar. **Future Improvements.** Lunar-calendar drift so festival dates shift year to year (already partially true for Diwali/Eid — modeled via actual dates).
**Risks.** Over-large festival multipliers can dominate signal. **Validation:** festival uplift bounded; EDA seasonal decomposition shows expected peaks in expected categories/regions.
**Acceptance Criteria.** Calendar covers all 1,095 days; regional festivals affect only their regions; pre-event ramps present.
**Future Scalability.** Extends to multi-country holiday calendars for global expansion (§29).

---

## Section 10 — Weather Engine

**Purpose.** Generate regional weather and translate it into `f_weather` (§7.2 #8).
**Scope.** Weather variable generation, extreme events, category responses. Feeds §7; extreme weather links to §18.
**Dependencies.** §1 (regions), §7. **Inputs.** Regional climate parameters. **Outputs.** `weather` table (date × region); weather multipliers.

### 10.1 Weather variables and regimes

| Variable | Definition | Range | Generation |
|---|---|---|---|
| `temp_c` | Daily mean temperature | 5–48 °C | Region-seasonal baseline + noise (sinusoidal annual + daily noise) |
| `precip_mm` | Daily precipitation | 0–300 | Monsoon-seasonal, region-specific, zero-inflated |
| `weather_index` | Composite demand-relevant index | 0–1 | Derived from temp/precip/extremes |
| `weather_regime` | Categorical | {Normal,Rain,Winter,Summer,Storm,HeatWave,Flood} | State process with regional/seasonal transition probabilities |

### 10.2 Extreme events

Rare regimes — **Storm, Heat Wave, Flood, Extreme Weather** — occur with low, region- and season-conditioned probabilities and persist for a sampled duration. Impacts are twofold: **demand-side** (heat wave ↑ beverages/ice cream, cold snap ↑ frozen/hot foods, storm/flood ↓ footfall and ↑ some staples via stock-up) and **supply-side** (floods/storms feed §18 disruptions — warehouse access, transport delays).

### 10.3 Category weather-response

Each category has a weather-sensitivity vector: Beverages and Frozen are highly temperature-sensitive; Staples are weather-inelastic (a stability anchor); Home Care mildly monsoon-sensitive. The multiplier is bounded and centered at 1 under normal weather.

**Design Rationale (major decision: exogenous stochastic weather with bounded category responses)**
- **Business.** Weather materially shifts fresh/beverage/seasonal demand; planners use weather signals.
- **ML.** Weather is a genuinely *exogenous, forecast-at-inference* feature — its inclusion (and the uncertainty of forecasted weather) is an explicit ablation (§25), teaching the difference between known-future (holidays) and forecasted-future (weather) covariates.
- **Software.** A regime state-process is deterministic under seed and testable.
- **Interview.** "Weather is exogenous and only *forecasted* at prediction time, unlike the known promo calendar" shows nuance about feature availability.

**Reason.** Adds realistic, partly-unpredictable demand variance. **Alternatives.** Deterministic seasonal weather (rejected: removes shock realism). **Trade-offs.** Adds a feature whose real-world future value is itself uncertain. **Future Improvements.** Couple to real historical weather when validating on real data (§ Document 1 Phase F).
**Risks.** Weather effects could be confounded with yearly seasonality. **Validation:** ensure weather multiplier is separable (ablation removes it cleanly); check correlation structure in EDA.
**Acceptance Criteria.** Weather generated for all region-days; extreme events rare and bounded; staples weather-inelastic.
**Future Scalability.** Swap synthetic weather for real reanalysis data without schema change (§29).

---

## Section 11 — Inventory Policy

**Purpose.** Define the inventory state dynamics and the **baseline** replenishment policy the *generator* uses, plus the invariants that the optimizer (later module) must respect. The generator's policy is deliberately simple/suboptimal so the optimizer has real room to improve.
**Scope.** Inventory balance mechanics, policy parameters, constraints, validation. Formulae consolidated in §19.
**Dependencies.** §4 (MOQ, reorder policy), §5 (capacity), §6 (lead time), §7 (demand). **Inputs.** Masters + demand. **Outputs.** `inventory_snapshot` records; POs (§3.2); the censoring that produces lost sales.

### 11.1 Inventory state variables (per series per day)

`opening_stock`, `received`, `sold`, `returned`, `damaged`, `shrinkage`, `closing_stock`, `in_transit` (on-order not yet received), `inventory_position` (on-hand + on-order − backorders), `stockout_flag`.

### 11.2 Inventory balance identity (hard invariant, formalized §19)

`closing_stock = opening_stock + received + returned − sold − damaged − shrinkage`, with `closing_stock ≥ 0` and `opening_stock(t) = closing_stock(t−1)`. This identity is **non-negotiable** and is the primary data-validation gate (§27). A single violated day is a generator defect.

### 11.3 Policy parameters (baseline generator policy)

| Parameter | Definition | Setting logic |
|---|---|---|
| **Safety stock (SS)** | Buffer against demand + lead-time variability | Sized from service-level z-score × σ over lead time (§19); differentiated by ABC (A:98%, B:95%, C:90%). |
| **Reorder point (ROP)** | Position triggering replenishment | `ROP = expected lead-time demand + SS` (§19). |
| **Order quantity (Q)** | Replenishment size | EOQ-based, bounded by MOQ and max_order_qty (§4, §19). |
| **Reorder policy type** | Control system | Per SKU (§4): (s,Q) continuous-review for A; (R,S) periodic-review for B; (T,S) simple periodic for C. |
| **Review period** | Frequency of inventory review | Continuous (daily) for A; weekly for B/C. |

### 11.4 Loss terms

- **Damages:** small continuous daily rate + event spikes (§18); perishables higher.
- **Shrinkage:** theft/miscount, continuous low rate.
- **Returns:** category `return_rate` (§4) applied after a lag; restocked if within shelf life, else scrapped.
- **Spoilage (perishables):** stock exceeding `shelf_life_days` is written off (drives waste cost, makes perishable optimization real).

### 11.5 Constraints

- On-hand ≤ warehouse capacity (§5) — hard.
- Storage-compatibility (§5) — hard.
- `Q` within `[MOQ, max_order_qty]` and ≤ supplier `max_capacity_per_order` (§6) — hard.
- Stockout when `sold` would exceed on-hand → `sold = on-hand`, remainder lost (censoring) and `stockout_flag = 1`.

### 11.6 Why the generator uses a *simple* baseline policy (major decision)

- **Business.** Most real retailers *start* with rule-of-thumb policies — the baseline is realistic and is exactly what the project improves upon.
- **ML.** A suboptimal baseline creates genuine, measurable headroom for the optimizer, so the "baseline vs. optimized" verdict table (Document 1 §12) shows real gains rather than noise.
- **Software.** The generator's policy and the optimizer are strictly separated: the optimizer consumes only observed data, never generator parameters (no leakage).
- **Interview.** "The data-generating policy is intentionally naive so my optimization gains are real, not circular" preempts the sharpest reviewer question.

**Reason.** Create honest optimization headroom. **Alternatives.** Optimal generator policy (rejected: nothing to improve → project has no punchline). **Trade-offs.** Baseline stockouts/costs are higher (intended). **Future Improvements.** Multi-echelon inventory, dynamic safety stock.
**Risks.** Baseline too naive → pathological stockouts starving series. **Validation:** monitor stockout rate stays in a realistic band (e.g., 2–8% SKU-days normal periods); no permanently dead series.
**Acceptance Criteria.** Inventory identity holds every series-day; on-hand within capacity; lost sales computed and stored; stockout rate in target band.
**Future Scalability.** Policy parameters are config; supports thousands of series and multi-echelon extension (§29).

---

## Section 12 — Transportation Network

**Purpose.** Define the physical flow **Suppliers → Distribution Centers → Warehouses → Stores → Customers**, its modes, costs, lead times, and failure modes — the source of inbound lead-time realism (coupled to §6) and transport cost (coupled to §13).
**Scope.** Network topology, modes, cost/lead-time/carbon models, failures. Formulae in §19/§13.
**Dependencies.** §5 (geo), §6 (mode, lead time), §1 (network strategy). **Inputs.** Warehouse/supplier coordinates. **Outputs.** `transportation`, `shipment` records; lead-time and cost inputs.

### 12.1 Network topology

- **Suppliers → Mother DC / Regional Warehouses (inbound):** governed by supplier lead-time model (§6) and mode.
- **Mother DC → Regional Warehouses (inter-warehouse replenishment/rebalancing):** internal transfers.
- **Warehouses → Stores / Customers (outbound, last mile):** abstracted as demand fulfillment at the warehouse grain (v1); last-mile SLA is a service attribute, not a modeled inventory node.

### 12.2 Transportation modes

| Mode | Use | Relative cost | Relative lead time | Carbon intensity | Failure/delay profile |
|---|---|---|---|---|---|
| **Road** | Domestic, flexible | Medium | Short–Medium | Medium | Weather/traffic delays |
| **Rail** | Domestic bulk | Low | Medium | Low | Schedule delays |
| **Sea** | Imports, bulk | Lowest per unit | Longest | Lowest per unit | Port congestion, high variance |
| **Air** | Urgent/high-value imports | Highest | Shortest (imports) | Highest | Rare but costly disruptions |

### 12.3 Cost, lead-time, distance, carbon (semantic; formalized §19)

- **Distance:** great-circle distance between origin/destination coordinates (§5), inflated by a road-circuity factor for road/rail.
- **Transport cost:** `base_rate(mode) × distance × weight/volume chargeable × cost_index(warehouse)` + fixed handling. Feeds ordering/transport cost in §13.
- **Lead time:** mode base + distance term + stochastic variability (§6) + possible delay events.
- **Carbon footprint:** `emission_factor(mode) × distance × chargeable weight` — tracked for a sustainability KPI (interview-relevant ESG angle), not optimized in v1.
- **Vehicle constraints:** capacity per trip (weight/volume) → large orders may require multiple trips (affects cost, not correctness).

### 12.4 Failures and delays

Transport-level disruptions (distinct from supplier-level): weather-driven (storms/floods from §10), strikes/congestion (rare), and §18 systemic events. These add delay or reroute (mode substitution at higher cost), producing realistic inbound variability that safety stock must absorb.

**Design Rationale (major decision: geo-anchored, mode-differentiated transport with failures)**
- **Business.** Transport cost and reliability are major supply-chain levers; import vs. domestic trade-offs are central to sourcing.
- **ML.** Transport variability is an upstream cause of stockouts → strengthens the lead-time/safety-stock coupling the optimizer must solve.
- **Software.** Real coordinates make distance/cost/lead-time internally consistent and reproducible.
- **Interview.** "I model modes, real distances, carbon, and transport failures separately from supplier reliability" demonstrates end-to-end supply-chain literacy.

**Reason.** Realistic inbound variability + cost structure. **Alternatives.** Flat lead time/cost (rejected: trivializes sourcing and safety stock). **Trade-offs.** More parameters; last-mile abstracted for v1 scope. **Future Improvements.** Full multi-echelon routing, vehicle-routing optimization, real last-mile.
**Risks.** Double-counting delay (supplier vs. transport). **Validation:** clear separation — supplier delay = order acceptance→dispatch; transport delay = dispatch→receipt; total lead time = sum, validated non-negative and within caps.
**Acceptance Criteria.** Every shipment has mode, distance, cost, lead time, carbon; distances match coordinates; total lead time = supplier + transport components.
**Future Scalability.** Topology is data; supports added echelons, modes, and international lanes (§29).

---

## Section 13 — Financial Model

**Purpose.** Define every monetary quantity so that business KPIs (Document 1 §12) are computed consistently in INR. This is what converts forecasting/inventory performance into **defensible dollar/rupee impact**.
**Scope.** Revenue and all cost components, working capital, margins, carrying cost. All formulae documented (semantics here, formal notation §19).
**Dependencies.** §4 (price/cost/margin), §5 (holding rate), §6 (payment terms), §11 (inventory), §12 (transport). **Inputs.** Transactions + masters. **Outputs.** Financial ledger; KPI inputs for evaluation and dashboard.

### 13.1 Revenue

`Revenue = Σ (units_sold × effective_selling_price)` over the period, where `effective_selling_price` reflects active promotions/discounts. Revenue is realized only on *sold* units (lost sales generate **no** revenue — the cost of stockouts is opportunity cost, §13.5).

### 13.2 Cost of Goods Sold & Gross Margin

`COGS = Σ (units_sold × unit_cost)`; `Gross Margin = Revenue − COGS`; `Gross Margin % = Gross Margin / Revenue`.

### 13.3 Holding (carrying) cost

`Holding Cost = Σ_t (average_inventory_value_t × daily_holding_rate)`, where `daily_holding_rate = holding_cost_rate_annual / 365` (warehouse-specific, cold storage higher, §5), and `average_inventory_value = on_hand_units × unit_cost`. Carrying cost captures capital cost + storage + obsolescence/spoilage risk — the core cost the optimizer reduces.

### 13.4 Ordering cost

`Ordering Cost = number_of_purchase_orders × fixed_cost_per_order` (+ variable transport cost from §12). Fixed cost per order motivates EOQ (trade-off vs. holding cost, §19).

### 13.5 Stockout / lost-sales cost

`Stockout Cost = Σ (lost_units × lost_margin_per_unit) + goodwill_penalty`, where `lost_units = latent_demand − units_sold` during stockouts, `lost_margin_per_unit = selling_price − unit_cost`, and an optional `goodwill_penalty` captures churn/customer-defection beyond immediate margin (linked to §7.2 #15 demand decay). This is the cost that improved forecasting/availability reduces.

### 13.6 Working capital, turns, and revenue reconciliation

- **Inventory Carrying Cost** — synonymous with §13.3 holding cost, expressed also as annualized carrying rate × average inventory value.
- **Working Capital (inventory component)** = average inventory value + receivables − payables(payment terms, §6). v1 focuses on the inventory component.
- **Inventory Turnover** = `COGS / average_inventory_value` (annualized). Target > 5 (Document 1).
- **Net Profit (modeled)** = Gross Margin − Holding − Ordering − Transport − Stockout − Damages/Shrinkage/Spoilage write-offs.
- **Revenue reconciliation (acceptance gate):** the sum of generated `sales` revenue must tie to the modeled BU revenue target (~₹6,500 Cr/yr) within **±5%**; if not, base-demand scaling (§7.1) is re-calibrated. This closes the loop on §1's internal-consistency promise.

**Design Rationale (major decision: full cost stack with lost-sales opportunity cost)**
- **Business.** Executives act on rupees, not MAPE; the financial model is what makes the project a *business* solution.
- **ML.** Forecast error is translated into cost via the inventory simulation, so model selection can be driven by **business cost**, not just statistical error (a superior objective).
- **Software.** A single costing module consumes transactions → one source of truth for all KPIs (dashboard + evaluation agree by construction).
- **Interview.** "I quantify forecast improvements in rupees of holding and stockout cost, reconciled to a target BU revenue" is the headline differentiator.

**Reason.** Convert model quality → business value. **Alternatives.** Report only statistical metrics (rejected: no business story). **Trade-offs.** Requires disciplined, reconciled costing. **Future Improvements.** Full P&L incl. labour, multi-currency (§29), tax.
**Risks.** Cost double-counting (e.g., transport in both ordering and transport lines). **Validation:** each cost has one owning formula; reconciliation gate; unit tests on identities.
**Acceptance Criteria.** All formulae implemented as pure functions of transactions+masters; revenue reconciles within ±5%; net profit decomposable into named components; KPIs match between dashboard and evaluation.
**Future Scalability.** Multi-currency, tax, and full P&L add as extensions without changing core identities (§29).

---

## Section 14 — ERP Database Design

**Purpose.** Specify every table's logical schema — purpose, columns, types, keys, indexes, relationships, expected row counts, validation — so the physical store (Parquet in v1; PostgreSQL-compatible) can be built without further design decisions. *(Logical specification only; no DDL/SQL, per document standards.)*
**Scope.** All dimension and fact tables. **Dependencies.** §4–§13. **Inputs.** Entire enterprise design. **Outputs.** The data contract shared by the synthetic generator and the real-data adapter (Document 1 §7.2).

### 14.1 Schema conventions (normative)

- Surrogate integer primary keys named `<entity>_id`; business/natural keys carried as separate attributes (e.g., `sku`).
- All dates stored as ISO `date` (day grain); no time-of-day in v1.
- Money stored as decimal INR; rates as decimals.
- Every fact table carries the `date` and the relevant dimension FKs to support star-schema joins.
- Nullability is explicit per column; FKs must resolve (referential integrity, §15/§27).
- Storage format: columnar **Parquet**, partitioned by `year` (and `region`/`warehouse_id` for large facts) for query performance; logical schema is RDBMS-portable.

### 14.2 Dimension tables

**`dim_category`** — *Purpose:* top taxonomy. *Key:* `category_id` (PK). *Columns:* `category_id`(int,PK), `category_name`(str), `default_storage_regime`(enum), `default_return_rate`(float), `weather_sensitivity`(float), `seasonality_profile`(str). *Indexes:* PK. *Relationships:* 1—∞ `dim_subcategory`, 1—∞ `dim_product`. *Expected rows:* **10**. *Validation:* unique names; regime ∈ allowed.

**`dim_subcategory`** — *Purpose:* finer taxonomy. *Key:* `subcategory_id`(PK). *Columns:* `subcategory_id`(int,PK), `category_id`(int,FK), `subcategory_name`(str). *Indexes:* PK, `category_id`. *Relationships:* ∞—1 `dim_category`. *Rows:* **50**. *Validation:* FK resolves; exactly 5 per category.

**`dim_product`** — *Purpose:* Product Master (§4). *Key:* `product_id`(PK). *Columns:* all §4.3 attributes. *Indexes:* PK, `category_id`, `subcategory_id`, `abc_class`, `xyz_class`, `supplier_id_primary`. *Relationships:* ∞—1 category/subcategory/supplier; 1—∞ facts. *Rows:* **300**. *Validation:* §4.3 rules; `unit_cost < selling_price`.

**`dim_warehouse`** — *Purpose:* Warehouse Master (§5). *Key:* `warehouse_id`(PK). *Columns:* §5.2 attributes. *Indexes:* PK, `region`. *Relationships:* 1—∞ inventory/sales/PO/shipment. *Rows:* **15**. *Validation:* §5.3 rules; exactly 1 MotherDC.

**`dim_supplier`** — *Purpose:* Supplier Master (§6). *Key:* `supplier_id`(PK). *Columns:* §6.2 attributes. *Indexes:* PK, `country`, `risk_category`. *Relationships:* 1—∞ products/POs. *Rows:* **30**. *Validation:* §6 rules.

**`dim_customer_segment`** — *Purpose:* segment definitions (§1.2, §7.4). *Key:* `segment_id`(PK). *Columns:* `segment_id`(int,PK), `segment_name`(enum), `avg_basket_size`(float), `price_sensitivity`(float), `promo_sensitivity`(float), `channel_mix`(json/str). *Rows:* **4**. *Validation:* proportions sum to 1 in channel mix.

**`dim_calendar`** — *Purpose:* date dimension. *Key:* `date`(PK). *Columns:* `date`(date,PK), `day_of_week`(int), `week_of_year`(int), `month`(int), `quarter`(int), `year`(int), `is_weekend`(bool), `is_month_start`(bool), `is_month_end`(bool), `season`(enum). *Rows:* **1,096**. *Validation:* contiguous daily coverage 2023-01-01…2025-12-31.

**`dim_holiday_calendar`** — *Purpose:* Holiday Engine (§9). *Key:* (`date`,`region`) composite PK. *Columns:* `date`(FK), `region`(enum), `holiday_name`(str,null), `holiday_class`(enum,null), `is_holiday`(bool), `demand_multiplier_hint`(float). *Indexes:* PK, `date`. *Rows:* **~5,480** (1,096 × 5 regions). *Validation:* regional applicability correct.

**`dim_weather`** — *Purpose:* Weather Engine (§10). *Key:* (`date`,`region`). *Columns:* `date`(FK), `region`(enum), `temp_c`(float), `precip_mm`(float), `weather_index`(float), `weather_regime`(enum). *Indexes:* PK, `date`. *Rows:* **~5,480**. *Validation:* ranges (§10.1).

**`dim_promotion`** — *Purpose:* Promotion Engine (§8). *Key:* `promo_id`(PK). *Columns:* `promo_id`(int,PK), `promo_type`(enum), `product_id`(FK,null for category-wide), `category_id`(FK,null), `region`(enum,null=national), `start_date`, `end_date`, `discount_pct`(float), `demand_multiplier`(float), `channel`(enum). *Indexes:* PK, `product_id`, (`start_date`,`end_date`). *Rows:* **~8,000–15,000** (see §16). *Validation:* `end_date ≥ start_date`; discount within caps (§8.3).

### 14.3 Fact tables

**`fact_demand_truth`** — *Purpose:* **ground-truth latent demand** (hidden from models; §7). *Grain:* `date × product_id × warehouse_id`. *Key:* composite. *Columns:* `date`, `product_id`(FK), `warehouse_id`(FK), `latent_demand`(int), plus optional driver-decomposition columns for diagnostics (`f_promo`,`f_holiday`,`f_weather`,…). *Indexes:* (`product_id`,`warehouse_id`,`date`). *Relationships:* ∞—1 product/warehouse/calendar. *Expected rows:* **≈ 4.93M** (4,500 series × 1,095 days). *Validation:* `latent_demand ≥ 0`; ≥ `units_sold` (§27). *Access rule:* **never** joined into the model training feature set; evaluation-only.

**`fact_sales`** — *Purpose:* observed, censored sales (§3.6). *Grain:* `date × product_id × warehouse_id` (aggregated over customers/channel; channel carried as split columns or a `channel` attribute). *Key:* composite (+`channel` if split). *Columns:* `date`, `product_id`(FK), `warehouse_id`(FK), `segment_id`(FK), `channel`(enum), `units_sold`(int), `effective_selling_price`(decimal), `promo_id`(FK,null), `revenue`(decimal), `stockout_flag`(bool). *Indexes:* (`product_id`,`warehouse_id`,`date`), `promo_id`, `date`. *Expected rows:* **≈ 3.0M** (sparsity: not every series sells every day, esp. intermittent C/Z SKUs). *Validation:* `units_sold ≥ 0`; `≤ latent_demand`; `revenue = units_sold × effective_selling_price`.

**`fact_inventory_snapshot`** — *Purpose:* daily inventory state (§11). *Grain:* `date × product_id × warehouse_id`. *Key:* composite. *Columns:* `date`, `product_id`(FK), `warehouse_id`(FK), `opening_stock`(int), `received`(int), `sold`(int), `returned`(int), `damaged`(int), `shrinkage`(int), `closing_stock`(int), `in_transit`(int), `inventory_position`(int), `stockout_flag`(bool). *Indexes:* (`product_id`,`warehouse_id`,`date`). *Expected rows:* **≈ 4.93M**. *Validation:* balance identity (§11.2/§19) every row; non-negativity; `opening(t)=closing(t−1)`.

**`fact_purchase_order`** — *Purpose:* PO header (§3.2). *Grain:* one row per PO. *Key:* `po_id`(PK). *Columns:* `po_id`(PK), `supplier_id`(FK), `warehouse_id`(FK), `order_date`, `expected_date`, `received_date`(null if open/cancelled), `status`(enum{Open,Shipped,Received,PartiallyReceived,Cancelled,Delayed}), `mode`(enum). *Indexes:* PK, `supplier_id`, `warehouse_id`, `order_date`. *Expected rows:* **≈ 200k** (see §16). *Validation:* `expected_date ≥ order_date`; `received_date ≥ order_date`.

**`fact_po_line`** — *Purpose:* PO line items. *Grain:* `po_id × product_id`. *Key:* composite. *Columns:* `po_id`(FK), `product_id`(FK), `order_qty`(int), `received_qty`(int), `unit_cost`(decimal), `line_cost`(decimal). *Indexes:* PK, `product_id`. *Expected rows:* **≈ 400k–600k** (avg 2–3 lines/PO). *Validation:* `MOQ ≤ order_qty ≤ max_order_qty`; `received_qty ≤ order_qty`.

**`fact_shipment`** — *Purpose:* transportation movements (§12). *Grain:* one row per shipment leg. *Key:* `shipment_id`(PK). *Columns:* `shipment_id`(PK), `po_id`(FK,null for internal transfers), `origin_id`, `destination_warehouse_id`(FK), `mode`(enum), `dispatch_date`, `arrival_date`, `distance_km`(float), `transport_cost`(decimal), `carbon_kg`(float), `status`(enum), `delay_days`(int). *Indexes:* PK, `destination_warehouse_id`, `dispatch_date`. *Expected rows:* **≈ 500k**. *Validation:* `arrival_date ≥ dispatch_date`; cost/carbon ≥ 0; distance matches coordinates.

**`fact_returns`** — *Purpose:* returns process (§3.8). *Grain:* `date × product_id × warehouse_id`. *Key:* composite. *Columns:* `date`, `product_id`(FK), `warehouse_id`(FK), `returned_units`(int), `restocked_units`(int), `scrapped_units`(int), `original_sale_ref`(approx window). *Indexes:* (`product_id`,`warehouse_id`,`date`). *Expected rows:* **≈ 300k–500k**. *Validation:* `returned_units ≤` prior-window sales; `restocked+scrapped = returned`.

### 14.4 Design Rationale (major decision: star schema with separated latent-truth fact)

- **Business.** A star schema mirrors how real BI/ERP reporting is structured; planners and analysts join facts to dimensions naturally.
- **ML.** Clean dimension/fact separation makes leakage-safe feature joins explicit; the isolated `fact_demand_truth` enforces the train-on-observed / evaluate-on-latent discipline structurally.
- **Software.** Star schema + Parquet partitioning gives predictable, fast batch reads at multi-million-row scale on a laptop.
- **Interview.** "I designed a proper star schema and physically separated ground-truth demand from observed sales so I can't accidentally leak it" is a strong data-engineering signal.

**Reason.** Analytics-grade, leakage-safe, portable. **Alternatives.** One wide denormalized table (rejected: redundancy, update anomalies, leakage risk); full 3NF OLTP (rejected: join-heavy for analytics). **Trade-offs.** Star schema needs join discipline but suits read-heavy ML workloads. **Future Improvements.** Add slowly-changing-dimension (SCD Type 2) history for price/cost changes.
**Risks.** Composite-key facts at ~5M rows can be slow if unpartitioned. **Validation:** partitioning + index plan; row-count acceptance gates (§16).
**Acceptance Criteria.** All tables generated with expected row counts (±10%); all FKs resolve; all per-table validations pass.
**Future Scalability.** Partitioning strategy scales to 10× SKUs; schema portable to a columnar warehouse (§29).

---

## Section 15 — ER Model

**Purpose.** Specify entity relationships, cardinalities, constraints, referential integrity, and normalization posture — the logical glue over §14. *(Described in prose/tables; no rendered diagram, per standards.)*
**Scope.** Relationship semantics and integrity rules. **Dependencies.** §14. **Inputs.** Table schemas. **Outputs.** Integrity contract for §27.

### 15.1 Cardinalities (authoritative)

| Relationship | Cardinality | Notes |
|---|---|---|
| `dim_category` — `dim_subcategory` | 1 — ∞ | Exactly 5 subcategories per category. |
| `dim_category` — `dim_product` | 1 — ∞ | ~30 products/category. |
| `dim_subcategory` — `dim_product` | 1 — ∞ | Product's subcategory nested in its category. |
| `dim_supplier` — `dim_product` (primary) | 1 — ∞ | Each product one primary supplier. |
| `dim_supplier` — `dim_product` (secondary) | 1 — ∞ (optional) | A-class only. |
| `dim_product` × `dim_warehouse` — `fact_*` | (∞ — 1) each | Facts reference both; series = product×warehouse. |
| `dim_calendar` — all facts | 1 — ∞ | Every fact has a `date`. |
| `dim_promotion` — `fact_sales` | 1 — ∞ (optional) | A sale may reference ≤1 price promo. |
| `dim_supplier` / `dim_warehouse` — `fact_purchase_order` | 1 — ∞ | PO sourced from supplier to warehouse. |
| `fact_purchase_order` — `fact_po_line` | 1 — ∞ | 2–3 lines/PO avg. |
| `fact_purchase_order` — `fact_shipment` | 1 — 1..∞ | PO may split into multiple shipments. |
| `dim_warehouse` — `fact_shipment` (destination) | 1 — ∞ | Inbound destination. |

### 15.2 Referential integrity & constraints

- Every FK value must exist in its parent dimension (enforced at generation and re-checked in §27).
- Composite fact keys unique (no duplicate series-days).
- Domain constraints: enums restricted to allowed values; ranges per §4–§13; non-negativity on quantities/money.
- Temporal constraints: fact `date` ∈ calendar; PO/shipment date orderings (§14.3).
- Business constraints: storage-compatibility (product↔warehouse), MOQ/capacity bounds, inventory identity — all cross-table, validated in §27.

### 15.3 Normalization posture

Dimensions are normalized (category→subcategory→product), facts are intentionally at a single reporting grain (star schema — a controlled denormalization for analytics). Derived/redundant columns (`revenue`, `line_cost`, `inventory_position`) are stored for query performance but are **functionally determined** by other columns and are validated for consistency (they must equal their defining formula — §27), so redundancy never becomes inconsistency.

**Design Rationale.** *Business:* mirrors ERP/BI norms. *ML:* explicit relationships define legal, leakage-safe joins. *Software:* integrity contract becomes an automated test suite. *Interview:* "normalized dimensions, star-schema facts, stored-but-validated derived columns" is a precise, senior answer.
**Reason/Alternatives/Trade-offs.** As §14.4. **Risks.** Stored derived columns drift → §27 consistency checks. **Validation.** Integrity + consistency suite. **Acceptance.** Zero orphan FKs; zero duplicate keys; derived columns consistent. **Future Scalability.** SCD history and additional facts slot in without breaking cardinalities.

---

## Section 16 — Synthetic Data Volume

**Purpose.** Freeze every volume parameter and justify each number so the generator targets are unambiguous and the dataset is neither trivial nor laptop-infeasible.
**Scope.** Row-count targets and their derivation. **Dependencies.** §14, §1 (scale). **Inputs.** Structural constants. **Outputs.** Generator size targets; acceptance gates.

### 16.1 Frozen volumes and derivation

| Dataset / table | Target volume | Derivation & justification |
|---|---:|---|
| Products | **300** | §0.2 amendment; enterprise-plausible portfolio, laptop-trainable. |
| Categories / Subcategories | **10 / 50** | Balanced taxonomy spanning storage/velocity/seasonality. |
| Warehouses | **15** | 1 MotherDC + 14 regional; enough for regional heterogeneity. |
| Suppliers | **30** | Multi-sourcing for A-class + geographic/risk diversity. |
| Regions | **5** | Covers India macro-regions; drives regional effects. |
| Customer segments | **4** | Distinct elasticity/promo behavior. |
| Time span | **1,095 days** (3 yr) | Enough to learn 2+ full yearly cycles + trend; standard for seasonal forecasting. |
| Series (product×warehouse) | **4,500** | 300×15; atomic forecasting units. |
| `fact_demand_truth` | **≈ 4.93M** | 4,500 × 1,095 (dense). |
| `fact_inventory_snapshot` | **≈ 4.93M** | Dense daily state per series (matches the "~5M inventory records" target). |
| `fact_sales` | **≈ 3.0M** | Sparse: intermittent/slow SKUs and post-launch cold starts yield ~60% non-zero series-days (matches "~3M sales records"). |
| `dim_promotion` | **≈ 8k–15k** | Multiple promo types × SKUs × 3 years, festival-clustered. |
| `fact_purchase_order` | **≈ 200k** | Replenishment frequency across 4,500 series over 3 yr under baseline policy. |
| `fact_po_line` | **≈ 400k–600k** | 2–3 lines/PO. |
| `fact_shipment` | **≈ 500k** | POs + splits + internal transfers. |
| `fact_returns` | **≈ 300k–500k** | Category return rates applied to sales. |
| Weather / Holiday rows | **≈ 5,480 each** | 1,096 × 5 regions. |

### 16.2 Why these numbers (major decision)

- **Business.** Volumes resemble a real BU's transaction footprint — millions of sales/inventory rows, hundreds of thousands of POs/shipments — so the system "could exist."
- **ML.** 4,500 series × 1,095 days gives global models ample cross-sectional and temporal signal, with realistic sparsity for intermittent-demand methods; small enough for Document 1's < 10-min batch NFR.
- **Software.** ~5M-row facts in partitioned Parquet are comfortable on a laptop (sub-GB compressed), keeping the project reproducible without a cluster.
- **Interview.** "≈3M sales and ≈5M inventory rows across 4,500 series over 3 years" is concrete, memorable, and defensible.

**Reason.** Realism ∩ tractability. **Alternatives.** 10× larger (rejected for laptop reproducibility in v1; a §29 scale target); much smaller (rejected: toy). **Trade-offs.** Not "big data" scale — deliberately, for reproducibility. **Future Improvements.** 3k/30k-SKU scale runs on cloud (§29).
**Risks.** Sales sparsity miscalibrated → unrealistic density. **Validation:** non-zero series-day ratio measured in EDA against the ~3M target; row counts within ±10% of targets.
**Acceptance Criteria.** Each table within ±10% of target; total on-disk footprint < ~2 GB compressed.
**Future Scalability.** Volumes are a linear function of (SKUs × warehouses × days); scaling is parameter-only.

---

## Section 17 — Synthetic Data Quality (Intentional Imperfections)

**Purpose.** Specify realistic *defects* injected into the observable data so the downstream Data-Validation module (Document 1 Module 2) has real work to do and models must be robust — while keeping ground truth (`fact_demand_truth`) pristine.
**Scope.** Defect types, injection probabilities, and where they may/may not appear. **Dependencies.** §7, §11, §14. **Inputs.** Clean generated data. **Outputs.** Realistically imperfect observable tables + a defect log.

### 17.1 Injected imperfections

| Defect | Where injected | Probability / rate | Business analogue | Must-NOT corrupt |
|---|---|---|---|---|
| **Missing values** | `fact_sales` price, `dim_weather`, some product attributes | 0.5–3% of cells | Sensor/ETL gaps | Keys; inventory identity |
| **Duplicate rows** | `fact_sales`, `fact_shipment` | ~0.1–0.5% | Double-posted transactions | Dimension PKs |
| **Supplier delays** | POs/shipments (already in §6/§12) | per supplier `delay_probability` | Real supply variance | — (already modeled) |
| **Inventory mismatch** | small `fact_inventory_snapshot` discrepancies | ~0.2% of series-days | Cycle-count errors | The *canonical* identity source (kept correct in truth; mismatch only in a "reported" variant) |
| **Price errors** | `fact_sales.effective_selling_price` outliers | ~0.1% | Pricing/tag errors | `dim_product` reference price |
| **Demand spikes** | observable sales (from §7/§18) | event-driven | Viral/bulk buys | — (real signal, not a defect) |
| **Demand collapse** | observable sales (from §18) | event-driven | Demand shocks | — |
| **Extreme events** | via §18 | rare | Black swans | Logged for carve-out |

### 17.2 Rules governing defect injection

- **Ground truth stays clean:** `fact_demand_truth` is never corrupted — it is the evaluation oracle. Defects live only in *observable* tables.
- **Keys and core identities stay valid** unless a defect type explicitly targets a non-key attribute; the inventory balance identity remains satisfiable/repairable (mismatches are flagged, not silently breaking §27's canonical check — see 17.1 note).
- **Every injected defect is logged** (type, location, seed) so the validation module's precision/recall can be measured against known ground truth — a rare, powerful ability.
- **Distinguish defects from signal:** demand spikes/collapse are *real events* (§18), not data errors; they must be preserved by validation, not "cleaned." This teaches the crucial difference between data quality and genuine outliers.

**Design Rationale (major decision: logged, ground-truth-preserving defect injection)**
- **Business.** Real ERP data is messy; a pipeline that only works on clean data is a toy.
- **ML.** Robustness to missing/duplicate/outlier data is a real requirement; and knowing injected-defect ground truth lets us *measure* validation quality.
- **Software.** A defect log turns data-validation into a testable, scored component (precision/recall), not a vibe.
- **Interview.** "I inject and log realistic defects, keeping ground truth pristine, so I can measure my validation's precision/recall and distinguish errors from real outliers" is an exceptional data-engineering answer.

**Reason.** Make validation real and measurable. **Alternatives.** Perfectly clean data (rejected: no validation work, unrealistic). **Trade-offs.** Adds a defect-logging subsystem. **Future Improvements.** Adversarial/drifting defects; schema drift over time.
**Risks.** Over-injection destroys signal. **Validation:** cap total defect rate; verify models still learn; verify validation module recovers logged defects.
**Acceptance Criteria.** Defect rates within configured caps; defect log complete; `fact_demand_truth` uncorrupted; validation module measurable against the log.
**Future Scalability.** New defect types register without changing clean-generation logic.

---

## Section 18 — Business Events (Shocks & Black Swans)

**Purpose.** Define rare, high-impact events that ripple through demand, supply, inventory, transport, and finance — giving the dataset macro-realism and the models/optimizer genuine stress tests.
**Scope.** Event catalog, mechanics, downstream propagation, logging. **Dependencies.** §7 (`f_event`), §10 (weather extremes), §6/§12 (supply/transport), §13 (finance). **Inputs.** Event schedule config. **Outputs.** Event overlays on facts + an event log for evaluation carve-outs.

### 18.1 Event catalog and propagation

| Event | Demand effect | Supply/transport effect | Inventory/finance effect | Duration |
|---|---|---|---|---|
| **COVID-like pandemic** | Sharp collapse in discretionary; surge + hoarding in staples/health/home care | Import lead times ↑↑, cancellations ↑ | Stockouts on essentials, overstock on discretionary; margin shock | Weeks–months |
| **Warehouse fire** | Local supply loss → forced substitution/stockouts | N/A | Inventory write-off at one warehouse; rerouting cost | Days–weeks |
| **Flood (regional)** | Regional demand shift (stock-up then suppression) | Transport delays/reroute (§10/§12) | Damaged stock; access loss | Days–weeks |
| **Fuel price increase** | Mild demand dip (macro) | Transport cost ↑ across modes | Ordering/transport cost ↑ | Months (persistent) |
| **Supplier bankruptcy** | Indirect (availability) | One supplier's orders fail; failover to secondary | Stockouts for single-sourced SKUs; procurement scramble | Permanent from event date |
| **Demand surge** | Category/SKU spike (viral/trend) | Replenishment stress | Stockouts, then bullwhip | Days–weeks |
| **Demand collapse** | Sharp drop (fad ends, recall) | Over-order overhang | Overstock, markdowns, spoilage | Weeks |
| **Inflation** | Gradual elasticity-driven demand shift, esp. value/rural | Cost ↑ | Price/cost drift; margin pressure | Persistent |
| **Currency change** | Import-linked cost shift | Import cost ↑/↓ | COGS on imports changes | Persistent |
| **Political event / strike** | Regional disruption | Transport/labour disruption | Temporary supply gaps | Days |
| **Generic black swan** | Configurable extreme multiplier | Configurable | Configurable | Rare |

### 18.2 Event mechanics and logging

- Events are **scheduled from config** with start date, duration, magnitude, affected scope (region/category/supplier), and a seed — fully reproducible.
- Each event applies overlay multipliers to the relevant drivers (`f_event`, cost factors, lead-time inflators) and is **logged** to an event table.
- The event log enables **evaluation carve-outs**: report model/KPI performance both including and excluding event windows (so a single pandemic month doesn't silently dominate MAPE), and demonstrate optimizer resilience under shocks.

**Design Rationale (major decision: scheduled, logged, multi-system shocks)**
- **Business.** Supply chains are defined by how they handle disruptions; an event-free dataset is naive.
- **ML.** Events create regime shifts and fat tails that test forecast robustness and expose overfitting; carve-outs make evaluation honest.
- **Software.** Config-scheduled, seeded events are reproducible and their propagation is testable across subsystems.
- **Interview.** "I model reproducible, logged macro-events that propagate through demand, supply, and finance, and I report metrics with and without event windows" is a standout systems-thinking answer.

**Reason.** Macro-realism + robustness testing. **Alternatives.** No events (rejected: unrealistic, no stress test); unlogged random shocks (rejected: not reproducible, can't carve out). **Trade-offs.** Cross-subsystem coupling complexity. **Future Improvements.** Correlated/compounding events; RL agent stress-testing (§29).
**Risks.** Events dominating the signal. **Validation:** events rare and logged; carve-out metrics computed; non-event baseline remains the primary evaluation.
**Acceptance Criteria.** Every event logged with scope/seed; propagation visible in ≥2 downstream tables; carve-out evaluation supported.
**Future Scalability.** Event library extensible; supports scenario/digital-twin simulation (§29).

---

## Section 19 — Mathematical Specification (Formal Notation)

**Purpose.** Consolidate the formal mathematics referenced throughout §7–§13 into one authoritative, notation-consistent reference. Nothing here contradicts earlier sections; it formalizes them.
**Scope.** Demand, inventory, lead time, financial, and inventory-theory formulae. **Dependencies.** §4–§13. **Outputs.** The equations every downstream module implements.

### 19.1 Notation and index sets

Let products be indexed by `p ∈ P` (|P| = 300), warehouses `w ∈ W` (|W| = 15), days `t ∈ T` (|T| = 1,095). A **series** is `s = (p, w) ∈ S = P × W`, |S| = 4,500. Random draws use a master seed `Ω` with deterministic sub-seeds `Ω(entity)`.

### 19.2 Demand function (formalizes §7)

Expected demand (intensity):

  **λ(p,w,t) = base(p,w) · ∏_{k∈K} f_k(p,w,t)**

where K is the driver set {trend, weekly, yearly, monthly, promo, holiday, weather, price, cross, region, marketing, econ, lifecycle, stockout_history, event}, each `f_k ≥ f_min > 0` and centered at 1 under neutral conditions, and `λ` is capped at `λ_max(p)` to prevent non-physical explosions.

Realized latent demand (over-dispersed count):

  **D(p,w,t) ~ NegBin(mean = λ(p,w,t), dispersion = r(p))**, with Var = λ + λ²/r(p).

Selected driver forms:
- Trend: `f_trend(t) = (1 + g_p)^{(t − t_0)/365}`, `g_p ∈ [−0.10, 0.20]`.
- Yearly seasonality: `f_yearly(t) = exp( Σ_{h=1}^{H} [a_{c,h} cos(2πh·doy/365) + b_{c,h} sin(2πh·doy/365)] )`, normalized to unit annual mean, per category `c(p)`, harmonics `H`.
- Weekly: `f_weekly(t) = ω_{c, dow(t)}`, with `mean_{dow} ω = 1`.
- Own-price elasticity: `f_price(p,t) = ( price(p,t) / price_ref(p) )^{ε_p}`, `ε_p < 0`.
- Promotion (formalizes §8.2): `f_promo = 1 + u_type · [1 − exp(−β · δ)]`, discount depth `δ`, saturation `β`, bounded by `promo_cap(c)`; post-promo dip `f_promo(t') = 1 − ρ·(borrowed)` over the following window with Σ conservation fraction.
- Stockout-history decay: `f_soh(s,t) = 1 − γ · SO_rate(s, [t−τ, t−1])`, bounded in `[f_soh_min, 1]`.

### 19.3 Inventory balance (formalizes §11.2)

For each series and day:

  **I_close(s,t) = I_open(s,t) + R(s,t) + Ret(s,t) − U(s,t) − Dmg(s,t) − Shr(s,t)**

subject to `I_close(s,t) ≥ 0` and `I_open(s,t) = I_close(s,t−1)`, where R = received, Ret = returned-to-stock, U = units_sold, Dmg = damaged, Shr = shrinkage.

Censoring (formalizes §3.6/§7.3): **U(s,t) = min( D(s,t), I_open(s,t) + R(s,t) )**; lost sales **LS(s,t) = D(s,t) − U(s,t) ≥ 0**.

Inventory position: **IP(s,t) = I_close(s,t) + OnOrder(s,t) − Backorder(s,t)**.

### 19.4 Lead-time distribution (formalizes §6.3)

Realized lead time **L ~ Gamma(k, θ)** with `k = (μ_L/σ_L)²`, `θ = σ_L²/μ_L`, so E[L]=μ_L, SD[L]=σ_L, L ≥ 0. With prob `p_delay`, add `Δ ~ Gamma` (mean `avg_delay_days`); with prob `p_cancel`, order voided (re-issue). Total inbound lead time = supplier component + transport component (§12), each non-negative.

### 19.5 Inventory-theory formulae

- **Safety stock:** **SS(s) = z_{α(class)} · σ_{DL}(s)**, where `σ_{DL}` is the standard deviation of demand over lead time. Under independence, **σ_{DL} = √( E[L]·σ_D² + E[D]²·σ_L² )** (demand + lead-time variance combined). `z_{α}` from target cycle service level (A:98%→2.05, B:95%→1.645, C:90%→1.28).
- **Reorder point:** **ROP(s) = E[D]·E[L] + SS(s)**.
- **Economic Order Quantity:** **EOQ(s) = √( 2·A·Ď / h )**, where A = fixed ordering cost, Ď = annual demand, h = per-unit annual holding cost = `unit_cost · holding_rate_annual(w)`. Order quantity `Q = clip(EOQ, MOQ, min(max_order_qty, supplier_max))`.
- **Service level (cycle):** **CSL = 1 − (stockout cycles / total cycles)**; **Fill rate = Σ U / Σ D** over the evaluation window.
- **Inventory turnover:** **ITR = COGS_annual / avg_inventory_value**.

### 19.6 Financial formulae (formalizes §13)

- **Revenue:** `Rev = Σ_{s,t} U(s,t)·price_eff(s,t)`.
- **COGS:** `Σ_{s,t} U(s,t)·c_unit(p)`; **Gross Margin** `= Rev − COGS`.
- **Holding cost:** `HC = Σ_{s,t} Ī(s,t)·c_unit(p)·(holding_rate_annual(w)/365)`, `Ī = ` avg on-hand.
- **Ordering cost:** `OC = N_PO · A + TransportCost`.
- **Transport cost:** `Σ_{shipments} base_rate(mode)·dist·chargeable + fixed`; **Carbon** `= Σ ef(mode)·dist·chargeable`.
- **Stockout cost:** `SC = Σ_{s,t} LS(s,t)·(price(p) − c_unit(p)) + goodwill`.
- **Net profit (modeled):** `GM − HC − OC − SC − writeoffs(Dmg,Shr,Spoilage)`.
- **Working capital (inventory):** `avg_inventory_value + receivables − payables(terms)`.

### 19.7 Assumptions (mathematical)

- Effects compound multiplicatively; `log λ` is additive in effects (tree/GBM-friendly).
- Demand is over-dispersed (NegBin, not Poisson).
- Demand and lead time independent for the σ_{DL} formula (a standard, documented simplification; correlation is a §24 sensitivity/§29 extension).
- Constant local price elasticity.
- Holding cost linear in average inventory value; ordering cost fixed per order.

**Validation Strategy.** Each formula implemented as a pure, unit-tested function; identities (inventory balance, revenue = U·price, σ_{DL}) checked by property-based tests; EOQ/ROP/SS sanity-checked against textbook cases.
**Acceptance Criteria.** All equations implemented exactly as written; no downstream module redefines a formula given here.
**Future Scalability.** Correlated demand-lead-time, non-constant elasticity, and stochastic-optimization variants extend this section without contradicting it (§29).

---

## Section 20 — Research Review

**Purpose.** Anchor every major subsystem to industry practice and academic literature, with a comparison of alternatives, so design choices are defensible as *informed*, not arbitrary.
**Scope.** Demand generation, forecasting model family, inventory theory, data engineering. *(References cited by name/venue, not reproduced.)*

### 20.1 Synthetic demand generation

- **Industry practice.** Retailers and vendors (Amazon, Walmart Labs, o9, Blue Yonder) use simulation/digital-twin environments to test policies before deployment; academic supply-chain uses discrete-event simulation and agent-based models.
- **Academic references (by name).** Makridakis M4/M5 competition design (hierarchical retail demand, Walmart data); Hyndman & Athanasopoulos, *Forecasting: Principles and Practice* (decomposition, ETS); Syntetos & Boylan on intermittent demand; Croston's method literature; Silver, Pyke & Peterson, *Inventory Management and Production Planning*.
- **Alternatives to our multiplicative NegBin process.** (a) Bootstrapping/resampling a real dataset — no known ground truth; (b) pure Poisson GLM — under-dispersed; (c) deep generative (GANs/TimeGAN) — opaque, no interpretable ground truth. **Chosen:** interpretable multiplicative decomposition + NegBin for known, controllable ground truth.

| Method | Ground truth | Interpretability | Realism | Complexity |
|---|---|---|---|---|
| Multiplicative + NegBin (**chosen**) | Known/controllable | High | High | Medium |
| Resample real data | Unknown | Medium | High | Low |
| Poisson GLM | Known | High | Medium (under-dispersed) | Low |
| Deep generative (TimeGAN) | Unknown | Low | High | High |

### 20.2 Forecasting model family (previewing later documents)

- **Industry practice.** Gradient-boosted trees (LightGBM/XGBoost) dominate the M5 retail competition; global models + engineered lags are standard; Prophet/ETS for interpretable baselines; deep models (N-BEATS, DeepAR, Temporal Fusion Transformer) for scale.
- **Comparison (interpretability vs. accuracy vs. cost).** GBMs: high accuracy, medium interpretability (SHAP), low compute → **primary**. Statistical (ETS/Prophet): interpretable baselines. DL (LSTM/TFT): high capacity, high compute, lower interpretability → benchmark/stretch (Document 1 out-of-scope for v1, §21).

### 20.3 Inventory theory

- **Industry/academic.** Classical EOQ (Harris/Wilson), (s,Q)/(R,S) policies, newsvendor for perishables, service-level safety stock (Silver-Pyke-Peterson), King's σ_{DL} formula for combined demand/lead-time variance.
- **Alternatives.** Deterministic EOQ only (ignores variability), full stochastic dynamic programming (optimal but intractable at scale), RL policies (powerful, data-hungry — §29). **Chosen:** service-level-driven (s,Q)/(R,S) with combined-variance safety stock — the industry-standard, interpretable, scalable baseline to *optimize*.

### 20.4 Data engineering

- **Practice.** Star-schema dimensional modeling (Kimball); columnar storage (Parquet/Arrow); schema-on-read validation (Great Expectations / Pandera); data contracts.
- **Chosen** per §14: star schema + Parquet + schema/business validation, with logged defect injection for measurable validation quality (§17).

**Acceptance Criteria.** Every major subsystem in this document maps to ≥1 cited practice/reference and a stated reason for the chosen method over alternatives.

---

## Section 21 — Benchmark Strategy

**Purpose.** Fix the model benchmark hierarchy that later documents will implement and compare, ensuring every advanced model is judged against honest, progressively stronger baselines.
**Scope.** The benchmark ladder and its role. **Dependencies.** §7, §19, §23.

### 21.1 Benchmark ladder (weakest → strongest)

1. **Naïve** (last value) — absolute floor.
2. **Seasonal Naïve** (value from same weekday/last year) — captures seasonality trivially; the *real* bar to beat.
3. **Moving Average** — smooths noise.
4. **Linear Regression** (with calendar/promo features) — first true feature-based model.
5. **Random Forest** — non-linear, no tuning baseline.
6. **XGBoost** — strong gradient boosting.
7. **LightGBM** — primary production candidate (speed/accuracy).
8. **CatBoost** — categorical-native comparison.
9. **Prophet** — interpretable statistical benchmark (trend/seasonality/holidays).
10. **LSTM** — sequence-model benchmark (stretch).
11. **Temporal Fusion Transformer (TFT)** — SOTA deep benchmark (stretch/future).

### 21.2 Role and rules

- Every model reports improvement **vs. Seasonal Naïve** (the meaningful baseline), not just vs. Naïve.
- Ladder is evaluated with the **same** backtesting harness, features (where applicable), and per-segment (ABC×XYZ) breakdown (§23).
- v1 commits to items **1–9**; **10–11 are documented stretch/future** (consistent with Document 1's DL out-of-scope). Their inclusion here defines what future documents will compare against so the roadmap is fixed now.

**Design Rationale.** *Business:* proves the advanced model earns its complexity. *ML:* prevents the classic error of reporting a fancy model with no honest baseline. *Software:* one harness, many models. *Interview:* "every model beats Seasonal Naïve on the same harness, reported per ABC×XYZ segment" is exactly what a rigorous reviewer wants.
**Acceptance Criteria.** Ladder implemented in order; each rung beats the prior on ≥ the aggregate metric or is explicitly explained; Seasonal Naïve is the reference for all % improvements.

---

## Section 22 — Resume-first Design

**Purpose.** Make explicit which résumé bullet each module enables, so the build is steered toward defensible, quantified outcomes from day one.
**Scope.** Module → outcome → bullet mapping.

| Module / subsystem | Business outcome it produces | Enabled résumé bullet (quantified later) |
|---|---|---|
| Synthetic Enterprise (this doc) | Known-ground-truth benchmark | "Designed a configurable synthetic retail enterprise (300 SKUs, 15 DCs, 30 suppliers, 3 yr) with separated latent-vs-censored demand as a controlled forecasting benchmark." |
| Forecasting | Lower forecast error | "Cut forecast error ≥20% vs. Seasonal Naïve; <10% MAPE on A-class SKUs via LightGBM global model with engineered lag/promo/holiday features + SHAP." |
| Inventory Optimization | Lower holding cost | "Reduced holding cost >15% via EOQ + service-level safety stock (ABC/XYZ-differentiated) driven by forecast-error distributions." |
| Simulation & Evaluation | Higher service level | "Raised cycle service level to >97% and cut stockouts >20% in a forecast-driven inventory simulation; quantified impact in ₹." |
| Recommendation Engine | Actionable, prioritized decisions | "Built a recommendation engine translating forecasts into prioritized reorder actions with per-action ₹ impact." |
| Data Validation | Data trust | "Engineered a validation gate with measured precision/recall against injected, logged data defects." |
| MLOps | Reproducibility & rigor | "Delivered a reproducible, tracked (MLflow/DVC), CI-tested pipeline." |
| Real-data validation (Phase F) | Generalization proof | "Re-pointed the frozen pipeline at a real retail dataset and reproduced accuracy/KPI gains, proving generalization." |

**Acceptance Criteria.** Every future module cites the bullet it serves; no module ships without a quantifiable outcome tied to a KPI (§23).

---

## Section 23 — Evaluation-first Design

**Purpose.** Force every module to define its success measurement *before* it is built.
**Scope.** Per-module target metric, dataset, KPI, threshold, method, expected outcome.

| Module | Target metric | Evaluation dataset | Business KPI | Acceptance threshold | Validation method | Expected outcome |
|---|---|---|---|---|---|---|
| Data generation | Distributional fidelity | Full synthetic | — | Effects recoverable in EDA | Seasonality/promo-uplift/CoV checks | Intended structure present |
| Data validation | Defect precision/recall | Defect-injected tables | Data trust | P≥0.9, R≥0.9 on logged defects | Compare vs. defect log (§17) | Reliable gate |
| Forecasting | WAPE/MAPE/RMSE/pinball, per ABC×XYZ | Rolling-origin backtest | Forecast accuracy | ≥20% RMSE gain vs. Seasonal Naïve; A-class MAPE<10% | Backtesting harness | Beats baselines per segment |
| Inventory optimization | Total cost (₹), SS/ROP correctness | Hold-out simulation | Holding cost, service level | Holding −15%, CSL>97% vs. baseline policy | Inventory simulation | Cost down, service up |
| Recommendation | Decision quality / ₹ impact | Simulated actions | Stockout ↓, ₹ impact | Stockout −20% | Simulated policy vs. baseline | Prioritized, positive-₹ actions |
| Dashboard | KPI parity w/ evaluation | KPI computations | Exec visibility | KPIs match evaluation exactly | Cross-check dashboard vs. eval module | Single source of truth |

**Design Rationale.** Defining metrics first prevents metric-shopping after results. **Acceptance Criteria.** No module built before its row here is filled and agreed.

---

## Section 24 — Sensitivity Analysis Plan

**Purpose.** Predefine "what-if" experiments (run in later phases) that quantify how business outcomes respond to parameter shifts — feeding the dashboard's scenario simulator (Document 1 §8.4).
**Scope.** Perturbation list, mechanism, expected direction of impact.

| Perturbation | Mechanism | Expected business impact (hypothesis) |
|---|---|---|
| **Holding cost +10%** | ↑ `holding_rate_annual` | ↓ optimal order size / safety stock; total holding cost ↑; favors leaner inventory. |
| **Lead time +5 days** | ↑ `avg_lead_time_days` | ↑ ROP & safety stock; ↑ stockout risk if unadjusted; ↑ working capital. |
| **Promotion +20%** | ↑ promo depth/uplift | ↑ demand peaks & forecast error at peaks; ↑ stockout risk on A-class; revenue ↑, margin/unit ↓. |
| **Demand spike +50%** | Inject surge (§18) | Bullwhip; stockouts then overstock; tests optimizer resilience. |
| **Supplier delay +40%** | ↑ `delay_probability`/`avg_delay_days` | ↑ stockouts; ↑ required safety stock; ↑ stockout cost. |
| **Weather extremes** | Force extreme regimes (§10) | Category-specific demand shocks; tests weather-feature value. |

**Design Rationale.** *Business:* executives ask "what if lead time slips?"; the simulator answers in ₹. *ML:* reveals model robustness to distribution shift. *Interview:* "I can quantify the ₹ impact of a 5-day lead-time slip" is a compelling scenario-planning claim.
**Acceptance Criteria.** Each perturbation is reproducible (seed + config delta) and produces a signed KPI delta table; directions match hypotheses or discrepancies are explained.

---

## Section 25 — Ablation Study Plan

**Purpose.** Predefine feature-removal experiments to quantify each feature group's contribution to forecast accuracy — justifying feature-engineering effort and exposing over-reliance.
**Scope.** Feature groups to ablate, expected impact.

| Ablation (remove) | Rationale | Expected impact on error |
|---|---|---|
| **Promotion features** | Largest controllable driver (§8) | Large error ↑, esp. A-class / promo-heavy categories. |
| **Holiday features** | Dominant seasonality (§9) | Large error ↑ around festivals; regional models hit hardest. |
| **Weather features** | Exogenous, *forecasted* at inference (§10) | Moderate ↑ for weather-sensitive categories; small elsewhere — tests whether weather earns its uncertainty. |
| **Lag features** | Core autoregressive signal | Large error ↑ across the board. |
| **Rolling-stat features** | Trend/level smoothing | Moderate ↑; more for volatile (Z) SKUs. |
| **Competitor/own-price features** | Elasticity signal (§7) | Moderate ↑ for elastic categories. |
| **Inventory/availability features** | Censoring/context | Small–moderate; risk of leakage if misused (must use *lagged* availability only). |

**Design Rationale.** *ML:* ablation is the standard evidence that features matter and aren't noise. *Interview:* "removing promo features raised A-class WAPE by X%" is concrete proof of feature value. **Acceptance Criteria.** Each ablation run on the same harness/seed; contribution table produced; leakage-prone features (inventory) validated to use only lagged values.

---

## Section 26 — Reproducibility

**Purpose.** Mandate the reproducibility contract every future experiment must satisfy (extends Document 1 Module 11).
**Scope.** What must be captured per run.

Every experiment run **must** persist, as a tracked record (MLflow run + DVC-versioned artifacts):

- **Random seed** (master `Ω` and any sub-seeds).
- **Dataset version** (DVC hash of the exact data snapshot).
- **Feature version** (feature-pipeline version/hash).
- **Hyperparameters** (full config).
- **Metrics** (all §23 metrics, per segment).
- **Git commit** (code state).
- **Environment** (OS, container image).
- **Python version** and **library versions** (lockfile).
- **Configuration version** (this enterprise-design version, e.g., "Doc2 v2.0").

**Rule (normative):** any result quoted in a résumé, dashboard, or report must be traceable to a run record containing all of the above. Unreproducible numbers are not reportable.
**Design Rationale.** *Engineering:* reproducibility is the difference between a science project and an experiment log. *Interview:* "every quoted metric ties to a seed, data hash, and git commit" is a maturity signal most student projects lack.
**Acceptance Criteria.** A run cannot be marked complete unless all fields are populated; a random audit reproduces a stored metric within numerical tolerance.

---

## Section 27 — Validation Rules (Master Checklist)

**Purpose.** Consolidate every machine-checkable rule the Data-Validation module (Document 1 Module 2) enforces before any modeling. This is the data-trust gate.
**Scope.** All invariants; cross-references to their defining sections.

| # | Rule | Type | Defined in | Severity |
|---|---|---|---|---|
| V1 | **Inventory conservation:** `I_close = I_open + R + Ret − U − Dmg − Shr`, `≥0`, `I_open(t)=I_close(t−1)` | Business identity | §11.2, §19.3 | Hard (block) |
| V2 | **Demand conservation / censoring:** `0 ≤ U ≤ D`; `LS = D − U ≥ 0` | Business identity | §7.3, §19.3 | Hard |
| V3 | **Price validation:** `unit_cost < selling_price`; `effective_price ≥ cost·(1+floor)` except flagged loss-leaders | Domain | §4, §8.3 | Hard (warn for loss-leaders) |
| V4 | **Lead-time validation:** realized `L ≥ 0`; total = supplier + transport; within caps | Domain | §6.3, §12, §19.4 | Hard |
| V5 | **Warehouse capacity:** on-hand units/volume ≤ capacity (normal periods) | Constraint | §5.3 | Hard (event windows: warn) |
| V6 | **Supplier capacity / MOQ:** `MOQ ≤ order_qty ≤ min(max_order_qty, supplier_max)` | Constraint | §4, §6 | Hard |
| V7 | **Referential integrity:** all FKs resolve | Structural | §15 | Hard |
| V8 | **Constraint validation:** enums/ranges/non-negativity per schema | Structural | §14 | Hard |
| V9 | **Consistency of derived columns:** `revenue=U·price`, `line_cost=qty·cost`, `IP` formula hold | Consistency | §15.3 | Hard |
| V10 | **Temporal integrity:** dates in calendar; PO/shipment orderings | Temporal | §14.3 | Hard |
| V11 | **Storage compatibility:** SKU regime ⊆ warehouse storage types | Business | §5.3 | Hard |
| V12 | **Ground-truth purity:** `fact_demand_truth` uncorrupted; never in training features | Governance | §14.3, §17.2 | Hard |
| V13 | **Defect recovery:** injected defects (§17) detected at P≥0.9,R≥0.9 | Quality metric | §17 | Metric gate |
| V14 | **Volume gate:** table row counts within ±10% of §16 targets | Volume | §16 | Warn/block |
| V15 | **Distribution gate:** ABC/XYZ proportions, sparsity, seasonality within tolerance | Statistical | §4.4, §7, §16 | Warn |

**Rule.** V1–V12 are **hard gates**: failing any blocks the pipeline. V13–V15 are quality/statistical gates producing a scored report.
**Acceptance Criteria.** All hard gates pass on the generated dataset before EDA begins; validation report artifact produced and versioned.

---

## Section 28 — Assumptions & Limitations

**Purpose.** Document every assumption so reviewers/interviewers see the boundaries explicitly (a strength, not a weakness).
**Scope.** Business, ML, engineering, operational assumptions and limitations.

**Business assumptions.** Single sales country (India), INR ledger; one modeled BU; everyday-low-price base with promo overlays; price is an input, not optimized (v1); baseline replenishment policy is intentionally suboptimal.
**ML assumptions.** Multiplicative demand composition; over-dispersed (NegBin) counts; demand–lead-time independence for σ_{DL}; constant local price elasticity; holiday/promo calendars known in advance; weather only forecasted at inference; one dominant lifecycle per SKU in-horizon.
**Engineering assumptions.** Daily grain; day-level dates (no intraday); Parquet store (Postgres-portable); laptop-scale reproducibility; single master seed governs all randomness.
**Operational assumptions.** Single-echelon inventory modeling (warehouse grain) inside a multi-echelon enterprise; last mile abstracted; store demand aggregated to warehouse.
**Limitations (v1).** No multi-echelon optimization; no price/markdown optimization; no deep-learning models in the committed scope; no real-time/streaming; no multi-currency; correlated disruptions simplified. Each limitation maps to a §29 future extension.

**Acceptance Criteria.** No downstream module silently violates an assumption here; any change to an assumption is a documented amendment (like §0.2).

---

## Section 29 — Scalability

**Purpose.** Show the design scales along a clear ladder without architectural rewrites.
**Scope.** Growth path and what changes at each step.

| Stage | Scale | What changes | What stays the same |
|---|---|---|---|
| **v1 (this)** | 300 SKUs, 15 WH, 4,500 series | — | Baseline architecture |
| **3,000 SKUs** | 10× SKUs | Distribution parameters, partitioning; still laptop-feasible with tuning | Schema, generator logic, formulae |
| **30,000 SKUs** | 100× | Move to cloud/distributed compute (Spark/Dask), warehouse (BigQuery/Snowflake) | Star schema, data contract, model family |
| **Global retail** | Multi-country | Add country dimension, per-country calendars/weather/regs | Core entities & processes |
| **Multiple currencies** | FX | Currency dimension + FX conversion in financial model | Financial identities |
| **Cloud deployment** | Production | Containerized services, managed store, orchestration | API/dashboard contracts (Doc 1) |
| **Digital twin** | Scenario engine | Promote generator to interactive simulator | Demand/inventory math |
| **RL inventory optimization** | Learned policies | Replace (s,Q)/(R,S) with RL agents trained in the twin | Simulation environment, KPIs |
| **Multi-agent AI** | Autonomous planning | Agents per function (procurement, replenishment) negotiating | Enterprise model, data contract |

**Design Rationale.** Because volumes are `f(SKUs × warehouses × days)` and logic is config-driven, scaling is parameter/infra work, not redesign. **Acceptance Criteria.** No scaling stage requires changing the §14 data contract or §19 formulae — only parameters and infrastructure.

---

## Section 30 — Versioning (Milestone Roadmap)

**Purpose.** Fix the version milestones so progress is legible and each version has a definition-of-done.
**Scope.** v0.1 → v1.0 map (aligned to Document 1 phases).

| Version | Milestone | Definition of done | Doc 1 phase |
|---|---|---|---|
| **v0.1** | Design (Doc 1) | Blueprint approved | A |
| **v0.2** | Enterprise Design (Doc 2 — this) | This document frozen; validation checklist agreed | B |
| **v0.3** | Synthetic Generator | Generator emits all §14 tables at §16 volumes, reproducibly | B/C |
| **v0.4** | Data Validation | All §27 hard gates pass; defect recovery ≥ targets | C |
| **v0.5** | EDA | Intended effects (§7–§10) empirically confirmed | D |
| **v0.6** | Feature Engineering | Leakage-safe feature store versioned | D |
| **v0.7** | Forecasting | Benchmark ladder (§21) run; targets (§23) met | D |
| **v0.8** | Inventory Optimization | EOQ/ROP/SS + simulation; holding −15%, CSL>97% | E |
| **v0.9** | Dashboard | Exec/forecast/inventory/scenario views; KPIs match eval | G |
| **v0.10** | Deployment | FastAPI + Docker + MLflow/DVC + CI | G |
| **v1.0** | Production + Real-data validation | Frozen pipeline reproduces gains on real dataset (Phase F) | F/G |

**Acceptance Criteria.** Each version tagged in git with its definition-of-done met; this document's version (Doc2 v2.0) recorded in every run's config version (§26).

---

## Section 31 — Interview Preparation

**Purpose.** Equip the builder to defend every major design choice under questioning — the ultimate goal (top placements).
**Scope.** Likely questions, follow-ups, defenses, alternatives, common mistakes — per major area.

### 31.1 Synthetic data (why not a real dataset?)
- **Likely Q:** "Why synthetic data instead of Kaggle/M5?" **Defense:** synthetic gives *known ground truth* (latent demand), controllable difficulty, and the ability to *measure* validation quality; the frozen pipeline is then proven on real data (Phase F) — best of both. **Follow-up:** "Isn't synthetic unrealistic?" → decomposed multiplicative NegBin process calibrated to real retail phenomena (festivals, promos, censoring, lead-time variance) and reconciled to a target BU revenue. **Common mistake:** claiming synthetic == real; instead frame it as a *controlled benchmark* plus a real-data generalization test.

### 31.2 Demand model
- **Q:** "Why multiplicative and NegBin?" **Defense:** effects compound; `log λ` additive suits GBMs; NegBin captures over-dispersion Poisson can't. **Follow-up:** "How do you avoid leakage?" → promo/holiday calendars are known-in-advance (Sales-owned plans, §2), weather is only *forecasted*, inventory features are lagged, and `fact_demand_truth` is physically isolated (§14/§27 V12). **Mistake:** using realized outcomes (fill, stockout) as features.

### 31.3 Ground truth vs. censored sales
- **Q:** "How do you know your model is good if sales are censored by stockouts?" **Defense:** we generate latent demand separately, train on observed sales, and *evaluate against latent demand* — and we quantify lost sales in ₹. This is the project's signature idea. **Mistake:** training and evaluating both on censored sales (systematic under-forecasting of true demand).

### 31.4 Inventory optimization
- **Q:** "Isn't beating your own baseline circular?" **Defense:** the *generator's* replenishment policy is intentionally naive and the optimizer never reads generator parameters — only observed data; gains are real headroom, then re-verified on real data. **Follow-up:** "Why (s,Q)/(R,S) not RL?" → interpretable, industry-standard, tractable baseline; RL is a documented §29 extension. **Mistake:** optimizing to generator internals (leakage).

### 31.5 Evaluation
- **Q:** "Which metric and why?" **Defense:** WAPE/pinball for intermittent SKUs (MAPE breaks on zeros), per ABC×XYZ segment, plus business KPIs in ₹ via simulation; all vs. Seasonal Naïve. **Follow-up:** "How do events affect metrics?" → event windows are logged and reported with carve-outs (§18). **Mistake:** a single aggregate MAPE hiding CZ failure.

### 31.6 Data engineering
- **Q:** "How do you ensure data quality?" **Defense:** star schema + hard validation gates (§27) + *logged, injected* defects so validation precision/recall is measured, not assumed. **Mistake:** treating real demand spikes as defects to "clean."

### 31.7 Reproducibility & scale
- **Q:** "Could someone reproduce your numbers / scale this?" **Defense:** seed + data hash + git commit + env per run (§26); config-driven volumes scale to 30k SKUs / cloud / digital twin without schema or formula changes (§29). **Mistake:** unreproducible, hand-tuned results.

### 31.8 General defense pattern
For any "why did you choose X?": state **(1)** the business reason, **(2)** the alternative and why it was rejected, **(3)** the trade-off accepted, **(4)** the future extension that removes the limitation. Every §-level Design Rationale in this document is written to supply exactly those four points.

**Acceptance Criteria.** The builder can, for each of §31.1–§31.7, deliver the defense, one alternative, one trade-off, and one future extension without notes.

---

## Document Close

### Traceability summary
- **Every entity** (§4–§6) is consumed by a fact table (§14) and ≥1 formula (§19).
- **Every demand driver** (§7) is independently ablatable (§25) and validated in EDA (§23).
- **Every invariant** (§11, §19) is a validation rule (§27).
- **Every module** maps to a résumé bullet (§22), an evaluation contract (§23), and a version milestone (§30).
- **Every major decision** carries Business/ML/Engineering/Interview rationale plus Reason/Alternatives/Trade-offs/Future/Risks/Validation/Acceptance/Scalability.

### Consistency with Document 1
Document 2 supersedes Document 1's enterprise-scale figures (§0.2) and refines its single-echelon commitment (§0.3). All other Document 1 decisions (stack, phases, KPI targets, baseline-vs-optimized verdict, synthetic→real generalization) are preserved and elaborated. **Reconciliation complete:** Document 1 was revised to v1.1 (§8, §9, §13 updated; defers to Doc 2 §14–§15 for the data contract). The two documents are consistent.

### Change log
| Version | Date | Change |
|---|---|---|
| 2.0 | 2026-07-25 | Initial Synthetic Enterprise Design Specification (Sections 0–31). Design frozen. Amends Document 1 enterprise scale. |

*End of Document 2 — Synthetic Enterprise Design Specification.*
