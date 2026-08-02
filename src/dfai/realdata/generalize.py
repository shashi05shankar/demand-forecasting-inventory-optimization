"""Generalization harness — run the frozen pipeline on two dataset instances and compare.

If the forecasting improvement over the baseline holds on both instances, the pipeline
generalizes beyond the specific data it was built on. The same comparison shape is used
for the synthetic-vs-real verdict table (Document 1 §12.3).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from dfai.forecasting.run import run_forecast
from dfai.validation.validate import load_tables


def _slim(report: dict) -> dict:
    o = report["overall"]
    return {
        "lightgbm_wape": o["lightgbm"]["wape"],
        "seasonal_naive_wape": o["seasonal_naive"]["wape"],
        "lightgbm_rmse": o["lightgbm"]["rmse"],
        "improvement_vs_seasonal_naive_pct": report["improvement_over_seasonal_naive"]["wape_vs_seasonal_naive_pct"],
    }


def compare_datasets(tables_a: dict, tables_b: dict, split_date: str,
                     label_a="instance_a", label_b="instance_b") -> dict:
    a = _slim(run_forecast(tables_a, split_date)["report"])
    b = _slim(run_forecast(tables_b, split_date)["report"])
    generalizes = (a["improvement_vs_seasonal_naive_pct"] >= 20
                   and b["improvement_vs_seasonal_naive_pct"] >= 20)
    return {label_a: a, label_b: b,
            "generalizes": bool(generalizes),
            "note": "LightGBM beats seasonal-naive by >=20% WAPE on both instances"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generalization comparison across two datasets")
    parser.add_argument("--data-a", default="synthetic_data/v0.3")
    parser.add_argument("--data-b", default="synthetic_data/realproxy")
    parser.add_argument("--split", default="2025-07-01")
    args = parser.parse_args(argv)

    result = compare_datasets(load_tables(args.data_a), load_tables(args.data_b),
                              args.split, Path(args.data_a).name, Path(args.data_b).name)
    Path("synthetic_data").mkdir(exist_ok=True)
    Path("synthetic_data/generalization_report.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
