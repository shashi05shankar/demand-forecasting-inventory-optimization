"""G14 invariant-checker tests."""

from __future__ import annotations

import pytest

from dfai.generator.invariant_check import GeneratorInvariantError, check_invariants
from tests.conftest import build_pipeline


@pytest.fixture(scope="module")
def pipe(small_config):
    return build_pipeline(small_config)


def test_clean_data_passes(pipe):
    assert pipe["invariant_report"]["hard"] == "PASS"
    assert isinstance(pipe["invariant_report"]["warnings"], dict)


def test_hard_gate_catches_broken_identity(pipe):
    facts = dict(pipe["facts"])
    inv = facts["fact_inventory_snapshot"].copy()
    inv.iloc[0, inv.columns.get_loc("closing_stock")] += 999  # break the balance identity
    facts["fact_inventory_snapshot"] = inv
    with pytest.raises(GeneratorInvariantError):
        check_invariants(pipe["dims"], facts, pipe["po"], pipe["lines"])


def test_hard_gate_catches_censoring_violation(pipe):
    facts = dict(pipe["facts"])
    inv = facts["fact_inventory_snapshot"].copy()
    inv["sold"] = inv["sold"] + 10_000  # sold now exceeds latent demand
    facts["fact_inventory_snapshot"] = inv
    with pytest.raises(GeneratorInvariantError):
        check_invariants(pipe["dims"], facts, pipe["po"], pipe["lines"])
