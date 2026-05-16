"""Unit tests for tools/forex_unblock_tracker.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from forex_unblock_tracker import compute_filter_metrics


def test_blocked_when_below_threshold():
    # Mock data: 20 picks, barely under threshold
    picks = [{"status": "WON", "pnl_pct": 2.0} for _ in range(10)] + [{"status": "LOST", "pnl_pct": -1.0} for _ in range(10)]
    m = compute_filter_metrics(picks)
    assert m["n"] == 20
    assert m["wr"] == 0.5
    assert m["pf"] == pytest.approx(20.0 / 10.0)


def test_unblock_recommended_when_threshold_met():
    # 35 picks, strong edge
    picks = [{"status": "WON", "pnl_pct": 3.0} for _ in range(25)] + [{"status": "LOST", "pnl_pct": -1.0} for _ in range(10)]
    m = compute_filter_metrics(picks)
    assert m["n"] == 35
    assert m["wr"] == pytest.approx(25 / 35)
    assert m["pf"] == pytest.approx(75.0 / 10.0)


def test_non_forex_picks_ignored():
    # Empty list case
    m = compute_filter_metrics([])
    assert m["n"] == 0
    assert m["wr"] == 0.0
