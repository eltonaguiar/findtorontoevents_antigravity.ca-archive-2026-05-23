"""Tests for _build_ac_timeframe_grid in audit_trail.dashboard_generator (B2)."""
from __future__ import annotations

import pytest

from audit_trail.dashboard_generator import (
    _build_ac_timeframe_grid,
    _STANDARD_ASSET_CLASSES,
    _STANDARD_TIMEFRAMES,
)


def test_empty_picks_returns_all_zeros():
    grid = _build_ac_timeframe_grid([])
    for ac in _STANDARD_ASSET_CLASSES:
        assert ac in grid
        for tf in _STANDARD_TIMEFRAMES:
            assert grid[ac][tf] == 0


def test_counts_increment_correctly():
    picks = [
        {"asset_class": "CRYPTO", "trade_timeframe": "INTRADAY"},
        {"asset_class": "CRYPTO", "trade_timeframe": "INTRADAY"},
        {"asset_class": "CRYPTO", "trade_timeframe": "SWING"},
        {"asset_class": "EQUITY", "trade_timeframe": "SWING"},
    ]
    grid = _build_ac_timeframe_grid(picks)
    assert grid["CRYPTO"]["INTRADAY"] == 2
    assert grid["CRYPTO"]["SWING"] == 1
    assert grid["EQUITY"]["SWING"] == 1
    # Standard empty lanes stay zero
    assert grid["FOREX"]["SCALP"] == 0
    assert grid["BOND"]["POSITION"] == 0


def test_standard_asset_classes_always_present():
    picks = [{"asset_class": "CRYPTO", "trade_timeframe": "SCALP"}]
    grid = _build_ac_timeframe_grid(picks)
    for ac in _STANDARD_ASSET_CLASSES:
        assert ac in grid, f"Standard asset class {ac} missing from grid"


def test_standard_timeframes_always_present():
    picks = [{"asset_class": "EQUITY", "trade_timeframe": "SWING"}]
    grid = _build_ac_timeframe_grid(picks)
    for ac in grid:
        for tf in _STANDARD_TIMEFRAMES:
            assert tf in grid[ac], f"Standard timeframe {tf} missing from grid[{ac}]"


def test_extra_asset_class_added():
    picks = [{"asset_class": "ETF", "trade_timeframe": "SWING"}]
    grid = _build_ac_timeframe_grid(picks)
    assert "ETF" in grid
    assert grid["ETF"]["SWING"] == 1
    # Standard TFs are seeded even for non-standard AC
    for tf in _STANDARD_TIMEFRAMES:
        assert tf in grid["ETF"]


def test_extra_timeframe_added():
    picks = [{"asset_class": "CRYPTO", "trade_timeframe": "LONG_TERM"}]
    grid = _build_ac_timeframe_grid(picks)
    assert grid["CRYPTO"]["LONG_TERM"] == 1


def test_missing_fields_default_gracefully():
    picks = [
        {"asset_class": None, "trade_timeframe": None},
        {"asset_class": "", "trade_timeframe": ""},
        {},
    ]
    grid = _build_ac_timeframe_grid(picks)
    # Should not raise; defaults to UNKNOWN / SWING
    assert isinstance(grid, dict)


def test_all_standard_positions_covered():
    picks = [
        {"asset_class": ac, "trade_timeframe": tf}
        for ac in _STANDARD_ASSET_CLASSES
        for tf in _STANDARD_TIMEFRAMES
    ]
    grid = _build_ac_timeframe_grid(picks)
    for ac in _STANDARD_ASSET_CLASSES:
        for tf in _STANDARD_TIMEFRAMES:
            assert grid[ac][tf] == 1
