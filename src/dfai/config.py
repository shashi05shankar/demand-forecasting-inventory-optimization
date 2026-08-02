"""G0 — Configuration schema and loader (Document 3 §3).

The configuration is the single source of variability: same config + same seed
=> identical dataset. The schema is strict (``extra='forbid'``) so typos and
out-of-range values fail loudly at load, before any generation begins.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

# A [low, high] band or [mu, sigma] pair, parsed from a YAML 2-element list.
Pair = tuple[float, float]
IntPair = tuple[int, int]


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MetaCfg(_Base):
    master_seed: int
    config_version: str
    horizon_start: dt.date
    horizon_end: dt.date
    timezone: str
    currency: str


class ScaleCfg(_Base):
    n_products: int
    n_categories: int
    n_subcategories: int
    n_warehouses: int
    n_suppliers: int
    n_regions: int
    n_segments: int


class CategoryCfg(_Base):
    name: str
    storage_regime: Literal["Ambient", "Chilled", "Frozen"]
    weather_sensitivity: float
    seasonality_profile: str
    margin: Pair
    unit_cost_log: Pair
    shelf_life: IntPair
    return_rate: Pair
    elasticity: Pair
    velocity_weights: tuple[float, float, float]


class ProductsCfg(_Base):
    base_demand: dict[str, Pair]
    weight_log: Pair
    volume_ratio: Pair
    moq_scale: Pair
    max_order_mult: Pair
    launch_post_start_frac: float
    a_intent_frac: float


class WarehousesCfg(_Base):
    mother_dc_index: int
    chilled_frac: float
    frozen_frac: float
    capacity_units: IntPair
    capacity_volume_m3: Pair
    holding_rate_annual: Pair
    cold_holding_premium: float
    handling_cost_per_unit: Pair
    labour_cost_index: Pair
    inbound_transport_cost_index: Pair
    receiving_capacity_per_day: IntPair
    dispatch_capacity_per_day: IntPair


class SuppliersCfg(_Base):
    domestic_frac: float
    countries_import: list[str]
    lead_time_domestic: IntPair
    lead_time_import: IntPair
    lead_time_std_frac: Pair
    reliability: Pair
    quality: Pair
    delay_prob_domestic: Pair
    delay_prob_import: Pair
    avg_delay_days: IntPair
    cancel_prob: Pair
    moq_units: IntPair
    max_capacity_per_order: IntPair
    payment_terms_days: IntPair
    mode_domestic: list[str]
    mode_import: list[str]
    risk_low_max: float
    risk_high_min: float


class WeatherCfg(_Base):
    temp_noise_sd: float
    rain_threshold_mm: float
    flood_mm: float
    heatwave_temp: float
    storm_prob: float


class SegmentCfg(_Base):
    name: str
    elasticity_mult: float
    promo_sensitivity: float
    avg_basket: float
    channel_online_frac: float


class PromotionsCfg(_Base):
    # Festival sales (category-level, aligned to festival dates).
    festival_categories: list[int]
    festival_discount: Pair
    festival_uplift_base: float
    festival_lead_days: int
    festival_duration: int
    # Weekend offers (SKU-level, dense).
    weekend_skus: IntPair
    weekend_discount: Pair
    weekend_uplift_base: float
    # Flash sales (SKU-level, online, short, deep).
    flash_per_year: int
    flash_discount: Pair
    flash_duration: IntPair
    flash_uplift_base: float
    # Coupons (SKU-level, monthly).
    coupon_per_month_skus: IntPair
    coupon_discount: Pair
    coupon_duration: IntPair
    coupon_uplift_base: float
    # Clearance (SKU-level, loss-leader).
    clearance_frac_per_quarter: float
    clearance_discount: Pair
    clearance_duration: IntPair
    clearance_uplift_base: float
    # BOGO (SKU-level, loss-leader, ~50% effective).
    bogo_per_year_skus: IntPair
    bogo_duration: IntPair
    bogo_uplift_base: float
    # Regional campaigns (category-level, region-scoped).
    regional_per_year: IntPair
    regional_discount: Pair
    regional_duration: IntPair
    regional_uplift_base: float
    # Marketing campaigns (category-level, awareness).
    marketing_per_year: IntPair
    marketing_discount: Pair
    marketing_duration: IntPair
    marketing_uplift_base: float
    # Global rules.
    min_margin_floor: float
    promo_cap_default: float
    pull_forward_frac: float


class EventCfg(_Base):
    name: str
    event_type: str
    start_date: dt.date
    duration_days: int
    scope: str  # e.g. "all", "region:West", "category:10", "supplier:20", "warehouse:7"
    demand_mult: float = 1.0
    cost_mult: float = 1.0
    lead_time_add_days: int = 0


class DemandCfg(_Base):
    global_scale: float                        # single revenue-reconciliation lever on base demand
    region_factors: dict[str, float]
    dispersion_by_velocity: dict[str, float]  # NegBin r per velocity tier
    trend_annual: Pair                         # per-product annual growth band
    weekly_weekend_lift: float
    yearly_amplitude: float
    monthly_paycycle_lift: float
    paycycle_days: int
    weather_response: float
    stockout_decay_gamma: float
    stockout_decay_window: int
    stockout_decay_floor: float
    econ_annual_drift: float
    lifecycle_ramp_days: int
    lambda_cap: float                          # cap on lambda as a multiple of base
    pull_forward_dip: float
    pull_forward_days: int


class InventoryCfg(_Base):
    service_z: dict[str, float]                # z-score by velocity tier (ABC proxy)
    review_period_days: dict[str, int]         # review cadence by velocity tier
    damage_rate_daily: float
    shrinkage_rate_daily: float
    perishable_spoilage_rate_daily: float
    perishable_shelf_life_days: int
    warmup_cover_days: int


class FinanceCfg(_Base):
    ordering_cost_per_po: float
    goodwill_penalty_per_lost_unit: float


class TransportCfg(_Base):
    mode_base_rate: dict[str, float]   # INR per kg-km
    emission_factor: dict[str, float]  # kg CO2 per tonne-km
    circuity: dict[str, float]         # distance multiplier by mode
    fixed_cost_per_shipment: float


class ReturnsCfg(_Base):
    return_lag_days: int
    restock_frac_durable: float
    restock_frac_perishable: float


class ClassificationCfg(_Base):
    abc_a_share: float   # cumulative revenue share cut for class A
    abc_b_share: float   # cumulative revenue share cut for classes A+B
    xyz_x_max: float     # CoV upper bound for X (most predictable)
    xyz_y_max: float     # CoV upper bound for Y


class DefectsCfg(_Base):
    missing_rate: float
    duplicate_rate: float
    price_error_rate: float
    inventory_mismatch_rate: float


class OutputCfg(_Base):
    dir: str
    compression: str = "snappy"


class AppConfig(_Base):
    meta: MetaCfg
    scale: ScaleCfg
    regions: list[str]
    categories: list[CategoryCfg]
    products: ProductsCfg
    warehouses: WarehousesCfg
    suppliers: SuppliersCfg
    weather: WeatherCfg
    promotions: PromotionsCfg
    events: list[EventCfg]
    demand: DemandCfg
    inventory: InventoryCfg
    finance: FinanceCfg
    transport: TransportCfg
    returns: ReturnsCfg
    classification: ClassificationCfg
    defects: DefectsCfg
    segments: list[SegmentCfg]
    output: OutputCfg

    @model_validator(mode="after")
    def _check_consistency(self) -> AppConfig:
        if len(self.categories) != self.scale.n_categories:
            raise ValueError(
                f"categories ({len(self.categories)}) != scale.n_categories "
                f"({self.scale.n_categories})"
            )
        if len(self.regions) != self.scale.n_regions:
            raise ValueError(
                f"regions ({len(self.regions)}) != scale.n_regions ({self.scale.n_regions})"
            )
        if len(self.segments) != self.scale.n_segments:
            raise ValueError(
                f"segments ({len(self.segments)}) != scale.n_segments ({self.scale.n_segments})"
            )
        if self.scale.n_subcategories % self.scale.n_categories != 0:
            raise ValueError("n_subcategories must be a whole multiple of n_categories")
        if self.meta.horizon_end < self.meta.horizon_start:
            raise ValueError("meta.horizon_end precedes meta.horizon_start")
        if not (0 <= self.warehouses.mother_dc_index < self.scale.n_warehouses):
            raise ValueError("warehouses.mother_dc_index out of range")
        return self


def load_config(path: str | Path) -> AppConfig:
    """Load and validate a YAML config file into an :class:`AppConfig`."""
    with open(path, "r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    return AppConfig.model_validate(raw)
