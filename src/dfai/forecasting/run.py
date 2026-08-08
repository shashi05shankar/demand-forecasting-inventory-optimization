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


_SEED = 42
_TREE_SAMPLE_ROWS = 400_000  # Random Forest / CatBoost train subsample (evaluated on full test)


def _lightgbm(x_train, y_train, x_test):
    from lightgbm import LGBMRegressor

    model = LGBMRegressor(
        objective="tweedie", tweedie_variance_power=1.2,
        n_estimators=250, learning_rate=0.05, num_leaves=63,
        min_child_samples=100, subsample=0.8, colsample_bytree=0.8,
        n_jobs=-1, verbose=-1,
    )
    model.fit(x_train, y_train, categorical_feature=CATEGORICAL)
    return np.clip(model.predict(x_test), 0, None)


def _linear_regression(x_train, y_train, x_test):
    # sklearn has no native categoricals, so one-hot the integer-coded CATEGORICAL columns.
    from sklearn.compose import ColumnTransformer
    from sklearn.linear_model import LinearRegression
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder

    numeric = [c for c in FEATURE_COLUMNS if c not in CATEGORICAL]
    pre = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=True), CATEGORICAL),
        ("num", "passthrough", numeric),
    ])
    pipe = Pipeline([("pre", pre), ("lr", LinearRegression())])
    # sklearn has no native NaN support; early-row lag/rolling NaNs -> 0 (as the naive baselines do).
    pipe.fit(x_train.fillna(0.0), y_train)
    return np.clip(pipe.predict(x_test.fillna(0.0)), 0, None)


def _random_forest(x_train, y_train, x_test, sample_rows=_TREE_SAMPLE_ROWS):
    from sklearn.ensemble import RandomForestRegressor

    tr = x_train.assign(_y=y_train)
    if len(tr) > sample_rows:
        tr = tr.sample(sample_rows, random_state=_SEED)
    model = RandomForestRegressor(
        n_estimators=200, max_depth=14, min_samples_leaf=20, n_jobs=-1, random_state=_SEED)
    model.fit(tr[FEATURE_COLUMNS].fillna(0.0), tr["_y"])  # sklearn rejects NaN -> fill 0
    return np.clip(model.predict(x_test.fillna(0.0)), 0, None), len(tr)


def _xgboost(x_train, y_train, x_test, sample_rows=None):
    from xgboost import XGBRegressor

    tr = x_train.assign(_y=y_train)
    if sample_rows and len(tr) > sample_rows:
        tr = tr.sample(sample_rows, random_state=_SEED)
    model = XGBRegressor(
        objective="reg:tweedie", tweedie_variance_power=1.2, tree_method="hist",
        n_estimators=300, max_depth=8, learning_rate=0.05, subsample=0.8,
        colsample_bytree=0.8, min_child_weight=5, n_jobs=-1, random_state=_SEED)
    model.fit(tr[FEATURE_COLUMNS], tr["_y"])
    return np.clip(model.predict(x_test), 0, None), len(tr)


def _catboost(x_train, y_train, x_test, sample_rows=_TREE_SAMPLE_ROWS):
    from catboost import CatBoostRegressor

    tr = x_train.assign(_y=y_train)
    if len(tr) > sample_rows:
        tr = tr.sample(sample_rows, random_state=_SEED)
    cat_idx = [FEATURE_COLUMNS.index(c) for c in CATEGORICAL]  # CatBoost wants column indices
    model = CatBoostRegressor(
        iterations=400, depth=8, learning_rate=0.08,
        loss_function="Tweedie:variance_power=1.2", cat_features=cat_idx,
        random_seed=_SEED, verbose=False)
    model.fit(tr[FEATURE_COLUMNS], tr["_y"])
    return np.clip(model.predict(x_test), 0, None), len(tr)


def run_forecast(tables: dict, split_date: str = _DEFAULT_SPLIT) -> dict:
    df = build_features(tables)
    split = pd.Timestamp(split_date)
    train = df[df["date"] < split]
    test = df[df["date"] >= split].copy()

    x_train, y_train = train[FEATURE_COLUMNS], train["sold"]
    x_test = test[FEATURE_COLUMNS]
    y = test["sold"].to_numpy()

    # Ladder (Document 2 §21): baselines -> feature-based models -> gradient boosters.
    subsampling = {}
    pred_lgbm = _lightgbm(x_train, y_train, x_test)  # production model (feeds inventory/recommend)
    pred_rf, rf_n = _random_forest(x_train, y_train, x_test)
    subsampling["random_forest"] = {"trained_on_sample_rows": rf_n, "full_train_rows": len(x_train)}
    pred_xgb, xgb_n = _xgboost(x_train, y_train, x_test)
    subsampling["xgboost"] = {"trained_on_sample_rows": xgb_n, "full_train_rows": len(x_train)}
    pred_cat, cat_n = _catboost(x_train, y_train, x_test)
    subsampling["catboost"] = {"trained_on_sample_rows": cat_n, "full_train_rows": len(x_train)}

    preds = {
        "naive": test["lag_1"].fillna(0).clip(lower=0).to_numpy(),
        "seasonal_naive": test["lag_7"].fillna(0).clip(lower=0).to_numpy(),
        "moving_avg": test["roll_mean_28"].fillna(0).clip(lower=0).to_numpy(),
        "linear_regression": _linear_regression(x_train, y_train, x_test),
        "random_forest": pred_rf,
        "xgboost": pred_xgb,
        "catboost": pred_cat,
        "lightgbm": pred_lgbm,
    }
    overall = {name: metrics(y, p) for name, p in preds.items()}

    # Per ABC segment (WAPE) for each model.
    per_abc = {}
    for cls, idx in test.groupby("abc_class").groups.items():
        rows = test.index.get_indexer(idx)
        per_abc[cls] = {name: metrics(y[rows], p[rows])["wape"] for name, p in preds.items()}

    # Improvement vs seasonal-naive, per model; top-level keys stay LightGBM (back-compat).
    base_wape, base_rmse = overall["seasonal_naive"]["wape"], overall["seasonal_naive"]["rmse"]
    per_model = {
        name: {
            "wape_vs_seasonal_naive_pct": round((base_wape - overall[name]["wape"]) / base_wape * 100, 1),
            "rmse_vs_seasonal_naive_pct": round((base_rmse - overall[name]["rmse"]) / base_rmse * 100, 1),
        }
        for name in preds if name not in ("naive", "seasonal_naive")
    }
    improvement = {**per_model["lightgbm"], "per_model": per_model}

    # Censoring gap: LightGBM WAPE against latent demand (the true target).
    latent_wape = metrics(test["latent_demand"].to_numpy(), pred_lgbm)["wape"]

    predictions = test[["date", "product_id", "warehouse_id", "sold", "latent_demand"]].copy()
    predictions["forecast"] = pred_lgbm  # unchanged: production forecast stays LightGBM

    return {
        "report": {
            "split_date": split_date, "train_rows": len(train), "test_rows": len(test),
            "overall": overall, "per_abc_wape": per_abc,
            "improvement_over_seasonal_naive": improvement,
            "lightgbm_wape_vs_latent": latent_wape,
            "subsampling": subsampling,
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
