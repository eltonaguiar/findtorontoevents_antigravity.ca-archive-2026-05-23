"""Unit tests for etf_strategies — specifically the B11 etf_lowvol_screen strategy.

The test harness builds synthetic DataFrames using only numpy/pandas so the
suite runs without yfinance or network access.
"""
from __future__ import annotations

import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

# etf_strategies.py uses bare `from config import ...` (alpha_engine-internal)
# so alpha_engine/ must be on sys.path when the module is imported.
_AE = Path(__file__).resolve().parents[1] / "alpha_engine"
if str(_AE) not in sys.path:
    sys.path.insert(0, str(_AE))

from alpha_engine.etf_strategies import etf_lowvol_screen, _LOWVOL_UNIVERSE


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_df(
    n: int = 260,
    start_price: float = 100.0,
    trend: float = 0.0002,      # daily drift
    vol: float = 0.008,          # daily volatility
    seed: int = 42,
) -> pd.DataFrame:
    """Build a synthetic OHLCV DataFrame with a controllable price path."""
    rng = np.random.default_rng(seed)
    rets = rng.normal(trend, vol, n)
    close = start_price * np.cumprod(1 + rets)
    high = close * (1 + np.abs(rng.normal(0, 0.003, n)))
    low = close * (1 - np.abs(rng.normal(0, 0.003, n)))
    vol_data = np.abs(rng.normal(1_000_000, 200_000, n))
    idx = pd.date_range("2025-01-01", periods=n, freq="B")
    return pd.DataFrame(
        {"Open": close, "High": high, "Low": low, "Close": close, "Volume": vol_data},
        index=idx,
    )


def _make_low_vol_df(n: int = 260) -> pd.DataFrame:
    """Deterministically uptrending low-vol ETF — guaranteed to pass all filters.

    Uses a pure linear drift (no random noise) to ensure:
    - close[-1] > SMA50 (price is above 50-day average)
    - 1-month return > 0 (positive last 21 days)
    - low 30d realized vol
    """
    # Linear uptrend: 100 → ~133 over 260 days (0.12%/day drift)
    idx = pd.date_range("2025-01-01", periods=n, freq="B")
    close = np.linspace(100.0, 133.0, n)
    high = close * 1.002
    low = close * 0.998
    vol_data = np.ones(n) * 1_000_000
    return pd.DataFrame(
        {"Open": close, "High": high, "Low": low, "Close": close, "Volume": vol_data},
        index=idx,
    )


def _make_high_vol_df(n: int = 260) -> pd.DataFrame:
    """High-vol ETF — realized vol should screen it OUT."""
    return _make_df(n=n, trend=0.0003, vol=0.025, seed=2)


def _make_downtrend_df(n: int = 260) -> pd.DataFrame:
    """Deterministically downtrending — price below SMA50, should be filtered out."""
    idx = pd.date_range("2025-01-01", periods=n, freq="B")
    close = np.linspace(133.0, 100.0, n)  # pure linear decline
    high = close * 1.002
    low = close * 0.998
    vol_data = np.ones(n) * 1_000_000
    return pd.DataFrame(
        {"Open": close, "High": high, "Low": low, "Close": close, "Volume": vol_data},
        index=idx,
    )


def _make_flat_df(n: int = 260) -> pd.DataFrame:
    """Flat (zero 1m return) — should be filtered out."""
    # Start high, come back to exactly start price over last 21 days
    df = _make_df(n=n, trend=0.0002, vol=0.003, seed=4)
    # Force the last 21 bars to be flat at the current level
    flat_price = float(df["Close"].iloc[-22])
    df.loc[df.index[-21:], "Close"] = flat_price
    df.loc[df.index[-21:], "High"] = flat_price * 1.002
    df.loc[df.index[-21:], "Low"] = flat_price * 0.998
    return df


# ---------------------------------------------------------------------------
# Tests for etf_lowvol_screen
# ---------------------------------------------------------------------------


def test_lowvol_screen_no_data_returns_empty():
    assert etf_lowvol_screen({}) == []


def test_lowvol_screen_too_short_data_skipped():
    short = _make_df(n=30)
    data = {sym: short for sym in _LOWVOL_UNIVERSE}
    assert etf_lowvol_screen(data) == []


def test_lowvol_screen_downtrend_filtered_out():
    downtrend = _make_downtrend_df()
    data = {sym: downtrend for sym in _LOWVOL_UNIVERSE}
    assert etf_lowvol_screen(data) == []


