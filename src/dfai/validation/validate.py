"""Module 2 orchestrator + CLI (Document 4 §6, §7, §8).

``validate_dataset(tables, cfg)`` runs all six layers and returns a ValidationReport.
The CLI loads a generated dataset from disk, validates it, writes the report artifact
(JSON summary + per-rule Parquet), prints the verdict, and returns a non-zero exit code
on FAIL so the pipeline halts.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from dfai.config import load_config
from dfai.validation.layers import (
    check_business,
    check_cross_table,
    check_governance,
    check_schema,
    check_statistical,
)
from dfai.validation.recovery import score_defect_recovery
from dfai.validation.report import Severity, ValidationReport, rule


def validate_dataset(tables: dict, cfg) -> ValidationReport:
    report = ValidationReport()
    report.add(*check_schema(tables))
    report.add(*check_business(tables))
    report.add(*check_cross_table(tables))
    stats, metrics = check_statistical(tables, cfg)
    report.add(*stats)
    report.metrics.update(metrics)
    report.add(*check_governance(tables))

    if "defect_log" in tables:
        recovery, precision, recall = score_defect_recovery(tables)
        report.metrics["defect_recovery"] = recovery
        report.add(rule("DFC-001-precision", "L5", Severity.METRIC, int(precision < 0.90),
                        f"precision={precision:.3f} (>=0.90)"))
        report.add(rule("DFC-002-recall", "L5", Severity.METRIC, int(recall < 0.90),
                        f"recall={recall:.3f} (>=0.90)"))
    return report


def load_tables(data_dir: str | Path) -> dict:
    base = Path(data_dir)
    tables = {}
    for sub in ("dim", "fact"):
        for p in (base / sub).glob("*.parquet"):
            tables[p.stem] = pd.read_parquet(p)
    truth = base / "fact" / "_truth" / "fact_demand_truth.parquet"
    if truth.exists():
        tables["fact_demand_truth"] = pd.read_parquet(truth)
    for name in ("defect_log", "event_log"):
        f = base / "logs" / f"{name}.parquet"
        if f.exists():
            tables[name] = pd.read_parquet(f)
    return tables


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DemandForecastingAI data validation gate")
    parser.add_argument("--data", default="synthetic_data/v0.3", help="Generated dataset dir")
    parser.add_argument("--config", default="configs/base.yaml", help="Path to YAML config")
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    tables = load_tables(args.data)
    report = validate_dataset(tables, cfg)
    summary = report.summary()

    out_dir = Path(args.data) / "validation"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    pd.DataFrame([r.to_dict() for r in report.results]).to_parquet(
        out_dir / "report.parquet", index=False)

    print(f"VERDICT: {summary['verdict']}")
    print(f"by severity: {summary['counts_by_severity']}")
    if summary["failing_rules"]:
        print(f"failing: {summary['failing_rules']}")
    dr = report.metrics.get("defect_recovery", {}).get("overall")
    if dr:
        print(f"defect recovery: {dr}")
    print(f"revenue: {report.metrics.get('revenue_per_year_cr')} Cr/yr")
    return 0 if summary["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
