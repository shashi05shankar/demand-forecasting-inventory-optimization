"""Inventory-optimization evaluation (Document 2 §12.2, §19.5).

For each series over the forecast hold-out, builds a **baseline** policy (safety stock
from historical demand variability) and an **optimized** policy (safety stock from the
forecast-error distribution + forecast-driven reorder point), simulates both against
actual demand, and aggregates KPIs. A better forecast shrinks the error distribution,
so the optimized policy holds less safety stock at equal-or-better service — quantified
in rupees.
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

_Z = 1.881  # 97% target cycle service level (Document 1 target), applied to BOTH policies


def _eoq(annual_demand, ordering_cost, holding_per_unit, moq, max_order):
    if annual_demand <= 0 or holding_per_unit <= 0:
        return moq
    q = math.sqrt(2 * ordering_cost * annual_demand / holding_per_unit)
    return int(min(max(q, moq), max_order))


def _simulate(demand, rop, q, lead):
    n = len(demand)
    incoming = [0] * n
    on_hand = float(rop + q)
    on_order = 0.0
    holding_unit_days = 0.0
    lost = 0.0
    served = 0.0
    orders = 0
    for t in range(n):
        r = incoming[t]
        on_hand += r
        on_order -= r
        d = demand[t]
        s = min(d, on_hand)
        on_hand -= s
        served += s
        lost += d - s
        holding_unit_days += on_hand
        if on_hand + on_order <= rop:
            arr = t + lead
            if arr < n:
                incoming[arr] += q
            on_order += q
            orders += 1
    return holding_unit_days, lost, served, orders


def run_inventory(tables, predictions, cfg, split_date):
    split = pd.Timestamp(split_date)
    tr = tables["fact_demand_truth"]
    prod = tables["dim_product"].set_index("product_id")
    wh = tables["dim_warehouse"].set_index("warehouse_id")
    sup = tables["dim_supplier"].set_index("supplier_id")
    A = cfg.finance.ordering_cost_per_po

    hist = tr[tr["date"] < split].groupby(["product_id", "warehouse_id"])["latent_demand"].agg(["mean", "std"])
    hist_mean = hist["mean"].to_dict()
    hist_std = hist["std"].to_dict()

    pred = predictions.sort_values(["product_id", "warehouse_id", "date"])
    err_std = (pred.assign(e=pred["latent_demand"] - pred["forecast"])
               .groupby(["product_id", "warehouse_id"])["e"].std().to_dict())

    agg = {p: {"holding": 0.0, "stockout": 0.0, "ordering": 0.0, "served": 0.0,
               "demand": 0.0, "inv_value": 0.0, "stockout_days": 0, "days": 0}
           for p in ("baseline", "optimized")}

    for (pid, wid), g in pred.groupby(["product_id", "warehouse_id"], sort=False):
        demand = g["latent_demand"].to_numpy(dtype=float)
        forecast = g["forecast"].to_numpy(dtype=float)
        n = len(demand)
        cost = float(prod.at[pid, "unit_cost"])
        price = float(prod.at[pid, "selling_price"])
        moq = int(prod.at[pid, "moq"])
        max_order = int(prod.at[pid, "max_order_qty"])
        hrate = float(wh.at[wid, "holding_cost_rate_annual"])
        lead = max(1, int(round(float(sup.at[int(prod.at[pid, "supplier_id_primary"]), "avg_lead_time_days"]))))
        h_unit = cost * hrate  # annual holding cost per unit
        daily_h = h_unit / 365.0
        margin = max(0.0, price - cost)

        mu_h = hist_mean.get((pid, wid), demand.mean())
        sd_h = hist_std.get((pid, wid), 0.0) or 0.0
        mu_f = float(forecast.mean())
        sd_e = err_std.get((pid, wid), sd_h)
        if sd_e is None or np.isnan(sd_e):
            sd_e = sd_h

        # Same service target for both (fair comparison). The baseline sizes safety stock
        # from historical DEMAND variability; the optimized policy from the (smaller)
        # FORECAST-ERROR variability -> less inventory for the same service level.
        policies = {
            "baseline": (_Z * sd_h * math.sqrt(lead), mu_h),
            "optimized": (_Z * sd_e * math.sqrt(lead), mu_f),
        }
        for name, (ss, mu) in policies.items():
            rop = mu * lead + ss
            q = _eoq(mu * 365, A, h_unit, moq, max_order)
            hud, lost, served, orders = _simulate(demand, rop, q, lead)
            a = agg[name]
            a["holding"] += hud * daily_h
            a["stockout"] += lost * margin
            a["ordering"] += orders * A
            a["served"] += served
            a["demand"] += demand.sum()
            a["inv_value"] += (hud / n) * cost
            a["days"] += n

    def kpis(a):
        total = a["holding"] + a["ordering"] + a["stockout"]
        return {
            "holding_cost_cr": round(a["holding"] / 1e7, 2),
            "ordering_cost_cr": round(a["ordering"] / 1e7, 2),
            "stockout_cost_cr": round(a["stockout"] / 1e7, 2),
            "total_cost_cr": round(total / 1e7, 2),
            "fill_rate": round(a["served"] / max(a["demand"], 1e-9), 4),
            "working_capital_cr": round(a["inv_value"] / 1e7, 2),
        }

    base, opt = kpis(agg["baseline"]), kpis(agg["optimized"])
    deltas = {
        "holding_cost_reduction_pct": round((base["holding_cost_cr"] - opt["holding_cost_cr"])
                                            / max(base["holding_cost_cr"], 1e-9) * 100, 1),
        "total_cost_reduction_pct": round((base["total_cost_cr"] - opt["total_cost_cr"])
                                          / max(base["total_cost_cr"], 1e-9) * 100, 1),
        "fill_rate_delta_pts": round((opt["fill_rate"] - base["fill_rate"]) * 100, 2),
    }
    return {"baseline": base, "optimized": opt, "deltas": deltas, "z_service": _Z}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DemandForecastingAI inventory optimization")
    parser.add_argument("--data", default="synthetic_data/v0.3")
    parser.add_argument("--split", default="2025-07-01")
    args = parser.parse_args(argv)

    cfg = load_config("configs/base.yaml")
    tables = load_tables(args.data)
    predictions = pd.read_parquet(Path(args.data) / "forecasting" / "predictions.parquet")
    report = run_inventory(tables, predictions, cfg, args.split)
    out = Path(args.data) / "inventory"
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
