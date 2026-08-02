"""Module 3 EDA profiler tests."""

from __future__ import annotations

import pytest

from dfai.eda.profile import build_profile
from tests.conftest import assemble_tables, build_pipeline


@pytest.fixture(scope="module")
def profile(small_config):
    return build_profile(assemble_tables(build_pipeline(small_config)))


def test_profile_structure(profile):
    for key in ["abc_xyz_9box", "sparsity", "weekly_seasonality",
                "promo_uplift", "service", "revenue_concentration"]:
        assert key in profile
    assert profile["n_products"] == 12
    assert profile["n_series"] == 36


def test_service_metrics_in_range(profile):
    s = profile["service"]
    assert 0.0 <= s["stockout_rate"] <= 1.0
    assert 0.0 <= s["fill_rate"] <= 1.0


def test_9box_sums_to_products(profile):
    assert sum(profile["abc_xyz_9box"].values()) == profile["n_products"]
