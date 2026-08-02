"""G2 — Master data generator (Document 3 §6.1; Document 2 §4, §5, §6).

Produces the six dimension tables that anchor every fact table:
``dim_category``, ``dim_subcategory``, ``dim_product``, ``dim_warehouse``,
``dim_supplier``, ``dim_customer_segment``.

ABC/XYZ classes are emergent (Document 2 §4.4) and are therefore left null here;
they are back-written after demand generation by the classification pass (G12).
Warehouse capacities are drawn from generous config bands; final capacity-vs-P99
validation is a downstream concern once demand exists (Document 2 §5.3).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from dfai.config import AppConfig
from dfai.generator.cities import WAREHOUSE_CITIES
from dfai.generator.geo_ref import DOMESTIC_SUPPLIER_CITIES, IMPORT_COUNTRY_COORDS
from dfai.seeds import SeedManager

VELOCITY_TIERS = ("fast", "medium", "slow")
_REORDER_BY_TIER = {"fast": "sQ", "medium": "RS", "slow": "TS"}


def _u(rng: np.random.Generator, band: tuple[float, float]) -> float:
    return float(rng.uniform(band[0], band[1]))


def _iu(rng: np.random.Generator, band: tuple[int, int]) -> int:
    # Inclusive of the upper bound (config bands read as inclusive ranges).
    return int(rng.integers(band[0], band[1] + 1))


def generate_master_data(cfg: AppConfig, seeds: SeedManager) -> dict[str, pd.DataFrame]:
    """Generate all dimension tables. Deterministic given ``cfg`` and ``seeds``."""
    categories = _gen_categories(cfg)
    subcategories = _gen_subcategories(cfg, categories)
    warehouses = _gen_warehouses(cfg, seeds)
    suppliers = _gen_suppliers(cfg, seeds)
    segments = _gen_segments(cfg)
    products = _gen_products(cfg, seeds, subcategories, suppliers)
    return {
        "dim_category": categories,
        "dim_subcategory": subcategories,
        "dim_product": products,
        "dim_warehouse": warehouses,
        "dim_supplier": suppliers,
        "dim_customer_segment": segments,
    }


def _gen_categories(cfg: AppConfig) -> pd.DataFrame:
    rows = []
    for i, c in enumerate(cfg.categories):
        rows.append(
            {
                "category_id": i + 1,
                "category_name": c.name,
                "default_storage_regime": c.storage_regime,
                "default_return_rate": round(sum(c.return_rate) / 2, 4),
                "weather_sensitivity": c.weather_sensitivity,
                "seasonality_profile": c.seasonality_profile,
            }
        )
    return pd.DataFrame(rows)


def _gen_subcategories(cfg: AppConfig, categories: pd.DataFrame) -> pd.DataFrame:
    per_cat = cfg.scale.n_subcategories // cfg.scale.n_categories
    rows = []
    sub_id = 0
    for _, cat in categories.iterrows():
        for k in range(1, per_cat + 1):
            sub_id += 1
            rows.append(
                {
                    "subcategory_id": sub_id,
                    "category_id": int(cat["category_id"]),
                    "subcategory_name": f"{cat['category_name']} — S{k}",
                }
            )
    return pd.DataFrame(rows)


def _gen_warehouses(cfg: AppConfig, seeds: SeedManager) -> pd.DataFrame:
    rng = seeds.rng("master_data", "warehouse")
    wc = cfg.warehouses
    rows = []
    for idx, city in enumerate(WAREHOUSE_CITIES[: cfg.scale.n_warehouses]):
        storage = ["Ambient"]
        if rng.random() < wc.chilled_frac:
            storage.append("Chilled")
        if rng.random() < wc.frozen_frac:
            storage.append("Frozen")
        cold = len(storage) > 1
        holding = _u(rng, wc.holding_rate_annual) + (wc.cold_holding_premium if cold else 0.0)
        rows.append(
            {
                "warehouse_id": idx + 1,
                "warehouse_name": f"{city['name']} DC",
                "region": city["region"],
                "latitude": city["lat"],
                "longitude": city["lon"],
                "warehouse_type": "MotherDC" if idx == wc.mother_dc_index else "Regional",
                "capacity_units": _iu(rng, wc.capacity_units),
                "capacity_volume_m3": round(_u(rng, wc.capacity_volume_m3), 1),
                "storage_types": "|".join(storage),
                "has_cold_storage": cold,
                "handling_cost_per_unit": round(_u(rng, wc.handling_cost_per_unit), 2),
                "labour_cost_index": round(_u(rng, wc.labour_cost_index), 3),
                "inbound_transport_cost_index": round(_u(rng, wc.inbound_transport_cost_index), 3),
                "receiving_capacity_per_day": _iu(rng, wc.receiving_capacity_per_day),
                "dispatch_capacity_per_day": _iu(rng, wc.dispatch_capacity_per_day),
                "holding_cost_rate_annual": round(holding, 4),
                "operational_since": pd.Timestamp("2020-01-01"),
            }
        )
    return pd.DataFrame(rows)


def _gen_suppliers(cfg: AppConfig, seeds: SeedManager) -> pd.DataFrame:
    rng = seeds.rng("master_data", "supplier")
    geo_rng = seeds.rng("master_data", "supplier_geo")  # separate stream: keeps risk draws stable
    sc = cfg.suppliers
    n = cfg.scale.n_suppliers
    n_domestic = round(n * sc.domestic_frac)
    rows = []
    for i in range(n):
        is_domestic = i < n_domestic
        country = "India" if is_domestic else sc.countries_import[(i - n_domestic) % len(sc.countries_import)]
        if is_domestic:
            lat, lon = DOMESTIC_SUPPLIER_CITIES[int(geo_rng.integers(len(DOMESTIC_SUPPLIER_CITIES)))]
        else:
            lat, lon = IMPORT_COUNTRY_COORDS[country]
        mean_lt = _iu(rng, sc.lead_time_domestic if is_domestic else sc.lead_time_import)
        std_lt = max(0.5, round(mean_lt * _u(rng, sc.lead_time_std_frac), 2))
        reliability = round(_u(rng, sc.reliability), 3)
        delay_prob = round(_u(rng, sc.delay_prob_domestic if is_domestic else sc.delay_prob_import), 3)
        cancel_prob = round(_u(rng, sc.cancel_prob), 4)
        moq = _iu(rng, sc.moq_units)
        max_cap = max(moq, _iu(rng, sc.max_capacity_per_order))
        mode = str(rng.choice(sc.mode_domestic if is_domestic else sc.mode_import))
        risk_score = (1 - reliability) + delay_prob + 2 * cancel_prob
        if risk_score <= sc.risk_low_max:
            risk = "Low"
        elif risk_score >= sc.risk_high_min:
            risk = "High"
        else:
            risk = "Medium"
        rows.append(
            {
                "supplier_id": i + 1,
                "supplier_name": f"Supplier {i + 1:02d} ({country})",
                "country": country,
                "is_domestic": is_domestic,
                "supplier_lat": round(lat, 4),
                "supplier_lon": round(lon, 4),
                "avg_lead_time_days": mean_lt,
                "lead_time_std_days": std_lt,
                "lead_time_distribution": "Gamma",
                "reliability_score": reliability,
                "quality_score": round(_u(rng, sc.quality), 4),
                "delay_probability": delay_prob,
                "avg_delay_days": _iu(rng, sc.avg_delay_days),
                "cancellation_probability": cancel_prob,
                "moq_units": moq,
                "max_capacity_per_order": max_cap,
                "transportation_mode": mode,
                "risk_category": risk,
                "payment_terms_days": _iu(rng, sc.payment_terms_days),
            }
        )
    return pd.DataFrame(rows)


def _gen_segments(cfg: AppConfig) -> pd.DataFrame:
    rows = []
    for i, s in enumerate(cfg.segments):
        rows.append(
            {
                "segment_id": i + 1,
                "segment_name": s.name,
                "avg_basket_size": s.avg_basket,
                "price_sensitivity": s.elasticity_mult,
                "promo_sensitivity": s.promo_sensitivity,
                "channel_online_frac": s.channel_online_frac,
            }
        )
    return pd.DataFrame(rows)


def _gen_products(
    cfg: AppConfig,
    seeds: SeedManager,
    subcategories: pd.DataFrame,
    suppliers: pd.DataFrame,
) -> pd.DataFrame:
    rng = seeds.rng("master_data", "product")
    n = cfg.scale.n_products
    n_cat = cfg.scale.n_categories
    pcfg = cfg.products

    subs_by_cat = subcategories.groupby("category_id")["subcategory_id"].apply(list).to_dict()
    all_suppliers = suppliers["supplier_id"].tolist()
    domestic_suppliers = suppliers.loc[suppliers["is_domestic"], "supplier_id"].tolist()

    cat_index = rng.integers(0, n_cat, size=n)
    horizon_start = pd.Timestamp(cfg.meta.horizon_start)

    rows = []
    for i in range(n):
        pid = i + 1
        cat_id = int(cat_index[i]) + 1
        spec = cfg.categories[cat_index[i]]

        sub_id = int(rng.choice(subs_by_cat[cat_id]))

        weights = np.asarray(spec.velocity_weights, dtype=float)
        weights = weights / weights.sum()
        tier = VELOCITY_TIERS[int(rng.choice(3, p=weights))]

        unit_cost = float(np.clip(rng.lognormal(*spec.unit_cost_log), 8.0, 4000.0))
        margin = _u(rng, spec.margin)
        selling_price = round(unit_cost * (1 + margin), 2)

        weight = float(np.clip(rng.lognormal(*pcfg.weight_log), 0.05, 25.0))
        volume = float(np.clip(weight * _u(rng, pcfg.volume_ratio), 0.0005, 0.15))

        base_demand = _u(rng, pcfg.base_demand[tier])

        # Sourcing: perishables prefer domestic suppliers (short, reliable lead times).
        eligible = domestic_suppliers if spec.storage_regime in ("Chilled", "Frozen") else all_suppliers
        primary = int(rng.choice(eligible))
        secondary: float | int = np.nan
        if rng.random() < pcfg.a_intent_frac and len(eligible) > 1:
            secondary = int(rng.choice([s for s in eligible if s != primary]))

        weekly = base_demand * 7
        moq = int(np.clip(weekly * _u(rng, pcfg.moq_scale), 10, 1000))
        max_order = max(moq, int(np.clip(moq * _u(rng, pcfg.max_order_mult), 500, 50000)))

        if rng.random() < pcfg.launch_post_start_frac:
            launch = horizon_start + pd.Timedelta(days=int(rng.integers(1, 730)))
        else:
            launch = horizon_start

        rows.append(
            {
                "product_id": pid,
                "sku": f"BM-C{cat_id:02d}-{pid:04d}",
                "product_name": f"{spec.name} Item {pid}",
                "category_id": cat_id,
                "subcategory_id": sub_id,
                "abc_class": None,  # emergent — filled by G12
                "xyz_class": None,  # emergent — filled by G12
                "unit_cost": round(unit_cost, 2),
                "selling_price": selling_price,
                "profit_margin": round(margin, 4),
                "weight_kg": round(weight, 3),
                "volume_m3": round(volume, 5),
                "storage_condition": spec.storage_regime,
                "shelf_life_days": _iu(rng, spec.shelf_life),
                "supplier_id_primary": primary,
                "supplier_id_secondary": secondary,
                "moq": moq,
                "max_order_qty": max_order,
                "reorder_policy": _REORDER_BY_TIER[tier],
                "return_rate": round(_u(rng, spec.return_rate), 4),
                "launch_date": launch,
                "base_demand_level": round(base_demand, 3),
                "price_elasticity": round(_u(rng, spec.elasticity), 3),
            }
        )

    columns = [
        "product_id", "sku", "product_name", "category_id", "subcategory_id",
        "abc_class", "xyz_class", "unit_cost", "selling_price", "profit_margin",
        "weight_kg", "volume_m3", "storage_condition", "shelf_life_days",
        "supplier_id_primary", "supplier_id_secondary", "moq", "max_order_qty",
        "reorder_policy", "return_rate", "launch_date", "base_demand_level",
        "price_elasticity",
    ]
    return pd.DataFrame(rows)[columns]
