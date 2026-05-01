"""Tests for tools/slippage_stress_test.py (B14)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.slippage_stress_test import (
    estimate_slippage_pct,
    stress_test_pick,
    run,
    _lookup_adv,
    _ADV_TIERS,
)


# ---------------------------------------------------------------------------
# estimate_slippage_pct
# ---------------------------------------------------------------------------


def test_slippage_increases_with_spike_mult():
    base = estimate_slippage_pct(10_000, 1_000_000_000)
    spiked = estimate_slippage_pct(10_000, 1_000_000_000, spike_mult=2.0)
    assert spiked > base


def test_slippage_decreases_with_larger_adv():
    big = estimate_slippage_pct(10_000, 1_000_000_000)
    small = estimate_slippage_pct(10_000, 5_000_000)
    assert small > big


def test_slippage_increases_with_order_size():
    s1 = estimate_slippage_pct(10_000, 100_000_000)
    s2 = estimate_slippage_pct(100_000, 100_000_000)
    assert s2 > s1


def test_slippage_is_positive():
    s = estimate_slippage_pct(10_000, 500_000_000)
    assert s > 0.0


def test_slippage_small_cap_is_high():
    s = estimate_slippage_pct(10_000, 5_000_000, spike_mult=2.0)
    # Small-cap 2× spike: expect > 1% total slippage
    assert s > 0.01


# ---------------------------------------------------------------------------
# _lookup_adv
# ---------------------------------------------------------------------------


def test_lookup_adv_btc():
    assert _lookup_adv("BTC", {}) == _ADV_TIERS["BTC"]


def test_lookup_adv_btcusdt_normalised():
    assert _lookup_adv("BTCUSDT", {}) == _ADV_TIERS["BTC"]


def test_lookup_adv_usd_suffix_normalised():
    assert _lookup_adv("BTC-USD", {}) == _ADV_TIERS["BTC"]


def test_lookup_adv_unknown_returns_small_cap():
    from tools.slippage_stress_test import _DEFAULT_ADV_SMALL_CAP
    assert _lookup_adv("OBSCURE999", {}) == _DEFAULT_ADV_SMALL_CAP


def test_lookup_adv_override_takes_priority():
    assert _lookup_adv("BTC", {"BTC": 999.0}) == 999.0


# ---------------------------------------------------------------------------
# stress_test_pick
# ---------------------------------------------------------------------------


def _make_pick(symbol="BTC", entry=50000.0, tp=55000.0, sl=47500.0):
    return {"symbol": symbol, "entry_price": entry, "take_profit": tp, "stop_loss": sl}


def test_stress_pick_has_required_keys():
    result = stress_test_pick(_make_pick(), 10_000, {}, spike_mult=2.0)
    for k in ("symbol", "slip_normal_pct", "slip_spike_pct", "edge_survives_normal",
              "edge_survives_spike", "net_tp_normal_pct", "net_sl_normal_pct"):
        assert k in result, f"Missing key: {k}"


def test_stress_pick_btc_edge_survives_normal():
    # BTC: 10% TP, 5% SL, $10K order → slippage tiny
    result = stress_test_pick(_make_pick("BTC", 50000, 55000, 47500), 10_000, {})
    assert result["edge_survives_normal"] is True


def test_stress_pick_btc_edge_survives_spike():
    result = stress_test_pick(_make_pick("BTC", 50000, 55000, 47500), 10_000, {}, spike_mult=2.0)
    assert result["edge_survives_spike"] is True


def test_stress_pick_small_cap_large_order_may_fail():
    # OBSCURE999 with $1M order: extreme slippage → edge should NOT survive spike
    pick = {"symbol": "OBSCURE999", "entry_price": 1.0, "take_profit": 1.02, "stop_loss": 0.99}
    result = stress_test_pick(pick, 1_000_000, {}, spike_mult=2.0)
    # 2% TP minus large slippage: may not survive
    if result["net_tp_spike_pct"] is not None:
        assert result["edge_survives_spike"] == (result["net_tp_spike_pct"] > 0)


def test_stress_pick_missing_tp_sl_handled():
    pick = {"symbol": "ETH", "entry_price": 3000.0}
    result = stress_test_pick(pick, 10_000, {})
    assert result["net_tp_normal_pct"] is None
    assert result["net_sl_normal_pct"] is None
    assert result["edge_survives_normal"] is False


def test_stress_pick_spike_slip_gt_normal():
    result = stress_test_pick(_make_pick(), 10_000, {}, spike_mult=2.0)
    assert result["slip_spike_pct"] > result["slip_normal_pct"]


# ---------------------------------------------------------------------------
# run()
# ---------------------------------------------------------------------------


def test_run_empty_picks(tmp_path):
    fp = tmp_path / "picks.json"
    fp.write_text(json.dumps({"picks": []}), encoding="utf-8")
    out = run(fp, order_size_usd=10_000, spike_mult=2.0)
    assert out["summary"]["n_picks"] == 0
    assert out["summary"]["pct_survives_spike"] == 0.0


def test_run_list_picks(tmp_path):
    picks = [
        {"symbol": "BTC", "entry_price": 50000, "take_profit": 55000, "stop_loss": 47500},
        {"symbol": "ETH", "entry_price": 3000, "take_profit": 3300, "stop_loss": 2850},
    ]
    fp = tmp_path / "picks.json"
    fp.write_text(json.dumps(picks), encoding="utf-8")
    out = run(fp, order_size_usd=10_000, spike_mult=2.0)
    assert out["summary"]["n_picks"] == 2
    assert out["summary"]["n_edge_survives_spike"] >= 0


def test_run_writes_output_file(tmp_path):
    picks = [{"symbol": "SOL", "entry_price": 150.0, "take_profit": 165.0, "stop_loss": 142.5}]
    fp = tmp_path / "picks.json"
    fp.write_text(json.dumps(picks), encoding="utf-8")
    out_path = tmp_path / "out.json"
    run(fp, order_size_usd=5_000, spike_mult=2.0, out_path=out_path)
    assert out_path.exists()
    loaded = json.loads(out_path.read_text())
    assert loaded["summary"]["n_picks"] == 1


def test_run_adv_overrides_applied(tmp_path):
    picks = [{"symbol": "BTC", "entry_price": 50000, "take_profit": 55000, "stop_loss": 47500}]
    fp = tmp_path / "picks.json"
    fp.write_text(json.dumps(picks), encoding="utf-8")
    # Override BTC ADV to tiny amount → big slippage
    out = run(fp, order_size_usd=10_000, spike_mult=2.0, adv_overrides={"BTC": 1_000.0})
    assert out["picks"][0]["slip_spike_pct"] > 1.0  # > 1% slippage with tiny ADV


def test_run_report_structure(tmp_path):
    picks = [{"symbol": "LINK", "entry_price": 15.0, "take_profit": 16.5, "stop_loss": 14.0}]
    fp = tmp_path / "picks.json"
    fp.write_text(json.dumps(picks), encoding="utf-8")
    out = run(fp)
    for k in ("generated_at", "input_path", "parameters", "summary", "picks"):
        assert k in out
    for k in ("n_picks", "n_edge_survives_normal", "n_edge_survives_spike",
              "pct_survives_normal", "pct_survives_spike",
              "avg_slip_normal_pct", "avg_slip_spike_pct"):
        assert k in out["summary"]
