"""Module 7 recommendation-engine tests (small config)."""

from __future__ import annotations

import pytest

from dfai.forecasting.run import run_forecast
from dfai.recommend.run import generate_recommendations
from tests.conftest import assemble_tables, build_pipeline


@pytest.fixture(scope="module")
def recs(small_config):
    tables = assemble_tables(build_pipeline(small_config))
    predictions = run_forecast(tables, split_date="2023-03-01")["predictions"]
    return generate_recommendations(tables, predictions, small_config)


def test_structure_and_actions(recs):
    assert set(recs["action"]).issubset({"Order", "Hold", "Reduce"})
    for col in ["product_id", "warehouse_id", "sku", "recommended_qty", "rupee_impact"]:
        assert col in recs.columns


def test_ranked_by_impact(recs):
    assert recs["rupee_impact"].is_monotonic_decreasing


def test_orders_have_quantity(recs):
    orders = recs[recs["action"] == "Order"]
    assert (orders["recommended_qty"] > 0).all()
    holds = recs[recs["action"] == "Hold"]
    assert (holds["recommended_qty"] == 0).all()
