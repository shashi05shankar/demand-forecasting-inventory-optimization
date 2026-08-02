"""G11 — Returns generator (Document 3 §6.9; Document 2 §11.4).

Applies each product's return rate to observed sales after a fixed lag, then splits
returned units into restocked vs. scrapped (perishables mostly scrapped). Emits
``fact_returns`` at (date x product x warehouse) grain.

v0.3 note: returns are recorded as their own table and are not restocked back into
``fact_inventory_snapshot`` (the snapshot carries ``returned`` = 0); coupling returns
into inventory is a documented future refinement.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from dfai.config import AppConfig

_COLUMNS = ["date", "product_id", "warehouse_id", "returned_units", "restocked_units", "scrapped_units"]


def generate_returns(sales: pd.DataFrame, products: pd.DataFrame, cfg: AppConfig) -> pd.DataFrame:
    if sales.empty:
        return pd.DataFrame(columns=_COLUMNS)

    rc = cfg.returns
    horizon_end = pd.Timestamp(cfg.meta.horizon_end)
    return_rate = dict(zip(products["product_id"], products["return_rate"]))
    shelf = dict(zip(products["product_id"], products["shelf_life_days"]))

    df = sales[["date", "product_id", "warehouse_id", "units_sold"]].copy()
    df["returned_units"] = np.floor(
        df["units_sold"] * df["product_id"].map(return_rate) + 0.5
    ).astype(np.int64)
    df = df[df["returned_units"] > 0].copy()

    df["date"] = df["date"] + pd.Timedelta(days=rc.return_lag_days)
    df = df[df["date"] <= horizon_end].copy()

    perishable = df["product_id"].map(shelf) <= cfg.inventory.perishable_shelf_life_days
    frac = np.where(perishable, rc.restock_frac_perishable, rc.restock_frac_durable)
    df["restocked_units"] = np.round(df["returned_units"] * frac).astype(np.int64)
    df["scrapped_units"] = df["returned_units"] - df["restocked_units"]
    return df[_COLUMNS].reset_index(drop=True)
