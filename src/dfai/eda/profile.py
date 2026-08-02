"""EDA profiling — computes and reports the key generated-data characteristics.

Produces a JSON profile demonstrating that the intended effects are present:
ABC/XYZ 9-box, demand sparsity by class, weekly and yearly seasonality, promotion
uplift, stockout/fill, and revenue concentration.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from dfai.validation.validate import load_tables

_BEVERAGES_CATEGORY_ID = 3  # summer-peak category (Document 2 §4.2)


def build_profile(tables: dict) -> dict:
    prod = tables["dim_product"]
    tr = tables["fact_demand_truth"]
    inv = tables["fact_inventory_snapshot"]
    sales = tables["fact_sales"]
    cal = tables["dim_calendar"]

    d = tr.merge(prod[["product_id", "abc_class", "xyz_class", "category_id"]], on="product_id")
    d = d.merge(cal[["date", "is_weekend", "season"]], on="date")
    lat = d["latent_demand"]

    weekly = d.groupby("is_weekend")["latent_demand"].mean()
    bev = d[d["category_id"] == _BEVERAGES_CATEGORY_ID].groupby("season")["latent_demand"].mean()

    promo = sales.dropna(subset=["effective_selling_price"])
    on_promo = promo.loc[promo["promo_id"].notna(), "units_sold"].mean()
    off_promo = promo.loc[promo["promo_id"].isna(), "units_sold"].mean()

    rev = sales.groupby("product_id")["revenue"].sum().sort_values(ascending=False)
    box = prod.groupby(["abc_class", "xyz_class"]).size()

    def _f(x):
        return round(float(x), 4)

    return {
        "n_products": len(prod),
        "n_series": int(len(prod) * len(tables["dim_warehouse"])),
        "n_days": len(cal),
        "abc_xyz_9box": {f"{a}{x}": int(box.get((a, x), 0)) for a in "ABC" for x in "XYZ"},
        "abc_counts": prod["abc_class"].value_counts().to_dict(),
        "xyz_counts": prod["xyz_class"].value_counts().to_dict(),
        "sparsity": {
            "overall_zero_demand_fraction": _f((lat == 0).mean()),
            "zero_fraction_by_abc": {k: _f((g == 0).mean())
                                     for k, g in d.groupby("abc_class")["latent_demand"]},
        },
        "weekly_seasonality": {
            "weekend_mean": _f(weekly.get(True, 0)), "weekday_mean": _f(weekly.get(False, 0)),
            "weekend_to_weekday_ratio": _f(weekly.get(True, 0) / max(weekly.get(False, 1e-9), 1e-9)),
        },
        "yearly_seasonality_beverages": {
            "summer_mean": _f(bev.get("Summer", 0)), "winter_mean": _f(bev.get("Winter", 0)),
            "summer_to_winter_ratio": _f(bev.get("Summer", 0) / max(bev.get("Winter", 1e-9), 1e-9)),
        },
        "promo_uplift": {
            "on_promo_mean_units": _f(on_promo), "off_promo_mean_units": _f(off_promo),
            "uplift_ratio": _f(on_promo / max(off_promo, 1e-9)),
        },
        "service": {
            "stockout_rate": _f(inv["stockout_flag"].mean()),
            "fill_rate": _f(inv["sold"].sum() / max(lat.sum(), 1e-9)),
        },
        "revenue_concentration": {
            "top_20pct_sku_revenue_share": _f(rev.head(max(1, int(0.2 * len(rev)))).sum() / rev.sum()),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DemandForecastingAI EDA profiler")
    parser.add_argument("--data", default="synthetic_data/v0.3")
    args = parser.parse_args(argv)
    tables = load_tables(args.data)
    profile = build_profile(tables)
    out = Path(args.data) / "eda"
    out.mkdir(parents=True, exist_ok=True)
    (out / "eda_profile.json").write_text(json.dumps(profile, indent=2), encoding="utf-8")
    print(json.dumps(profile, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
