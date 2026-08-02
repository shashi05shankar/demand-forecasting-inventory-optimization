"""G5 — Weather engine (Document 3 §6.3; Document 2 §10).

Produces ``dim_weather`` at (date x region) grain: temperature (annual sinusoid +
noise), monsoon-seasonal zero-inflated precipitation, a composite heat ``weather_index``
in [0, 1], and a categorical ``weather_regime`` with rare extremes. Exogenous and
seeded per region so it is deterministic and order-independent.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from dfai.config import AppConfig
from dfai.generator.weather_ref import (
    PRECIP_MAX,
    PRECIP_MIN,
    REGION_CLIMATE,
    TEMP_MAX,
    TEMP_MIN,
)
from dfai.seeds import SeedManager

WEATHER_REGIMES = ("Normal", "Winter", "Summer", "Rain", "HeatWave", "Flood", "Storm")


def generate_weather(cfg: AppConfig, seeds: SeedManager) -> pd.DataFrame:
    dates = pd.date_range(cfg.meta.horizon_start, cfg.meta.horizon_end, freq="D")
    doy = dates.dayofyear.to_numpy()
    month = dates.month.to_numpy()
    n = len(dates)
    wc = cfg.weather

    frames = []
    for region in cfg.regions:
        rng = seeds.rng("weather", region)
        clim = REGION_CLIMATE[region]

        temp = (
            clim["temp_mean"]
            + clim["temp_amp"] * np.cos(2 * np.pi * (doy - clim["temp_peak_doy"]) / 365.25)
            + rng.normal(0.0, wc.temp_noise_sd, n)
        )
        temp = np.clip(temp, TEMP_MIN, TEMP_MAX)

        is_monsoon = np.isin(month, clim["monsoon_months"])
        rain_prob = np.where(is_monsoon, clim["monsoon_rain_prob"], 0.05)
        rains = rng.random(n) < rain_prob
        scale = np.where(is_monsoon, clim["monsoon_intensity"], 3.0)
        precip = np.where(rains, rng.exponential(1.0, n) * scale, 0.0)
        precip = np.clip(precip, PRECIP_MIN, PRECIP_MAX)

        weather_index = np.clip((temp - TEMP_MIN) / (TEMP_MAX - TEMP_MIN), 0.0, 1.0)

        # Base regime from conditions, then rare extremes override.
        regime = np.full(n, "Normal", dtype=object)
        regime[temp < 15.0] = "Winter"
        regime[temp > 40.0] = "Summer"
        regime[is_monsoon & (precip > wc.rain_threshold_mm)] = "Rain"
        regime[temp >= wc.heatwave_temp] = "HeatWave"
        regime[precip >= wc.flood_mm] = "Flood"
        regime[rng.random(n) < wc.storm_prob] = "Storm"

        frames.append(
            pd.DataFrame(
                {
                    "date": dates,
                    "region": region,
                    "temp_c": np.round(temp, 2),
                    "precip_mm": np.round(precip, 2),
                    "weather_index": np.round(weather_index, 4),
                    "weather_regime": regime,
                }
            )
        )

    return pd.concat(frames, ignore_index=True)
