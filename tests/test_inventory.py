"""Module 6 inventory-optimization smoke tests (small config)."""

from __future__ import annotations

import pytest

from dfai.forecasting.run import run_forecast
from dfai.inventory.run import run_inventory
from tests.conftest import assemble_tables, build_pipeline


@pytest.fixture(scope="module")
def result(small_config):
    tables = assemble_tables(build_pipeline(small_config))
    predictions = run_forecast(tables, split_date="2023-03-01")["predictions"]
    return run_inventory(tables, predictions, small_config, "2023-03-01")


def test_report_structure(result):
    for policy in ("baseline", "optimized"):
        for kpi in ("holding_cost_cr", "total_cost_cr", "fill_rate", "working_capital_cr"):
            assert kpi in result[policy]
    assert "holding_cost_reduction_pct" in result["deltas"]


def test_kpis_non_negative_and_bounded(result):
    for policy in ("baseline", "optimized"):
        assert result[policy]["holding_cost_cr"] >= 0
        assert 0.0 <= result[policy]["fill_rate"] <= 1.0
