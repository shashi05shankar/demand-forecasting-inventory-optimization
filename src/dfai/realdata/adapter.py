"""External real-dataset adapter (Document 1 §7.2, Phase F).

Maps a raw external retail sales frame (columns for date, product, warehouse, units,
and optionally price/category) onto the platform schema, filling covariates the real
source lacks (holiday/weather) with neutral stubs and computing ABC/XYZ. The output
is consumable by the identical feature/forecasting pipeline — "swap only the data
source". Latent demand is set to observed sales (real data has no censoring oracle).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from dfai.generator.classification import classify_products

KEY = ["date", "product_id", "warehouse_id"]
_SEASON = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Summer", 4: "Summer", 5: "Summer",
           6: "Monsoon", 7: "Monsoon", 8: "Monsoon", 9: "Monsoon", 10: "Autumn", 11: "Autumn"}


def adapt_external_sales(raw: pd.DataFrame, col_map: dict, default_price: float = 100.0) -> dict:
    req = {"date", "product_id", "warehouse_id", "units_sold"}
    if not req.issubset(col_map):
        raise ValueError(f"col_map must map at least {req}")
    df = raw.rename(columns={v: k for k, v in col_map.items()})
    df = df[[c for c in ("date", "product_id", "warehouse_id", "units_sold", "price", "category")
             if c in df.columns]].copy()
    df["date"] = pd.to_datetime(df["date"])
    df["units_sold"] = df["units_sold"].astype(int)

    products = sorted(df["product_id"].unique())
    warehouses = sorted(df["warehouse_id"].unique())
    dates = pd.date_range(df["date"].min(), df["date"].max(), freq="D")

    grid = pd.MultiIndex.from_product([dates, products, warehouses], names=KEY).to_frame(index=False)
    agg = df.groupby(KEY, as_index=False)["units_sold"].sum()
    dense = grid.merge(agg, on=KEY, how="left").fillna({"units_sold": 0})
    dense["units_sold"] = dense["units_sold"].astype(int)

    price_by_prod = (df.groupby("product_id")["price"].median().to_dict()
                     if "price" in df.columns else {})
    cat_by_prod = (df.groupby("product_id")["category"].first().to_dict()
                   if "category" in df.columns else {})

    dim_product = pd.DataFrame({"product_id": products})
    dim_product["sku"] = dim_product["product_id"].astype(str)
    cats = {c: i + 1 for i, c in enumerate(sorted(set(cat_by_prod.values())))} or {None: 1}
    dim_product["category_id"] = dim_product["product_id"].map(
        lambda p: cats.get(cat_by_prod.get(p), 1))
    dim_product["selling_price"] = dim_product["product_id"].map(
        lambda p: float(price_by_prod.get(p, default_price)))
    dim_product["unit_cost"] = (dim_product["selling_price"] * 0.7).round(2)
    dim_product["price_elasticity"] = -1.0
    dim_product["storage_condition"] = "Ambient"
    dim_product["moq"] = 10
    dim_product["max_order_qty"] = 100000
    dim_product["supplier_id_primary"] = 1
    dim_product["shelf_life_days"] = 365
    dim_product["abc_class"] = None
    dim_product["xyz_class"] = None

    dim_warehouse = pd.DataFrame({"warehouse_id": warehouses})
    dim_warehouse["region"] = "R1"
    dim_warehouse["holding_cost_rate_annual"] = 0.25
    dim_warehouse["latitude"] = 0.0
    dim_warehouse["longitude"] = 0.0

    cal = pd.DataFrame({"date": dates})
    dt = cal["date"].dt
    cal["day_of_week"] = dt.dayofweek
    cal["month"] = dt.month
    cal["week_of_year"] = dt.isocalendar().week.astype(int)
    cal["is_weekend"] = dt.dayofweek >= 5
    cal["is_month_start"] = dt.is_month_start
    cal["is_month_end"] = dt.is_month_end
    cal["season"] = cal["month"].map(_SEASON)

    region_days = pd.MultiIndex.from_product([dates, ["R1"]], names=["date", "region"]).to_frame(index=False)
    holiday = region_days.assign(demand_multiplier_hint=1.0)
    weather = region_days.assign(temp_c=28.0, weather_index=0.5)

    inv = dense.rename(columns={"units_sold": "sold"})
    inv["stockout_flag"] = False
    truth = dense.rename(columns={"units_sold": "latent_demand"})
    sold_rows = dense[dense["units_sold"] > 0].copy()
    sold_rows["effective_selling_price"] = sold_rows["product_id"].map(
        dim_product.set_index("product_id")["selling_price"])
    sold_rows["revenue"] = (sold_rows["units_sold"] * sold_rows["effective_selling_price"]).round(2)
    sold_rows["promo_id"] = np.nan
    sold_rows["stockout_flag"] = False
    sold_rows["channel"] = "all"

    tables = {
        "dim_product": dim_product, "dim_warehouse": dim_warehouse, "dim_calendar": cal,
        "dim_holiday_calendar": holiday, "dim_weather": weather,
        "fact_inventory_snapshot": inv, "fact_demand_truth": truth, "fact_sales": sold_rows,
    }
    tables["dim_product"] = classify_products(dim_product, truth, sold_rows, _MinimalCfg())
    return tables


class _MinimalCfg:
    """Just the classification thresholds needed by classify_products."""
    class classification:
        abc_a_share = 0.80
        abc_b_share = 0.95
        xyz_x_max = 0.5
        xyz_y_max = 1.0
