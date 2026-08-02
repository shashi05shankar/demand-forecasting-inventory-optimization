"""Module 2 — Data Validation (Document 4, v0.4).

A scored, fail-fast validation gate over the generator output. Six layers:
L1 schema, L2 business invariants, L3 cross-table, L4 statistical, L5 defect-recovery
scoring (precision/recall vs the generator's defect log), L6 ground-truth governance.
"""
