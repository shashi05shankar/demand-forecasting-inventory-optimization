"""Module 8 dashboard data-helper tests."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from dfai.dashboard import data as D

_DATA = "synthetic_data/v0.3"
_HAS = Path(_DATA, "forecasting/predictions.parquet").exists()


def test_app_parses():
    src = Path("src/dfai/dashboard/app.py").read_text(encoding="utf-8")
    ast.parse(src)  # the Streamlit app is syntactically valid


@pytest.mark.skipif(not _HAS, reason="requires generated artifacts")
def test_kpi_summary_keys():
    kpi = D.kpi_summary(_DATA)
    for key in ["revenue_per_year_cr", "forecast_wape", "validation_verdict",
                "inventory_baseline", "inventory_optimized"]:
        assert key in kpi


@pytest.mark.skipif(not _HAS, reason="requires generated artifacts")
def test_series_and_forecast():
    options = D.series_options(_DATA, limit=5)
    assert len(options) > 0
    pid, wid = options[0]
    series = D.forecast_series(_DATA, pid, wid)
    assert {"date", "sold", "forecast"}.issubset(series.columns)
    assert len(series) > 0
