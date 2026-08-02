"""G12 — ABC/XYZ classification (Document 3 §6.9; Document 2 §4.4).

Emergent, two-pass classification computed AFTER demand generation:
* ABC by cumulative revenue share — SKUs comprising the top ``abc_a_share`` of
  revenue are A, the next band B, the remainder C (textbook Pareto cut).
* XYZ by coefficient of variation of each SKU's total daily demand — low CoV is X
  (predictable), high CoV is Z (erratic/intermittent).

Back-writes ``abc_class`` and ``xyz_class`` onto ``dim_product`` (left null by G2).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from dfai.config import AppConfig


def classify_products(
    products: pd.DataFrame, demand_truth: pd.DataFrame, sales: pd.DataFrame, cfg: AppConfig
) -> pd.DataFrame:
    cc = cfg.classification
    p = products.copy()

    # --- ABC: cumulative revenue share, revenue-descending ---
    rev = sales.groupby("product_id")["revenue"].sum()
    rev = rev.reindex(p["product_id"]).fillna(0.0).sort_values(ascending=False)
    total = rev.sum()
    prev_cum = (rev.cumsum().shift(1).fillna(0.0)) / total if total > 0 else rev * 0
    abc = np.where(prev_cum < cc.abc_a_share, "A",
                   np.where(prev_cum < cc.abc_b_share, "B", "C"))
    abc = pd.Series(abc, index=rev.index)

    # --- XYZ: per-series CoV of latent demand, averaged to the SKU ---
    # Per series (product x warehouse), not SKU-total: aggregating across warehouses
    # would smooth away the intermittency that makes slow movers hard to forecast.
    g = demand_truth.groupby(["product_id", "warehouse_id"])["latent_demand"]
    series_cov = g.std() / g.mean().replace(0, np.nan)
    cov = series_cov.groupby("product_id").mean().fillna(np.inf)
    xyz = np.where(cov <= cc.xyz_x_max, "X", np.where(cov <= cc.xyz_y_max, "Y", "Z"))
    xyz = pd.Series(xyz, index=cov.index)

    p["abc_class"] = p["product_id"].map(abc)
    p["xyz_class"] = p["product_id"].map(xyz)
    return p
