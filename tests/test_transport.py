"""G10 transport tests."""

from __future__ import annotations

import pytest

from tests.conftest import build_pipeline


@pytest.fixture(scope="module")
def pipe(small_config):
    return build_pipeline(small_config)


def test_one_shipment_per_po(pipe):
    ship, po = pipe["shipments"], pipe["po"]
    assert len(ship) == len(po)
    assert ship["shipment_id"].is_unique
    assert set(ship["po_id"]) == set(po["po_id"])


def test_physical_quantities_non_negative(pipe):
    ship = pipe["shipments"]
    assert (ship["distance_km"] >= 0).all()
    assert (ship["transport_cost"] >= 0).all()
    assert (ship["carbon_kg"] >= 0).all()
    assert (ship["delay_days"] >= 0).all()


def test_dates_and_status(pipe):
    ship = pipe["shipments"]
    assert (ship["arrival_date"] >= ship["dispatch_date"]).all()
    assert set(ship["status"]).issubset({"Delivered", "InTransit"})


def test_import_shipments_travel_farther(pipe):
    # Sea/Air (import) legs should be longer on average than Road/Rail (domestic).
    ship = pipe["shipments"]
    imp = ship[ship["mode"].isin(["Sea", "Air"])]["distance_km"]
    dom = ship[ship["mode"].isin(["Road", "Rail"])]["distance_km"]
    if len(imp) and len(dom):
        assert imp.mean() > dom.mean()
