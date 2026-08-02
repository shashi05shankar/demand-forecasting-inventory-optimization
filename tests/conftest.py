"""Shared test fixtures."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest

from dfai.config import AppConfig, load_config

REPO_ROOT = Path(__file__).resolve().parents[1]
BASE_CONFIG = REPO_ROOT / "configs" / "base.yaml"


@pytest.fixture()
def config_path() -> Path:
    return BASE_CONFIG


@pytest.fixture(scope="module")
def small_config() -> AppConfig:
    """A reduced config (12 SKUs x 3 warehouses x ~74 days) for fast simulator tests."""
    cfg = load_config(BASE_CONFIG)
    meta = cfg.meta.model_copy(update={"horizon_end": dt.date(2023, 3, 15)})
    scale = cfg.scale.model_copy(update={"n_products": 12, "n_warehouses": 3})
    return cfg.model_copy(update={"meta": meta, "scale": scale})


def build_pipeline(cfg: AppConfig) -> dict:
    """Run the full generation chain (G2-G11) for a config. Used by downstream tests."""
    from dfai.generator.calendar_engine import generate_calendar
    from dfai.generator.classification import classify_products
    from dfai.generator.defects import inject_defects
    from dfai.generator.event_engine import generate_events
    from dfai.generator.holiday_engine import generate_holiday_calendar
    from dfai.generator.invariant_check import check_invariants
    from dfai.generator.master_data import generate_master_data
    from dfai.generator.procurement import generate_purchase_orders
    from dfai.generator.promotion_engine import generate_promotions
    from dfai.generator.returns import generate_returns
    from dfai.generator.simulator import simulate
    from dfai.generator.transport import generate_shipments
    from dfai.generator.weather_engine import generate_weather
    from dfai.seeds import SeedManager

    seeds = SeedManager(cfg.meta.master_seed)
    dims = generate_master_data(cfg, seeds)
    dims["dim_calendar"] = generate_calendar(cfg)
    dims["dim_holiday_calendar"] = generate_holiday_calendar(cfg)
    dims["dim_weather"] = generate_weather(cfg, seeds)
    dims["dim_promotion"] = generate_promotions(cfg, seeds, dims["dim_product"])
    holiday = dims["dim_holiday_calendar"]
    weather = dims["dim_weather"]
    events = generate_events(cfg, seeds)
    facts, orders = simulate(cfg, seeds, dims, holiday, weather, events)
    po, lines = generate_purchase_orders(orders, dims["dim_product"], dims["dim_supplier"], cfg)
    shipments = generate_shipments(po, lines, dims["dim_product"], dims["dim_warehouse"],
                                   dims["dim_supplier"], cfg)
    returns = generate_returns(facts["fact_sales"], dims["dim_product"], cfg)
    dims["dim_product"] = classify_products(
        dims["dim_product"], facts["fact_demand_truth"], facts["fact_sales"], cfg)
    invariant_report = check_invariants(dims, facts, po, lines)
    sales_obs, inv_obs, defect_log = inject_defects(
        facts["fact_sales"], facts["fact_inventory_snapshot"], cfg, seeds)
    return {"cfg": cfg, "dims": dims, "facts": facts, "orders": orders, "events": events,
            "po": po, "lines": lines, "shipments": shipments, "returns": returns,
            "invariant_report": invariant_report, "sales_obs": sales_obs,
            "inv_obs": inv_obs, "defect_log": defect_log}


def assemble_tables(pipe: dict) -> dict:
    """Assemble the observable dataset dict (as the validator sees it) from a pipeline run."""
    t = dict(pipe["dims"])
    t["fact_sales"] = pipe["sales_obs"]
    t["fact_inventory_snapshot"] = pipe["inv_obs"]
    t["fact_demand_truth"] = pipe["facts"]["fact_demand_truth"]
    t["fact_purchase_order"] = pipe["po"]
    t["fact_po_line"] = pipe["lines"]
    t["fact_shipment"] = pipe["shipments"]
    t["fact_returns"] = pipe["returns"]
    t["defect_log"] = pipe["defect_log"]
    t["event_log"] = pipe["events"]
    return t
