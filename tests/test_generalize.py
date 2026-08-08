"""Phase F — adapter + generalization tests."""

from __future__ import annotations

import numpy as np
import pandas as pd

from dfai.forecasting.run import run_forecast
from dfai.realdata.adapter import adapt_external_sales
from dfai.realdata.generalize import compare_datasets
from tests.conftest import assemble_tables, build_pipeline


def test_adapter_produces_forecastable_tables():
    rng = np.random.default_rng(0)
    dates = pd.date_range("2023-01-01", "2023-03-31")
    rows = [{"d": d, "p": p, "w": w, "u": int(rng.poisson(5 + p)), "pr": 50 * p}
            for p in range(1, 7) for w in range(1, 3) for d in dates]
    raw = pd.DataFrame(rows)
    tables = adapt_external_sales(
        raw, {"date": "d", "product_id": "p", "warehouse_id": "w", "units_sold": "u", "price": "pr"})
    for t in ["dim_product", "dim_warehouse", "dim_calendar", "fact_sales",
              "fact_inventory_snapshot", "fact_demand_truth"]:
        assert t in tables
    assert tables["dim_product"]["abc_class"].notna().all()
    out = run_forecast(tables, split_date="2023-03-15")
    assert out["report"]["test_rows"] > 0
    assert set(out["report"]["overall"]) == {
        "naive", "seasonal_naive", "moving_avg",
        "linear_regression", "random_forest", "xgboost", "catboost", "lightgbm",
    }


def test_generalization_two_instances(small_config):
    tables_a = assemble_tables(build_pipeline(small_config))
    cfg_b = small_config.model_copy(
        update={"meta": small_config.meta.model_copy(update={"master_seed": 999})})
    tables_b = assemble_tables(build_pipeline(cfg_b))
    result = compare_datasets(tables_a, tables_b, "2023-03-01")
    assert "instance_a" in result and "instance_b" in result
    assert "generalizes" in result
    assert result["instance_a"]["lightgbm_wape"] >= 0
