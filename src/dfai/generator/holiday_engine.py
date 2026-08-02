"""G4 — Holiday engine (Document 3 §6.3; Document 2 §9).

Produces ``dim_holiday_calendar`` at (date x region) grain. Applies national and
festival events with pre-event ramps and post-event decays, regional weighting for
national festivals, and single-region scope for regional festivals. The
``demand_multiplier_hint`` is the combined (max) uplift the demand engine (G8) reads;
``is_holiday`` marks public-holiday days.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from dfai.config import AppConfig
from dfai.generator.holidays_ref import HOLIDAY_EVENTS


def _event_dates(event: dict, years: list[int]) -> list[pd.Timestamp]:
    if event["fixed"] is not None:
        month, day = event["fixed"]
        return [pd.Timestamp(year=y, month=month, day=day) for y in years]
    return [pd.Timestamp(v) for y, v in event["by_year"].items() if y in years]


def generate_holiday_calendar(cfg: AppConfig) -> pd.DataFrame:
    """Return the (date x region) holiday calendar with demand-multiplier hints."""
    dates = pd.date_range(cfg.meta.horizon_start, cfg.meta.horizon_end, freq="D")
    regions = list(cfg.regions)
    years = sorted({d.year for d in dates})

    grid = pd.MultiIndex.from_product([dates, regions], names=["date", "region"]).to_frame(
        index=False
    )
    n = len(grid)
    pos = {(ts, r): i for i, (ts, r) in enumerate(zip(grid["date"], grid["region"]))}

    name = np.array([None] * n, dtype=object)
    holiday_class = np.array([None] * n, dtype=object)
    is_holiday = np.zeros(n, dtype=bool)
    hint = np.ones(n, dtype=float)

    def apply(idx: int, ev_name, ev_cls, public: bool, mult: float) -> None:
        if mult > hint[idx]:
            hint[idx] = mult
            name[idx] = ev_name
            holiday_class[idx] = ev_cls
        if public:
            is_holiday[idx] = True

    for event in HOLIDAY_EVENTS:
        applicable = regions if event["regions"] == "all" else event["regions"]
        weights = event.get("weights", {})
        pre, post = event["pre_days"], event["post_days"]
        for ev_date in _event_dates(event, years):
            for region in applicable:
                weight = weights.get(region, 1.0)
                peak_eff = 1.0 + (event["peak"] - 1.0) * weight
                # Peak day (public holiday).
                idx = pos.get((ev_date, region))
                if idx is not None:
                    apply(idx, event["name"], event["cls"], event["is_public"], peak_eff)
                # Pre-event ramp (stock-up); nearer days lift more. Not public holidays.
                for k in range(1, pre + 1):
                    idx = pos.get((ev_date - pd.Timedelta(days=k), region))
                    if idx is not None:
                        mult = 1.0 + (peak_eff - 1.0) * (1.0 - k / (pre + 1))
                        apply(idx, event["name"], event["cls"], False, mult)
                # Post-event decay.
                for k in range(1, post + 1):
                    idx = pos.get((ev_date + pd.Timedelta(days=k), region))
                    if idx is not None:
                        mult = 1.0 + (peak_eff - 1.0) * (1.0 - k / (post + 1))
                        apply(idx, event["name"], event["cls"], False, mult)

    grid["holiday_name"] = name
    grid["holiday_class"] = holiday_class
    grid["is_holiday"] = is_holiday
    grid["demand_multiplier_hint"] = np.round(hint, 4)
    return grid
