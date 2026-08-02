"""Streamlit executive dashboard. Run: streamlit run src/dfai/dashboard/app.py"""

from __future__ import annotations

import os

import pandas as pd
import plotly.express as px
import streamlit as st

from dfai.dashboard import data as D

st.set_page_config(page_title="DemandForecastingAI", layout="wide")
DATA_DIR = os.environ.get("DFAI_DATA", "synthetic_data/v0.3")

st.title("Intelligent Demand Forecasting & Inventory Optimization")
st.caption(f"Data source: {DATA_DIR}")

kpi = D.kpi_summary(DATA_DIR)
tab_exec, tab_fc, tab_inv, tab_rec = st.tabs(
    ["Executive", "Forecast", "Inventory", "Recommendations"])

with tab_exec:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Revenue / yr", f"₹{kpi.get('revenue_per_year_cr', '—')} Cr")
    c2.metric("Forecast WAPE", kpi.get("forecast_wape", "—"),
              f"{kpi.get('forecast_improvement_pct', 0)}% vs seasonal-naive")
    c3.metric("Holding cost", f"-{kpi.get('holding_cost_reduction_pct', 0)}%")
    c4.metric("Validation", kpi.get("validation_verdict", "—"))
    if kpi.get("abc_distribution"):
        left, right = st.columns(2)
        left.plotly_chart(px.bar(x=list(kpi["abc_distribution"]), y=list(kpi["abc_distribution"].values()),
                                 title="ABC classes", labels={"x": "class", "y": "SKUs"}),
                          use_container_width=True)
        right.plotly_chart(px.bar(x=list(kpi["xyz_distribution"]), y=list(kpi["xyz_distribution"].values()),
                                  title="XYZ classes", labels={"x": "class", "y": "SKUs"}),
                           use_container_width=True)

with tab_fc:
    options = D.series_options(DATA_DIR)
    if options:
        choice = st.selectbox("Series (product, warehouse)", options,
                              format_func=lambda t: f"product {t[0]} @ warehouse {t[1]}")
        series = D.forecast_series(DATA_DIR, choice[0], choice[1])
        long = series.melt("date", ["sold", "forecast"], "kind", "units")
        st.plotly_chart(px.line(long, x="date", y="units", color="kind",
                                title="Actual vs forecast"), use_container_width=True)
    else:
        st.info("No forecast predictions found. Run: python -m dfai.forecasting.run")

with tab_inv:
    base, opt = kpi.get("inventory_baseline"), kpi.get("inventory_optimized")
    if base and opt:
        comp = pd.DataFrame({"policy": ["baseline", "optimized"],
                             "holding_cost_cr": [base["holding_cost_cr"], opt["holding_cost_cr"]],
                             "working_capital_cr": [base["working_capital_cr"], opt["working_capital_cr"]],
                             "fill_rate": [base["fill_rate"], opt["fill_rate"]]})
        st.dataframe(comp, use_container_width=True)
        st.plotly_chart(px.bar(comp, x="policy", y=["holding_cost_cr", "working_capital_cr"],
                               barmode="group", title="Baseline vs optimized (₹ Cr)"),
                        use_container_width=True)
    else:
        st.info("No inventory report. Run: python -m dfai.inventory.run")

with tab_rec:
    action = st.radio("Action", ["Order", "Reduce", "Hold"], horizontal=True)
    recs = D.recommendations(DATA_DIR, limit=25, action=action)
    if not recs.empty:
        st.dataframe(recs, use_container_width=True)
    else:
        st.info("No recommendations. Run: python -m dfai.recommend.run")
