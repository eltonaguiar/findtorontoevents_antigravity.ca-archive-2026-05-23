"""Regression tests for clamp_non_crypto_tp_sl.

Protects against the 2026-04-11 NYSE:T unprotected-picks bug where the
function bailed early when upstream pick generators wrote tp/sl = 0, shipping
picks with no protection to seven different paper accounts simultaneously.
"""
from alpha_engine.non_crypto_policy import clamp_non_crypto_tp_sl


def test_equity_long_zero_tpsl_gets_safe_caps():
    pick = {
        "symbol": "NYSE:T",
        "asset_class": "equity",
        "direction": "LONG",
        "entry_price": 26.85,
        "take_profit": 0,
        "stop_loss": 0,
    }
    out = clamp_non_crypto_tp_sl(pick)
    # equity caps: 8% tp, 5% sl
    assert out["take_profit"] == round(26.85 * 1.08, 6)
    assert out["stop_loss"] == round(26.85 * 0.95, 6)


def test_equity_short_zero_tpsl_gets_safe_caps():
    pick = {
        "symbol": "NYSE:BAC",
        "asset_class": "equity",
        "direction": "SHORT",
        "entry_price": 52.72,
        "take_profit": 0,
        "stop_loss": 0,
    }
    out = clamp_non_crypto_tp_sl(pick)
    assert out["take_profit"] == round(52.72 * 0.92, 6)
    assert out["stop_loss"] == round(52.72 * 1.05, 6)


def test_valid_tpsl_within_caps_untouched():
    pick = {
        "symbol": "AAPL",
        "asset_class": "equity",
        "direction": "LONG",
        "entry_price": 200,
        "take_profit": 210,
        "stop_loss": 195,
    }
    out = clamp_non_crypto_tp_sl(pick)
    assert out["take_profit"] == 210
    assert out["stop_loss"] == 195


def test_over_cap_tpsl_gets_clamped():
    pick = {
        "symbol": "AAPL",
        "asset_class": "equity",
        "direction": "LONG",
        "entry_price": 200,
        "take_profit": 999,
        "stop_loss": 50,
    }
    out = clamp_non_crypto_tp_sl(pick)
    assert out["take_profit"] == 216.0
    assert out["stop_loss"] == 190.0


def test_zero_entry_bails_early():
    pick = {
        "symbol": "X",
        "asset_class": "equity",
        "direction": "LONG",
        "entry_price": 0,
        "take_profit": 0,
        "stop_loss": 0,
    }
    out = clamp_non_crypto_tp_sl(pick)
    assert out.get("take_profit") == 0
    assert out.get("stop_loss") == 0


def test_forex_long_zero_tpsl_gets_tight_caps():
    pick = {
        "symbol": "EURUSD",
        "asset_class": "forex",
        "direction": "LONG",
        "entry_price": 1.0850,
        "take_profit": 0,
        "stop_loss": 0,
    }
    out = clamp_non_crypto_tp_sl(pick)
    # forex caps: 0.5% tp, 0.4% sl
    assert out["take_profit"] == round(1.0850 * 1.005, 6)
    assert out["stop_loss"] == round(1.0850 * 0.996, 6)


def test_futures_long_zero_tpsl_gets_cap_defaults():
    pick = {
        "symbol": "CME_MINI:MES1!",
        "asset_class": "futures",
        "direction": "LONG",
        "entry_price": 6865.75,
        "take_profit": 0,
        "stop_loss": 0,
    }
    out = clamp_non_crypto_tp_sl(pick)
    # futures caps: 3% tp, 2% sl
    assert out["take_profit"] == round(6865.75 * 1.03, 6)
    assert out["stop_loss"] == round(6865.75 * 0.98, 6)
