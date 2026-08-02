"""Validation layers L1-L4 and L6 (Document 4 §3-§4).

Each function returns a list of RuleResult. Rules that detect the *injected* defect
types (missing/duplicate/price/mismatch) are intentionally NOT hard gates here — they
are expected at the configured rate and are scored in L5 instead; the hard gates cover
invariants the generator guarantees even on observable data.
"""

from __future__ import annotations

import pandas as pd

from dfai.validation.report import Severity, rule

KEY = ["date", "product_id", "warehouse_id"]

_REQUIRED = {
    "dim_product": ["product_id", "sku", "category_id", "unit_cost", "selling_price",
                    "storage_condition", "abc_class", "xyz_class", "moq", "max_order_qty"],
    "fact_sales": ["date", "product_id", "warehouse_id", "units_sold",
                   "effective_selling_price", "revenue", "stockout_flag"],
    "fact_inventory_snapshot": ["date", "product_id", "warehouse_id", "opening_stock", "received",
                                "sold", "returned", "damaged", "shrinkage", "closing_stock",
                                "in_transit", "inventory_position", "reported_closing_stock"],
    "fact_demand_truth": ["date", "product_id", "warehouse_id", "latent_demand"],
    "fact_purchase_order": ["po_id", "supplier_id", "warehouse_id", "order_date", "status"],
    "fact_po_line": ["po_id", "product_id", "order_qty", "received_qty", "unit_cost", "line_cost"],
    "fact_shipment": ["shipment_id", "po_id", "distance_km", "transport_cost", "carbon_kg"],
    "fact_returns": ["date", "product_id", "warehouse_id", "returned_units",
                     "restocked_units", "scrapped_units"],
}
_ENUMS = {
    ("dim_product", "storage_condition"): {"Ambient", "Chilled", "Frozen"},
    ("dim_product", "abc_class"): {"A", "B", "C"},
    ("dim_product", "xyz_class"): {"X", "Y", "Z"},
    ("dim_supplier", "risk_category"): {"Low", "Medium", "High"},
    ("dim_warehouse", "warehouse_type"): {"MotherDC", "Regional"},
    ("fact_purchase_order", "status"): {"Received", "PartiallyReceived", "InTransit"},
}
# fact_sales PK is intentionally excluded — duplicates are injected defects (scored in L5).
_PK = {
    "dim_product": ["product_id"], "dim_warehouse": ["warehouse_id"], "dim_supplier": ["supplier_id"],
    "dim_category": ["category_id"], "dim_subcategory": ["subcategory_id"],
    "dim_customer_segment": ["segment_id"], "dim_calendar": ["date"],
    "fact_inventory_snapshot": KEY, "fact_demand_truth": KEY,
    "fact_purchase_order": ["po_id"], "fact_po_line": ["po_id", "product_id"],
    "fact_shipment": ["shipment_id"],
}


def check_schema(tables):
    out = []
    for t, cols in _REQUIRED.items():
        df = tables.get(t)
        missing = [c for c in cols if df is None or c not in df.columns]
        out.append(rule(f"SCH-COLS-{t}", "L1", Severity.HARD, len(missing), f"missing={missing}"))
    for (t, c), allowed in _ENUMS.items():
        df = tables.get(t)
        if df is not None and c in df.columns:
            bad = int((~df[c].dropna().isin(allowed)).sum())
            out.append(rule(f"SCH-ENUM-{t}.{c}", "L1", Severity.HARD, bad))
    for t, keys in _PK.items():
        df = tables.get(t)
        if df is not None and all(k in df.columns for k in keys):
            out.append(rule(f"SCH-PK-{t}", "L1", Severity.HARD, int(df.duplicated(subset=keys).sum())))
    return out


