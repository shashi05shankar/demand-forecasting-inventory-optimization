"""MLflow experiment tracking (Document 2 §26).

Logs a forecasting run's params, metrics, SHAP importances, and reproducibility tags
(config version, seed, git commit) to a local MLflow store, so every quoted result is
traceable to its inputs.
"""

from __future__ import annotations

from dfai.generator.manifest import _git_commit


def log_forecast_run(params: dict, metrics: dict, importance: dict,
                     tags: dict | None = None,
                     tracking_uri: str = "sqlite:///mlflow.db") -> str:
    import mlflow

    # MLflow 3.x deprecated the file store; use a local sqlite backend.
    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment("dfai-forecasting")
    with mlflow.start_run() as run:
        mlflow.log_params({k: v for k, v in params.items() if not isinstance(v, (list, dict))})
        for k, v in metrics.items():
            if isinstance(v, (int, float)):
                mlflow.log_metric(k, float(v))
        for k, v in importance.items():
            mlflow.log_metric(f"shap__{k}", float(v))
        mlflow.set_tags({"git_commit": _git_commit() or "unknown", **(tags or {})})
        return run.info.run_id
