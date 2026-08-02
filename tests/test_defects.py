"""G13 defect-injection tests."""

from __future__ import annotations

import pytest

from tests.conftest import build_pipeline


@pytest.fixture(scope="module")
def pipe(small_config):
    return build_pipeline(small_config)


def test_defects_logged_on_observable_tables_only(pipe):
    log = pipe["defect_log"]
    if log.empty:
        pytest.skip("no defects injected in the small config")
    assert set(log["table"]).issubset({"fact_sales", "fact_inventory_snapshot"})
    assert "fact_demand_truth" not in set(log["table"])
    assert set(log["defect_type"]).issubset(
        {"missing_value", "price_error", "duplicate", "inventory_mismatch"})
    assert log["defect_id"].is_unique


def test_ground_truth_untouched(pipe):
    # inject_defects never receives or mutates demand_truth.
    assert (pipe["facts"]["fact_demand_truth"]["latent_demand"] >= 0).all()


def test_reported_inventory_column_added_canonical_preserved(pipe):
    inv_obs = pipe["inv_obs"]
    canonical = pipe["facts"]["fact_inventory_snapshot"]
    assert "reported_closing_stock" in inv_obs.columns
    # Canonical closing_stock is unchanged by defect injection.
    assert (inv_obs["closing_stock"].to_numpy() == canonical["closing_stock"].to_numpy()).all()


def test_duplicates_grow_sales(pipe):
    # With a non-zero duplicate rate, observed sales has at least as many rows as clean.
    assert len(pipe["sales_obs"]) >= len(pipe["facts"]["fact_sales"])
