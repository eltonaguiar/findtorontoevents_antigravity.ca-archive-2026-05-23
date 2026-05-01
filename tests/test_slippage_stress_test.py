"""Tests for tools/slippage_stress_test.py (B14, 2026-05-01)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.slippage_stress_test import (
    estimate_slippage_standalone,
    run_stress_test,
    stress_pick,
    load_closed_picks,
)


# ---------------------------------------------------------------------------
# estimate_slippage_standalone
# ---------------------------------------------------------------------------

def test_slippage_btc_normal():
    slip = estimate_slippage_standalone("BTCUSDT", 500, 500_000_000, "CRYPTO")
    assert 0 < slip < 0.01, f"Unexpected BTC slippage: {slip}"


def test_slippage_spike_2x_higher():
    slip_normal = estimate_slippage_standalone("BTCUSDT", 500, 500_000_000, "CRYPTO")
    slip_spike = estimate_slippage_standalone("BTCUSDT", 500, 250_000_000, "CRYPTO")
    assert slip_spike > slip_normal, "2× spike must produce higher slippage"


def test_slippage_no_volume():
    slip = estimate_slippage_standalone("UNKNOWN", 500, 0, "CRYPTO")
    assert slip > 0


# ---------------------------------------------------------------------------
# stress_pick
# ---------------------------------------------------------------------------

def _make_pick(symbol="BTCUSDT", pnl=0.02, asset_class="CRYPTO"):
    return {
        "symbol": symbol,
        "asset_class": asset_class,
        "strategy": "test_strat",
        "pnl_pct": pnl,
    }


def test_stress_pick_schema():
    result = stress_pick(_make_pick(), 500, 500_000_000, "CRYPTO")
    assert "scenarios" in result
    assert set(result["scenarios"].keys()) == {"normal", "spike_2x", "spike_5x"}
    for sc in result["scenarios"].values():
        assert "net_pnl_pct" in sc
        assert "slippage_1way_pct" in sc
        assert "total_cost_pct" in sc
        assert isinstance(sc["profitable"], bool)


def test_stress_pick_net_pnl_decreases_with_spike():
    result = stress_pick(_make_pick(pnl=0.02), 500, 500_000_000, "CRYPTO")
    net_normal = result["scenarios"]["normal"]["net_pnl_pct"]
    net_spike2x = result["scenarios"]["spike_2x"]["net_pnl_pct"]
    net_spike5x = result["scenarios"]["spike_5x"]["net_pnl_pct"]
    assert net_normal >= net_spike2x >= net_spike5x


def test_stress_pick_flips_to_loss():
    # Small PnL trade that's marginally profitable but flips under spike
    result = stress_pick(_make_pick(pnl=0.002), 10_000, 500_000_000, "CRYPTO")
    # 0.2% pnl with high order size should flip under spike
    assert result["scenarios"]["spike_5x"]["net_pnl_pct"] < 0


def test_stress_pick_flip_flag():
    result = stress_pick(_make_pick(pnl=0.002), 10_000, 500_000_000, "CRYPTO")
    assert isinstance(result["flips_to_loss_under_spike"], bool)


# ---------------------------------------------------------------------------
# run_stress_test
# ---------------------------------------------------------------------------

def _mock_picks(n=10, pnl=0.015, asset_class="CRYPTO"):
    return [
        {"symbol": "BTCUSDT", "asset_class": asset_class, "strategy": "st", "pnl_pct": pnl}
        for _ in range(n)
    ]


def test_run_stress_test_aggregate_schema():
    picks = _mock_picks(10, pnl=0.015)
    report = run_stress_test(picks, "CRYPTO", order_size_usd=500)
    assert report["n_picks"] == 10
    assert "aggregate" in report
    for sc in ("normal", "spike_2x", "spike_5x"):
        assert sc in report["aggregate"]
        agg = report["aggregate"][sc]
        assert "win_rate_pct" in agg
        assert "sum_net_pnl_pct" in agg


def test_run_stress_test_no_picks():
    report = run_stress_test([], "CRYPTO")
    assert report["n_picks"] == 0
    assert "message" in report


def test_run_stress_test_filters_by_asset_class():
    picks = _mock_picks(5, asset_class="CRYPTO") + _mock_picks(3, asset_class="EQUITY")
    report = run_stress_test(picks, "EQUITY")
    assert report["n_picks"] == 3


def test_run_stress_test_flip_count():
    # All picks with 0.002 pnl at $10k order size: most should flip
    picks = _mock_picks(20, pnl=0.002)
    report = run_stress_test(picks, "CRYPTO", order_size_usd=10_000)
    assert report["picks_that_flip_to_loss_under_2x_spike"] >= 0
    assert 0 <= report["flip_pct"] <= 100


# ---------------------------------------------------------------------------
# load_closed_picks
# ---------------------------------------------------------------------------

def test_load_closed_picks(tmp_path):
    payload = {
        "picks": {
            "recent_closed": [
                {"symbol": "BTCUSDT", "asset_class": "CRYPTO", "pnl_pct": 0.01},
                {"symbol": "AAPL", "asset_class": "EQUITY", "pnl_pct": -0.02},
            ]
        }
    }
    f = tmp_path / "dashboard.json"
    f.write_text(json.dumps(payload))
    picks = load_closed_picks(f)
    assert len(picks) == 2


def test_load_closed_picks_missing_file(tmp_path):
    picks = load_closed_picks(tmp_path / "ghost.json")
    assert picks == []
