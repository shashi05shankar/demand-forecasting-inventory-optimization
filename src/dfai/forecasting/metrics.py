"""Forecast accuracy metrics (Document 2 §12.1).

WAPE is the primary metric (robust to the intermittent zeros that break MAPE);
MAPE is reported on positive actuals only; bias is the relative mean error.
"""

from __future__ import annotations

import numpy as np


def metrics(y: np.ndarray, yhat: np.ndarray) -> dict:
    y = np.asarray(y, dtype=float)
    yhat = np.asarray(yhat, dtype=float)
    err = yhat - y
    abs_err = np.abs(err)
    sy = y.sum()
    pos = y > 0
    return {
        "wape": round(float(abs_err.sum() / sy), 4) if sy > 0 else None,
        "mape": round(float(np.mean(abs_err[pos] / y[pos]) * 100), 2) if pos.any() else None,
        "rmse": round(float(np.sqrt(np.mean(err ** 2))), 3),
        "mae": round(float(abs_err.mean()), 3),
        "bias": round(float(err.mean() / y.mean()), 4) if y.mean() != 0 else None,
        "n": len(y),
    }
