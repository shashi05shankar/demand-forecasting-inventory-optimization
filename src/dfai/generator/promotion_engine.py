"""G6 — Promotion planner (Document 3 §6.4; Document 2 §8).

Produces ``dim_promotion``: a promotion calendar known in advance. Category-level
promotions (festival, regional, marketing) carry ``category_id``; SKU-level price
promotions (weekend, flash, coupon, clearance, BOGO) carry ``product_id`` and are
kept **non-overlapping per SKU** (Document 2 §8.3 — no two price promos on one SKU at
once). Net price is held at or above the margin floor except explicit loss-leaders
(BOGO/Clearance). ``demand_multiplier`` is a nominal planned uplift; the simulator
(G8) recomputes the realized, per-SKU uplift from the SKU's own elasticity.
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd

from dfai.config import AppConfig
from dfai.generator.holiday_engine import _event_dates
from dfai.generator.holidays_ref import HOLIDAY_EVENTS
from dfai.seeds import SeedManager

_COLUMNS = [
    "promo_id", "promo_type", "product_id", "category_id", "region",
    "start_date", "end_date", "discount_pct", "demand_multiplier", "channel",
]


def _u(rng: np.random.Generator, band: tuple[float, float]) -> float:
    return float(rng.uniform(band[0], band[1]))


def _iu(rng: np.random.Generator, band: tuple[int, int]) -> int:
    return int(rng.integers(band[0], band[1] + 1))


def _multiplier(promo_type: str, discount: float, uplift_base: float, cap: float) -> float:
    if promo_type == "MarketingCampaign":  # awareness, not discount-driven
        m = 1.0 + uplift_base * 0.5
    else:
        m = 1.0 + uplift_base * (1.0 - np.exp(-3.0 * discount))
    return round(float(np.clip(m, 1.0, cap)), 3)


def generate_promotions(
    cfg: AppConfig, seeds: SeedManager, products: pd.DataFrame
) -> pd.DataFrame:
    rng = seeds.rng("promotions")
    pc = cfg.promotions
    start = pd.Timestamp(cfg.meta.horizon_start)
    end = pd.Timestamp(cfg.meta.horizon_end)
    years = list(range(start.year, end.year + 1))
    n_years = len(years)

    pids = products["product_id"].to_numpy()
    cost = dict(zip(products["product_id"], products["unit_cost"]))
    price = dict(zip(products["product_id"], products["selling_price"]))
    occupied: dict[int, list[tuple[pd.Timestamp, pd.Timestamp]]] = defaultdict(list)
    rows: list[dict] = []

    def emit(promo_type, product_id, category_id, region, s, e, discount, uplift_base,
             channel="all", loss_leader=False) -> None:
        if product_id is not None and not loss_leader:
            max_disc = max(0.0, 1.0 - (cost[product_id] * (1.0 + pc.min_margin_floor)) / price[product_id])
            discount = min(discount, max_disc)
        discount = max(0.0, float(np.floor(discount * 10000) / 10000))  # floor so net >= margin floor
        rows.append(
            {
                "promo_id": len(rows) + 1,
                "promo_type": promo_type,
                "product_id": int(product_id) if product_id is not None else None,
                "category_id": int(category_id) if category_id is not None else None,
                "region": region,
                "start_date": s,
                "end_date": e,
                "discount_pct": round(discount, 4),
                "demand_multiplier": _multiplier(promo_type, discount, uplift_base, pc.promo_cap_default),
                "channel": channel,
            }
        )

    def emit_sku(promo_type, product_id, s, e, discount, uplift_base, channel="all",
                 loss_leader=False) -> bool:
        for os_, oe_ in occupied[product_id]:  # reject overlapping price promos on same SKU
            if not (e < os_ or s > oe_):
                return False
        occupied[product_id].append((s, e))
        emit(promo_type, product_id, None, None, s, e, discount, uplift_base, channel, loss_leader)
        return True

    def rand_window(duration: int) -> tuple[pd.Timestamp, pd.Timestamp]:
        span = max(1, (end - start).days - duration)
        s = start + pd.Timedelta(days=int(rng.integers(0, span)))
        return s, s + pd.Timedelta(days=duration - 1)

    # Sparse, high-value promos first so they claim dates before dense weekend offers.
    # 1. Festival sales (category-level, aligned to festivals).
    for ev in HOLIDAY_EVENTS:
        if ev["cls"] not in ("MajorFestival", "RegionalFestival"):
            continue
        region = None if ev["regions"] == "all" else ev["regions"][0]
        for fdate in _event_dates(ev, years):
            s = max(fdate - pd.Timedelta(days=pc.festival_lead_days), start)
            e = min(s + pd.Timedelta(days=pc.festival_duration - 1), end)
            if s > e:
                continue
            for cat in pc.festival_categories:
                emit("FestivalSale", None, cat, region, s, e, _u(rng, pc.festival_discount),
                     pc.festival_uplift_base)

    # 2. Regional campaigns (category-level, per region).
    for region in cfg.regions:
        for _ in range(_iu(rng, pc.regional_per_year) * n_years):
            s, e = rand_window(_iu(rng, pc.regional_duration))
            cat = int(rng.integers(1, cfg.scale.n_categories + 1))
            emit("RegionalCampaign", None, cat, region, s, e, _u(rng, pc.regional_discount),
                 pc.regional_uplift_base)

    # 3. Marketing campaigns (category-level, awareness).
    for _ in range(_iu(rng, pc.marketing_per_year) * n_years):
        s, e = rand_window(_iu(rng, pc.marketing_duration))
        cat = int(rng.integers(1, cfg.scale.n_categories + 1))
        emit("MarketingCampaign", None, cat, None, s, e, _u(rng, pc.marketing_discount),
             pc.marketing_uplift_base)

    # 4. Flash sales (SKU-level, online).
    for _ in range(pc.flash_per_year * n_years):
        s, e = rand_window(_iu(rng, pc.flash_duration))
        emit_sku("FlashSale", int(rng.choice(pids)), s, e, _u(rng, pc.flash_discount),
                 pc.flash_uplift_base, channel="online")

    # 5. BOGO (SKU-level, loss-leader, ~50% effective).
    for _ in range(_iu(rng, pc.bogo_per_year_skus) * n_years):
        s, e = rand_window(_iu(rng, pc.bogo_duration))
        emit_sku("BOGO", int(rng.choice(pids)), s, e, 0.5, pc.bogo_uplift_base, loss_leader=True)

    # 6. Clearance (SKU-level, loss-leader).
    n_clear = min(len(pids), int(round(pc.clearance_frac_per_quarter * len(pids))))
    for _q in range(4 * n_years):
        for pid in rng.choice(pids, size=n_clear, replace=False):
            s, e = rand_window(_iu(rng, pc.clearance_duration))
            emit_sku("Clearance", int(pid), s, e, _u(rng, pc.clearance_discount),
                     pc.clearance_uplift_base, loss_leader=True)

    # 7. Coupons (SKU-level, monthly).
    n_months = (end.year - start.year) * 12 + (end.month - start.month) + 1
    for _m in range(n_months):
        k = min(len(pids), _iu(rng, pc.coupon_per_month_skus))
        for pid in rng.choice(pids, size=k, replace=False):
            s, e = rand_window(_iu(rng, pc.coupon_duration))
            emit_sku("Coupon", int(pid), s, e, _u(rng, pc.coupon_discount), pc.coupon_uplift_base)

    # 8. Weekend offers (SKU-level, dense) — scheduled last to fill remaining dates.
    for sat in pd.date_range(start, end, freq="W-SAT"):
        e = min(sat + pd.Timedelta(days=1), end)
        k = min(len(pids), _iu(rng, pc.weekend_skus))
        for pid in rng.choice(pids, size=k, replace=False):
            emit_sku("WeekendOffer", int(pid), sat, e, _u(rng, pc.weekend_discount),
                     pc.weekend_uplift_base)

    return pd.DataFrame(rows, columns=_COLUMNS)
