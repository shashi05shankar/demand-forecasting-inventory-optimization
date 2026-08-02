"""Generator entry point — full Module 1 pipeline (Document 3 §5).

G0 config -> G1 seeds -> G2 master data -> G3 calendar -> G4 holiday -> G5 weather
-> G6 promotions -> G7 events -> G8 demand+fulfillment simulator -> G9 procurement
-> G10 transport -> G11 returns -> G12 ABC/XYZ classification -> G14 invariant gate
(on canonical data) -> G13 defect injection -> G15 manifest -> write.

Dimension tables under ``<out>/dim``, facts under ``<out>/fact`` (ground truth isolated
under ``<out>/fact/_truth``), logs under ``<out>/logs``, and ``<out>/manifest.json``.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from dfai.config import load_config
from dfai.generator.calendar_engine import generate_calendar
from dfai.generator.classification import classify_products
from dfai.generator.defects import inject_defects
from dfai.generator.event_engine import generate_events
from dfai.generator.holiday_engine import generate_holiday_calendar
from dfai.generator.invariant_check import check_invariants
from dfai.generator.manifest import build_manifest
from dfai.generator.master_data import generate_master_data
from dfai.generator.procurement import generate_purchase_orders
from dfai.generator.promotion_engine import generate_promotions
from dfai.generator.returns import generate_returns
from dfai.generator.simulator import simulate
from dfai.generator.transport import generate_shipments
from dfai.generator.weather_engine import generate_weather
from dfai.seeds import SeedManager


def _write(df, path: Path, compression: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False, compression=compression)
    print(f"wrote {path.name:30s} {len(df):>9d} rows -> {path}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DemandForecastingAI synthetic data generator")
    parser.add_argument("--config", default="configs/base.yaml", help="Path to YAML config")
    parser.add_argument("--out", default=None, help="Output dir (defaults to config output.dir)")
    parser.add_argument("--seed", type=int, default=None, help="Override master_seed (new data instance)")
    args = parser.parse_args(argv)

    t0 = time.perf_counter()
    cfg = load_config(args.config)
    if args.seed is not None:
        cfg = cfg.model_copy(update={"meta": cfg.meta.model_copy(update={"master_seed": args.seed})})
    seeds = SeedManager(cfg.meta.master_seed)
    comp = cfg.output.compression
    base = Path(args.out or cfg.output.dir)

    dims = generate_master_data(cfg, seeds)
    dims["dim_calendar"] = generate_calendar(cfg)
    dims["dim_holiday_calendar"] = generate_holiday_calendar(cfg)
    dims["dim_weather"] = generate_weather(cfg, seeds)
    dims["dim_promotion"] = generate_promotions(cfg, seeds, dims["dim_product"])
    event_log = generate_events(cfg, seeds)
    print(f"[dims+engines {time.perf_counter() - t0:5.1f}s]")

    facts, orders = simulate(
        cfg, seeds, dims, dims["dim_holiday_calendar"], dims["dim_weather"], event_log)
    print(f"[simulation {time.perf_counter() - t0:5.1f}s]")

    po, po_lines = generate_purchase_orders(orders, dims["dim_product"], dims["dim_supplier"], cfg)
    shipments = generate_shipments(po, po_lines, dims["dim_product"], dims["dim_warehouse"],
                                   dims["dim_supplier"], cfg)
    returns = generate_returns(facts["fact_sales"], dims["dim_product"], cfg)

    # G12 classification (back-write ABC/XYZ), G14 gate on canonical data.
    dims["dim_product"] = classify_products(
        dims["dim_product"], facts["fact_demand_truth"], facts["fact_sales"], cfg)
    invariant_report = check_invariants(dims, facts, po, po_lines)
    revenue_year = facts["fact_sales"]["revenue"].sum() / 1e7 / 3
    print(f"[classify+gate {time.perf_counter() - t0:5.1f}s] gate={invariant_report}")

    # G13 defects on observable tables (ground truth untouched).
    sales_obs, inv_obs, defect_log = inject_defects(
        facts["fact_sales"], facts["fact_inventory_snapshot"], cfg, seeds)

    # G15 manifest.
    row_counts = {
        **{n: len(df) for n, df in dims.items()},
        "fact_sales": len(sales_obs), "fact_inventory_snapshot": len(inv_obs),
        "fact_demand_truth": len(facts["fact_demand_truth"]),
        "fact_purchase_order": len(po), "fact_po_line": len(po_lines),
        "fact_shipment": len(shipments), "fact_returns": len(returns),
        "event_log": len(event_log), "defect_log": len(defect_log), "orders_raw": len(orders),
    }
    manifest = build_manifest(
        cfg, row_counts, revenue_year,
        dims["dim_product"]["abc_class"].value_counts().to_dict(),
        dims["dim_product"]["xyz_class"].value_counts().to_dict(),
        len(event_log), defect_log["defect_type"].value_counts().to_dict(), invariant_report)

    for name, df in dims.items():
        _write(df, base / "dim" / f"{name}.parquet", comp)
    _write(sales_obs, base / "fact" / "fact_sales.parquet", comp)
    _write(inv_obs, base / "fact" / "fact_inventory_snapshot.parquet", comp)
    _write(po, base / "fact" / "fact_purchase_order.parquet", comp)
    _write(po_lines, base / "fact" / "fact_po_line.parquet", comp)
    _write(shipments, base / "fact" / "fact_shipment.parquet", comp)
    _write(returns, base / "fact" / "fact_returns.parquet", comp)
    _write(facts["fact_demand_truth"], base / "fact" / "_truth" / "fact_demand_truth.parquet", comp)
    _write(event_log, base / "logs" / "event_log.parquet", comp)
    _write(defect_log, base / "logs" / "defect_log.parquet", comp)
    _write(orders, base / "logs" / "orders_raw.parquet", comp)
    (base / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[done {time.perf_counter() - t0:5.1f}s] manifest -> {base / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
