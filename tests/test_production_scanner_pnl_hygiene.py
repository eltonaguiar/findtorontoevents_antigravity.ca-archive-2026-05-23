"""Smoke test for alpha_engine/production_scanner.py pnl_pct hygiene fix.

Regression guard for the backwards `|v|>1 -> /100` heuristic at
production_scanner.py:562. The fix delegates to
audit_trail.closed_picks_hygiene.normalize_pnl_units (per-source median
detection). See docs/PNL_PCT_CONSUMER_AUDIT_2026-04-11.md.
"""
from __future__ import annotations

import os

# Production_scanner redirects stdout/stderr on import unless GITHUB_ACTIONS
# is set. Force the GH-Actions branch so the test runner's stdout stays intact.
os.environ.setdefault("GITHUB_ACTIONS", "true")

import pytest  # noqa: E402


def test_normalize_pnl_format_converts_percent_form_in_zero_one_band():
    from alpha_engine.production_scanner import normalize_pnl_format

    picks = [
        {"source_system": "src_a", "symbol": "BTC", "pnl_pct": 0.50},
        {"source_system": "src_a", "symbol": "ETH", "pnl_pct": -0.48},
        {"source_system": "src_a", "symbol": "SOL", "pnl_pct": 0.46},
        {"source_system": "src_a", "symbol": "XRP", "pnl_pct": -0.52},
        {"source_system": "src_a", "symbol": "ADA", "pnl_pct": 0.40},
    ]
    out = normalize_pnl_format(picks)
    assert len(out) == 5
    for p in out:
        assert abs(p["pnl_pct"]) < 0.01, (
            f"expected fraction form after normalization, got {p['pnl_pct']}"
        )
        assert "pnl_pct_raw" in p and abs(p["pnl_pct_raw"]) > 0.3


def test_normalize_pnl_format_leaves_fraction_form_alone():
    from alpha_engine.production_scanner import normalize_pnl_format

    picks = [
        {"source_system": "frac_src", "symbol": "BTC", "pnl_pct": 0.021},
        {"source_system": "frac_src", "symbol": "ETH", "pnl_pct": -0.015},
        {"source_system": "frac_src", "symbol": "SOL", "pnl_pct": 0.008},
    ]
    originals = [p["pnl_pct"] for p in picks]
    out = normalize_pnl_format(picks)
    assert [p["pnl_pct"] for p in out] == originals
    for p in out:
        assert "pnl_pct_raw" not in p
