"""G9 procurement tests."""

from __future__ import annotations

import pytest

from tests.conftest import build_pipeline


@pytest.fixture(scope="module")
def pipe(small_config):
    return build_pipeline(small_config)


def test_po_ids_unique_and_lines_resolve(pipe):
    po, lines = pipe["po"], pipe["lines"]
    assert po["po_id"].is_unique
    assert set(lines["po_id"]).issubset(set(po["po_id"]))


def test_grouping_is_by_supplier_warehouse_date(pipe):
    # Each PO must have a single (supplier, warehouse, order_date).
    po = pipe["po"]
    per_po = po.groupby("po_id")[["supplier_id", "warehouse_id", "order_date"]].nunique()
    assert (per_po == 1).all().all()
    # Grouping should not exceed the raw order-event count.
    assert len(po) <= len(pipe["orders"])


def test_date_orderings(pipe):
    po = pipe["po"]
    assert (po["expected_date"] >= po["order_date"]).all()
    received = po[po["received_date"].notna()]
    assert (received["received_date"] >= received["order_date"]).all()


def test_line_quantities(pipe):
    cfg, lines = pipe["cfg"], pipe["lines"]
    moq = dict(zip(pipe["dims"]["dim_product"]["product_id"], pipe["dims"]["dim_product"]["moq"]))
    assert (lines["received_qty"] <= lines["order_qty"]).all()
    assert all(r.order_qty >= moq[r.product_id] for r in lines.itertuples(index=False))
    assert (lines["line_cost"] == (lines["order_qty"] * lines["unit_cost"]).round(2)).all()


def test_status_values(pipe):
    assert set(pipe["po"]["status"]).issubset({"Received", "PartiallyReceived", "InTransit"})
