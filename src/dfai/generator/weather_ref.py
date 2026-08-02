"""Reference regional climate baselines (Document 2 §10).

Per-region annual temperature shape and monsoon behavior. Reference geography, so
in code; the tunable extreme-event knobs live in config (``weather`` namespace).

Fields per region:
    temp_mean            annual mean temperature (C)
    temp_amp             seasonal amplitude (C) — peak minus mean
    temp_peak_doy        day-of-year of the temperature peak (~mid-May)
    monsoon_months       months with active monsoon
    monsoon_rain_prob    P(rain) on a monsoon day
    monsoon_intensity    mean daily precip (mm) when it rains in monsoon
"""

from __future__ import annotations

REGION_CLIMATE: dict[str, dict] = {
    "North": {"temp_mean": 24.0, "temp_amp": 11.0, "temp_peak_doy": 140,
              "monsoon_months": [7, 8, 9], "monsoon_rain_prob": 0.45, "monsoon_intensity": 12.0},
    "South": {"temp_mean": 28.0, "temp_amp": 5.0, "temp_peak_doy": 130,
              "monsoon_months": [6, 7, 8, 9, 10], "monsoon_rain_prob": 0.40, "monsoon_intensity": 10.0},
    "East": {"temp_mean": 27.0, "temp_amp": 8.0, "temp_peak_doy": 135,
             "monsoon_months": [6, 7, 8, 9], "monsoon_rain_prob": 0.55, "monsoon_intensity": 18.0},
    "West": {"temp_mean": 28.0, "temp_amp": 5.0, "temp_peak_doy": 130,
             "monsoon_months": [6, 7, 8, 9], "monsoon_rain_prob": 0.60, "monsoon_intensity": 22.0},
    "Central": {"temp_mean": 27.0, "temp_amp": 10.0, "temp_peak_doy": 140,
                "monsoon_months": [7, 8, 9], "monsoon_rain_prob": 0.45, "monsoon_intensity": 14.0},
}

# Physical bounds (Document 2 §10.1).
TEMP_MIN, TEMP_MAX = 5.0, 48.0
PRECIP_MIN, PRECIP_MAX = 0.0, 300.0
