"""G12 ABC/XYZ classification tests."""

from __future__ import annotations

import pytest

from tests.conftest import build_pipeline


@pytest.fixture(scope="module")
def pipe(small_config):
    return build_pipeline(small_config)


def test_every_product_classified(pipe):
    p = pipe["dims"]["dim_product"]
    assert p["abc_class"].notna().all()
    assert p["xyz_class"].notna().all()
    assert set(p["abc_class"]).issubset({"A", "B", "C"})
    assert set(p["xyz_class"]).issubset({"X", "Y", "Z"})


def test_abc_ordering_by_revenue(pipe):
    # A-class SKUs should out-earn C-class SKUs on average.
    p = pipe["dims"]["dim_product"]
    sales = pipe["facts"]["fact_sales"]
    rev = sales.groupby("product_id")["revenue"].sum()
    a = rev.reindex(p.loc[p["abc_class"] == "A", "product_id"]).fillna(0).mean()
    c = rev.reindex(p.loc[p["abc_class"] == "C", "product_id"]).fillna(0).mean()
    if p["abc_class"].eq("A").any() and p["abc_class"].eq("C").any():
        assert a > c


def test_classification_deterministic(small_config):
    a = build_pipeline(small_config)["dims"]["dim_product"][["product_id", "abc_class", "xyz_class"]]
    b = build_pipeline(small_config)["dims"]["dim_product"][["product_id", "abc_class", "xyz_class"]]
    assert a.equals(b)
