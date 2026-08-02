"""Hyperparameter tuning with Optuna (Document 2 §5, FR-5.5).

Tunes the LightGBM global model on a temporal validation split, minimizing WAPE.
Tuning happens *after* a baseline exists (the benchmark ladder), per the discipline
rule "no tuning before a baseline".
"""

from __future__ import annotations

from dfai.features.build import CATEGORICAL
from dfai.forecasting.metrics import metrics


def tune_lightgbm(x_tr, y_tr, x_val, y_val, n_trials: int = 20, seed: int = 42):
    import optuna
    from lightgbm import LGBMRegressor

    optuna.logging.set_verbosity(optuna.logging.WARNING)

    def objective(trial):
        params = {
            "objective": "tweedie",
            "tweedie_variance_power": trial.suggest_float("tweedie_variance_power", 1.1, 1.5),
            "n_estimators": trial.suggest_int("n_estimators", 100, 400),
            "learning_rate": trial.suggest_float("learning_rate", 0.02, 0.2, log=True),
            "num_leaves": trial.suggest_int("num_leaves", 31, 127),
            "min_child_samples": trial.suggest_int("min_child_samples", 50, 300),
            "subsample": trial.suggest_float("subsample", 0.6, 1.0),
            "colsample_bytree": trial.suggest_float("colsample_bytree", 0.6, 1.0),
            "n_jobs": -1, "verbose": -1,
        }
        model = LGBMRegressor(**params)
        model.fit(x_tr, y_tr, categorical_feature=CATEGORICAL)
        wape = metrics(y_val, model.predict(x_val).clip(min=0))["wape"]
        return wape if wape is not None else 1e9

    study = optuna.create_study(direction="minimize",
                                sampler=optuna.samplers.TPESampler(seed=seed))
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
    return study.best_params, round(float(study.best_value), 4)
