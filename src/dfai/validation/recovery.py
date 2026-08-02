"""L5 — Defect-recovery scoring (Document 4 §3.5).

Detects each injected defect type on the observable tables, then scores the detections
against the generator's defect log (precision/recall/F1 per type and overall). This is
what turns "we validate data" into "our validator detects injected defects at P/R >= 0.9".
"""

from __future__ import annotations

import pandas as pd

_DEFECT_TYPES = ("missing_value", "price_error", "duplicate", "inventory_mismatch")


def _keys(df: pd.DataFrame, dcol="date", pcol="product_id", wcol="warehouse_id") -> set:
    # Normalize to (int64 ns, int64, int64) tuples so set ops are dtype-robust.
    d = pd.to_datetime(df[dcol]).astype("datetime64[ns]").astype("int64").to_numpy()
    return set(zip(d.tolist(),
                   df[pcol].to_numpy().astype("int64").tolist(),
                   df[wcol].to_numpy().astype("int64").tolist()))


def score_defect_recovery(tables):
    sales, inv, prod = tables["fact_sales"], tables["fact_inventory_snapshot"], tables["dim_product"]
    dl = tables["defect_log"]
    list_price = dict(zip(prod["product_id"], prod["selling_price"]))

    # Detections.
    detected = {}
    detected["missing_value"] = _keys(sales[sales["effective_selling_price"].isna()])
    priced = sales.dropna(subset=["effective_selling_price"])
    lp = priced["product_id"].map(list_price)
    detected["price_error"] = _keys(priced[priced["effective_selling_price"] > lp * 1.01])
    dups = sales[sales.duplicated(subset=["date", "product_id", "warehouse_id"], keep=False)]
    detected["duplicate"] = _keys(dups.drop_duplicates(subset=["date", "product_id", "warehouse_id"]))
    detected["inventory_mismatch"] = _keys(inv[inv["reported_closing_stock"] != inv["closing_stock"]])

    per_type, tp_t, fp_t, fn_t = {}, 0, 0, 0
    for dtype in _DEFECT_TYPES:
        logged = _keys(dl[dl["defect_type"] == dtype], "key_date", "key_product_id", "key_warehouse_id")
        d = detected[dtype]
        tp, fp, fn = len(d & logged), len(d - logged), len(logged - d)
        prec = tp / (tp + fp) if (tp + fp) else 1.0
        rec = tp / (tp + fn) if (tp + fn) else 1.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        per_type[dtype] = {"precision": round(prec, 3), "recall": round(rec, 3),
                           "f1": round(f1, 3), "tp": tp, "fp": fp, "fn": fn}
        tp_t, fp_t, fn_t = tp_t + tp, fp_t + fp, fn_t + fn

    overall_p = tp_t / (tp_t + fp_t) if (tp_t + fp_t) else 1.0
    overall_r = tp_t / (tp_t + fn_t) if (tp_t + fn_t) else 1.0
    return ({"overall": {"precision": round(overall_p, 3), "recall": round(overall_r, 3)},
             "per_type": per_type}, overall_p, overall_r)
