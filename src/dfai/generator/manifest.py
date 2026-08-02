"""G15 — Run manifest (Document 3 §7.3).

Builds the reproducibility record for a generation run: config version + master seed,
generator code version + git commit, library versions, per-table row counts, defect
and event summaries, ABC/XYZ distribution, revenue reconciliation, and the G14 gate
result. Written as ``manifest.json`` alongside the data.
"""

from __future__ import annotations

import datetime as dt
import importlib.metadata as md
import subprocess
import sys

from dfai import __version__


def _pkg_version(name: str):
    try:
        return md.version(name)
    except md.PackageNotFoundError:
        return None


def _git_commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, text=True
        ).strip()
    except Exception:
        return None


def _int_dict(d: dict) -> dict:
    return {str(k): int(v) for k, v in d.items()}


def build_manifest(cfg, row_counts, revenue_year, abc_counts, xyz_counts,
                   event_count, defect_counts, invariant_report) -> dict:
    target = 6500.0
    revenue_year = float(revenue_year)
    return {
        "generator_version": __version__,
        "config_version": cfg.meta.config_version,
        "master_seed": int(cfg.meta.master_seed),
        "git_commit": _git_commit(),
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "python_version": sys.version.split()[0],
        "library_versions": {p: _pkg_version(p) for p in ("numpy", "pandas", "pyarrow", "pydantic")},
        "horizon": {"start": cfg.meta.horizon_start.isoformat(),
                    "end": cfg.meta.horizon_end.isoformat()},
        "row_counts": _int_dict(row_counts),
        "revenue_reconciliation": {
            "revenue_per_year_cr": round(revenue_year, 1),
            "target_cr": target,
            "within_5pct": bool(abs(revenue_year - target) / target <= 0.05),
        },
        "abc_distribution": _int_dict(abc_counts),
        "xyz_distribution": _int_dict(xyz_counts),
        "event_count": int(event_count),
        "defect_summary": _int_dict(defect_counts),
        "invariant_gate": {"hard": invariant_report["hard"],
                           "warnings": _int_dict(invariant_report["warnings"])},
    }
