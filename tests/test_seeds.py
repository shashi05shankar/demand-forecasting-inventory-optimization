"""G1 seed-manager determinism tests (Document 3 §4.3)."""

from __future__ import annotations

import numpy as np

from dfai.seeds import SeedManager


def test_same_path_same_draw():
    sm = SeedManager(123)
    assert np.array_equal(sm.rng("x", 1).random(5), sm.rng("x", 1).random(5))


def test_different_path_different_draw():
    sm = SeedManager(123)
    assert not np.array_equal(sm.rng("x", 1).random(5), sm.rng("x", 2).random(5))


def test_same_master_seed_reproduces():
    assert np.array_equal(SeedManager(7).rng("t").random(3), SeedManager(7).rng("t").random(3))


def test_different_master_seed_diverges():
    assert not np.array_equal(SeedManager(7).rng("t").random(3), SeedManager(8).rng("t").random(3))
