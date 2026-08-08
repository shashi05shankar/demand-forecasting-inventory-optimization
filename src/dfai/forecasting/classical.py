"""Classical time-series benchmark on the aggregate demand series (Document 2 §21 extension).

Complements the per-SKU global-model ladder in :mod:`dfai.forecasting.run` with a
single-series analysis — seasonal decomposition, ADF stationarity, ACF/PACF-informed
ARIMA/SARIMA order selection, Holt-Winters, and Prophet (if available). This is the kind
of benchmark a classical single-series forecast reports, computed on the aggregated daily
total for direct MAPE comparability. It is a secondary diagnostic; the per-SKU ladder in
``run.py`` is what feeds the production inventory pipeline.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from dfai.forecasting.metrics import metrics
from dfai.validation.validate import load_tables

_DEFAULT_SPLIT = "2025-07-01"


def _aggregate_series(tables: dict) -> pd.Series:
    """Sum observed `sold` across all product x warehouse series per day (dense grid)."""
    inv = tables["fact_inventory_snapshot"]
    s = inv.groupby("date")["sold"].sum().sort_index()
    s.index = pd.DatetimeIndex(s.index)
    return s.asfreq("D").fillna(0.0)


def _adf_report(series: pd.Series) -> dict:
    from statsmodels.tsa.stattools import adfuller

    def _run(x):
        stat, pval = adfuller(x, autolag="AIC")[:2]
        return {"stat": round(float(stat), 4), "p_value": round(float(pval), 4),
                "stationary": bool(pval < 0.05)}

    raw = _run(series.to_numpy())
    if raw["stationary"]:
        return {"raw": raw, "differenced": None, "chosen_d": 0}
    diffed = series.diff().dropna()
    return {"raw": raw, "differenced": _run(diffed.to_numpy()), "chosen_d": 1}


def _acf_significant_lags(series: pd.Series, max_lag: int = 21) -> list[int]:
    from statsmodels.tsa.stattools import acf

    n = len(series)
    max_lag = min(max_lag, n // 3) if n > 9 else max(1, n - 1)
    vals = acf(series, nlags=max_lag, fft=True)
    band = 1.96 / np.sqrt(n)
    return [lag for lag in range(1, len(vals)) if abs(vals[lag]) > band]


def _decomposition_summary(series: pd.Series, period: int = 7) -> dict | None:
    from statsmodels.tsa.seasonal import seasonal_decompose

    if len(series) < 2 * period:
        return None
    r = seasonal_decompose(series, period=period, model="additive", extrapolate_trend="freq")
    return {
        "period": period,
        "trend_mean": round(float(np.nanmean(r.trend)), 3),
        "seasonal_amplitude": round(float(np.nanmax(r.seasonal) - np.nanmin(r.seasonal)), 3),
        "residual_std": round(float(np.nanstd(r.resid)), 3),
    }


def _holt_winters(train: pd.Series, test_len: int) -> np.ndarray:
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    fit = ExponentialSmoothing(train, trend="add", seasonal="add", seasonal_periods=7,
                               initialization_method="estimated").fit()
    return np.clip(fit.forecast(test_len).to_numpy(), 0, None)


def _best_arima_order(train: pd.Series, d: int) -> tuple[int, int, int]:
    from contextlib import suppress

    from statsmodels.tsa.arima.model import ARIMA

    best_aic, best_order = np.inf, (1, d, 0)
    for p in (0, 1, 2):
        for q in (0, 1, 2):
            if p == 0 and q == 0:
                continue
            with suppress(Exception):  # skip non-converging orders
                aic = ARIMA(train, order=(p, d, q)).fit().aic
                if aic < best_aic:
                    best_aic, best_order = aic, (p, d, q)
    return best_order


def _arima(train: pd.Series, test_len: int, d: int):
    from statsmodels.tsa.arima.model import ARIMA

    order = _best_arima_order(train, d)
    fit = ARIMA(train, order=order).fit()
    return order, np.clip(fit.forecast(test_len).to_numpy(), 0, None)


def _sarima(train: pd.Series, test_len: int, d: int):
    from statsmodels.tsa.statespace.sarimax import SARIMAX

    order, seasonal_order = (1, d, 1), (1, 1, 1, 7)
    fit = SARIMAX(train, order=order, seasonal_order=seasonal_order,
                  enforce_stationarity=False, enforce_invertibility=False).fit(disp=False)
    return {"order": list(order), "seasonal_order": list(seasonal_order)}, \
        np.clip(fit.forecast(test_len).to_numpy(), 0, None)


def _prophet(train: pd.Series, test_index: pd.DatetimeIndex) -> dict:
    try:
        from prophet import Prophet
    except Exception as exc:  # ImportError or a broken build on this Python version
        return {"available": False, "reason": f"prophet import failed ({type(exc).__name__})"}
    try:
        model = Prophet(weekly_seasonality=True, yearly_seasonality=False, daily_seasonality=False)
        model.fit(pd.DataFrame({"ds": train.index, "y": train.to_numpy()}))
        yhat = model.predict(pd.DataFrame({"ds": test_index}))["yhat"].to_numpy()
        return {"available": True, "pred": np.clip(yhat, 0, None)}
    except Exception as exc:
        return {"available": False, "reason": f"prophet fit failed ({type(exc).__name__})"}


def run_classical(tables: dict, split_date: str = _DEFAULT_SPLIT) -> dict:
    series = _aggregate_series(tables)
    split = pd.Timestamp(split_date)
    train, test = series[series.index < split], series[series.index >= split]
    if len(test) == 0:  # split beyond series end -> reserve the last 20%
        cut = max(1, int(len(series) * 0.8))
        train, test = series.iloc[:cut], series.iloc[cut:]
    y_test = test.to_numpy()

    adf = _adf_report(train)
    d = adf["chosen_d"]
    models: dict[str, dict] = {}

    models["holt_winters"] = metrics(y_test, _holt_winters(train, len(test)))
    a_order, a_pred = _arima(train, len(test), d)
    models["arima"] = {**metrics(y_test, a_pred), "order": list(a_order)}
    s_meta, s_pred = _sarima(train, len(test), d)
    models["sarima"] = {**metrics(y_test, s_pred), **s_meta}

    prophet = _prophet(train, test.index)
    models["prophet"] = ({**metrics(y_test, prophet["pred"])} if prophet.get("available")
                         else {"available": False, "reason": prophet["reason"]})

    scored = {k: v for k, v in models.items() if isinstance(v.get("mape"), (int, float))}
    best = min(scored, key=lambda k: scored[k]["mape"]) if scored else None

    return {
        "series_length": len(series), "train_len": len(train), "test_len": len(test),
        "adf": adf, "acf_significant_lags": _acf_significant_lags(train),
        "decomposition_summary": _decomposition_summary(train), "models": models,
        "best_model_by_mape": best,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Classical time-series benchmark (aggregate series)")
    parser.add_argument("--data", default="synthetic_data/v0.3")
    parser.add_argument("--split", default=_DEFAULT_SPLIT)
    args = parser.parse_args(argv)

    report = run_classical(load_tables(args.data), args.split)
    out = Path(args.data) / "forecasting"
    out.mkdir(parents=True, exist_ok=True)
    (out / "classical_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("ADF:", report["adf"]["raw"], "chosen_d:", report["adf"]["chosen_d"])
    print(json.dumps(report["models"], indent=2))
    print("best model by MAPE:", report["best_model_by_mape"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