def check_business(tables):
    inv, prod, line = tables["fact_inventory_snapshot"], tables["dim_product"], tables["fact_po_line"]
    identity = inv["closing_stock"] != (
        inv["opening_stock"] + inv["received"] + inv["returned"]
        - inv["sold"] - inv["damaged"] - inv["shrinkage"])
    moq = dict(zip(prod["product_id"], prod["moq"]))
    return [
        rule("INV-001-identity", "L2", Severity.HARD, int(identity.sum())),
        rule("INV-002-nonneg", "L2", Severity.HARD, int((inv["closing_stock"] < 0).sum())),
        rule("PRC-001-price-gt-cost", "L2", Severity.HARD, int((prod["selling_price"] <= prod["unit_cost"]).sum())),
        rule("ORD-001-moq", "L2", Severity.HARD, int((line["order_qty"] < line["product_id"].map(moq)).sum())),
        rule("ORD-002-received-le-order", "L2", Severity.HARD, int((line["received_qty"] > line["order_qty"]).sum())),
    ]


def check_cross_table(tables):
    inv, tr = tables["fact_inventory_snapshot"], tables["fact_demand_truth"]
    prod, wh, sup = tables["dim_product"], tables["dim_warehouse"], tables["dim_supplier"]
    sales, po, ret = tables["fact_sales"], tables["fact_purchase_order"], tables["fact_returns"]
    m = inv[KEY + ["sold"]].merge(tr, on=KEY, how="inner")
    pids, wids, sids = set(prod["product_id"]), set(wh["warehouse_id"]), set(sup["supplier_id"])
    return [
        rule("DEM-001-censoring", "L3", Severity.HARD, int((m["sold"] > m["latent_demand"]).sum())),
        rule("REF-001-sales-fk", "L3", Severity.HARD,
             len(set(sales["product_id"]) - pids) + len(set(sales["warehouse_id"]) - wids)),
        rule("REF-002-po-fk", "L3", Severity.HARD,
             len(set(po["supplier_id"]) - sids) + len(set(po["warehouse_id"]) - wids)),
        rule("XTB-returns-le-sales", "L3", Severity.HARD,
             int(ret["returned_units"].sum() > sales["units_sold"].sum())),
        rule("XTB-returns-split", "L3", Severity.HARD,
             int((ret["restocked_units"] + ret["scrapped_units"] != ret["returned_units"]).sum())),
    ]


def check_statistical(tables, cfg):
    n_days = (pd.Timestamp(cfg.meta.horizon_end) - pd.Timestamp(cfg.meta.horizon_start)).days + 1
    expected = cfg.scale.n_products * cfg.scale.n_warehouses * n_days
    inv, tr, prod = tables["fact_inventory_snapshot"], tables["fact_demand_truth"], tables["dim_product"]
    rev_yr = float(tables["fact_sales"]["revenue"].sum() / 1e7 / 3)
    within = abs(rev_yr - 6500.0) / 6500.0 <= 0.05
    metrics = {"revenue_per_year_cr": round(rev_yr, 1),
               "abc_distribution": prod["abc_class"].value_counts().to_dict(),
               "xyz_distribution": prod["xyz_class"].value_counts().to_dict()}
    results = [
        rule("VOL-inventory", "L4", Severity.HARD, int(len(inv) != expected), f"{len(inv)} vs {expected}"),
        rule("VOL-truth", "L4", Severity.HARD, int(len(tr) != expected), f"{len(tr)} vs {expected}"),
        rule("STA-abc-present", "L4", Severity.WARN, int(set(prod["abc_class"]) != {"A", "B", "C"})),
        rule("STA-xyz-present", "L4", Severity.WARN, int(set(prod["xyz_class"]) != {"X", "Y", "Z"})),
        rule("FIN-001-revenue", "L4", Severity.METRIC, int(not within), f"{rev_yr:.0f} Cr/yr (target 6500 +/-5%)"),
    ]
    return results, metrics


def check_governance(tables):
    tr = tables["fact_demand_truth"]
    dl = tables.get("defect_log")
    out = [
        rule("GOV-002-latent-nonneg", "L6", Severity.HARD, int((tr["latent_demand"] < 0).sum())),
        rule("GOV-003-no-truth-leak", "L6", Severity.HARD,
             int("latent_demand" in tables["fact_sales"].columns
                 or "latent_demand" in tables["fact_inventory_snapshot"].columns)),
    ]
    if dl is not None and len(dl):
        out.append(rule("GOV-001-truth-pure", "L6", Severity.HARD,
                        int((dl["table"] == "fact_demand_truth").sum())))
    return out
