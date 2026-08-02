"""G7 — Event scheduler (Document 3 §6.5; Document 2 §18).

Reads config-scheduled business events and records them to an ``event_log`` with a
stable per-event seed. The overlay *effects* (demand/cost/lead-time multipliers,
inventory shocks) are applied downstream by the simulator (G8) and procurement/
transport stages (G9/G10); this stage produces the authoritative, reproducible log
that also drives evaluation carve-outs (Document 2 §18.2).
"""

from __future__ import annotations

import pandas as pd

from dfai.config import AppConfig
from dfai.seeds import SeedManager

_COLUMNS = [
    "event_id", "name", "event_type", "start_date", "end_date", "duration_days",
    "scope", "demand_mult", "cost_mult", "lead_time_add_days", "event_seed",
]


def generate_events(cfg: AppConfig, seeds: SeedManager) -> pd.DataFrame:
    rows = []
    for i, ev in enumerate(cfg.events):
        start = pd.Timestamp(ev.start_date)
        end = start + pd.Timedelta(days=ev.duration_days - 1)
        rows.append(
            {
                "event_id": i + 1,
                "name": ev.name,
                "event_type": ev.event_type,
                "start_date": start,
                "end_date": end,
                "duration_days": ev.duration_days,
                "scope": ev.scope,
                "demand_mult": ev.demand_mult,
                "cost_mult": ev.cost_mult,
                "lead_time_add_days": ev.lead_time_add_days,
                "event_seed": seeds.child_seed("event", ev.name),
            }
        )
    return pd.DataFrame(rows, columns=_COLUMNS)