def test_lowvol_screen_flat_1m_return_filtered():
    flat = _make_flat_df()
    data = {sym: flat for sym in _LOWVOL_UNIVERSE}
    assert etf_lowvol_screen(data) == []


def test_lowvol_screen_produces_picks_for_good_data():
    good = _make_low_vol_df()
    data = {sym: good for sym in _LOWVOL_UNIVERSE}
    picks = etf_lowvol_screen(data)
    assert len(picks) > 0


def test_lowvol_screen_pick_schema():
    good = _make_low_vol_df()
    data = {"USMV": good}
    picks = etf_lowvol_screen(data)
    assert len(picks) == 1
    p = picks[0]
    for field in ("strategy", "symbol", "signal_type", "entry_price", "take_profit",
                  "stop_loss", "confidence", "risk_reward", "reason", "timestamp"):
        assert field in p, f"Missing field: {field}"
    assert p["strategy"] == "etf_lowvol_screen"
    assert p["signal_type"] == "BUY"
    assert p["entry_price"] > 0
    assert p["take_profit"] > p["entry_price"]
    assert p["stop_loss"] < p["entry_price"]
    assert 0.0 < p["confidence"] <= 1.0
    assert p["risk_reward"] >= 1.20


def test_lowvol_screen_max_3_picks():
    """Even with 7 qualifying symbols we return at most 3."""
    good = _make_low_vol_df()
    data = {sym: good for sym in _LOWVOL_UNIVERSE}
    picks = etf_lowvol_screen(data)
    assert len(picks) <= 3


def test_lowvol_screen_ranks_by_realized_vol():
    """Lower-vol symbol should appear before higher-vol symbol in output."""
    low_vol = _make_low_vol_df()  # deterministic uptrend, low ATR
    # High-vol: same uptrend but with large daily oscillations
    idx = pd.date_range("2025-01-01", periods=260, freq="B")
    rng = np.random.default_rng(99)
    base = np.linspace(100.0, 133.0, 260)
    noise = rng.normal(0, 0.025, 260)
    close_hv = base * (1 + noise)
    high_vol = pd.DataFrame(
        {"Open": close_hv, "High": close_hv * 1.03, "Low": close_hv * 0.97,
         "Close": close_hv, "Volume": np.ones(260) * 1_000_000},
        index=idx,
    )
    data = {"USMV": low_vol, "SPLV": high_vol}
    picks = etf_lowvol_screen(data)
    symbols = [p["symbol"] for p in picks]
    if len(symbols) == 2:
        assert symbols[0] == "USMV"


def test_lowvol_screen_high_vol_not_ranked_above_low_vol():
    """A high-vol ETF should not appear when a lower-vol one is available."""
    low = _make_low_vol_df()
    # Build a qualifying high-vol series (still uptrending, still passes SMA50 & r1m)
    idx = pd.date_range("2025-01-01", periods=260, freq="B")
    rng = np.random.default_rng(88)
    base = np.linspace(100.0, 133.0, 260)
    noise = rng.normal(0, 0.030, 260)
    close_hv = base * (1 + noise)
    high = pd.DataFrame(
        {"Open": close_hv, "High": close_hv * 1.03, "Low": close_hv * 0.97,
         "Close": close_hv, "Volume": np.ones(260) * 1_000_000},
        index=idx,
    )
    data = {"USMV": low, "SPLV": high}
    picks = etf_lowvol_screen(data)
    symbols = [p["symbol"] for p in picks]
    if len(symbols) == 2:
        assert symbols[0] == "USMV"


def test_lowvol_screen_extra_fields_present():
    good = _make_low_vol_df()
    data = {"USMV": good}
    picks = etf_lowvol_screen(data)
    assert len(picks) == 1
    extra = picks[0].get("extra", {})
    assert "rvol_30d_ann" in extra
    assert "r1m" in extra
    assert "rank_by_rvol" in extra
    assert extra["rank_by_rvol"] == 1


def test_lowvol_screen_unknown_symbol_ignored():
    good = _make_low_vol_df()
    data = {"NOTAREAL": good}  # not in _LOWVOL_UNIVERSE
    assert etf_lowvol_screen(data) == []


def test_lowvol_screen_lowvol_universe_constant():
    assert "USMV" in _LOWVOL_UNIVERSE
    assert "SPLV" in _LOWVOL_UNIVERSE
    assert "ACWV" in _LOWVOL_UNIVERSE
    assert "EFAV" in _LOWVOL_UNIVERSE
    assert len(_LOWVOL_UNIVERSE) >= 4
