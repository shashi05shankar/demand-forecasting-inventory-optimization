"""Forecasting benchmark runner (Document 2 §21).

Temporal split (train on history, test on the final window), fit the baseline ladder
plus a LightGBM global model, evaluate per ABC/XYZ segment, and report improvement
over seasonal-naive. Saves test predictions for the inventory-optimization stage (v0.8).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from dfai.features.build import CATEGORICAL, FEATURE_COLUMNS, build_features
from dfai.forecasting.metrics import metrics
from dfai.validation.validate import load_tables

_DEFAULT_SPLIT = "2025-07-01"


def _lightgbm(x_train, y_train, x_test):
    from lightgbm import LGBMRegressor

    model = LGBMRegressor(
        objective="tweedie", tweedie_variance_power=1.2,
        n_estimators=250, learning_rate=0.05, num_leaves=63,
        min_child_samples=100, subsample=0.8, colsample_bytree=0.8,
        n_jobs=-1, verbose=-1,
    )
    model.fit(x_train, y_train, categorical_feature=CATEGORICAL)
    return model, np.clip(model.predict(x_test), 0, None)


def run_forecast(tables: dict, split_date: str = _DEFAULT_SPLIT) -> dict:
    df = build_features(tables)
    split = pd.Timestamp(split_date)
    train = df[df["date"] < split]
    test = df[df["date"] >= split].copy()

    x_train, y_train = train[FEATURE_COLUMNS], train["sold"]
    model, pred_lgbm = _lightgbm(x_train, y_train, test[FEATURE_COLUMNS])
    y = test["sold"].to_numpy()

    preds = {
        "naive": test["lag_1"].fillna(0).clip(lower=0).to_numpy(),
        "seasonal_naive": test["lag_7"].fillna(0).clip(lower=0).to_numpy(),
        "moving_avg": test["roll_mean_28"].fillna(0).clip(lower=0).to_numpy(),
        "lightgbm": pred_lgbm,
    }
    overall = {name: metrics(y, p) for name, p in preds.items()}

    # Per ABC segment (WAPE) for each model.
    per_abc = {}
    for cls, idx in test.groupby("abc_class").groups.items():
        rows = test.index.get_indexer(idx)
        per_abc[cls] = {name: metrics(y[rows], p[rows])["wape"] for name, p in preds.items()}

    base_wape = overall["seasonal_naive"]["wape"]
    lgbm_wape = overall["lightgbm"]["wape"]
    base_rmse = overall["seasonal_naive"]["rmse"]
    lgbm_rmse = overall["lightgbm"]["rmse"]
    improvement = {
        "wape_vs_seasonal_naive_pct": round((base_wape - lgbm_wape) / base_wape * 100, 1),
        "rmse_vs_seasonal_naive_pct": round((base_rmse - lgbm_rmse) / base_rmse * 100, 1),
    }
    # Censoring gap: LightGBM WAPE against latent demand (the true target).
    latent_wape = metrics(test["latent_demand"].to_numpy(), pred_lgbm)["wape"]

    predictions = test[["date", "product_id", "warehouse_id", "sold", "latent_demand"]].copy()
    predictions["forecast"] = pred_lgbm

    return {
        "report": {
            "split_date": split_date, "train_rows": len(train), "test_rows": len(test),
            "overall": overall, "per_abc_wape": per_abc,
            "improvement_over_seasonal_naive": improvement,
            "lightgbm_wape_vs_latent": latent_wape,
        },
        "predictions": predictions,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DemandForecastingAI forecasting benchmark")
    parser.add_argument("--data", default="synthetic_data/v0.3")
    parser.add_argument("--split", default=_DEFAULT_SPLIT)
    args = parser.parse_args(argv)

    out = run_forecast(load_tables(args.data), args.split)
    d = Path(args.data) / "forecasting"
    d.mkdir(parents=True, exist_ok=True)
    (d / "report.json").write_text(json.dumps(out["report"], indent=2), encoding="utf-8")
    out["predictions"].to_parquet(d / "predictions.parquet", index=False)
    print(json.dumps(out["report"]["overall"], indent=2))
    print("improvement vs seasonal-naive:", out["report"]["improvement_over_seasonal_naive"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
