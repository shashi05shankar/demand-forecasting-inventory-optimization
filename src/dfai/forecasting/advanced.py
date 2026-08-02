"""Advanced forecasting: Optuna-tuned LightGBM + SHAP + MLflow (Phase D/G).

Runs the disciplined sequence: baseline exists -> tune on a validation split (Optuna)
-> train the tuned model -> evaluate on the hold-out -> explain (SHAP) -> track (MLflow).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from dfai.features.build import CATEGORICAL, FEATURE_COLUMNS, build_features
from dfai.forecasting.explain import shap_importance
from dfai.forecasting.metrics import metrics
from dfai.forecasting.tune import tune_lightgbm
from dfai.validation.validate import load_tables


def run_advanced(tables, split_date="2025-07-01", n_trials=20, val_days=60,
                 track=False, seed=42) -> dict:
    from lightgbm import LGBMRegressor

    df = build_features(tables)
    split = pd.Timestamp(split_date)
    val_start = split - pd.Timedelta(days=val_days)

    train = df[df["date"] < split]
    tr = train[train["date"] < val_start]
    val = train[train["date"] >= val_start]
    test = df[df["date"] >= split].copy()

    # Tune on a subsample (keeps Optuna trials fast); final model trains on full train.
    tr_s = tr.sample(min(len(tr), 250_000), random_state=seed)
    val_s = val.sample(min(len(val), 100_000), random_state=seed)
    best_params, best_val_wape = tune_lightgbm(
        tr_s[FEATURE_COLUMNS], tr_s["sold"], val_s[FEATURE_COLUMNS], val_s["sold"],
        n_trials=n_trials, seed=seed)

    model = LGBMRegressor(objective="tweedie", n_jobs=-1, verbose=-1, **best_params)
    model.fit(train[FEATURE_COLUMNS], train["sold"], categorical_feature=CATEGORICAL)
    pred = np.clip(model.predict(test[FEATURE_COLUMNS]), 0, None)

    y = test["sold"].to_numpy()
    tuned = metrics(y, pred)
    seasonal_naive = metrics(y, test["lag_7"].fillna(0).clip(lower=0).to_numpy())
    sample = test[FEATURE_COLUMNS].sample(min(3000, len(test)), random_state=seed)
    importance = shap_importance(model, sample)

    report = {
        "split_date": split_date, "n_trials": n_trials,
        "best_params": best_params, "best_val_wape": best_val_wape,
        "tuned_lightgbm": tuned, "seasonal_naive": seasonal_naive,
        "wape_improvement_pct": round((seasonal_naive["wape"] - tuned["wape"])
                                      / seasonal_naive["wape"] * 100, 1),
        "shap_importance": importance,
    }
    if track:
        from dfai.mlops.track import log_forecast_run
        report["mlflow_run_id"] = log_forecast_run(
            best_params, {"test_wape": tuned["wape"], "test_rmse": tuned["rmse"],
                          "val_wape": best_val_wape}, importance,
            tags={"split_date": split_date})
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Advanced forecasting (tune + SHAP + MLflow)")
    parser.add_argument("--data", default="synthetic_data/v0.3")
    parser.add_argument("--split", default="2025-07-01")
    parser.add_argument("--trials", type=int, default=20)
    parser.add_argument("--track", action="store_true")
    args = parser.parse_args(argv)

    report = run_advanced(load_tables(args.data), args.split, args.trials, track=args.track)
    out = Path(args.data) / "forecasting"
    out.mkdir(parents=True, exist_ok=True)
    (out / "advanced_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("best params:", report["best_params"])
    print("tuned WAPE:", report["tuned_lightgbm"]["wape"],
          "| improvement vs seasonal-naive:", report["wape_improvement_pct"], "%")
    print("top SHAP features:", list(report["shap_importance"])[:8])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
