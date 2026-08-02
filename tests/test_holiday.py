"""G4 holiday-engine tests."""

from __future__ import annotations

import pandas as pd

from dfai.config import load_config
from dfai.generator.holiday_engine import generate_holiday_calendar


def _gen(config_path):
    cfg = load_config(config_path)
    return cfg, generate_holiday_calendar(cfg)


def test_grid_shape(config_path):
    cfg, h = _gen(config_path)
    assert len(h) == 1096 * cfg.scale.n_regions
    assert set(h["region"]) == set(cfg.regions)


def test_national_holiday_all_regions(config_path):
    _, h = _gen(config_path)
    rd = h[h["date"] == pd.Timestamp("2024-01-26")]  # Republic Day
    assert rd["is_holiday"].all()
    assert (rd["holiday_name"] == "Republic Day").all()


def test_regional_festival_single_region(config_path):
    _, h = _gen(config_path)
    pongal = h[h["date"] == pd.Timestamp("2024-01-15")]  # Pongal (South)
    south = pongal[pongal["region"] == "South"]
    other = pongal[pongal["region"] != "South"]
    assert south["is_holiday"].all()
    assert (south["demand_multiplier_hint"] > 1.0).all()
    assert not other["is_holiday"].any()


def test_hint_bounds_and_default(config_path):
    _, h = _gen(config_path)
    assert (h["demand_multiplier_hint"] >= 1.0).all()
    # A plain non-festival weekday should have a neutral hint.
    plain = h[(h["date"] == pd.Timestamp("2024-06-05")) & (h["region"] == "Central")]
    assert (plain["demand_multiplier_hint"] == 1.0).all()


def test_diwali_regional_weighting(config_path):
    # Diwali 2023-11-12: North weighted above South.
    _, h = _gen(config_path)
    day = h[h["date"] == pd.Timestamp("2023-11-12")].set_index("region")["demand_multiplier_hint"]
    assert day["North"] > day["South"]


def test_pre_event_ramp_present(config_path):
    # Days before Diwali should be elevated (stock-up), below the peak.
    _, h = _gen(config_path)
    north = h[h["region"] == "North"].set_index("date")["demand_multiplier_hint"]
    peak = north[pd.Timestamp("2023-11-12")]
    pre = north[pd.Timestamp("2023-11-08")]
    assert 1.0 < pre < peak
