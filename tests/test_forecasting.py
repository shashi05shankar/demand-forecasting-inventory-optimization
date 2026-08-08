"""Module 4/5 feature + forecasting smoke tests (small config)."""

from __future__ import annotations

import pytest

from dfai.features.build import FEATURE_COLUMNS, build_features
from dfai.forecasting.metrics import metrics
from dfai.forecasting.run import run_forecast
from tests.conftest import assemble_tables, build_pipeline


@pytest.fixture(scope="module")
def tables(small_config):
    return assemble_tables(build_pipeline(small_config))


def test_features_leakage_safe_columns(tables):
    df = build_features(tables)
    assert all(c in df.columns for c in FEATURE_COLUMNS)
    # lag_1 must equal the previous day's sold within a series (no look-ahead).
    one = df[(df["product_id"] == df["product_id"].iloc[0]) &
             (df["warehouse_id"] == df["warehouse_id"].iloc[0])].sort_values("date")
    assert one["lag_1"].to_numpy()[1] == one["sold"].to_numpy()[0]


def test_metrics_perfect_forecast():
    import numpy as np
    y = np.array([0, 1, 5, 10, 3])
    m = metrics(y, y)
    assert m["wape"] == 0.0 and m["rmse"] == 0.0


def test_forecast_runs_and_beats_nothing_broken(tables):
    out = run_forecast(tables, split_date="2023-03-01")
    overall = out["report"]["overall"]
    assert set(overall) == {
        "naive", "seasonal_naive", "moving_avg",
        "linear_regression", "random_forest", "xgboost", "catboost", "lightgbm",
    }
    assert overall["lightgbm"]["rmse"] >= 0
    assert len(out["predictions"]) > 0
    assert (out["predictions"]["forecast"] >= 0).all()
    # Improvement is reported per non-baseline model.
    per_model = out["report"]["improvement_over_seasonal_naive"]["per_model"]
    assert set(per_model) == set(overall) - {"naive", "seasonal_naive"}
