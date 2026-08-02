"""G7 event-scheduler tests."""

from __future__ import annotations

import pandas as pd

from dfai.config import load_config
from dfai.generator.event_engine import generate_events
from dfai.seeds import SeedManager


def test_event_log_matches_config(config_path):
    cfg = load_config(config_path)
    log = generate_events(cfg, SeedManager(cfg.meta.master_seed))
    assert len(log) == len(cfg.events) > 0
    assert log["event_id"].is_unique


def test_end_date_from_duration(config_path):
    cfg = load_config(config_path)
    log = generate_events(cfg, SeedManager(cfg.meta.master_seed))
    assert (log["end_date"] >= log["start_date"]).all()
    assert (log["duration_days"] > 0).all()
    assert (((log["end_date"] - log["start_date"]).dt.days + 1) == log["duration_days"]).all()


def test_event_windows_within_horizon(config_path):
    cfg = load_config(config_path)
    log = generate_events(cfg, SeedManager(cfg.meta.master_seed))
    assert (log["start_date"] >= pd.Timestamp(cfg.meta.horizon_start)).all()
    assert (log["end_date"] <= pd.Timestamp(cfg.meta.horizon_end)).all()


def test_deterministic(config_path):
    cfg = load_config(config_path)
    a = generate_events(cfg, SeedManager(cfg.meta.master_seed))
    b = generate_events(cfg, SeedManager(cfg.meta.master_seed))
    pd.testing.assert_frame_equal(a, b)
