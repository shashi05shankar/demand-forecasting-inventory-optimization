"""G2 master-data tests — enforces the Document 2 §4–§6 / §27 invariants."""

from __future__ import annotations

import pandas as pd
import pytest

from dfai.config import load_config
from dfai.generator.master_data import generate_master_data
from dfai.seeds import SeedManager


@pytest.fixture()
def tables(config_path):
    cfg = load_config(config_path)
    return cfg, generate_master_data(cfg, SeedManager(cfg.meta.master_seed))


def test_row_counts(tables):
    _, t = tables
    assert len(t["dim_category"]) == 10
    assert len(t["dim_subcategory"]) == 50
    assert len(t["dim_product"]) == 300
    assert len(t["dim_warehouse"]) == 15
    assert len(t["dim_supplier"]) == 30
    assert len(t["dim_customer_segment"]) == 4


def test_primary_keys_unique(tables):
    _, t = tables
    for table, key in [
        ("dim_category", "category_id"),
        ("dim_subcategory", "subcategory_id"),
        ("dim_product", "product_id"),
        ("dim_product", "sku"),
        ("dim_warehouse", "warehouse_id"),
        ("dim_supplier", "supplier_id"),
        ("dim_customer_segment", "segment_id"),
    ]:
        assert t[table][key].is_unique, f"{table}.{key} not unique"


def test_price_exceeds_cost(tables):
    # Document 2 §27 V3.
    _, t = tables
    p = t["dim_product"]
    assert (p["selling_price"] > p["unit_cost"]).all()


def test_exactly_one_mother_dc(tables):
    _, t = tables
    assert (t["dim_warehouse"]["warehouse_type"] == "MotherDC").sum() == 1


def test_five_subcategories_per_category(tables):
    _, t = tables
    counts = t["dim_subcategory"].groupby("category_id").size()
    assert (counts == 5).all()
    assert set(t["dim_subcategory"]["category_id"]) == set(range(1, 11))


def test_foreign_keys_resolve(tables):
    # Document 2 §27 V7.
    _, t = tables
    p = t["dim_product"]
    categories = set(t["dim_category"]["category_id"])
    subcategories = set(t["dim_subcategory"]["subcategory_id"])
    suppliers = set(t["dim_supplier"]["supplier_id"])
    assert set(p["category_id"]).issubset(categories)
    assert set(p["subcategory_id"]).issubset(subcategories)
    assert set(p["supplier_id_primary"]).issubset(suppliers)
    secondary = p["supplier_id_secondary"].dropna().astype(int)
    assert set(secondary).issubset(suppliers)


def test_subcategory_nested_in_category(tables):
    # A product's subcategory must belong to that product's category.
    _, t = tables
    p = t["dim_product"]
    sub_to_cat = t["dim_subcategory"].set_index("subcategory_id")["category_id"].to_dict()
    assert all(sub_to_cat[s] == c for s, c in zip(p["subcategory_id"], p["category_id"]))


def test_storage_condition_enum(tables):
    _, t = tables
    assert set(t["dim_product"]["storage_condition"]).issubset({"Ambient", "Chilled", "Frozen"})


def test_moq_within_max_order(tables):
    # Document 2 §27 V6 (order-quantity bounds, static form).
    _, t = tables
    p = t["dim_product"]
    assert (p["moq"] <= p["max_order_qty"]).all()
    assert (p["moq"] >= 1).all()


def test_perishables_sourced_domestically(tables):
    _, t = tables
    p, s = t["dim_product"], t["dim_supplier"]
    domestic = set(s.loc[s["is_domestic"], "supplier_id"])
    perishable = p[p["storage_condition"].isin(["Chilled", "Frozen"])]
    assert set(perishable["supplier_id_primary"]).issubset(domestic)


def test_secondary_supplier_present_for_some(tables):
    _, t = tables
    assert t["dim_product"]["supplier_id_secondary"].notna().sum() > 0


def test_deterministic(config_path):
    cfg = load_config(config_path)
    a = generate_master_data(cfg, SeedManager(cfg.meta.master_seed))["dim_product"]
    b = generate_master_data(cfg, SeedManager(cfg.meta.master_seed))["dim_product"]
    pd.testing.assert_frame_equal(a, b)
