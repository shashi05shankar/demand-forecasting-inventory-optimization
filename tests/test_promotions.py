"""G6 promotion-planner tests (Document 2 §8 rules)."""

from __future__ import annotations

import pandas as pd
import pytest

from dfai.config import load_config
from dfai.generator.master_data import generate_master_data
from dfai.generator.promotion_engine import generate_promotions
from dfai.seeds import SeedManager


@pytest.fixture()
def promos(config_path):
    cfg = load_config(config_path)
    seeds = SeedManager(cfg.meta.master_seed)
    products = generate_master_data(cfg, seeds)["dim_product"]
    return cfg, products, generate_promotions(cfg, seeds, products)


def test_volume_and_unique_ids(promos):
    _, _, p = promos
    assert 3000 <= len(p) <= 20000
    assert p["promo_id"].is_unique


def test_windows_valid(promos):
    _, _, p = promos
    assert (p["end_date"] >= p["start_date"]).all()


def test_discount_and_multiplier_bounds(promos):
    cfg, _, p = promos
    assert p["discount_pct"].between(0.0, 0.6).all()
    assert p["demand_multiplier"].between(1.0, cfg.promotions.promo_cap_default + 1e-9).all()


def test_scope_is_exclusive(promos):
    # Exactly one of product_id / category_id is set (SKU-level vs category-level).
    _, _, p = promos
    has_product = p["product_id"].notna()
    has_category = p["category_id"].notna()
    assert (has_product ^ has_category).all()


def test_no_overlapping_sku_price_promos(promos):
    # Document 2 §8.3 — no two price promos on the same SKU at once.
    _, _, p = promos
    sku = p[p["product_id"].notna()]
    for pid, grp in sku.groupby("product_id"):
        intervals = sorted(zip(grp["start_date"], grp["end_date"]))
        for (s1, e1), (s2, e2) in zip(intervals, intervals[1:]):
            assert e1 < s2, f"overlapping promos for product {pid}"


def test_margin_floor_respected_except_loss_leaders(promos):
    cfg, products, p = promos
    cost = dict(zip(products["product_id"], products["unit_cost"]))
    price = dict(zip(products["product_id"], products["selling_price"]))
    floor = cfg.promotions.min_margin_floor
    sku = p[p["product_id"].notna()]
    non_loss = sku[~sku["promo_type"].isin(["BOGO", "Clearance"])]
    for _, r in non_loss.iterrows():
        pid = int(r["product_id"])
        net_price = price[pid] * (1.0 - r["discount_pct"])
        assert net_price >= cost[pid] * (1.0 + floor) - 1e-6


def test_deterministic(config_path):
    cfg = load_config(config_path)
    products = generate_master_data(cfg, SeedManager(cfg.meta.master_seed))["dim_product"]
    a = generate_promotions(cfg, SeedManager(cfg.meta.master_seed), products)
    b = generate_promotions(cfg, SeedManager(cfg.meta.master_seed), products)
    pd.testing.assert_frame_equal(a, b)
