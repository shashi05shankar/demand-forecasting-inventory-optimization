"""Reference geography for the 15 distribution warehouses (Document 2 §5).

Real Indian city coordinates, three per region across the five regions. Index 0
(Nagpur, Central) is designated the national mother DC in the base config. This
is fixed reference data — locations are geography, not a tunable knob — so it lives
in code rather than config; the *number* of warehouses remains config-driven.
"""

from __future__ import annotations

WAREHOUSE_CITIES: list[dict[str, object]] = [
    # Central (index 0 = mother DC)
    {"name": "Nagpur", "region": "Central", "lat": 21.1458, "lon": 79.0882},
    {"name": "Bhopal", "region": "Central", "lat": 23.2599, "lon": 77.4126},
    {"name": "Raipur", "region": "Central", "lat": 21.2514, "lon": 81.6296},
    # North
    {"name": "Delhi", "region": "North", "lat": 28.7041, "lon": 77.1025},
    {"name": "Jaipur", "region": "North", "lat": 26.9124, "lon": 75.7873},
    {"name": "Lucknow", "region": "North", "lat": 26.8467, "lon": 80.9462},
    # South
    {"name": "Bengaluru", "region": "South", "lat": 12.9716, "lon": 77.5946},
    {"name": "Chennai", "region": "South", "lat": 13.0827, "lon": 80.2707},
    {"name": "Hyderabad", "region": "South", "lat": 17.3850, "lon": 78.4867},
    # East
    {"name": "Kolkata", "region": "East", "lat": 22.5726, "lon": 88.3639},
    {"name": "Patna", "region": "East", "lat": 25.5941, "lon": 85.1376},
    {"name": "Bhubaneswar", "region": "East", "lat": 20.2961, "lon": 85.8245},
    # West
    {"name": "Mumbai", "region": "West", "lat": 19.0760, "lon": 72.8777},
    {"name": "Pune", "region": "West", "lat": 18.5204, "lon": 73.8567},
    {"name": "Ahmedabad", "region": "West", "lat": 23.0225, "lon": 72.5714},
]
