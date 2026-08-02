"""G11 returns tests."""

from __future__ import annotations

import pandas as pd
import pytest

from tests.conftest import build_pipeline


@pytest.fixture(scope="module")
def pipe(small_config):
    return build_pipeline(small_config)


def test_returns_positive_and_split_identity(pipe):
    ret = pipe["returns"]
    if ret.empty:
        pytest.skip("no returns generated in the small config window")
    assert (ret["returned_units"] > 0).all()
    assert (ret["restocked_units"] + ret["scrapped_units"] == ret["returned_units"]).all()
    assert (ret["restocked_units"] >= 0).all()
    assert (ret["scrapped_units"] >= 0).all()


def test_returns_within_horizon(pipe):
    cfg, ret = pipe["cfg"], pipe["returns"]
    if ret.empty:
        pytest.skip("no returns")
    assert (ret["date"] <= pd.Timestamp(cfg.meta.horizon_end)).all()


def test_returns_bounded_by_sales(pipe):
    # Total returned units cannot exceed total units sold.
    ret, sales = pipe["returns"], pipe["facts"]["fact_sales"]
    assert ret["returned_units"].sum() <= sales["units_sold"].sum()
