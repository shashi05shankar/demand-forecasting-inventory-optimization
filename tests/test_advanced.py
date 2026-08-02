"""Advanced forecasting (Optuna tune + SHAP) smoke tests."""

from __future__ import annotations

import pytest

from dfai.forecasting.advanced import run_advanced
from tests.conftest import assemble_tables, build_pipeline


@pytest.fixture(scope="module")
def report(small_config):
    tables = assemble_tables(build_pipeline(small_config))
    return run_advanced(tables, split_date="2023-03-01", n_trials=2, val_days=14, track=False)


def test_tuning_returns_params(report):
    assert isinstance(report["best_params"], dict)
    assert "learning_rate" in report["best_params"]
    assert report["best_val_wape"] >= 0


def test_metrics_and_improvement(report):
    assert report["tuned_lightgbm"]["rmse"] >= 0
    assert "wape_improvement_pct" in report


def test_shap_importance(report):
    imp = report["shap_importance"]
    assert isinstance(imp, dict) and len(imp) > 0
    assert all(isinstance(v, float) for v in imp.values())
