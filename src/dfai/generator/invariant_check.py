"""G14 — Fail-fast invariant checker (Document 3 §6.11; Document 2 §27).

Runs the hard-gate invariants on the CANONICAL (pre-defect) data before final write.
Any hard-gate violation raises :class:`GeneratorInvariantError` so the generator never
emits data that breaks the core identities. Capacity (V5) and storage-compatibility
(V11) are reported as WARNINGS in v0.3, since the generator simulates the full
SKU x warehouse grid without enforcing those two placement constraints (a documented
simplification).
"""

from __future__ import annotations


class GeneratorInvariantError(RuntimeError):
    pass


def check_invariants(dims, facts, po, po_lines) -> dict:
    inv = facts["fact_inventory_snapshot"]
    truth = facts["fact_demand_truth"]
    sales = facts["fact_sales"]
    prod, wh, sup = dims["dim_product"], dims["dim_warehouse"], dims["dim_supplier"]

    hard: dict[str, int] = {}
    warn: dict[str, int] = {}

    def fail(name, mask_bad_count):
        if mask_bad_count:
            hard[name] = int(mask_bad_count)

    # V1 — inventory identity, non-negativity.
    identity = inv["closing_stock"] == (
        inv["opening_stock"] + inv["received"] + inv["returned"]
        - inv["sold"] - inv["damaged"] - inv["shrinkage"])
    fail("V1_inventory_identity", int((~identity).sum()))
    fail("V1_non_negative_closing", int((inv["closing_stock"] < 0).sum()))
    # V2 — censoring (rows are build-aligned between the two facts).
    fail("V2_censoring", int((inv["sold"].to_numpy() > truth["latent_demand"].to_numpy()).sum()))
    fail("V2_lost_non_negative", int((truth["latent_demand"] < 0).sum()))
    # V3 — price sanity.
    fail("V3_price_gt_cost", int((prod["selling_price"] <= prod["unit_cost"]).sum()))
    # V6 — order-quantity bounds.
    moq = dict(zip(prod["product_id"], prod["moq"]))
    fail("V6_moq", int((po_lines["order_qty"] < po_lines["product_id"].map(moq)).sum()))
    fail("V6_received_le_order", int((po_lines["received_qty"] > po_lines["order_qty"]).sum()))
    # V7 — referential integrity.
    pids, wids, sids = set(prod["product_id"]), set(wh["warehouse_id"]), set(sup["supplier_id"])
    fail("V7_sales_product_fk", len(set(sales["product_id"]) - pids))
    fail("V7_inv_warehouse_fk", len(set(inv["warehouse_id"]) - wids))
    fail("V7_po_supplier_fk", len(set(po["supplier_id"]) - sids))
    # V9 — derived-column consistency (clean sales).
    rev_ok = (sales["revenue"] - sales["units_sold"] * sales["effective_selling_price"]).abs() <= 0.011
    fail("V9_revenue_consistency", int((~rev_ok).sum()))
    line_ok = (po_lines["line_cost"] - (po_lines["order_qty"] * po_lines["unit_cost"]).round(2)).abs() <= 0.011
    fail("V9_line_cost_consistency", int((~line_ok).sum()))

    # V5 (WARN) — warehouse capacity.
    cap = dict(zip(wh["warehouse_id"], wh["capacity_units"]))
    over = inv["closing_stock"] > inv["warehouse_id"].map(cap)
    if over.any():
        warn["V5_capacity_exceeded_rows"] = int(over.sum())
    # V11 (WARN) — storage compatibility on distinct series.
    series = inv[["product_id", "warehouse_id"]].drop_duplicates()
    regime = dict(zip(prod["product_id"], prod["storage_condition"]))
    stypes = dict(zip(wh["warehouse_id"], wh["storage_types"]))
    incompat = [regime[p] not in stypes[w].split("|")
                for p, w in zip(series["product_id"], series["warehouse_id"])]
    if any(incompat):
        warn["V11_storage_incompatible_series"] = int(sum(incompat))

    if hard:
        raise GeneratorInvariantError(f"Hard invariant gate failed: {hard}")
    return {"hard": "PASS", "warnings": warn}
