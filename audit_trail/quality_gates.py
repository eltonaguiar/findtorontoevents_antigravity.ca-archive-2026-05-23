"""
Quality Gates for Audit Dashboard Picks

This module implements the filtering logic to ensure only high-quality,
tradeable picks appear on findtorontoevents.ca/audit

Usage:
    from audit_trail.quality_gates import passes_active_gate, passes_smart_gate

    if passes_active_gate(pick):
        active_picks.append(pick)

Optional strict data-quality mode (off by default): set environment variable
``AUDIT_PICK_SANITY_GATE=1`` to reject picks that fail ``audit_trail.pick_sanity``
after normal trade-geometry checks. Prediction-market rows are exempt (same as
geometry skip list).

    if passes_smart_gate(pick):
        smart_picks.append(pick)
"""