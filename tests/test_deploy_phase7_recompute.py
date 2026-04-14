"""
Tests for the 2026-04-14 stale-pick recompute fix in
alpha_engine/deploy_phase7_picks.py.

These tests never touch the network — fetch_live_quote is replaced with
an injected lambda. Covers:
- Symbol classification (crypto vs equity)
- _to_kucoin_symbol / _split_base_quote helpers
- recompute_levels_at_live math and stale-pick detection
- build_deployment_plan end-to-end with a mock live_quote_fn
"""

import pytest

from alpha_engine.deploy_phase7_picks import (
    _is_crypto_symbol,
    _to_kucoin_symbol,
    _split_base_quote,
    recompute_levels_at_live,
    build_deployment_plan,
    STALE_PICK_DRIFT_MAX_PCT,
)


# ────────────────────────────────────────────────────────────────
# Helpers
# ────────────────────────────────────────────────────────────────

def _pick(symbol, direction, entry, tp, sl, *, conf=0.82, elite="A", hist_wr=0.70):
    """Build a minimal pick dict matching build_deployment_plan's field reads."""
    return {
        "symbol": symbol,
        "direction": direction,
        "entry_price": entry,
        "take_profit": tp,
        "stop_loss": sl,
        "confidence": conf,
        "elite_grade": elite,
        "historical_wr": hist_wr,
    }


# ────────────────────────────────────────────────────────────────
# _is_crypto_symbol
# ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("symbol", [
    "BTCUSDT", "BINANCE:BTCUSDT", "AVAXUSDT", "KUCOIN:SUI-USDT",
    "ETHUSDC", "BNBBTC",
])
def test_is_crypto_true(symbol):
    assert _is_crypto_symbol(symbol)


@pytest.mark.parametrize("symbol", [
    "NYSE:T", "NASDAQ:NVDA", "AMEX:SPY", "NYMEX:NG1!", "CME_MINI:MES1!",
    "WFC", "GOOGL",
])
def test_is_crypto_false(symbol):
    assert not _is_crypto_symbol(symbol)


# ────────────────────────────────────────────────────────────────
# Symbol transforms
# ────────────────────────────────────────────────────────────────

def test_to_kucoin_symbol():
    assert _to_kucoin_symbol("BTCUSDT") == "BTC-USDT"
    assert _to_kucoin_symbol("ETHUSDC") == "ETH-USDC"
    assert _to_kucoin_symbol("BNBBTC") == "BNB-BTC"
    assert _to_kucoin_symbol("WFC") is None


def test_split_base_quote():
    assert _split_base_quote("BTCUSDT") == ("BTC", "USDT")
    assert _split_base_quote("AVAXUSDC") == ("AVAX", "USDC")
    assert _split_base_quote("BNBBTC") is None  # BTC is not in USD-stablecoin quotes
    assert _split_base_quote("SPY") is None


# ────────────────────────────────────────────────────────────────
# recompute_levels_at_live — math
# ────────────────────────────────────────────────────────────────

def test_recompute_long_happy_path_preserves_rr():
    # Original: entry=100, tp=108 (+8%), sl=96 (-4%), R:R = 2.0
    # Live drifted up to 105 — recompute should keep the 2:1 ratio
    new_e, new_tp, new_sl, stale, reason = recompute_levels_at_live(
        entry=100.0, tp=108.0, sl=96.0, live=105.0, direction="LONG",
    )
    assert not stale, reason
    assert new_e == pytest.approx(105.0)
    assert new_tp == pytest.approx(105.0 * 1.08)
    assert new_sl == pytest.approx(105.0 * 0.96)
    # R:R preserved
    rr_new = (new_tp - new_e) / (new_e - new_sl)
    assert rr_new == pytest.approx(2.0)


def test_recompute_short_happy_path():
    # Short: entry=100, tp=92 (-8%), sl=104 (+4%), R:R = 2.0
    new_e, new_tp, new_sl, stale, reason = recompute_levels_at_live(
        entry=100.0, tp=92.0, sl=104.0, live=95.0, direction="SHORT",
    )
    assert not stale, reason
    assert new_tp == pytest.approx(95.0 * 0.92)
    assert new_sl == pytest.approx(95.0 * 1.04)


def test_recompute_long_tp_already_hit_is_stale():
    # Live 108.5 is past the original TP 108 → signal hit, stale
    _, _, _, stale, reason = recompute_levels_at_live(
        entry=100.0, tp=108.0, sl=96.0, live=108.5, direction="LONG",
    )
    assert stale
    assert "tp_already_hit" in reason


def test_recompute_short_tp_already_hit_is_stale():
    # Short TP at 92, live at 91.5 → past target, stale
    _, _, _, stale, reason = recompute_levels_at_live(
        entry=100.0, tp=92.0, sl=104.0, live=91.5, direction="SHORT",
    )
    assert stale
    assert "tp_already_hit" in reason


