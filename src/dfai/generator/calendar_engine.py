"""G3 — Calendar engine (Document 3 §6.2; Document 2 §14.2).

Produces ``dim_calendar``: one row per day across the horizon. The horizon
2023-01-01 … 2025-12-31 is **1,096 days** — 2024 is a leap year, so the nominal
"3 x 365 = 1,095" understates it by the Feb-29 leap day, which is included.
"""

from __future__ import annotations

import pandas as pd

from dfai.config import AppConfig

# India-oriented meteorological seasons by month.
_SEASON_BY_MONTH = {
    12: "Winter", 1: "Winter", 2: "Winter",
    3: "Summer", 4: "Summer", 5: "Summer",
    6: "Monsoon", 7: "Monsoon", 8: "Monsoon", 9: "Monsoon",
    10: "Autumn", 11: "Autumn",
}


def generate_calendar(cfg: AppConfig) -> pd.DataFrame:
    """Return the daily date dimension for the configured horizon."""
    dates = pd.date_range(cfg.meta.horizon_start, cfg.meta.horizon_end, freq="D")
    dt = dates.to_series().dt
    df = pd.DataFrame(
        {
            "date": dates,
            "day_of_week": dt.dayofweek.to_numpy(),  # 0 = Monday
            "week_of_year": dt.isocalendar().week.to_numpy().astype(int),
            "month": dt.month.to_numpy(),
            "quarter": dt.quarter.to_numpy(),
            "year": dt.year.to_numpy(),
            "is_weekend": (dt.dayofweek >= 5).to_numpy(),
            "is_month_start": dt.is_month_start.to_numpy(),
            "is_month_end": dt.is_month_end.to_numpy(),
        }
    )
    df["season"] = df["month"].map(_SEASON_BY_MONTH)
    return df.reset_index(drop=True)
