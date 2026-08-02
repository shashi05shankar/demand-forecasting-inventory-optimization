"""G9 — Procurement generator (Document 3 §6.7; Document 2 §14.3).

Serializes the raw order decisions the simulator (G8) already made into purchase
orders. Same-day orders sharing a (supplier, warehouse) are grouped into one PO
header with a line per product; the simulator's realized lead time is recorded, not
re-sampled (Document 3 §5.2). Emits ``fact_purchase_order`` and ``fact_po_line``.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from dfai.config import AppConfig

_PO_COLUMNS = ["po_id", "supplier_id", "warehouse_id", "order_date", "expected_date",
               "received_date", "status", "mode"]
_LINE_COLUMNS = ["po_id", "product_id", "order_qty", "received_qty", "unit_cost", "line_cost"]


def generate_purchase_orders(
    orders: pd.DataFrame, products: pd.DataFrame, suppliers: pd.DataFrame, cfg: AppConfig
):
    horizon_end = pd.Timestamp(cfg.meta.horizon_end)
    if orders.empty:
        return pd.DataFrame(columns=_PO_COLUMNS), pd.DataFrame(columns=_LINE_COLUMNS)

    unit_cost = dict(zip(products["product_id"], products["unit_cost"]))
    avg_lead = dict(zip(suppliers["supplier_id"], suppliers["avg_lead_time_days"]))

    o = orders.sort_values(["order_date", "supplier_id", "warehouse_id"]).reset_index(drop=True)
    o["po_id"] = o.groupby(["order_date", "supplier_id", "warehouse_id"], sort=False).ngroup() + 1

    lines = o[["po_id", "product_id", "order_qty", "received_qty"]].copy()
    lines["unit_cost"] = lines["product_id"].map(unit_cost)
    lines["line_cost"] = (lines["order_qty"] * lines["unit_cost"]).round(2)

    hdr = o.groupby("po_id", sort=True).agg(
        supplier_id=("supplier_id", "first"),
        warehouse_id=("warehouse_id", "first"),
        order_date=("order_date", "first"),
        arrival_date=("arrival_date", "max"),
        mode=("mode", "first"),
        total_order=("order_qty", "sum"),
        total_recv=("received_qty", "sum"),
    ).reset_index()

    lead_days = hdr["supplier_id"].map(avg_lead).astype("int64").to_numpy()
    hdr["expected_date"] = hdr["order_date"].to_numpy() + lead_days * np.timedelta64(1, "D")
    in_transit = hdr["arrival_date"].isna() | (hdr["arrival_date"] > horizon_end)
    hdr["received_date"] = hdr["arrival_date"].where(~in_transit)
    hdr["status"] = np.where(
        in_transit, "InTransit",
        np.where(hdr["total_recv"] < hdr["total_order"], "PartiallyReceived", "Received"),
    )
    po = hdr[_PO_COLUMNS]
    return po, lines[_LINE_COLUMNS]
