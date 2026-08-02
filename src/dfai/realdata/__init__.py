"""Phase F — Generalization / real-data validation (Document 1 Phase F).

Runs the *frozen* forecasting pipeline on a second, independently-generated dataset
(different seed) to show the architecture generalizes beyond a single data instance,
and provides an adapter that maps an external real retail dataset onto the platform
schema so the identical pipeline can consume it ("swap only the data source").
"""
