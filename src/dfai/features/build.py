"""Feature-matrix builder (Document 3 §6; Document 2 §7 drivers as features).

Target is observed ``sold`` (what a real retailer sees); ``latent_demand`` is carried
for censoring-aware evaluation. Lags/rolling use ``.shift`` so no future information
leaks. Holiday and weather are joined on (date, region); promotion effects are captured
implicitly through the lag/rolling features in v0.6 (explicit promo features are a
documented enhancement).
"""

from __future__ import annotations

import pandas as pd

KEY = ["date", "product_id", "warehouse_id"]
_ABC = {"A": 0, "B": 1, "C": 2}
_XYZ = {"X": 0, "Y": 1, "Z": 2}
_STORAGE = {"Ambient": 0, "Chilled": 1, "Frozen": 2}

FEATURE_COLUMNS = [
    "day_of_week", "month", "week_of_year", "is_weekend", "is_month_start", "is_month_end",
    "category_id", "warehouse_id", "region_code", "abc_code", "xyz_code", "storage_code",
    "unit_cost", "selling_price", "price_elasticity",
    "holiday_hint", "temp_c", "weather_index",
    "lag_1", "lag_7", "lag_14", "lag_28", "roll_mean_7", "roll_mean_28", "roll_std_28",
]
CATEGORICAL = ["day_of_week", "month", "category_id", "warehouse_id",
               "region_code", "abc_code", "xyz_code", "storage_code"]


def build_features(tables: dict) -> pd.DataFrame:
    inv = tables["fact_inventory_snapshot"][KEY + ["sold", "stockout_flag"]]
    tr = tables["fact_demand_truth"][KEY + ["latent_demand"]]
    prod, wh, cal = tables["dim_product"], tables["dim_warehouse"], tables["dim_calendar"]
    hol, wea = tables["dim_holiday_calendar"], tables["dim_weather"]

    df = inv.merge(tr, on=KEY)
    df = df.merge(
        prod[["product_id", "category_id", "unit_cost", "selling_price", "price_elasticity",
              "abc_class", "xyz_class", "storage_condition"]], on="product_id")
    df = df.merge(wh[["warehouse_id", "region"]], on="warehouse_id")
    df = df.merge(
        cal[["date", "day_of_week", "month", "week_of_year", "is_weekend",
             "is_month_start", "is_month_end"]], on="date")
    df = df.merge(hol[["date", "region", "demand_multiplier_hint"]], on=["date", "region"], how="left")
    df = df.merge(wea[["date", "region", "temp_c", "weather_index"]], on=["date", "region"], how="left")
    df = df.rename(columns={"demand_multiplier_hint": "holiday_hint"})

    regions = {r: i for i, r in enumerate(sorted(wh["region"].unique()))}
    df["region_code"] = df["region"].map(regions)
    df["abc_code"] = df["abc_class"].map(_ABC)
    df["xyz_code"] = df["xyz_class"].map(_XYZ)
    df["storage_code"] = df["storage_condition"].map(_STORAGE)
    df["is_weekend"] = df["is_weekend"].astype(int)
    df["is_month_start"] = df["is_month_start"].astype(int)
    df["is_month_end"] = df["is_month_end"].astype(int)

    df = df.sort_values(["product_id", "warehouse_id", "date"]).reset_index(drop=True)
    g = df.groupby(["product_id", "warehouse_id"], sort=False)["sold"]
    for lag in (1, 7, 14, 28):
        df[f"lag_{lag}"] = g.shift(lag)
    df["roll_mean_7"] = g.transform(lambda s: s.shift(1).rolling(7, min_periods=1).mean())
    df["roll_mean_28"] = g.transform(lambda s: s.shift(1).rolling(28, min_periods=1).mean())
    df["roll_std_28"] = g.transform(lambda s: s.shift(1).rolling(28, min_periods=2).std())
    return df
