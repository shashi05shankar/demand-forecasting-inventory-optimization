"""G3 calendar-engine tests."""

from __future__ import annotations

import pandas as pd

from dfai.config import load_config
from dfai.generator.calendar_engine import generate_calendar


def test_day_count_includes_leap_day(config_path):
    # 2023 + 2024 (leap) + 2025 = 365 + 366 + 365 = 1096 days.
    cal = generate_calendar(load_config(config_path))
    assert len(cal) == 1096
    assert (cal["date"].dt.year == 2024).sum() == 366


def test_dates_contiguous_and_unique(config_path):
    cal = generate_calendar(load_config(config_path))
    assert cal["date"].is_unique
    diffs = cal["date"].diff().dropna().dt.days
    assert (diffs == 1).all()
    assert cal["date"].iloc[0] == pd.Timestamp("2023-01-01")
    assert cal["date"].iloc[-1] == pd.Timestamp("2025-12-31")


def test_derived_fields(config_path):
    cal = generate_calendar(load_config(config_path))
    assert set(cal["season"]).issubset({"Winter", "Summer", "Monsoon", "Autumn"})
    assert cal["day_of_week"].between(0, 6).all()
    # Weekend = Saturday(5)/Sunday(6).
    assert (cal["is_weekend"] == (cal["day_of_week"] >= 5)).all()
    # Every year has 12 month-start and 12 month-end days.
    assert cal["is_month_start"].sum() == 36
    assert cal["is_month_end"].sum() == 36
