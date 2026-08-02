# Document 4 — Data Validation Specification

> **Document class:** Software Requirements Specification + Technical Design Document (build spec).
> **Standard:** Internal Amazon/Microsoft engineering design-doc quality. Implementation-ready without unstated decisions.
> **Constraint:** Specification only — no source code, SQL, or literal pseudocode. Rules and algorithms are expressed as ordered, natural-language steps and spec tables.

| | |
|---|---|
| **Project** | Intelligent Demand Forecasting & Inventory Optimization Platform (`DemandForecastingAI`) |
| **Document** | 4 of N — Data Validation Specification |
| **Depends on** | Document 1 (Blueprint v1.1) · Document 2 (Enterprise Design v2.0) · Document 3 (Generator Spec v3.0) |
| **Implements** | Module 2 (Data Validation); milestone **v0.4** (Doc 2 §30) |
| **Version** | 4.0 (spec frozen) |
| **Status** | Phase C — Data validation build spec |
| **Date** | 2026-07-25 |

---

## 1. Purpose, Scope, and Position

**Purpose.** Specify the **data-trust gate**: a module that consumes the generator's output (Doc 3 §7) and *proves* it satisfies every structural, business, cross-table, and statistical rule before any EDA/feature/model work is allowed to begin. Uniquely, because the generator **logs the defects it injects** (Doc 2 §17, Doc 3 §6.10), this module also **scores its own detection quality** (precision/recall) — validation that is measured, not assumed.

**Scope (in).** Validation of the full dataset: schema/structural, business invariants, cross-table consistency, statistical/distributional gates, defect-recovery scoring, ground-truth governance; the validation **report artifact**; pipeline/CI gating; and the (relaxed) profile for validating **real** data in Phase F.

