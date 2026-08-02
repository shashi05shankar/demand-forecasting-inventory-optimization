"""FastAPI application (Document 1 Module 9).

Endpoints:
    GET /health                                 liveness
    GET /kpis                                   business KPIs (inventory + forecast)
    GET /recommendations?limit=N&action=Order   ranked action list
    GET /forecast/{product_id}/{warehouse_id}   forecast vs actual for one series

Data location is set by the DFAI_DATA env var (default synthetic_data/v0.3). Artifacts
are loaded lazily and cached.
"""

from __future__ import annotations

import functools
import json
import os
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException, Query

app = FastAPI(title="DemandForecastingAI API", version="0.9.0")


def _data_dir() -> Path:
    return Path(os.environ.get("DFAI_DATA", "synthetic_data/v0.3"))


@functools.lru_cache(maxsize=1)
def _predictions() -> pd.DataFrame:
    return pd.read_parquet(_data_dir() / "forecasting" / "predictions.parquet")


@functools.lru_cache(maxsize=1)
def _recommendations() -> pd.DataFrame:
    return pd.read_parquet(_data_dir() / "recommend" / "recommendations.parquet")


def _read_json(rel: str) -> dict:
    path = _data_dir() / rel
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "data_dir": str(_data_dir())}


@app.get("/kpis")
def kpis() -> dict:
    inv = _read_json("inventory/report.json")
    fc = _read_json("forecasting/report.json")
    return {
        "forecast": {
            "overall_wape": fc.get("overall", {}).get("lightgbm", {}).get("wape"),
            "improvement_over_seasonal_naive": fc.get("improvement_over_seasonal_naive"),
        },
        "inventory": {"baseline": inv.get("baseline"), "optimized": inv.get("optimized"),
                      "deltas": inv.get("deltas")},
    }


@app.get("/recommendations")
def recommendations(limit: int = Query(20, ge=1, le=1000), action: str | None = None) -> list[dict]:
    recs = _recommendations()
    if action:
        recs = recs[recs["action"] == action]
    return recs.head(limit).to_dict(orient="records")


@app.get("/forecast/{product_id}/{warehouse_id}")
def forecast(product_id: int, warehouse_id: int) -> dict:
    p = _predictions()
    s = p[(p["product_id"] == product_id) & (p["warehouse_id"] == warehouse_id)].sort_values("date")
    if s.empty:
        raise HTTPException(status_code=404, detail="series not found in forecast horizon")
    return {
        "product_id": product_id, "warehouse_id": warehouse_id,
        "dates": s["date"].dt.strftime("%Y-%m-%d").tolist(),
        "forecast": s["forecast"].round(2).tolist(),
        "actual_sold": s["sold"].tolist(),
        "latent_demand": s["latent_demand"].tolist(),
    }
