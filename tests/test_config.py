"""G0 config-loader tests."""

from __future__ import annotations

import pytest

from dfai.config import load_config


def test_loads_and_scale(config_path):
    cfg = load_config(config_path)
    assert cfg.scale.n_products == 300
    assert cfg.scale.n_categories == 10 == len(cfg.categories)
    assert cfg.scale.n_subcategories == 50
    assert cfg.scale.n_warehouses == 15
    assert cfg.scale.n_suppliers == 30
    assert cfg.scale.n_regions == 5 == len(cfg.regions)
    assert cfg.scale.n_segments == 4 == len(cfg.segments)


def test_meta_and_horizon(config_path):
    cfg = load_config(config_path)
    assert cfg.meta.currency == "INR"
    assert cfg.meta.horizon_start.isoformat() == "2023-01-01"
    assert cfg.meta.horizon_end.isoformat() == "2025-12-31"
    assert cfg.meta.horizon_end > cfg.meta.horizon_start


def test_rejects_unknown_key(tmp_path, config_path):
    # extra='forbid' must reject typos/unexpected keys.
    import yaml

    raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    raw["meta"]["not_a_real_key"] = 1
    bad = tmp_path / "bad.yaml"
    bad.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(Exception):
        load_config(bad)
