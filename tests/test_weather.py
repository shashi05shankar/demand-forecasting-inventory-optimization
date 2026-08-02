"""G5 weather-engine tests."""

from __future__ import annotations

import pandas as pd

from dfai.config import load_config
from dfai.generator.weather_engine import WEATHER_REGIMES, generate_weather
from dfai.seeds import SeedManager


def _gen(config_path):
    cfg = load_config(config_path)
    return cfg, generate_weather(cfg, SeedManager(cfg.meta.master_seed))


def test_grid_shape(config_path):
    cfg, w = _gen(config_path)
    assert len(w) == 1096 * cfg.scale.n_regions
    assert set(w["region"]) == set(cfg.regions)


def test_physical_bounds(config_path):
    _, w = _gen(config_path)
    assert w["temp_c"].between(5.0, 48.0).all()
    assert w["precip_mm"].between(0.0, 300.0).all()
    assert w["weather_index"].between(0.0, 1.0).all()
    assert set(w["weather_regime"]).issubset(set(WEATHER_REGIMES))


def test_monsoon_wetter_than_dry_season(config_path):
    _, w = _gen(config_path)
    w = w.assign(month=w["date"].dt.month)
    monsoon = w[w["month"].isin([7, 8])]["precip_mm"].mean()
    dry = w[w["month"].isin([1, 2])]["precip_mm"].mean()
    assert monsoon > dry


def test_deterministic(config_path):
    cfg = load_config(config_path)
    a = generate_weather(cfg, SeedManager(cfg.meta.master_seed))
    b = generate_weather(cfg, SeedManager(cfg.meta.master_seed))
    pd.testing.assert_frame_equal(a, b)
