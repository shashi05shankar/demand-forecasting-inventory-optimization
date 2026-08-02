"""Module 2 — data validation tests.

Uses the small-config pipeline. The revenue-reconciliation metric (FIN-001) is
scale-dependent and expected to fail at small scale, so these tests assert the HARD
gates pass and the L5 defect-recovery scores are high, rather than the full verdict
(the full-scale verdict is checked by running the CLI on a generated dataset)."""

from __future__ import annotations

import pytest

from dfai.validation.report import Severity
from dfai.validation.validate import validate_dataset
from tests.conftest import assemble_tables, build_pipeline


@pytest.fixture(scope="module")
def report_tables(small_config):
    pipe = build_pipeline(small_config)
    tables = assemble_tables(pipe)
    return validate_dataset(tables, small_config), tables


def test_all_hard_gates_pass_on_clean_structure(report_tables):
    report, _ = report_tables
    hard_failures = [r.rule_id for r in report.results
                     if r.severity == Severity.HARD and not r.passed]
    assert hard_failures == []


def test_defect_recovery_precision_recall_high(report_tables):
    report, _ = report_tables
    overall = report.metrics["defect_recovery"]["overall"]
    assert overall["precision"] >= 0.90
    assert overall["recall"] >= 0.90


def test_l5_rules_present_and_metric(report_tables):
    report, _ = report_tables
    l5 = [r for r in report.results if r.layer == "L5"]
    assert {r.rule_id for r in l5} == {"DFC-001-precision", "DFC-002-recall"}
    assert all(r.severity == Severity.METRIC for r in l5)


def test_validator_catches_broken_identity(report_tables, small_config):
    _, tables = report_tables
    broken = dict(tables)
    inv = broken["fact_inventory_snapshot"].copy()
    inv.iloc[0, inv.columns.get_loc("closing_stock")] += 500
    broken["fact_inventory_snapshot"] = inv
    report = validate_dataset(broken, small_config)
    assert report.verdict == "FAIL"
    assert any(r.rule_id == "INV-001-identity" and not r.passed for r in report.results)


def test_governance_flags_truth_leak(report_tables, small_config):
    _, tables = report_tables
    leaked = dict(tables)
    sales = leaked["fact_sales"].copy()
    sales["latent_demand"] = 0  # simulate ground-truth leaking into an observable table
    leaked["fact_sales"] = sales
    report = validate_dataset(leaked, small_config)
    assert any(r.rule_id == "GOV-003-no-truth-leak" and not r.passed for r in report.results)