**Scope (out).** Generating data (Doc 3). Fixing/repairing data (this module **detects and gates**, it does not silently repair — see §5.4). EDA/statistics for insight (that is Module 3 / v0.5; this module's statistics are pass/fail gates, not exploration).

**Position in pipeline.**

> Generator (Doc 3) → Parquet + defect log + event log + manifest → **[This: Validation Gate / Module 2]** → (pass ⇒ EDA v0.5 …) / (fail ⇒ pipeline halts) 

**Definition of Done (v0.4).** On the generator's default output, the module runs all rules, produces a versioned validation report, **passes all hard gates**, achieves **defect-detection precision ≥ 0.90 and recall ≥ 0.90** against the defect log, correctly **exempts logged events** from statistical anomaly flags, halts the pipeline on any hard failure, and runs in CI on every PR.

---

## 2. Design Stance & Architecture

### 2.1 Stance
- **Fail-fast gate, not a cleaner.** The module's job is to *decide* whether data is trustworthy and to *diagnose* precisely where it is not. It never mutates the dataset (except to emit a separate report). Repair, if ever needed, is an explicit, logged, downstream decision — never a silent side effect.
- **Declarative rules over imperative checks.** Every rule is a first-class, catalogued object (id, layer, severity, scope, threshold) so the rule set is auditable, testable, and versioned — not scattered `if` statements.
- **Contract-bound.** The schema layer binds to the Document 2 §14 contract; a schema drift is a hard failure, protecting every downstream consumer.

### 2.2 Tooling (from the frozen stack, Doc 1 §10)
- **Schema layer:** Pandera schemas (types, nullability, ranges, uniqueness, allowed values) — declarative, testable.
- **Business/cross-table/statistical layers:** a **custom rule engine** (a registry of rule objects), because these checks span rows/tables and encode domain identities Pandera alone cannot express.
- **Report:** structured artifact (Parquet + JSON summary), DVC-versioned, MLflow-logged.

### 2.3 Component map
| # | Component | Responsibility |
|---|---|---|
| C0 | **Loader** | Read Parquet tables, defect log, event log, manifest; bind schema descriptor. |
| C1 | **Schema validator (L1)** | Structural conformance per table (Pandera). |
| C2 | **Business-rule engine (L2)** | Row/aggregate invariants (identities, bounds). |
| C3 | **Cross-table validator (L3)** | Referential + inter-table consistency. |
| C4 | **Statistical gate (L4)** | Distribution/volume gates; event-aware anomaly checks. |
| C5 | **Defect-recovery scorer (L5)** | Precision/recall/F1 vs. defect log. |
| C6 | **Governance checker (L6)** | Ground-truth purity & leakage-boundary checks. |
| C7 | **Report builder** | Aggregate results → report artifact + pass/fail verdict. |
| C8 | **Gate/CI hook** | Exit status that blocks or allows the pipeline. |

---

## 3. Validation Layers (L1–L6)

Each layer states what it checks, its inputs, and its outputs. Layers run in order; L1 failures can short-circuit deeper layers per policy (§6).

### 3.1 L1 — Schema / Structural
Per table (Doc 2 §14): column presence, exact dtype, nullability, value domains (enums), numeric ranges, primary-key uniqueness (incl. composite fact keys), and no unexpected columns. Also verifies partitioning layout and that the emitted schema descriptor equals the Doc 2 §14 contract. **Output:** per-table pass/fail + offending columns/rows.

### 3.2 L2 — Business Invariants
Row-level and per-series-day identities and bounds (Doc 2 §19/§27), e.g.: inventory conservation, opening=prior-closing, non-negativity, censoring (`0 ≤ U ≤ D`, `lost ≥ 0`), price sanity (`cost < price`; net price ≥ floor except flagged loss-leaders), lead-time non-negativity and caps, MOQ/max/supplier-cap on order quantities, storage compatibility, temporal orderings, and derived-column consistency (`revenue=U·price`, `line_cost=qty·cost`, inventory-position formula). **Output:** per-rule violation counts + example offending keys.

### 3.3 L3 — Cross-Table Consistency
Referential integrity (all FKs resolve), and inter-table identities the generator's staging must satisfy: **receipts↔shipments** (every `received` in inventory matches a shipment arrival, Doc 3 §5.2), **PO↔PO-line** (headers have lines; line sums consistent), **returns ≤ prior-window sales** per series, and **sales↔inventory** (`sold` in sales equals `sold` in inventory per series-day). **Output:** per-relationship consistency report.

### 3.4 L4 — Statistical / Distributional Gates
Gate (not explore) the emergent structure the generator promised (Doc 2 §23 "data generation" row, §16 volumes): table **row counts within ±10%** of targets; **sales sparsity** near the ~3M non-zero target; **ABC/XYZ proportions** within tolerance; **seasonality recoverable** (weekly/yearly signal present per category); **promo uplift** within configured bands; **revenue reconciliation** within ±5% (cross-check against manifest). Crucially, L4 is **event-aware**: windows in the event log (Doc 2 §18) are **exempted** from anomaly/spike gates so genuine shocks are not flagged as errors (Doc 2 §17.2). **Output:** per-gate metric vs. threshold.

### 3.5 L5 — Defect-Recovery Scoring (the differentiator)
Because the generator logs every injected defect (Doc 3 §6.10), the validator's detections can be scored against ground truth:
1. Run L1–L3 anomaly detections that correspond to injected defect types (missing values, duplicates, price outliers, reported-inventory mismatches).
2. Join detections to the **defect log** by (table, row key, type).
3. Compute **precision, recall, F1 per defect type and overall**.
4. Gate: **precision ≥ 0.90, recall ≥ 0.90** overall (Doc 2 §23). Report per-type breakdown.
This turns "we validate data" into "our validator detects injected defects at P/R ≥ 0.9" — a rare, quantified claim. **Output:** confusion summary + P/R/F1 table.

### 3.6 L6 — Ground-Truth Governance
Structural guarantees around `fact_demand_truth`: it exists at the separated path, is **uncorrupted** (no defects injected — cross-check it does not appear in the defect log), and — as a static guard for downstream — a manifest/contract assertion that truth columns are **excluded from any feature contract** (Doc 2 §27 V12). **Output:** governance pass/fail.

---

## 4. Rule Catalog

Every rule is a catalogued object. The catalog **extends and operationalizes** Doc 2 §27 (V1–V15); each rule carries: `rule_id`, `layer`, `description`, `severity`, `scope` (table/series/global), `check_method`, `threshold`, `on_fail_action`. The table below is the authoritative rule list (thresholds in config).

| rule_id | Layer | Description | Severity | Doc 2 §27 |
|---|---|---|---|---|
| SCH-001 | L1 | All tables match Doc 2 §14 schema (cols/types/null/domain) | Hard | V8 |
| SCH-002 | L1 | Primary/composite keys unique | Hard | V8 |
| SCH-003 | L1 | Enum/range domains respected | Hard | V8 |
| REF-001 | L3 | All foreign keys resolve | Hard | V7 |
| INV-001 | L2 | Inventory identity holds every series-day | Hard | V1 |
| INV-002 | L2 | `opening(t)=closing(t−1)`; on-hand ≥ 0 | Hard | V1 |
| INV-003 | L2 | On-hand ≤ warehouse capacity (non-event) | Hard (event: Warn) | V5 |
| DEM-001 | L2 | Censoring: `0 ≤ units_sold ≤ latent_demand` | Hard | V2 |
| DEM-002 | L2 | `lost_sales = latent − sold ≥ 0` | Hard | V2 |
| PRC-001 | L2 | `unit_cost < selling_price` | Hard | V3 |
| PRC-002 | L2 | Net price ≥ cost×(1+floor) unless flagged loss-leader | Hard (warn loss-leaders) | V3 |
| LDT-001 | L2 | Realized lead time ≥ 0; = supplier+transport; within cap | Hard | V4 |
| ORD-001 | L2 | `MOQ ≤ order_qty ≤ min(max_order, supplier_max)` | Hard | V6 |
| STO-001 | L2 | SKU storage regime ⊆ warehouse storage types | Hard | V11 |
| TMP-001 | L2 | Fact dates ∈ calendar; PO/shipment date orderings | Hard | V10 |
| DRV-001 | L2 | Derived columns equal defining formula | Hard | V9 |
| XTB-001 | L3 | Receipts ↔ shipment arrivals match | Hard | V1/§5.2 |
| XTB-002 | L3 | PO ↔ PO-line consistency | Hard | V8 |
| XTB-003 | L3 | Returns ≤ prior-window sales; restock+scrap=returns | Hard | V2 |
| XTB-004 | L3 | `sales.sold` = `inventory.sold` per series-day | Hard | V1 |
| GOV-001 | L6 | `fact_demand_truth` uncorrupted, separated | Hard | V12 |
| GOV-002 | L6 | Truth columns excluded from feature contract | Hard | V12 |
| VOL-001 | L4 | Row counts within ±10% of §16 | Warn→Block* | V14 |
| STA-001 | L4 | ABC/XYZ proportions within tolerance | Warn | V15 |
| STA-002 | L4 | Sales sparsity near ~3M target | Warn | V15 |
| STA-003 | L4 | Seasonality/promo uplift recoverable | Warn | V15 |
| FIN-001 | L4 | Revenue reconciliation within ±5% | Hard | §13.6 |
| EVT-001 | L4 | Event windows exempt from anomaly gates | Rule-modifier | §17.2 |
| DFC-001 | L5 | Defect detection precision ≥ 0.90 | Metric gate | V13 |
| DFC-002 | L5 | Defect detection recall ≥ 0.90 | Metric gate | V13 |

\* VOL-001 is a Warn during development and a Block for a release/tagged dataset (configurable).

---

## 5. Severity Model & Gating Policy

### 5.1 Severity levels
- **Hard** — a violation means the data is untrustworthy; the pipeline **halts**. Zero tolerance (count must be 0), except where a bounded tolerance is explicitly defined.
- **Warn** — surfaced prominently in the report but does not halt (development); may be promoted to Block for release datasets.
- **Metric gate** — a measured score (e.g., L5 P/R) with a threshold; below threshold blocks a release dataset and warns in development.
- **Rule-modifier** — not a pass/fail itself; alters other rules (e.g., EVT-001 exempts event windows).

### 5.2 Gate verdict
The overall verdict is **PASS** iff every Hard rule has zero violations (within defined tolerances), every release-promoted Warn passes, and every Metric gate meets its threshold. Otherwise **FAIL**, and C8 returns a non-zero status that halts the pipeline and fails CI.

### 5.3 Tolerances
Only these rules carry non-zero tolerance: VOL-001 (±10%), FIN-001 (±5%), STA-* (configured bands), DFC-* (≥0.90). All identity/structural rules are exact.

### 5.4 No silent repair (normative)
The validator must not modify source data. If a dataset fails, the response is: diagnose (report), then either regenerate with a fixed generator/config (preferred) or make an explicit, logged repair decision downstream. Silent imputation/dedup here would hide generator bugs and corrupt the benchmark.

---

## 6. Execution Model

1. **C0 Loader** binds tables + logs + manifest.
2. **L1 schema** runs per table; a schema failure (SCH/REF structural) can short-circuit deeper per-table checks (a mis-typed column makes L2 meaningless) — configurable "fail-closed" behavior.
3. **L2/L3** run as vectorized aggregate checks (e.g., group-by series to test the inventory identity across all series-days at once) — not row-by-row Python loops — to meet performance.
4. **L4** computes distribution/volume gates, consulting the event log for EVT-001 exemptions.
5. **L5** joins detections to the defect log and scores P/R/F1.
6. **L6** governance checks.
7. **C7** aggregates into the report; **C8** emits the verdict/exit status.

**Performance:** validation of ~5M-row facts completes in a small number of minutes on the reference laptop by using columnar/group-by operations and partition-parallel reads; it must be comfortably faster than generation.

---

## 7. Validation Report Artifact

**Purpose.** A durable, versioned, human- and machine-readable record of data trust for each dataset version.

### 7.1 Contents
- **Header:** dataset version/hash, generator `config_version` + `master_seed` + git commit (from manifest), validation module version, timestamp.
- **Verdict:** overall PASS/FAIL.
- **Per-rule results:** rule_id, layer, severity, violation count, threshold, pass/fail, and up to N example offending keys per failing rule (row-level diagnostics).
- **L4 metrics:** each statistical gate's value vs. threshold.
- **L5 scorecard:** precision/recall/F1 overall and per defect type; confusion summary.
- **Summary tables:** counts by severity; top failing rules.

### 7.2 Format & storage
Machine-readable **Parquet** (per-rule results) + a **JSON summary** (verdict + headline metrics); both DVC-versioned and MLflow-logged so a dataset's trust status is reproducible and auditable (Doc 2 §26). A concise Markdown/HTML render is generated for humans.

### 7.3 Acceptance criteria (report)
Every rule in §4 appears in the report; failing rules include example keys; the report ties to the exact dataset+config+seed; verdict matches the gate exit status.

---

## 8. Pipeline & CI Integration

- **Pipeline gate:** the validator is a mandatory stage between generation (v0.3) and EDA (v0.5). A FAIL verdict halts the pipeline; EDA/feature/model stages refuse to run without a PASS report for the current dataset hash.
- **CI (GitHub Actions, Doc 1 Module 11):** on every PR touching the generator, validator, schema, or config, CI regenerates a **small seeded sample** dataset and runs the full validator; a FAIL fails the build. The full-scale validation runs on dataset release/tagging.
- **DVC/MLflow linkage:** the report is versioned alongside the dataset; a dataset is only promotable to downstream use if its linked report says PASS.

---

## 9. Validating Real Data (Phase F Profile)

The **same** validator runs on the real-data adapter's output (Doc 1 §7.2, Phase F), with a **relaxed profile**, because real data lacks a defect log and ground truth and has unknown internal generation:
- **Disabled/relaxed:** L5 defect scoring (no defect log), L6 truth-purity (no latent truth), FIN-001 reconciliation (no target), some STA-* bands (real distributions differ), INV-003 capacity (may be unknown → Warn).
- **Kept hard:** schema conformance to the shared contract, referential integrity, censoring/non-negativity where observable, temporal orderings, derived-column consistency.
- A **profile config** selects `synthetic` vs. `real` rule sets, so the module is one codebase with two rule profiles — reinforcing the "same pipeline, swap only the data source" thesis (Doc 1 §7.2).

**Acceptance:** real-data profile runs on the adapter output and gates it on the shared-contract rules without requiring synthetic-only artifacts.

---

## 10. Testing Strategy

| Test class | What it checks | Examples |
|---|---|---|
| **Per-rule unit** | Each rule fires correctly | A crafted row violating the inventory identity is flagged by INV-001; a compliant row is not. |
| **Pass/fail fixtures** | Whole-dataset verdicts | A known-good mini dataset → PASS; a mini dataset with a seeded FK break → FAIL on REF-001. |
| **Property-based** | Rules over random inputs | For random valid data, all Hard rules pass; injecting one violation flips exactly the expected rule. |
| **Defect-recovery** | L5 scoring correctness | Against a known defect log, computed P/R matches hand-calculated values. |
| **Event-awareness** | EVT-001 exemption | An event-window spike is *not* flagged by STA-003; the same spike outside an event window *is*. |
| **Real-profile** | Profile switching | Real profile disables L5/L6 and still gates schema/referential rules. |
| **Performance** | Runtime budget | Full-scale validation within budget on reference machine. |

**Acceptance:** all unit/fixture/property tests pass in CI; defect-recovery and event-awareness tests included; performance test recorded.

---

## 11. Reproducibility, Versioning & 12. Risks

### 11.1 Reproducibility & versioning
The report captures dataset hash + generator config/seed/commit + validator version, so any verdict is reproducible (Doc 2 §26). This spec is **Doc4 v4.0**, implementing milestone **v0.4**. A change to a rule threshold or the schema contract is a documented version bump because it changes what "trusted" means.

### 12.1 Risks & mitigations
| Risk | Mitigation |
|---|---|
| Statistical gates flag genuine events as errors | EVT-001 event-window exemption (L4); tests enforce it. |
| Validator "passes" by being too lax (low recall) | L5 measures recall ≥ 0.90 against the defect log — laxity is caught quantitatively. |
| Silent data repair hides generator bugs | §5.4: detect-and-gate only; no mutation of source data. |
| Schema drift breaks downstream silently | SCH-001 binds to the Doc 2 §14 contract as a Hard gate. |
| Row-by-row checks too slow at ~5M rows | Vectorized group-by/columnar checks; partition-parallel reads (§6). |
| Ground truth leaks via validation tooling | L6 governance + validator never writes truth into any feature/output path. |
| Real data lacks synthetic artifacts | Explicit `real` rule profile (§9). |

---

## 13. Acceptance Criteria (v0.4 Definition of Done)

On the generator's default output:
1. All rules in §4 execute and appear in a versioned report tied to the dataset hash+config+seed.
2. **All Hard rules pass** (zero violations within defined tolerances); FIN-001 within ±5%.
3. **L5 defect detection precision ≥ 0.90 and recall ≥ 0.90** overall, with a per-type breakdown.
4. **EVT-001** verified: logged event windows are exempt from statistical anomaly gates; a control spike outside an event window is still flagged.
5. **Ground-truth governance (L6)** passes: truth separated, uncorrupted, excluded from the feature contract.
6. A **FAIL** verdict returns non-zero and halts the pipeline; a **PASS** is required before EDA (v0.5).
7. Runs in CI on PRs (sample dataset) within budget; full-scale run gates dataset release.
8. The **real-data profile** (§9) runs on adapter output using shared-contract rules.

---

## 14. Open Decisions (to confirm before build)

Defaults proposed so silence is safe.
1. **Schema library:** **Pandera** (proposed, in stack) vs. Great Expectations. *Default: Pandera* for the schema layer + custom engine for the rest. GE is a heavier alternative if a data-docs UI is later wanted.
2. **Example-offending-keys cap N** per failing rule in the report. *Default: 50.*
3. **VOL-001 severity in development:** Warn (proposed) vs. Block. *Default: Warn in dev, Block for release datasets.*
4. **Report human render:** Markdown (proposed) vs. HTML. *Default: Markdown now; HTML when the dashboard exists (v0.9).*

---

## Change log
| Version | Date | Change |
|---|---|---|
| 4.0 | 2026-07-25 | Initial Data Validation Specification (Module 2 / v0.4). Spec frozen pending §14 confirmations. |

*End of Document 4 — Data Validation Specification.*
