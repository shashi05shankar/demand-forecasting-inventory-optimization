"""Recommendation engine (Document 2 §7 / Module 7).

For each series: current inventory position (latest snapshot) vs. the forecast-driven
reorder point. Emits an action (Order / Hold / Reduce) with quantity and a rupee-impact
priority (revenue at risk over the lead time for orders; annual holding saved for
reductions), so the output is a ranked action list.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from dfai.config import load_config
from dfai.validation.validate import load_tables

_Z = 1.881  # 97% service target (consistent with inventory optimization)


def generate_recommendations(tables, predictions, cfg) -> pd.DataFrame:
    prod = tables["dim_product"].set_index("product_id")
    wh = tables["dim_warehouse"].set_index("warehouse_id")
    sup = tables["dim_supplier"].set_index("supplier_id")

    inv = tables["fact_inventory_snapshot"]
    last = inv.loc[inv.groupby(["product_id", "warehouse_id"])["date"].idxmax(),
                   ["product_id", "warehouse_id", "closing_stock", "in_transit"]]
    position = {(r.product_id, r.warehouse_id): r.closing_stock + r.in_transit
                for r in last.itertuples(index=False)}

    fc_mean_by_series = predictions.groupby(["product_id", "warehouse_id"])["forecast"].mean()
    err = (predictions.assign(e=predictions["latent_demand"] - predictions["forecast"])
           .groupby(["product_id", "warehouse_id"])["e"].std())

    rows = []
    for (pid, wid), fc_mean in fc_mean_by_series.items():
        cost = float(prod.at[pid, "unit_cost"])
        price = float(prod.at[pid, "selling_price"])
        moq = int(prod.at[pid, "moq"])
        max_order = int(prod.at[pid, "max_order_qty"])
        hrate = float(wh.at[wid, "holding_cost_rate_annual"])
        lead = max(1, int(round(float(sup.at[int(prod.at[pid, "supplier_id_primary"]), "avg_lead_time_days"]))))
        sd_e = err.get((pid, wid), 0.0)
        sd_e = 0.0 if (sd_e is None or np.isnan(sd_e)) else sd_e
        margin = max(0.0, price - cost)

        ss = _Z * sd_e * math.sqrt(lead)
        rop = fc_mean * lead + ss
        h_unit = cost * hrate
        q = int(min(max(math.sqrt(2 * cfg.finance.ordering_cost_per_po * fc_mean * 365 / h_unit)
                        if fc_mean > 0 and h_unit > 0 else moq, moq), max_order))
        pos = float(position.get((pid, wid), 0.0))

        if pos <= rop:
            action, qty = "Order", q
            impact = fc_mean * lead * margin  # revenue at risk over the lead time
        elif pos > rop + 2 * q:
            action, qty = "Reduce", int(pos - (rop + q))
            impact = max(0, pos - (rop + q)) * h_unit  # annual holding cost tied up
        else:
            action, qty, impact = "Hold", 0, 0.0

        rows.append({
            "product_id": int(pid), "warehouse_id": int(wid), "sku": prod.at[pid, "sku"],
            "abc_class": prod.at[pid, "abc_class"], "xyz_class": prod.at[pid, "xyz_class"],
            "action": action, "recommended_qty": int(qty),
            "current_position": round(pos, 1), "reorder_point": round(rop, 1),
            "forecast_daily": round(float(fc_mean), 2), "rupee_impact": round(float(impact), 2),
        })
    return pd.DataFrame(rows).sort_values("rupee_impact", ascending=False).reset_index(drop=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DemandForecastingAI recommendation engine")
    parser.add_argument("--data", default="synthetic_data/v0.3")
    args = parser.parse_args(argv)
    cfg = load_config("configs/base.yaml")
    tables = load_tables(args.data)
    predictions = pd.read_parquet(Path(args.data) / "forecasting" / "predictions.parquet")
    recs = generate_recommendations(tables, predictions, cfg)

    out = Path(args.data) / "recommend"
    out.mkdir(parents=True, exist_ok=True)
    recs.to_parquet(out / "recommendations.parquet", index=False)
    summary = {"total": len(recs), "by_action": recs["action"].value_counts().to_dict(),
               "top_10": recs.head(10).to_dict(orient="records")}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    print(f"actions: {summary['by_action']}")
    print(recs.head(8).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
