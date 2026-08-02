"""Reference holiday/festival calendar for FY2023-2025 (Document 2 §9).

Fixed reference data (dates are real-world facts, not tunable knobs), so it lives
in code. Each event carries a peak demand-multiplier hint and pre/post ramp windows
consumed by the holiday engine (G4). Variable (lunar) festivals list explicit dates
per year; fixed national holidays give (month, day).

Event fields:
    name        display name
    cls         one of National | MajorFestival | RegionalFestival
    regions     "all" or a list of region names it applies to
    peak        peak demand multiplier hint on the event day (before regional weight)
    pre_days    ramp-up window length before the event (stock-up)
    post_days   decay window length after the event
    is_public   whether the day is a public holiday (sets is_holiday)
    fixed       (month, day) for fixed-date events, else None
    by_year     {year: "YYYY-MM-DD"} for variable-date events, else None
    weights     optional {region: factor} scaling the peak by region
"""

from __future__ import annotations

HOLIDAY_EVENTS: list[dict] = [
    # ---- National public holidays (fixed date, all regions) ----
    {"name": "Republic Day", "cls": "National", "regions": "all", "peak": 1.15,
     "pre_days": 1, "post_days": 0, "is_public": True, "fixed": (1, 26), "by_year": None},
    {"name": "Independence Day", "cls": "National", "regions": "all", "peak": 1.15,
     "pre_days": 1, "post_days": 0, "is_public": True, "fixed": (8, 15), "by_year": None},
    {"name": "Gandhi Jayanti", "cls": "National", "regions": "all", "peak": 1.10,
     "pre_days": 1, "post_days": 0, "is_public": True, "fixed": (10, 2), "by_year": None},

    # ---- Major festivals (national reach, regional weighting) ----
    {"name": "Diwali", "cls": "MajorFestival", "regions": "all", "peak": 2.5,
     "pre_days": 10, "post_days": 3, "is_public": True, "fixed": None,
     "by_year": {2023: "2023-11-12", 2024: "2024-11-01", 2025: "2025-10-21"},
     "weights": {"North": 1.10, "West": 1.10, "East": 1.05, "Central": 1.0, "South": 0.85}},
    {"name": "Holi", "cls": "MajorFestival", "regions": "all", "peak": 1.8,
     "pre_days": 5, "post_days": 1, "is_public": True, "fixed": None,
     "by_year": {2023: "2023-03-08", 2024: "2024-03-25", 2025: "2025-03-14"},
     "weights": {"North": 1.15, "Central": 1.05, "West": 1.0, "East": 1.0, "South": 0.8}},
    {"name": "Dussehra", "cls": "MajorFestival", "regions": "all", "peak": 1.9,
     "pre_days": 7, "post_days": 1, "is_public": True, "fixed": None,
     "by_year": {2023: "2023-10-24", 2024: "2024-10-12", 2025: "2025-10-02"}},
    {"name": "Eid al-Fitr", "cls": "MajorFestival", "regions": "all", "peak": 1.7,
     "pre_days": 5, "post_days": 1, "is_public": True, "fixed": None,
     "by_year": {2023: "2023-04-22", 2024: "2024-04-11", 2025: "2025-03-31"}},
    {"name": "Christmas", "cls": "MajorFestival", "regions": "all", "peak": 1.6,
     "pre_days": 7, "post_days": 1, "is_public": True, "fixed": (12, 25), "by_year": None,
     "weights": {"South": 1.15, "East": 1.05, "North": 1.0, "West": 1.0, "Central": 1.0}},

    # ---- Regional festivals (single region) ----
    {"name": "Pongal", "cls": "RegionalFestival", "regions": ["South"], "peak": 1.9,
     "pre_days": 4, "post_days": 2, "is_public": True, "fixed": None,
     "by_year": {2023: "2023-01-15", 2024: "2024-01-15", 2025: "2025-01-14"}},
    {"name": "Onam", "cls": "RegionalFestival", "regions": ["South"], "peak": 1.8,
     "pre_days": 7, "post_days": 2, "is_public": True, "fixed": None,
     "by_year": {2023: "2023-08-29", 2024: "2024-09-15", 2025: "2025-09-05"}},
    {"name": "Durga Puja", "cls": "RegionalFestival", "regions": ["East"], "peak": 2.2,
     "pre_days": 6, "post_days": 2, "is_public": True, "fixed": None,
     "by_year": {2023: "2023-10-22", 2024: "2024-10-10", 2025: "2025-09-30"}},
    {"name": "Ganesh Chaturthi", "cls": "RegionalFestival", "regions": ["West"], "peak": 2.0,
     "pre_days": 5, "post_days": 3, "is_public": True, "fixed": None,
     "by_year": {2023: "2023-09-19", 2024: "2024-09-07", 2025: "2025-08-27"}},
    {"name": "Baisakhi", "cls": "RegionalFestival", "regions": ["North"], "peak": 1.6,
     "pre_days": 3, "post_days": 1, "is_public": True, "fixed": (4, 13), "by_year": None},
]
