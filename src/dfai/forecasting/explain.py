"""Model explainability with SHAP (Document 2 §5, FR-5.6).

Global feature importance from mean absolute SHAP values on a sample of the test set —
makes the LightGBM forecast auditable (which drivers move demand).
"""

from __future__ import annotations

import numpy as np


def shap_importance(model, x_sample, top_k: int = 15) -> dict:
    import shap

    explainer = shap.TreeExplainer(model)
    values = explainer.shap_values(x_sample)
    mean_abs = np.abs(values).mean(axis=0)
    ranked = sorted(zip(x_sample.columns, mean_abs), key=lambda kv: -kv[1])
    return {str(k): round(float(v), 4) for k, v in ranked[:top_k]}
