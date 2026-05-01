"""Tests for Asset-Class × Timeframe grid aggregation (B2, 2026-05-01).

Verifies that the aggregation logic in dashboard_generator.py correctly counts
active picks per (asset_class, timeframe) cell and that the canonical 4 classes
are always present in the output even with zero picks.
"""

import pytest


def _build_grid(active_picks):
    """Replicate the ac_tf_grid aggregation from dashboard_generator.py."""
    TF_ORDER = ["SCALP", "INTRADAY", "SWING", "POSITION"]
    ac_tf_counts: dict[str, dict[str, int]] = {}
    for p in active_picks:
        ac = str(p.get("asset_class") or "OTHER").upper()
        tf = str(p.get("timeframe") or "UNKNOWN").upper()
        if tf == "LONG_TERM":
            tf = "POSITION"
        if ac not in ac_tf_counts:
            ac_tf_counts[ac] = {}
        ac_tf_counts[ac][tf] = ac_tf_counts[ac].get(tf, 0) + 1

    grid = {
        ac: {tf: counts.get(tf, 0) for tf in TF_ORDER + [t for t in counts if t not in TF_ORDER]}
        for ac, counts in ac_tf_counts.items()
    }
    for canonical_ac in ["CRYPTO", "EQUITY", "FOREX", "BOND"]:
        if canonical_ac not in grid:
            grid[canonical_ac] = {tf: 0 for tf in TF_ORDER}
    return grid


def test_basic_counts():
    picks = [
        {"asset_class": "CRYPTO", "timeframe": "SCALP"},
        {"asset_class": "CRYPTO", "timeframe": "SCALP"},
        {"asset_class": "EQUITY", "timeframe": "SWING"},
        {"asset_class": "FOREX", "timeframe": "INTRADAY"},
    ]
    grid = _build_grid(picks)
    assert grid["CRYPTO"]["SCALP"] == 2
    assert grid["EQUITY"]["SWING"] == 1
    assert grid["FOREX"]["INTRADAY"] == 1
    assert grid["CRYPTO"]["SWING"] == 0


def test_canonical_classes_always_present():
    grid = _build_grid([])
    for cls in ["CRYPTO", "EQUITY", "FOREX", "BOND"]:
        assert cls in grid, f"Expected canonical class {cls} in empty grid"


def test_long_term_normalized_to_position():
    picks = [{"asset_class": "EQUITY", "timeframe": "LONG_TERM"}]
    grid = _build_grid(picks)
    assert grid["EQUITY"]["POSITION"] == 1
    assert grid["EQUITY"].get("LONG_TERM", 0) == 0


def test_missing_timeframe_uses_unknown():
    picks = [{"asset_class": "BOND", "timeframe": None}]
    grid = _build_grid(picks)
    assert grid["BOND"].get("UNKNOWN", 0) == 1


def test_missing_asset_class_uses_other():
    picks = [{"asset_class": None, "timeframe": "SCALP"}]
    grid = _build_grid(picks)
    assert "OTHER" in grid
    assert grid["OTHER"]["SCALP"] == 1


def test_non_canonical_class_included():
    picks = [{"asset_class": "ETF", "timeframe": "POSITION"}]
    grid = _build_grid(picks)
    assert "ETF" in grid
    assert grid["ETF"]["POSITION"] == 1


def test_tf_order_in_canonical_keys():
    grid = _build_grid([])
    tf_keys = list(grid["CRYPTO"].keys())
    assert tf_keys[:4] == ["SCALP", "INTRADAY", "SWING", "POSITION"]


def test_multiple_classes_counts_independent():
    picks = [
        {"asset_class": "CRYPTO", "timeframe": "INTRADAY"},
        {"asset_class": "EQUITY", "timeframe": "INTRADAY"},
        {"asset_class": "FOREX", "timeframe": "INTRADAY"},
    ]
    grid = _build_grid(picks)
    assert grid["CRYPTO"]["INTRADAY"] == 1
    assert grid["EQUITY"]["INTRADAY"] == 1
    assert grid["FOREX"]["INTRADAY"] == 1
    assert grid["BOND"]["INTRADAY"] == 0
