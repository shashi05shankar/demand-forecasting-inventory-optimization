"""G13 — Defect injector (Document 3 §6.10; Document 2 §17).

Injects realistic, LOGGED imperfections into observable tables only — ground truth
(``fact_demand_truth``) is never touched. Each injection is recorded in a defect log
so the validation module (Module 2) can be scored on precision/recall against known
defects. Defect types: missing values, duplicate rows, price outliers, and reported
inventory mismatches (the canonical ``closing_stock`` is preserved; a separate
``reported_closing_stock`` column carries the discrepancy — Document 2 §17.1).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from dfai.config import AppConfig
from dfai.seeds import SeedManager

_LOG_COLUMNS = ["defect_id", "table", "defect_type", "column",
                "key_date", "key_product_id", "key_warehouse_id", "original_value"]


def _log(table, dtype, col, df, idx, orig):
    return pd.DataFrame({
        "table": table, "defect_type": dtype, "column": col,
        "key_date": df["date"].to_numpy()[idx],
        "key_product_id": df["product_id"].to_numpy()[idx],
        "key_warehouse_id": df["warehouse_id"].to_numpy()[idx],
        "original_value": np.asarray(orig, dtype=object),
    })


def inject_defects(sales: pd.DataFrame, inventory: pd.DataFrame, cfg: AppConfig, seeds: SeedManager):
    rng = seeds.rng("defects")
    dc = cfg.defects
    sales = sales.reset_index(drop=True).copy()
    n = len(sales)
    logs = []

    def pick(k):
        return rng.choice(n, size=int(n * k), replace=False) if n else np.array([], dtype=int)

    # Missing values in effective_selling_price.
    mi = pick(dc.missing_rate)
    if len(mi):
        logs.append(_log("fact_sales", "missing_value", "effective_selling_price",
                         sales, mi, sales["effective_selling_price"].to_numpy()[mi]))
        sales.loc[mi, "effective_selling_price"] = np.nan

    # Price outliers (x10).
    pe = pick(dc.price_error_rate)
    if len(pe):
        logs.append(_log("fact_sales", "price_error", "effective_selling_price",
                         sales, pe, sales["effective_selling_price"].to_numpy()[pe]))
        sales.loc[pe, "effective_selling_price"] = sales.loc[pe, "effective_selling_price"] * 10.0

    # Duplicate rows (appended).
    du = pick(dc.duplicate_rate)
    if len(du):
        logs.append(_log("fact_sales", "duplicate", None, sales, du, None))
        sales = pd.concat([sales, sales.iloc[du]], ignore_index=True)

    # Reported inventory mismatch (canonical closing_stock preserved).
    inv = inventory.copy()
    inv["reported_closing_stock"] = inv["closing_stock"]
    m = len(inv)
    mm = rng.choice(m, size=int(m * dc.inventory_mismatch_rate), replace=False) if m else np.array([], dtype=int)
    if len(mm):
        delta = rng.integers(1, 6, size=len(mm)) * rng.choice([-1, 1], size=len(mm))  # nonzero
        logs.append(_log("fact_inventory_snapshot", "inventory_mismatch", "reported_closing_stock",
                         inv, mm, inv["closing_stock"].to_numpy()[mm]))
        inv.loc[mm, "reported_closing_stock"] = np.clip(
            inv["closing_stock"].to_numpy()[mm] + delta, 0, None)

    if logs:
        log = pd.concat(logs, ignore_index=True)
    else:
        log = pd.DataFrame(columns=[c for c in _LOG_COLUMNS if c != "defect_id"])
    log.insert(0, "defect_id", np.arange(1, len(log) + 1))
    return sales, inv, log[_LOG_COLUMNS]
