"""G1 — Deterministic, path-keyed seed management (Document 3 §4).

Every sub-generator derives its randomness *only* from a child RNG keyed by a
stable path (e.g. ``("demand", product_id, warehouse_id)``) — never from a shared
global RNG. Because the child seed is a pure function of the path and the master
seed, generation is:

* **reproducible** — same master seed + path => identical draws, on any run;
* **order-independent** — parallel workers get identical results regardless of
  execution order (no shared mutable RNG state);
* **locally regenerable** — a single series can be reproduced in isolation for
  debugging by re-deriving its path.
"""

from __future__ import annotations

import hashlib
from typing import Any

import numpy as np


class SeedManager:
    """Derives independent NumPy RNGs from a master seed and a stable key path."""

    def __init__(self, master_seed: int) -> None:
        self.master_seed = int(master_seed)

    def _spawn_key(self, path: tuple[Any, ...]) -> int:
        """Fold an arbitrary key path into a stable 64-bit spawn key."""
        joined = "/".join(str(p) for p in path)
        digest = hashlib.blake2b(joined.encode("utf-8"), digest_size=8).digest()
        return int.from_bytes(digest, "big")

    def rng(self, *path: Any) -> np.random.Generator:
        """Return a fresh, deterministic RNG bound to ``path``."""
        seq = np.random.SeedSequence(
            entropy=self.master_seed, spawn_key=(self._spawn_key(path),)
        )
        return np.random.default_rng(seq)

    def child_seed(self, *path: Any) -> int:
        """Return a stable integer seed for ``path`` (for logging / sub-processes)."""
        return self._spawn_key(path)
