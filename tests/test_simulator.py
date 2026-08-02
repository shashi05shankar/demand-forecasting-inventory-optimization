"""G8 demand+fulfillment simulator tests — enforces the core Document 2 §11/§19 invariants."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from dfai.generator.calendar_engine import generate_calendar  # noqa: F401 (parity import)
from dfai.generator.event_engine import generate_events
from dfai.generator.holiday_engine import generate_holiday_calendar
from dfai.generator.master_data import generate_master_data
from dfai.generator.promotion_engine import generate_promotions
from dfai.generator.simulator import simulate
from dfai.generator.weather_engine import generate_weather
from dfai.seeds import SeedManager


def _run(cfg):
    seeds = SeedManager(cfg.meta.master_seed)
    dims = generate_master_data(cfg, seeds)
    dims["dim_promotion"] = generate_promotions(cfg, seeds, dims["dim_product"])
    holiday = generate_holiday_calendar(cfg)
    weather = generate_weather(cfg, seeds)
    events = generate_events(cfg, seeds)
    facts, orders = simulate(cfg, seeds, dims, holiday, weather, events)
    return cfg, dims, facts, orders


@pytest.fixture(scope="module")
def sim(small_config):
    return _run(small_config)


def test_fact_shapes(sim):
    cfg, _, facts, _ = sim
    n_days = (pd.Timestamp(cfg.meta.horizon_end) - pd.Timestamp(cfg.meta.horizon_start)).days + 1
    n_series = cfg.scale.n_products * cfg.scale.n_warehouses
    assert len(facts["fact_demand_truth"]) == n_series * n_days
    assert len(facts["fact_inventory_snapshot"]) == n_series * n_days


def test_inventory_identity(sim):
    # Document 2 §19.3.
    _, _, facts, _ = sim
    inv = facts["fact_inventory_snapshot"]
    lhs = inv["closing_stock"]
    rhs = (inv["opening_stock"] + inv["received"] + inv["returned"]
           - inv["sold"] - inv["damaged"] - inv["shrinkage"])
    assert (lhs == rhs).all()


def test_non_negativity(sim):
    _, _, facts, _ = sim
    inv = facts["fact_inventory_snapshot"]
    for col in ["opening_stock", "received", "sold", "damaged", "shrinkage", "closing_stock", "in_transit"]:
        assert (inv[col] >= 0).all(), col
    assert (facts["fact_demand_truth"]["latent_demand"] >= 0).all()


def test_position_identity(sim):
    _, _, facts, _ = sim
    inv = facts["fact_inventory_snapshot"]
    assert (inv["inventory_position"] == inv["closing_stock"] + inv["in_transit"]).all()


def test_opening_equals_prior_closing(sim):
    _, _, facts, _ = sim
    inv = facts["fact_inventory_snapshot"].sort_values(["product_id", "warehouse_id", "date"])
    ok = inv.groupby(["product_id", "warehouse_id"], sort=False).apply(
        lambda g: np.array_equal(g["opening_stock"].to_numpy()[1:], g["closing_stock"].to_numpy()[:-1]),
        include_groups=False,
    )
    assert ok.all()


def test_censoring(sim):
    # Document 2 §19.3 — observed sales never exceed latent demand.
    _, _, facts, _ = sim
    inv = facts["fact_inventory_snapshot"][["date", "product_id", "warehouse_id", "sold"]]
    truth = facts["fact_demand_truth"]
    m = inv.merge(truth, on=["date", "product_id", "warehouse_id"])
    assert (m["sold"] <= m["latent_demand"]).all()


def test_sales_are_sparse_and_positive(sim):
    _, _, facts, _ = sim
    sales = facts["fact_sales"]
    assert (sales["units_sold"] > 0).all()
    # Sparse: fewer sales rows than the dense grid.
    assert len(sales) < len(facts["fact_inventory_snapshot"])


def test_sales_match_inventory_sold(sim):
    _, _, facts, _ = sim
    sales = facts["fact_sales"][["date", "product_id", "warehouse_id", "units_sold"]]
    inv = facts["fact_inventory_snapshot"][["date", "product_id", "warehouse_id", "sold"]]
    m = sales.merge(inv, on=["date", "product_id", "warehouse_id"])
    assert (m["units_sold"] == m["sold"]).all()


def test_orders_valid(sim):
    cfg, dims, _, orders = sim
    if orders.empty:
        return
    # Arrivals beyond the horizon are recorded as NaT (still in transit).
    arrived = orders[orders["arrival_date"].notna()]
    assert (arrived["arrival_date"] >= arrived["order_date"]).all()
    assert (orders["lead_time_days"] >= 1).all()
    assert (orders["received_qty"] <= orders["order_qty"]).all()
    moq = dict(zip(dims["dim_product"]["product_id"], dims["dim_product"]["moq"]))
    assert all(orders.loc[i, "order_qty"] >= moq[orders.loc[i, "product_id"]] for i in orders.index)


def test_deterministic(small_config):
    _, _, facts_a, orders_a = _run(small_config)
    _, _, facts_b, orders_b = _run(small_config)
    pd.testing.assert_frame_equal(facts_a["fact_inventory_snapshot"], facts_b["fact_inventory_snapshot"])
    pd.testing.assert_frame_equal(orders_a, orders_b)
