"""G10 — Transportation generator (Document 3 §6.8; Document 2 §12).

Materializes one shipment per purchase order: great-circle distance (origin supplier
-> destination warehouse) inflated by mode circuity, mode-based transport cost and
carbon, and dispatch/arrival dates consistent with the lead time the simulator
already realized. Emits ``fact_shipment``.

v0.3 note: one shipment per PO (no splitting); event-driven transport cost overlays
are deferred (the supplier/lead-time disruptions already flow through G8).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from dfai.config import AppConfig

_COLUMNS = ["shipment_id", "po_id", "origin_id", "destination_warehouse_id", "mode",
            "dispatch_date", "arrival_date", "distance_km", "transport_cost",
            "carbon_kg", "status", "delay_days"]


def _haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlmb = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlmb / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


def generate_shipments(
    po: pd.DataFrame, lines: pd.DataFrame, products: pd.DataFrame,
    warehouses: pd.DataFrame, suppliers: pd.DataFrame, cfg: AppConfig
) -> pd.DataFrame:
    if po.empty:
        return pd.DataFrame(columns=_COLUMNS)

    tc = cfg.transport
    weight = dict(zip(products["product_id"], products["weight_kg"]))
    kg = lines.assign(kg=lines["received_qty"] * lines["product_id"].map(weight))
    po_kg = kg.groupby("po_id")["kg"].sum()

    sup = suppliers.set_index("supplier_id")
    wh = warehouses.set_index("warehouse_id")

    s = po.copy()
    s["chargeable_kg"] = s["po_id"].map(po_kg).fillna(0.0)
    s["olat"] = s["supplier_id"].map(sup["supplier_lat"])
    s["olon"] = s["supplier_id"].map(sup["supplier_lon"])
    s["dlat"] = s["warehouse_id"].map(wh["latitude"])
    s["dlon"] = s["warehouse_id"].map(wh["longitude"])
    s["inbound_index"] = s["warehouse_id"].map(wh["inbound_transport_cost_index"])

    circ = s["mode"].map(tc.circuity).astype(float)
    base = s["mode"].map(tc.mode_base_rate).astype(float)
    ef = s["mode"].map(tc.emission_factor).astype(float)

    dist = _haversine_km(s["olat"].to_numpy(), s["olon"].to_numpy(),
                         s["dlat"].to_numpy(), s["dlon"].to_numpy()) * circ.to_numpy()
    s["distance_km"] = np.round(dist, 1)
    s["transport_cost"] = np.round(
        base.to_numpy() * dist * s["chargeable_kg"].to_numpy() * s["inbound_index"].to_numpy()
        + tc.fixed_cost_per_shipment, 2)
    s["carbon_kg"] = np.round(ef.to_numpy() * dist * (s["chargeable_kg"].to_numpy() / 1000.0), 2)

    delivered = s["received_date"].notna()
    s["dispatch_date"] = s["order_date"]
    s["arrival_date"] = s["received_date"].where(delivered, s["expected_date"])
    s["status"] = np.where(delivered, "Delivered", "InTransit")
    delay = (s["arrival_date"] - s["expected_date"]).dt.days
    s["delay_days"] = delay.clip(lower=0).fillna(0).astype(int)
    s["origin_id"] = s["supplier_id"]
    s["destination_warehouse_id"] = s["warehouse_id"]
    s["shipment_id"] = np.arange(1, len(s) + 1)
    return s[_COLUMNS]
