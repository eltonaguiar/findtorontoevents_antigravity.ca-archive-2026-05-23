"""B2 (2026-05-01) — Asset-Class × Timeframe grid payload aggregation tests.

Covers _build_asset_class_timeframe_grid() in audit_trail/dashboard_generator.py.
"""
import os
import sys

REPO_ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, REPO_ROOT)

from audit_trail.dashboard_generator import _build_asset_class_timeframe_grid


CANONICAL_CLASSES = ["CRYPTO", "EQUITY", "FOREX", "BOND", "ETF", "COMMODITY"]
CANONICAL_TFS = ["SCALP", "INTRADAY", "SWING", "POSITION"]

SAMPLE_PICKS = [
    {"asset_class": "CRYPTO", "timeframe": "INTRADAY"},
    {"asset_class": "CRYPTO", "timeframe": "INTRADAY"},
    {"asset_class": "CRYPTO", "timeframe": "SWING"},
    {"asset_class": "EQUITY", "trade_timeframe": "POSITION"},
    {"asset_class": "EQUITY", "timeframe": "INTRADAY"},
    {"asset_class": "FOREX", "timeframe": "SCALP"},
]


def test_returns_all_canonical_classes():
    r = _build_asset_class_timeframe_grid(SAMPLE_PICKS)
    assert r["asset_classes"] == CANONICAL_CLASSES


def test_returns_canonical_timeframes():
    r = _build_asset_class_timeframe_grid(SAMPLE_PICKS)
    assert r["timeframes"] == CANONICAL_TFS


def test_counts_correctly():
    r = _build_asset_class_timeframe_grid(SAMPLE_PICKS)
    assert r["grid"]["CRYPTO"]["INTRADAY"] == 2
    assert r["grid"]["CRYPTO"]["SWING"] == 1
    assert r["grid"]["EQUITY"]["POSITION"] == 1
    assert r["grid"]["FOREX"]["SCALP"] == 1


def test_trade_timeframe_fallback():
    """pick.trade_timeframe used when pick.timeframe is absent."""
    picks = [{"asset_class": "BOND", "trade_timeframe": "POSITION"}]
    r = _build_asset_class_timeframe_grid(picks)
    assert r["grid"]["BOND"]["POSITION"] == 1


def test_empty_lanes_populated():
    r = _build_asset_class_timeframe_grid(SAMPLE_PICKS)
    # BOND has no picks → all 4 TF lanes empty
    bond_empty = [e for e in r["empty_lanes"] if e["asset_class"] == "BOND"]
    assert len(bond_empty) == 4


def test_empty_lanes_not_populated_for_present_cell():
    r = _build_asset_class_timeframe_grid(SAMPLE_PICKS)
    not_empty = [e for e in r["empty_lanes"] if e["asset_class"] == "CRYPTO" and e["timeframe"] == "INTRADAY"]
    assert not_empty == [], "CRYPTO|INTRADAY should not be in empty_lanes (2 picks)"


def test_empty_picks_list():
    r = _build_asset_class_timeframe_grid([])
    # All 6×4 cells are empty
    assert len(r["empty_lanes"]) == len(CANONICAL_CLASSES) * len(CANONICAL_TFS)
    assert r["total_active"] == 0


def test_none_picks():
    r = _build_asset_class_timeframe_grid(None)
    assert r["total_active"] == 0
    assert r["grid"]["CRYPTO"]["SCALP"] == 0


def test_grid_keys_complete():
    r = _build_asset_class_timeframe_grid(SAMPLE_PICKS)
    for ac in CANONICAL_CLASSES:
        assert ac in r["grid"], f"{ac} missing from grid"
        for tf in CANONICAL_TFS:
            assert tf in r["grid"][ac], f"{ac}|{tf} missing from grid"


def test_total_active():
    r = _build_asset_class_timeframe_grid(SAMPLE_PICKS)
    assert r["total_active"] == len(SAMPLE_PICKS)