def test_recompute_excessive_drift_is_stale():
    # 20% drift exceeds STALE_PICK_DRIFT_MAX_PCT (15%)
    _, _, _, stale, reason = recompute_levels_at_live(
        entry=100.0, tp=108.0, sl=96.0, live=80.0, direction="LONG",
    )
    assert stale
    assert "excessive_drift" in reason


def test_recompute_drift_within_threshold_ok():
    # 14% drift is under the 15% threshold → not stale
    _, _, _, stale, _ = recompute_levels_at_live(
        entry=100.0, tp=108.0, sl=96.0, live=86.0, direction="LONG",
    )
    assert not stale


def test_recompute_rejects_bad_inputs():
    _, _, _, stale, reason = recompute_levels_at_live(
        entry=0.0, tp=108.0, sl=96.0, live=100.0, direction="LONG",
    )
    assert stale and "invalid_inputs" in reason

    _, _, _, stale, reason = recompute_levels_at_live(
        entry=100.0, tp=108.0, sl=96.0, live=100.0, direction="HOLD",
    )
    assert stale and "unknown_direction" in reason


# ────────────────────────────────────────────────────────────────
# build_deployment_plan integration with injected live_quote_fn
# ────────────────────────────────────────────────────────────────

def test_build_plan_uses_injected_quote_fn_to_recompute():
    picks = [
        _pick("BTCUSDT", "LONG", entry=70000, tp=75600, sl=67200, conf=0.82, elite="A"),
    ]

    # Fake live at 71000 — 1.4% drift, well within threshold
    quotes = {"BTCUSDT": 71000.0}
    plan = build_deployment_plan(picks, live_quote_fn=lambda s: quotes.get(s))

    # Should appear in SCALPER (conf>=0.80, elite A)
    scalper = plan["SCALPER"]
    assert len(scalper) == 1
    t = scalper[0]
    assert t["valid"], t.get("reason")
    # Recomputed fields populated
    assert t["recomputed_entry"] == pytest.approx(71000.0)
    assert t["recomputed_tp"] == pytest.approx(71000.0 * (75600 / 70000))
    assert t["recomputed_sl"] == pytest.approx(71000.0 * (67200 / 70000))
    assert t["_live_price"] == 71000.0


def test_build_plan_marks_stale_when_tp_already_hit():
    picks = [
        _pick("ETHUSDT", "LONG", entry=3000, tp=3240, sl=2880, conf=0.82, elite="A"),
    ]
    # Live 3250 is past the TP 3240 → stale
    plan = build_deployment_plan(picks, live_quote_fn=lambda s: 3250.0)
    scalper = plan["SCALPER"]
    assert len(scalper) == 1
    t = scalper[0]
    assert not t["valid"]
    assert "PICK_STALE" in t["reason"]
    assert "tp_already_hit" in t.get("_stale_reason", "")


def test_build_plan_no_quote_keeps_original_levels():
    # Non-crypto symbol — live_quote_fn returns None, plan should still
    # include the pick with original levels unchanged (no recompute)
    picks = [
        _pick("NASDAQ:NVDA", "LONG", entry=180, tp=195, sl=172, conf=0.82, elite="A"),
    ]
    plan = build_deployment_plan(picks, live_quote_fn=lambda s: None)
    scalper = plan["SCALPER"]
    assert len(scalper) == 1
    t = scalper[0]
    assert t["valid"], t.get("reason")
    assert "recomputed_entry" not in t  # no recompute happened


def test_build_plan_skips_missing_tp_sl():
    picks = [
        _pick("BTCUSDT", "LONG", entry=70000, tp=None, sl=67200),
    ]
    plan = build_deployment_plan(picks, live_quote_fn=lambda s: 70500.0)
    scalper = plan["SCALPER"]
    assert len(scalper) == 1
    assert not scalper[0]["valid"]
    assert "Missing TP/SL" in scalper[0]["reason"]


def test_build_plan_rejects_side_fail_after_recompute():
    # Original levels are already invalid (SL > entry on a LONG)
    picks = [
        _pick("BTCUSDT", "LONG", entry=70000, tp=75000, sl=71000, conf=0.82, elite="A"),
    ]
    # After recompute at live 70500, new_sl = 70500 * (71000/70000) ≈ 71507,
    # which is still > new_entry 70500 → side-sanity should fail
    plan = build_deployment_plan(picks, live_quote_fn=lambda s: 70500.0)
    scalper = plan["SCALPER"]
    assert len(scalper) == 1
    t = scalper[0]
    assert not t["valid"]
    assert "LONG side fail" in t["reason"]
