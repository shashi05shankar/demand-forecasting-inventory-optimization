"""Classical time-series benchmark (aggregate series) smoke tests."""

from __future__ import annotations

import pytest

from dfai.forecasting.classical import run_classical
from tests.conftest import assemble_tables, build_pipeline


@pytest.fixture(scope="module")
def report(small_config):
    tables = assemble_tables(build_pipeline(small_config))
    return run_classical(tables, split_date="2023-03-01")


def test_series_long_enough(report):
    assert report["series_length"] >= 30
    assert report["train_len"] >= 14 and report["test_len"] >= 1


def test_adf_and_acf_structure(report):
    assert "stat" in report["adf"]["raw"] and "p_value" in report["adf"]["raw"]
    assert report["adf"]["chosen_d"] in (0, 1)
    assert isinstance(report["acf_significant_lags"], list)


def test_models_nonnegative_metrics(report):
    for name in ("holt_winters", "arima", "sarima"):
        m = report["models"][name]
        assert m["rmse"] >= 0
        assert m["wape"] is None or m["wape"] >= 0


def test_prophet_available_or_documented_skip(report):
    p = report["models"]["prophet"]
    if p.get("available") is False:
        assert "reason" in p
    else:
        assert p["rmse"] >= 0


def test_best_model_selected(report):
    assert report["best_model_by_mape"] in report["models"]
