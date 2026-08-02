"""Module 4 — Feature engineering (Phase D, v0.6).

Builds a leakage-safe feature matrix on the dense (product x warehouse x day) grid:
calendar, static SKU attributes, holiday + weather covariates, and lag/rolling
statistics of past observed sales. All time-dependent features use strictly past
information (shifted), so there is no target leakage.
"""
