"""Reference geography for supplier origins (Document 2 §6, §12).

Import suppliers are placed at a representative port/hub in their country; domestic
suppliers are spread across Indian cities. Used by the transport stage (G10) to
compute great-circle distances to destination warehouses.
"""

from __future__ import annotations

IMPORT_COUNTRY_COORDS: dict[str, tuple[float, float]] = {
    "China": (31.23, 121.47),      # Shanghai
    "Vietnam": (10.82, 106.63),    # Ho Chi Minh City
    "Thailand": (13.75, 100.50),   # Bangkok
    "UAE": (25.20, 55.27),         # Dubai
    "Germany": (53.55, 9.99),      # Hamburg
    "USA": (40.71, -74.01),        # New York
    "Indonesia": (-6.21, 106.85),  # Jakarta
}

DOMESTIC_SUPPLIER_CITIES: list[tuple[float, float]] = [
    (28.70, 77.10),   # Delhi
    (19.08, 72.88),   # Mumbai
    (22.57, 88.36),   # Kolkata
    (13.08, 80.27),   # Chennai
    (23.02, 72.57),   # Ahmedabad
    (21.17, 72.83),   # Surat
    (26.45, 80.33),   # Kanpur
    (22.72, 75.86),   # Indore
    (11.02, 76.97),   # Coimbatore
    (30.90, 75.86),   # Ludhiana
]
