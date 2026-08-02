"""Module 6 — Inventory optimization (Phase E, v0.8).

Closes the loop forecast -> decision -> business KPI in currency. Sizes safety stock
from the forecast-error distribution (optimized) vs. historical demand variability
(baseline), simulates both policies over the hold-out with actual demand, and reports
service level, holding cost, stockout cost, and total cost in INR.
"""
