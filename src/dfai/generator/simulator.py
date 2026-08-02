"""G8 — Demand + Fulfillment simulator (Document 3 §6.6; Document 2 §7, §11, §19).

The core of the generator. For each series (product x warehouse) it runs an online,
day-by-day loop that:

1. composes a multiplicative latent-demand intensity from the engine hints
   (trend, weekly/yearly/monthly seasonality, promotions, holidays, weather, econ,
   lifecycle, events), draws latent demand through a Negative Binomial (over-dispersed
   -> emergent XYZ classes), and applies the **online stockout-history feedback**;
2. **censors** demand against on-hand stock -> observed sales, lost sales, stockouts;
3. maintains the daily **inventory-balance identity**; and
4. fires **replenishment** orders, realizing the supplier lead time itself (owning the
   stochastic lead time; G9/G10 later serialize the orders into POs/shipments).

Emits ``fact_demand_truth`` (latent, dense), ``fact_sales`` (censored, sparse — only
sold>0 days), ``fact_inventory_snapshot`` (dense), and a raw-orders frame for G9.

Simplifications documented for v0.3 (tracked for later refinement):
* own-price response is folded into the promotion uplift (no separate f_price);
* region and marketing effects are folded into base(p,w) and the promo table;
* cross-product cannibalization is deferred (f_cross = 1);
* shelf-life spoilage is approximated by an elevated daily loss rate on perishables
  rather than explicit FIFO age tracking;
* returns are emitted as a separate table by G11 and are not restocked into inventory
  here (``returned`` = 0 in the snapshot).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from dfai.config import AppConfig
from dfai.seeds import SeedManager

_TIER_BY_POLICY = {"sQ": "fast", "RS": "medium", "TS": "slow"}

# Yearly seasonality shape by category profile: (amplitude_scale, peak_day_of_year).
_YEARLY_PROFILE = {
    "flat": (0.0, 1),
    "mild_annual": (0.4, 60),
    "summer_peak": (1.0, 135),
    "winter_peak": (1.0, 15),
    "festival_peak": (1.0, 300),
}
# Weather response direction by profile (+1 heat-driven, -1 cold-driven, 0 neutral).
_WEATHER_SIGN = {"summer_peak": 1.0, "winter_peak": -1.0}


def _build_time_axes(cfg: AppConfig):
    dates = pd.date_range(cfg.meta.horizon_start, cfg.meta.horizon_end, freq="D")
    n = len(dates)
    doy = dates.dayofyear.to_numpy()
    dow = dates.dayofweek.to_numpy()
    dom = dates.day.to_numpy()
    day_idx = np.arange(n)
    return dates, n, doy, dow, dom, day_idx


def _global_factors(cfg: AppConfig, n, doy, dow, dom, day_idx):
    d = cfg.demand
    # Weekly (weekend lift), normalized to unit weekly mean.
    week = np.ones(7)
    week[5] = week[6] = 1.0 + d.weekly_weekend_lift
    week = week / week.mean()
    weekly = week[dow]
    # Monthly pay-cycle lift on the first paycycle_days of each month.
    monthly = np.where(dom <= d.paycycle_days, 1.0 + d.monthly_paycycle_lift, 1.0)
    # Slow economic drift + carries an inflation dampener via events elsewhere.
    econ = 1.0 + d.econ_annual_drift * (day_idx / 365.0)
    return weekly, monthly, econ


def _yearly_by_category(cfg: AppConfig, doy):
    out = {}
    for i, c in enumerate(cfg.categories):
        amp_scale, peak = _YEARLY_PROFILE[c.seasonality_profile]
        out[i + 1] = 1.0 + cfg.demand.yearly_amplitude * amp_scale * np.cos(
            2 * np.pi * (doy - peak) / 365.0
        )
    return out


def _region_series(df: pd.DataFrame, value_col: str, regions, n):
    """Return {region: array[n]} for a (date x region) table ordered by date."""
    out = {}
    for r in regions:
        sub = df[df["region"] == r].sort_values("date")
        out[r] = sub[value_col].to_numpy()[:n]
    return out


def _index_promotions(promo: pd.DataFrame, start0: pd.Timestamp, n: int):
    """Return (sku_promos, cat_promos) keyed for fast per-series lookup."""
    sku: dict[int, list] = {}
    cat: dict[tuple, list] = {}
    s_idx = (promo["start_date"] - start0).dt.days.to_numpy()
    e_idx = (promo["end_date"] - start0).dt.days.to_numpy()
    for row, si, ei in zip(promo.itertuples(index=False), s_idx, e_idx):
        si = max(0, int(si))
        ei = min(n - 1, int(ei))
        if ei < si:
            continue
        entry = (si, ei, float(row.discount_pct), float(row.demand_multiplier), int(row.promo_id))
        if row.product_id is not None and not pd.isna(row.product_id):
            sku.setdefault(int(row.product_id), []).append(entry)
        else:
            cat.setdefault((int(row.category_id), row.region), []).append(entry)
    return sku, cat


def _series_promo_arrays(entries, n, dip, dip_days):
    """Build (multiplier, discount, promo_id) day-arrays from a list of promo entries."""
    mult = np.ones(n)
    disc = np.zeros(n)
    pid = np.full(n, -1, dtype=np.int64)
    for si, ei, d, m, pid_val in entries:
        win = slice(si, ei + 1)
        better = m > mult[win]
        seg = mult[win]
        seg_d = disc[win]
        seg_p = pid[win]
        seg[better] = m
        seg_d[better] = d
        seg_p[better] = pid_val
        mult[win] = seg
        disc[win] = seg_d
        pid[win] = seg_p
    # Post-promo pull-forward dip, only where no active promo.
    for si, ei, _d, _m, _p in entries:
        d0, d1 = ei + 1, min(n, ei + 1 + dip_days)
        if d0 >= n:
            continue
        seg = mult[d0:d1]
        seg[seg == 1.0] = 1.0 - dip
        mult[d0:d1] = seg
    return mult, disc, pid


def _event_series_arrays(events: pd.DataFrame, n, start0, region, cat_id, wh_id, sup_id):
    """Per-series event demand multiplier, lead-time add, and cost multiplier arrays."""
    demand = np.ones(n)
    lead_add = np.zeros(n, dtype=np.int64)
    cost = np.ones(n)
    for ev in events.itertuples(index=False):
        scope = ev.scope
        applies = (
            scope == "all"
            or scope == f"region:{region}"
            or scope == f"category:{cat_id}"
            or scope == f"warehouse:{wh_id}"
            or scope == f"supplier:{sup_id}"
        )
        if not applies:
            continue
        si = max(0, (ev.start_date - start0).days)
        ei = min(n - 1, (ev.end_date - start0).days)
        if ei < si:
            continue
        win = slice(si, ei + 1)
        demand[win] *= ev.demand_mult
        cost[win] *= ev.cost_mult
        lead_add[win] += int(ev.lead_time_add_days)
    return demand, lead_add, cost


def simulate(
    cfg: AppConfig,
    seeds: SeedManager,
    dims: dict[str, pd.DataFrame],
    holiday: pd.DataFrame,
    weather: pd.DataFrame,
    events: pd.DataFrame,
):
    """Run the full simulation. Returns (facts dict, orders DataFrame)."""
    d, inv, fin = cfg.demand, cfg.inventory, cfg.finance
    dates, n, doy, dow, dom, day_idx = _build_time_axes(cfg)
    start0 = dates[0]

    products = dims["dim_product"]
    warehouses = dims["dim_warehouse"]
    suppliers = dims["dim_supplier"].set_index("supplier_id")
    promo = dims["dim_promotion"]

    weekly, monthly, econ = _global_factors(cfg, n, doy, dow, dom, day_idx)
    yearly = _yearly_by_category(cfg, doy)
    hol_hint = _region_series(holiday, "demand_multiplier_hint", cfg.regions, n)
    w_index = _region_series(weather, "weather_index", cfg.regions, n)
    w_regime = _region_series(weather, "weather_regime", cfg.regions, n)
    storm_flood = {r: np.isin(w_regime[r], ["Storm", "Flood"]) for r in cfg.regions}
    sku_promos, cat_promos = _index_promotions(promo, start0, n)

    cat_sign = {i + 1: _WEATHER_SIGN.get(c.seasonality_profile, 0.0) for i, c in enumerate(cfg.categories)}
    cat_wsens = {i + 1: c.weather_sensitivity for i, c in enumerate(cfg.categories)}

    # Accumulators.
    order_rows: list[tuple] = []
    lat_list, op_list, rec_list, sold_list = [], [], [], []
    ret_list, dam_list, shr_list, clo_list = [], [], [], []
    intr_list, ipos_list, sto_list = [], [], []
    sales_frames = []
    series_pid, series_wid = [], []

    for prod in products.itertuples(index=False):
        pid = int(prod.product_id)
        cat_id = int(prod.category_id)
        tier = _TIER_BY_POLICY[prod.reorder_policy]
        r_disp = d.dispersion_by_velocity[tier]
        z = inv.service_z[tier]
        review = inv.review_period_days[tier]
        cost_u = float(prod.unit_cost)
        price_u = float(prod.selling_price)
        sup_id = int(prod.supplier_id_primary)
        sup = suppliers.loc[sup_id]
        mean_L = float(sup.avg_lead_time_days)
        std_L = float(sup.lead_time_std_days)
        quality = float(sup.quality_score)
        delay_prob = float(sup.delay_probability)
        avg_delay = int(sup.avg_delay_days)
        cancel_prob = float(sup.cancellation_probability)
        sup_max = int(sup.max_capacity_per_order)
        sup_mode = str(sup.transportation_mode)
        moq = int(prod.moq)
        max_order = int(prod.max_order_qty)
        perishable = int(prod.shelf_life_days) <= inv.perishable_shelf_life_days
        launch_idx = max(0, (pd.Timestamp(prod.launch_date) - start0).days)
        g_p = float(seeds.rng("trend", pid).uniform(*d.trend_annual))
        trend = (1.0 + g_p) ** (day_idx / 365.0)
        yearly_c = yearly[cat_id]
        # Lifecycle ramp only for SKUs launched after horizon start.
        if launch_idx > 0:
            lifecycle = 1.0 / (1.0 + np.exp(-(day_idx - launch_idx - d.lifecycle_ramp_days / 2) / (d.lifecycle_ramp_days / 6)))
            lifecycle[:launch_idx] = 0.0
        else:
            lifecycle = np.ones(n)
        sku_entries = sku_promos.get(pid, [])

        for w in warehouses.itertuples(index=False):
            wid = int(w.warehouse_id)
            region = w.region
            holding_rate = float(w.holding_cost_rate_annual)

            base = float(prod.base_demand_level) * d.region_factors[region] * d.global_scale
            # Promotions: SKU-level + category-level (region + national).
            entries = list(sku_entries)
            entries += cat_promos.get((cat_id, region), [])
            entries += cat_promos.get((cat_id, None), [])
            pm, pdisc, ppid = _series_promo_arrays(entries, n, d.pull_forward_dip, d.pull_forward_days)
            # Weather factor for this category/region.
            sign = cat_sign[cat_id]
            wfac = 1.0 + d.weather_response * cat_wsens[cat_id] * sign * (2 * w_index[region] - 1)
            wfac = np.where(storm_flood[region], wfac * 0.9, wfac)
            wfac = np.clip(wfac, 0.1, None)
            # Events.
            ev_demand, ev_lead, ev_cost = _event_series_arrays(events, n, start0, region, cat_id, wid, sup_id)

            lam = (
                base * trend * weekly * yearly_c * monthly * econ * lifecycle
                * pm * hol_hint[region] * wfac * ev_demand
            )
            lam = np.clip(lam, 0.0, base * d.lambda_cap)

            rng = seeds.rng("sim", pid, wid)
            p_nb = np.where(lam > 0, r_disp / (r_disp + lam), 1.0)
            d_base = rng.negative_binomial(r_disp, p_nb).astype(np.int64)
            d_base[:launch_idx] = 0

            # Inventory policy parameters (bootstrap on the base draw).
            post = d_base[launch_idx:] if launch_idx < n else d_base
            mean_d = float(post.mean()) if post.size else 0.0
            std_d = float(post.std()) if post.size else 0.0
            sigma_dl = float(np.sqrt(max(0.0, mean_L * std_d**2 + mean_d**2 * std_L**2)))
            ss = z * sigma_dl
            rop = mean_d * mean_L + ss
            h = max(1e-6, cost_u * holding_rate)
            annual_demand = mean_d * 365.0
            eoq = np.sqrt(2 * fin.ordering_cost_per_po * annual_demand / h) if annual_demand > 0 else moq
            q = int(np.clip(eoq, moq, min(max_order, sup_max)))

            out = _run_series(
                n, launch_idx, review, d_base, rop, q, quality, mean_L, std_L,
                delay_prob, avg_delay, cancel_prob, ev_lead, inv, perishable, rng,
                decay_gamma=d.stockout_decay_gamma,
                decay_window=d.stockout_decay_window,
                decay_floor=d.stockout_decay_floor,
                warmup=int(round(ss + mean_d * inv.warmup_cover_days)),
            )
            (lat, op, rec, sold_a, dam, shr, clo, intr, ipos, sto, orders) = out

            lat_list.append(lat); op_list.append(op); rec_list.append(rec); sold_list.append(sold_a)
            ret_list.append(np.zeros(n, np.int64)); dam_list.append(dam); shr_list.append(shr)
            clo_list.append(clo); intr_list.append(intr); ipos_list.append(ipos); sto_list.append(sto)
            series_pid.append(pid); series_wid.append(wid)

            mask = sold_a > 0
            if mask.any():
                idx = np.nonzero(mask)[0]
                eff_price = np.round(price_u * (1.0 - pdisc[idx]), 2)
                sales_frames.append(
                    pd.DataFrame(
                        {
                            "date": dates.to_numpy()[idx],
                            "product_id": pid,
                            "warehouse_id": wid,
                            "units_sold": sold_a[idx],
                            "effective_selling_price": eff_price,
                            "promo_id": np.where(ppid[idx] >= 0, ppid[idx], np.nan),
                            "revenue": np.round(sold_a[idx] * eff_price, 2),
                            "stockout_flag": sto[idx].astype(bool),
                            "channel": "all",
                        }
                    )
                )
            for od in orders:
                arr_date = dates[od[1]] if od[1] < n else pd.NaT
                order_rows.append((dates[od[0]], arr_date, pid, wid, sup_id,
                                   od[2], od[3], od[4], sup_mode, od[5]))

    facts = _assemble_facts(
        dates, n, series_pid, series_wid,
        lat_list, op_list, rec_list, sold_list, ret_list, dam_list, shr_list,
        clo_list, intr_list, ipos_list, sto_list, sales_frames,
    )
    order_cols = ["order_date", "arrival_date", "product_id", "warehouse_id", "supplier_id",
                  "order_qty", "received_qty", "lead_time_days", "mode", "cost_mult"]
    orders_df = pd.DataFrame(order_rows, columns=order_cols)
    return facts, orders_df


def _run_series(n, launch_idx, review, d_base, rop, q, quality, mean_L, std_L,
                delay_prob, avg_delay, cancel_prob, ev_lead, inv, perishable, rng,
                decay_gamma, decay_window, decay_floor, warmup):
    # Pure-Python hot loop: list ops are far cheaper than per-element numpy assignment.
    d_base_l = d_base.tolist()
    ev_lead_l = ev_lead.tolist()
    incoming = [0] * n
    lat = [0] * n; op = [0] * n; rec = [0] * n; sold_a = [0] * n
    dam = [0] * n; shr = [0] * n; clo = [0] * n; intr = [0] * n
    ipos = [0] * n; sto = [0] * n

    gamma_k = (mean_L / std_L) ** 2 if std_L > 0 else 1e6
    gamma_theta = std_L**2 / mean_L if std_L > 0 and mean_L > 0 else 1e-6
    loss_rate = inv.damage_rate_daily + (inv.perishable_spoilage_rate_daily if perishable else 0.0)
    shrink_rate = inv.shrinkage_rate_daily

    on_hand = int(max(0, warmup))
    on_order = 0
    so_ring = [0] * decay_window
    so_sum = 0
    ptr = 0
    win = decay_window
    orders: list[tuple] = []
    defect_prob = 1.0 - quality  # quality is a defect probability, not a per-order haircut
    # Pre-draw one uniform per day; gamma is drawn lazily only when an order fires.
    reorder_rolls = rng.random(n)

    for t in range(n):
        opening = on_hand
        r = incoming[t]
        if r:
            on_hand += r
            on_order -= r

        if t < launch_idx:
            demand = 0
        else:
            f_soh = 1.0 - decay_gamma * (so_sum / win)
            f_soh = max(f_soh, decay_floor)
            demand = int(d_base_l[t] * f_soh + 0.5)

        sold = min(demand, on_hand)
        on_hand -= sold
        damaged = int(on_hand * loss_rate)
        shrink = int(on_hand * shrink_rate)
        if damaged + shrink > on_hand:
            shrink = on_hand - damaged
            shrink = max(shrink, 0)
        on_hand -= damaged + shrink
        stockout = 1 if demand > sold else 0

        position = on_hand + on_order
        lat[t] = demand; op[t] = opening; rec[t] = r; sold_a[t] = sold
        dam[t] = damaged; shr[t] = shrink; clo[t] = on_hand
        intr[t] = on_order; ipos[t] = position; sto[t] = stockout

        so_sum += stockout - so_ring[ptr]
        so_ring[ptr] = stockout
        ptr += 1
        if ptr == win:
            ptr = 0

        if position <= rop and t % review == 0 and reorder_rolls[t] >= cancel_prob:
            lead = float(rng.gamma(gamma_k, gamma_theta))
            if rng.random() < delay_prob:
                lead += int(rng.integers(1, avg_delay if avg_delay > 1 else 2))
            lead += ev_lead_l[t]
            lead = int(lead + 0.5)
            lead = max(lead, 1)
            # Full receipt normally; a defective batch (prob = 1 - quality) is partial.
            if rng.random() < defect_prob:
                q_recv = int(q * (0.70 + 0.25 * rng.random()) + 0.5)
            else:
                q_recv = q
            arr = t + lead
            if arr < n:
                incoming[arr] += q_recv
            on_order += q_recv
            orders.append((t, arr, q, q_recv, lead, 1.0))

    i64 = np.int64
    return (np.asarray(lat, i64), np.asarray(op, i64), np.asarray(rec, i64),
            np.asarray(sold_a, i64), np.asarray(dam, i64), np.asarray(shr, i64),
            np.asarray(clo, i64), np.asarray(intr, i64), np.asarray(ipos, i64),
            np.asarray(sto, np.int8), orders)


def _assemble_facts(dates, n, series_pid, series_wid, lat_list, op_list, rec_list,
                    sold_list, ret_list, dam_list, shr_list, clo_list, intr_list,
                    ipos_list, sto_list, sales_frames):
    n_series = len(series_pid)
    pid_col = np.repeat(np.asarray(series_pid, np.int64), n)
    wid_col = np.repeat(np.asarray(series_wid, np.int64), n)
    date_col = np.tile(dates.to_numpy(), n_series)

    demand_truth = pd.DataFrame(
        {"date": date_col, "product_id": pid_col, "warehouse_id": wid_col,
         "latent_demand": np.concatenate(lat_list)}
    )
    inventory = pd.DataFrame(
        {
            "date": date_col, "product_id": pid_col, "warehouse_id": wid_col,
            "opening_stock": np.concatenate(op_list),
            "received": np.concatenate(rec_list),
            "sold": np.concatenate(sold_list),
            "returned": np.concatenate(ret_list),
            "damaged": np.concatenate(dam_list),
            "shrinkage": np.concatenate(shr_list),
            "closing_stock": np.concatenate(clo_list),
            "in_transit": np.concatenate(intr_list),
            "inventory_position": np.concatenate(ipos_list),
            "stockout_flag": np.concatenate(sto_list).astype(bool),
        }
    )
    if sales_frames:
        sales = pd.concat(sales_frames, ignore_index=True)
    else:
        sales = pd.DataFrame(
            columns=["date", "product_id", "warehouse_id", "units_sold",
                     "effective_selling_price", "promo_id", "revenue", "stockout_flag", "channel"]
        )
    return {
        "fact_demand_truth": demand_truth,
        "fact_sales": sales,
        "fact_inventory_snapshot": inventory,
    }
