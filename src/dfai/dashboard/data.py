"""Pure data-access helpers for the dashboard (testable without Streamlit)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def _read_json(data_dir: str | Path, rel: str) -> dict:
    path = Path(data_dir) / rel
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def kpi_summary(data_dir: str | Path) -> dict:
    fc = _read_json(data_dir, "forecasting/report.json")
    inv = _read_json(data_dir, "inventory/report.json")
    manifest = _read_json(data_dir, "manifest.json")
    validation = _read_json(data_dir, "validation/report.json")
    return {
        "revenue_per_year_cr": manifest.get("revenue_reconciliation", {}).get("revenue_per_year_cr"),
        "forecast_wape": fc.get("overall", {}).get("lightgbm", {}).get("wape"),
        "forecast_improvement_pct": fc.get("improvement_over_seasonal_naive", {}).get("wape_vs_seasonal_naive_pct"),
        "holding_cost_reduction_pct": inv.get("deltas", {}).get("holding_cost_reduction_pct"),
        "working_capital_optimized_cr": inv.get("optimized", {}).get("working_capital_cr"),
        "fill_rate_optimized": inv.get("optimized", {}).get("fill_rate"),
        "validation_verdict": validation.get("verdict"),
        "abc_distribution": manifest.get("abc_distribution"),
        "xyz_distribution": manifest.get("xyz_distribution"),
        "inventory_baseline": inv.get("baseline"),
        "inventory_optimized": inv.get("optimized"),
    }


def recommendations(data_dir: str | Path, limit: int = 20, action: str | None = None) -> pd.DataFrame:
    path = Path(data_dir) / "recommend" / "recommendations.parquet"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    if action:
        df = df[df["action"] == action]
    return df.head(limit)


def _predictions(data_dir: str | Path) -> pd.DataFrame:
    path = Path(data_dir) / "forecasting" / "predictions.parquet"
    return pd.read_parquet(path) if path.exists() else pd.DataFrame()


def series_options(data_dir: str | Path, limit: int = 200) -> list[tuple[int, int]]:
    p = _predictions(data_dir)
    if p.empty:
        return []
    pairs = p[["product_id", "warehouse_id"]].drop_duplicates().head(limit)
    return list(map(tuple, pairs.to_numpy().tolist()))


def forecast_series(data_dir: str | Path, product_id: int, warehouse_id: int) -> pd.DataFrame:
    p = _predictions(data_dir)
    if p.empty:
        return p
    s = p[(p["product_id"] == product_id) & (p["warehouse_id"] == warehouse_id)]
    return s.sort_values("date")[["date", "sold", "forecast", "latent_demand"]]
