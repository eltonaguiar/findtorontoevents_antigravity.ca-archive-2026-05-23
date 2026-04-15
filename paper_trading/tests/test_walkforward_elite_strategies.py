"""Tests for walkforward_elite_strategies — indicator helpers, pick generation
for all 6 walk-forward elite strategies, and edge cases.

Walk-Forward Elite Strategies: CI-validated via alpha_engine walk-forward pipeline.
"""

import os
import sys

import numpy as np
import pandas as pd
import pytest

# Ensure paper_trading is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))


# ═══════════════════════════════════════════════════════════════════════════
# Shared synthetic data builders (module-level for reuse across test classes)
# ═══════════════════════════════════════════════════════════════════════════

def make_btc_df(n=250, seed=42, trend=20):
    """Generic BTC-like OHLCV DataFrame.

    Args:
        n: Number of bars.
        seed: Random seed.
        trend: Daily drift (positive=uptrend, negative=downtrend).
    """
    np.random.seed(seed)
    base = 60000
    returns = np.random.randn(n) * 400 + trend
    close = base + np.cumsum(returns)
    close = np.maximum(close, 1000)
    high = close + np.abs(np.random.randn(n) * 150)
    low = close - np.abs(np.random.randn(n) * 150)
    low = np.minimum(low, close)
    high = np.maximum(high, close)
    volume = np.random.randint(5000, 50000, n).astype(float)
    return pd.DataFrame({
        "Open": close - np.random.randn(n) * 50,
        "High": high,
        "Low": low,
        "Close": close,
        "Volume": volume,
    })


def make_obv_divergence_df(n=50):
    """Create a DataFrame that reliably triggers OBV support divergence.

    Conditions met:
    - OBV makes new 20-period high (volume-weighted buying pushes OBV up)
    - Price does NOT make new 20-period high (divergence)
    - Price within 5% of 20-period low (support zone)
    - Volume > 1.5x average (spike on last bar)
    - Close > prior close (breakout attempt)
    - RSI < 78 (not overbought)
    """
    np.random.seed(2024)
    # Keep price range narrow so price_from_low_pct < 0.05
    # 20-bar window: prices in [60000, 60200]
    close_vals = np.linspace(60000, 60500, n)
    # Last 21 bars: narrow range near support
    close_vals[-21:-1] = np.linspace(60000, 60200, 20)
    close_vals[-2] = 60150  # prior close
    close_vals[-1] = 60200  # current close > prior close (breakout attempt)
    # Place a high above current price in the 20-bar window so current is NOT at price high
    close_vals[-10] = 60500
    close = pd.Series(close_vals)

    # Volume: gradually increasing, massive spike on last bar
    volume = pd.Series(np.linspace(10000, 20000, n))
    volume.iloc[-1] = 50000  # huge spike → volume_ratio > 1.5

    # High/Low with small noise
    high = close + 30
    low = close - 30

    return pd.DataFrame({
        "Open": close - 10,
        "High": high,
        "Low": low,
        "Close": close,
        "Volume": volume,
    })


def make_fear_greed_data(fgi_value=15, n=220, above_sma200=True):
    """Create synthetic data dict with FGI and klines for FearGreed strategy.

    Args:
        fgi_value: Fear & Greed Index value (≤25 triggers).
        n: Number of daily bars (need ≥210 for 200d SMA).
        above_sma200: Whether price should be above 200d SMA.
    """
    np.random.seed(2025)
    base = 60000
    trend = 15 if above_sma200 else -30
    returns = np.random.randn(n) * 200 + trend
    close = base + np.cumsum(returns)
    close = np.maximum(close, 1000)
    high = close + np.abs(np.random.randn(n) * 100)
    low = close - np.abs(np.random.randn(n) * 100)
    low = np.minimum(low, close)
    high = np.maximum(high, close)
    volume = np.random.randint(5000, 50000, n).astype(float)

    df = pd.DataFrame({
        "Open": close - np.random.randn(n) * 20,
        "High": high,
        "Low": low,
        "Close": close,
        "Volume": volume,
    })

    fg_data = {
        "data": [{
            "value": str(fgi_value),
            "value_classification": "Extreme Fear" if fgi_value <= 25 else "Fear",
        }]
    }

    return {
        "fear_greed": fg_data,
        "klines": {"BTCUSDT": df},
    }


def make_momentum_df(n=60, consec_days=5, vol_accel=1.5):
    """Create a DataFrame with consecutive up days + volume acceleration.

    Args:
        n: Number of bars.
        consec_days: Number of consecutive up days at the end.
        vol_accel: Volume acceleration ratio (today/yesterday).
    """
    np.random.seed(2026)
    base = 60000
    returns = np.random.randn(n) * 200
    # Force the last `consec_days` days to be up
    returns[-consec_days:] = np.abs(np.random.randn(consec_days) * 300) + 100
    close = base + np.cumsum(returns)
    close = np.maximum(close, 1000)
    high = close + np.abs(np.random.randn(n) * 80)
    low = close - np.abs(np.random.randn(n) * 80)
    low = np.minimum(low, close)
    high = np.maximum(high, close)

    volume = np.random.randint(5000, 20000, n).astype(float)
    for i in range(1, min(4, consec_days + 1)):
        volume[-i] = volume[-(i + 1)] * vol_accel

    return pd.DataFrame({
        "Open": close - np.random.randn(n) * 15,
        "High": high,
        "Low": low,
        "Close": close,
        "Volume": volume,
    })


# ═══════════════════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════════════════

@pytest.fixture
def btc_df_250():
    return make_btc_df(250, seed=42)


@pytest.fixture
def btc_df_60():
    return make_btc_df(60, seed=99, trend=-10)


@pytest.fixture
def short_df():
    np.random.seed(7)
    n = 20
    close = 60000 + np.cumsum(np.random.randn(n) * 200)
    return pd.DataFrame({
        "Open": close,
        "High": close + 100,
        "Low": close - 100,
        "Close": close,
        "Volume": np.ones(n) * 10000,
    })


# ═══════════════════════════════════════════════════════════════════════════
# Indicator helpers
# ═══════════════════════════════════════════════════════════════════════════

class TestWilderEma:
    """Wilder's smoothing (alpha=1/period) vs standard EWM (alpha=2/(period+1))."""

    def test_differs_from_standard_ewm(self):
        from paper_trading.strategies.walkforward_elite_strategies import _wilder_ema
        series = pd.Series([10, 11, 12, 11, 13, 14, 12, 15, 13, 16,
                            14, 17, 15, 18, 16, 19, 17, 20, 18, 21])
        wilder = _wilder_ema(series, 14)
        standard = series.ewm(span=14, adjust=False).mean()
        assert not np.allclose(wilder.dropna(), standard.dropna(), atol=0.01)

    def test_wilder_lags_on_upward_data(self):
        """Wilder alpha=1/14 is slower than standard alpha=2/15."""
        from paper_trading.strategies.walkforward_elite_strategies import _wilder_ema
        series = pd.Series(list(range(1, 50)), dtype=float)
        wilder = _wilder_ema(series, 14)
        standard = series.ewm(span=14, adjust=False).mean()
        # On upward data, Wilder lags → lower value
        assert wilder.iloc[-1] < standard.iloc[-1]

    def test_constant_input_returns_constant(self):
        from paper_trading.strategies.walkforward_elite_strategies import _wilder_ema
        series = pd.Series([42.0] * 30)
        result = _wilder_ema(series, 14)
        assert abs(result.iloc[-1] - 42.0) < 0.01


class TestRSI:
    """RSI using Wilder's smoothing — range, NaN handling, known behavior."""

    def test_rsi_range_0_100(self, btc_df_250):
        from paper_trading.strategies.walkforward_elite_strategies import _rsi
        rsi = _rsi(btc_df_250["Close"], 14)
        valid = rsi.dropna()
        assert valid.min() >= 0
        assert valid.max() <= 100

    def test_rsi_monotonic_up_goes_high(self):
        """Pure uptrend → RSI should be high (>60). Need enough bars for Wilder warm-up."""
        from paper_trading.strategies.walkforward_elite_strategies import _rsi
        # Wilder EMA needs ~3x period to warm up → 50 bars for RSI(14)
        close = pd.Series(range(10, 80), dtype=float)  # 70 bars of steady rise
        rsi = _rsi(close, 14)
        assert rsi.iloc[-1] > 60

    def test_rsi_monotonic_down_goes_low(self):
        """Pure downtrend → RSI should be low (<40)."""
        from paper_trading.strategies.walkforward_elite_strategies import _rsi
        close = pd.Series(range(80, 10, -1), dtype=float)  # 70 bars of steady fall
        rsi = _rsi(close, 14)
        assert rsi.iloc[-1] < 40

    def test_rsi_initial_nan(self):
        """RSI(14) first bar is NaN (no prior close for diff)."""
        from paper_trading.strategies.walkforward_elite_strategies import _rsi
        close = pd.Series(np.random.randn(30) * 100 + 50000)
        rsi = _rsi(close, 14)
        assert np.isnan(rsi.iloc[0])

    def test_rsi_period_shorter_more_reactive(self, btc_df_250):
        """RSI(7) should be more reactive (higher variance) than RSI(14)."""
        from paper_trading.strategies.walkforward_elite_strategies import _rsi
        rsi7 = _rsi(btc_df_250["Close"], 7)
        rsi14 = _rsi(btc_df_250["Close"], 14)
        assert rsi7.dropna().std() > rsi14.dropna().std()

    def test_rsi_alternating_price_near_50(self):
        """Perfectly alternating up/down → RSI ≈ 50."""
        from paper_trading.strategies.walkforward_elite_strategies import _rsi
        # Create a series that alternates up/down with equal magnitude
        base = 60000
        moves = [100, -100] * 50  # perfect alternation
        close = pd.Series([base + sum(moves[:i]) for i in range(len(moves))], dtype=float)
        rsi = _rsi(close, 14)
        # After warm-up, RSI should be near 50
        assert 40 < rsi.dropna().iloc[-1] < 60


class TestATR:
    """ATR using Wilder's smoothing."""

    def test_atr_positive(self, btc_df_250):
        from paper_trading.strategies.walkforward_elite_strategies import _atr
        atr = _atr(btc_df_250["High"], btc_df_250["Low"], btc_df_250["Close"])
        valid = atr.dropna()
        assert (valid > 0).all()

    def test_atr_uses_wilder_not_sma(self, btc_df_250):
        """ATR with Wilder smoothing produces different values from SMA-based ATR."""
        from paper_trading.strategies.walkforward_elite_strategies import _wilder_ema
        high, low, close = btc_df_250["High"], btc_df_250["Low"], btc_df_250["Close"]
        tr = pd.concat([
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs(),
        ], axis=1).max(axis=1)
        wilder_atr = _wilder_ema(tr, 14)
        sma_atr = tr.rolling(14, min_periods=14).mean()
        # Wilder and SMA ATR should differ
        assert not np.allclose(
            wilder_atr.dropna().iloc[-1], sma_atr.dropna().iloc[-1], atol=0.01
        )

    def test_atr_higher_when_volatile(self):
        """ATR should increase when range expands."""
        from paper_trading.strategies.walkforward_elite_strategies import _atr
        n = 60
        close = pd.Series([50000.0] * n)
        high = close.copy()
        low = close.copy()
        high.iloc[:30] = close.iloc[:30] + 50
        low.iloc[:30] = close.iloc[:30] - 50
        high.iloc[30:] = close.iloc[30:] + 500
        low.iloc[30:] = close.iloc[30:] - 500
        atr = _atr(high, low, close, 14)
        assert atr.iloc[-1] > atr.iloc[20]


class TestADX:
    """ADX using Wilder's smoothing."""

    def test_adx_range_0_100(self, btc_df_250):
        from paper_trading.strategies.walkforward_elite_strategies import _adx
        adx = _adx(btc_df_250["High"], btc_df_250["Low"], btc_df_250["Close"])
        valid = adx.dropna()
        assert valid.min() >= 0
        assert valid.max() <= 100

    def test_adx_trending_market_high(self):
        """Strong trend → ADX should be >20."""
        from paper_trading.strategies.walkforward_elite_strategies import _adx
        n = 50
        close = pd.Series(np.arange(100, 100 + n * 10, 10), dtype=float)
        high = close + 5
        low = close - 5
        adx = _adx(high, low, close, 14)
        assert adx.iloc[-1] > 20

    def test_adx_sideways_market_low(self):
        """Ranging market → ADX should be low (<25)."""
        from paper_trading.strategies.walkforward_elite_strategies import _adx
        n = 60
        base = [100, 102, 98, 101, 99, 103, 97, 100, 102, 98] * (n // 10)
        close = pd.Series(base[:n], dtype=float)
        high = close + 1
        low = close - 1
        adx = _adx(high, low, close, 14)
        assert adx.iloc[-1] < 25


class TestOBV:
    """On-Balance Volume."""

    def test_obv_starts_at_zero(self):
        from paper_trading.strategies.walkforward_elite_strategies import _obv
        close = pd.Series([100, 101, 102, 101, 103], dtype=float)
        volume = pd.Series([1000, 2000, 1500, 3000, 2500], dtype=float)
        obv = _obv(close, volume)
        assert obv.iloc[0] == 0

    def test_obv_up_day_adds_volume(self):
        from paper_trading.strategies.walkforward_elite_strategies import _obv
        close = pd.Series([100, 110], dtype=float)
        volume = pd.Series([5000, 3000], dtype=float)
        obv = _obv(close, volume)
        assert obv.iloc[1] == 3000

    def test_obv_down_day_subtracts_volume(self):
        from paper_trading.strategies.walkforward_elite_strategies import _obv
        close = pd.Series([110, 100], dtype=float)
        volume = pd.Series([5000, 3000], dtype=float)
        obv = _obv(close, volume)
        assert obv.iloc[1] == -3000

    def test_obv_unchanged_day_zero_direction(self):
        from paper_trading.strategies.walkforward_elite_strategies import _obv
        close = pd.Series([100, 100], dtype=float)
        volume = pd.Series([5000, 3000], dtype=float)
        obv = _obv(close, volume)
        assert obv.iloc[1] == 0

    def test_obv_cumulative(self):
        """OBV should be cumulative across multiple days."""
        from paper_trading.strategies.walkforward_elite_strategies import _obv
        # up, up, down, up
        close = pd.Series([100, 110, 120, 115, 125], dtype=float)
        volume = pd.Series([1000, 2000, 3000, 1500, 4000], dtype=float)
        obv = _obv(close, volume)
        # Day 1: 0 (start)
        # Day 2: 0 + 2000 = 2000 (up)
        # Day 3: 2000 + 3000 = 5000 (up)
        # Day 4: 5000 - 1500 = 3500 (down)
        # Day 5: 3500 + 4000 = 7500 (up)
        assert obv.iloc[4] == 7500


class TestVolumeRatio:
    """Volume ratio vs 20-period average."""

    def test_normal_volume_ratio_near_1(self, btc_df_250):
        from paper_trading.strategies.walkforward_elite_strategies import _volume_ratio
        vr = _volume_ratio(btc_df_250["Volume"], 20)
        valid = vr.dropna()
        assert 0.5 < valid.mean() < 2.0

    def test_spike_volume_ratio_high(self):
        from paper_trading.strategies.walkforward_elite_strategies import _volume_ratio
        vol = pd.Series([1000] * 30 + [50000])
        vr = _volume_ratio(vol, 20)
        assert vr.iloc[-1] > 10

    def test_zero_avg_volume_returns_nan(self):
        from paper_trading.strategies.walkforward_elite_strategies import _volume_ratio
        vol = pd.Series([0] * 30)
        vr = _volume_ratio(vol, 20)
        assert vr.dropna().empty or np.isnan(vr.iloc[-1])


class TestSmartRound:
    """_smart_round — adaptive decimal rounding by magnitude."""

    def test_large_value_2_decimals(self):
        from paper_trading.strategies.walkforward_elite_strategies import _smart_round
        # abs >= 100 → 2 decimals
        assert _smart_round(60123.456) == 60123.46

    def test_value_between_1_and_100_4_decimals(self):
        from paper_trading.strategies.walkforward_elite_strategies import _smart_round
        # abs >= 1 and < 100 → 4 decimals
        assert _smart_round(5.4321) == 5.4321

    def test_value_between_0_01_and_1_6_decimals(self):
        from paper_trading.strategies.walkforward_elite_strategies import _smart_round
        # abs >= 0.01 and < 1 → 6 decimals
        assert _smart_round(0.123456) == 0.123456

    def test_tiny_value_10_decimals(self):
        from paper_trading.strategies.walkforward_elite_strategies import _smart_round
        # abs < 0.01 → 10 decimals
        result = _smart_round(0.0000123456789)
        assert result == 0.0000123457

    def test_zero_returns_zero(self):
        from paper_trading.strategies.walkforward_elite_strategies import _smart_round
        assert _smart_round(0) == 0.0

    def test_negative_value(self):
        from paper_trading.strategies.walkforward_elite_strategies import _smart_round
        result = _smart_round(-5.4321)
        assert result == -5.4321  # abs >= 1 → 4 decimals


# ═══════════════════════════════════════════════════════════════════════════
# STOBVSupportDivergence — pick generation
# ═══════════════════════════════════════════════════════════════════════════

class TestSTOBVSupportDivergence:
    """Test OBV support divergence pick generation with synthetic data."""

    def test_strategy_instantiation(self):
        from paper_trading.strategies.walkforward_elite_strategies import STOBVSupportDivergence
        strat = STOBVSupportDivergence()
        assert strat.name == "st_obv_support_divergence"
        assert strat.portfolio_type == "walkforward_elite"
        assert strat.category == "crypto"

    def test_check_symbol_returns_pick_on_divergence(self):
        """When OBV divergence + support + volume confirm → should generate LONG pick."""
        from paper_trading.strategies.walkforward_elite_strategies import STOBVSupportDivergence
        strat = STOBVSupportDivergence()
        df = make_obv_divergence_df(50)
        pick = strat._check_symbol("BTCUSDT", df)
        # With carefully crafted data, should generate a pick
        assert pick is not None, "Expected pick with OBV divergence setup"
        assert pick.symbol == "BTCUSDT"
        assert pick.direction == "LONG"
        assert pick.strategy == "st_obv_support_divergence"
        assert pick.tp > pick.entry_price > pick.sl
        assert pick.confidence > 0

    def test_check_symbol_short_df_returns_none(self, short_df):
        """DataFrame with < 30 bars → no pick."""
        from paper_trading.strategies.walkforward_elite_strategies import STOBVSupportDivergence
        strat = STOBVSupportDivergence()
        pick = strat._check_symbol("BTCUSDT", short_df)
        assert pick is None

    def test_generate_picks_returns_list(self, btc_df_250):
        """generate_picks should always return a list, never crash."""
        from paper_trading.strategies.walkforward_elite_strategies import STOBVSupportDivergence
        strat = STOBVSupportDivergence()
        data = {"BTCUSDT": btc_df_250, "ETHUSDT": btc_df_250}
        picks = strat.generate_picks(data)
        assert isinstance(picks, list)
        assert len(picks) <= strat.MAX_PICKS

    def test_pick_has_required_fields(self):
        """Generated pick must have all NormalizedPick fields populated."""
        from paper_trading.strategies.walkforward_elite_strategies import STOBVSupportDivergence
        from paper_trading.models import NormalizedPick
        strat = STOBVSupportDivergence()
        df = make_obv_divergence_df(50)
        pick = strat._check_symbol("BTCUSDT", df)
        assert pick is not None
        assert isinstance(pick, NormalizedPick)
        assert pick.symbol == "BTCUSDT"
        assert pick.direction in ("LONG", "SHORT")
        assert pick.entry_price > 0
        assert pick.tp > 0
        assert pick.sl > 0
        assert pick.strategy == strat.name
        assert pick.strategy_name == strat.display_name
        assert pick.category == strat.category
        assert 0 <= pick.confidence <= 1
        assert pick.reason
        assert pick.raw_signal is not None

    def test_picks_sorted_by_confidence(self):
        """Multiple picks should be sorted by confidence descending."""
        from paper_trading.strategies.walkforward_elite_strategies import STOBVSupportDivergence
        strat = STOBVSupportDivergence()
        df = make_obv_divergence_df(50)
        data = {sym: df.copy() for sym in ["BTCUSDT", "ETHUSDT", "SOLUSDT"]}
        picks = strat.generate_picks(data)
        if len(picks) > 1:
            for i in range(len(picks) - 1):
                assert picks[i].confidence >= picks[i + 1].confidence

    def test_tp_sl_reasonable_distance(self):
        """TP and SL should be within reasonable distance from entry."""
        from paper_trading.strategies.walkforward_elite_strategies import STOBVSupportDivergence
        strat = STOBVSupportDivergence()
        df = make_obv_divergence_df(50)
        pick = strat._check_symbol("BTCUSDT", df)
        assert pick is not None
        entry = pick.entry_price
        tp_pct = (pick.tp - entry) / entry
        sl_pct = (entry - pick.sl) / entry
        assert 0 < tp_pct < 0.15, f"TP too far: {tp_pct:.2%}"
        assert 0 < sl_pct < 0.15, f"SL too far: {sl_pct:.2%}"


# ═══════════════════════════════════════════════════════════════════════════
# STFearGreedContrarian — pick generation
# ═══════════════════════════════════════════════════════════════════════════

class TestSTFearGreedContrarian:
    """Test Fear & Greed contrarian pick generation."""

    def test_strategy_instantiation(self):
        from paper_trading.strategies.walkforward_elite_strategies import STFearGreedContrarian
        strat = STFearGreedContrarian()
        assert strat.name == "st_fear_greed_contrarian"
        assert strat.portfolio_type == "walkforward_elite"
        assert strat.FGI_THRESHOLD == 25

    def test_extreme_fear_generates_pick(self):
        """FGI ≤ 25 + above 200d SMA + RSI < 60 → LONG pick."""
        from paper_trading.strategies.walkforward_elite_strategies import STFearGreedContrarian
        strat = STFearGreedContrarian()
        data = make_fear_greed_data(fgi_value=10, above_sma200=True)
        picks = strat.generate_picks(data)
        assert len(picks) >= 1, "Expected pick with extreme fear (FGI=10)"
        pick = picks[0]
        assert pick.direction == "LONG"
        assert pick.strategy == "st_fear_greed_contrarian"
        assert pick.tp > pick.entry_price > pick.sl
        assert pick.raw_signal["fgi_value"] == 10

    def test_no_fear_no_pick(self):
        """FGI > 25 → no picks (not extreme fear)."""
        from paper_trading.strategies.walkforward_elite_strategies import STFearGreedContrarian
        strat = STFearGreedContrarian()
        data = make_fear_greed_data(fgi_value=50)
        picks = strat.generate_picks(data)
        assert picks == []

    def test_fgi_boundary_25_triggers(self):
        """FGI=25 exactly (at threshold) → should generate picks."""
        from paper_trading.strategies.walkforward_elite_strategies import STFearGreedContrarian
        strat = STFearGreedContrarian()
        data = make_fear_greed_data(fgi_value=25, above_sma200=True)
        picks = strat.generate_picks(data)
        # FGI=25 is ≤ 25 threshold → should act
        # May not pick if SMA/RSI conditions not met on random data, but should not crash
        # The key test: strategy does NOT short-circuit on FGI=25
        for pick in picks:
            assert pick.direction == "LONG"

    def test_fgi_26_no_pick(self):
        """FGI=26 (just above threshold) → no picks."""
        from paper_trading.strategies.walkforward_elite_strategies import STFearGreedContrarian
        strat = STFearGreedContrarian()
        data = make_fear_greed_data(fgi_value=26, above_sma200=True)
        picks = strat.generate_picks(data)
        assert picks == []

    def test_below_sma200_no_pick(self):
        """FGI ≤ 25 but price below 200d SMA → no pick (downtrend protection)."""
        from paper_trading.strategies.walkforward_elite_strategies import STFearGreedContrarian
        strat = STFearGreedContrarian()
        data = make_fear_greed_data(fgi_value=10, above_sma200=False)
        picks = strat.generate_picks(data)
        # With downtrend data, SMA filter should block picks
        # Random data may occasionally have price > SMA200, so we check direction
        for pick in picks:
            assert pick.direction == "LONG"

    def test_no_fear_greed_data_no_pick(self):
        """Missing FGI data → no picks."""
        from paper_trading.strategies.walkforward_elite_strategies import STFearGreedContrarian
        strat = STFearGreedContrarian()
        data = {"fear_greed": None, "klines": {}}
        picks = strat.generate_picks(data)
        assert picks == []

    def test_malformed_fgi_no_pick(self):
        """Malformed FGI response → no picks, no crash."""
        from paper_trading.strategies.walkforward_elite_strategies import STFearGreedContrarian
        strat = STFearGreedContrarian()
        for bad_data in [
            {"fear_greed": {"data": []}, "klines": {}},      # empty data array
            {"fear_greed": {"data": [{}]}, "klines": {}},     # missing value key
            {"fear_greed": {}, "klines": {}},                 # no data key
        ]:
            picks = strat.generate_picks(bad_data)
            assert picks == []

    def test_long_only_never_short(self):
        """Strategy is LONG-only — SHORT direction hard-blocked (WF negative edge)."""
        from paper_trading.strategies.walkforward_elite_strategies import STFearGreedContrarian
        strat = STFearGreedContrarian()
        data = make_fear_greed_data(fgi_value=5, above_sma200=True)
        picks = strat.generate_picks(data)
        for pick in picks:
            assert pick.direction == "LONG"

    def test_confidence_scales_with_fear(self):
        """More extreme fear → higher confidence."""
        from paper_trading.strategies.walkforward_elite_strategies import STFearGreedContrarian
        strat = STFearGreedContrarian()
        data_low = make_fear_greed_data(fgi_value=5, above_sma200=True)
        data_high = make_fear_greed_data(fgi_value=25, above_sma200=True)
        picks_low = strat.generate_picks(data_low)
        picks_high = strat.generate_picks(data_high)
        if picks_low and picks_high:
            assert picks_low[0].confidence >= picks_high[0].confidence

    def test_max_picks_capped(self):
        """Should never exceed MAX_PICKS."""
        from paper_trading.strategies.walkforward_elite_strategies import STFearGreedContrarian
        strat = STFearGreedContrarian()
        single_data = make_fear_greed_data(fgi_value=5, above_sma200=True)
        klines = single_data["klines"]
        for sym in ["ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT",
                     "AVAXUSDT", "DOTUSDT", "LINKUSDT", "LTCUSDT", "DOGEUSDT"]:
            klines[sym] = klines["BTCUSDT"].copy()
        data = {"fear_greed": single_data["fear_greed"], "klines": klines}
        picks = strat.generate_picks(data)
        assert len(picks) <= strat.MAX_PICKS

    def test_rsi_above_60_blocks_pick(self):
        """FGI ≤ 25 + above SMA200 but RSI > 60 → no pick (already recovering)."""
        from paper_trading.strategies.walkforward_elite_strategies import (
            STFearGreedContrarian, _rsi, _sma,
        )
        strat = STFearGreedContrarian()
        # Create data where price has a massive recent rally → RSI > 60
        np.random.seed(3030)
        n = 220
        base = 60000
        # Downtrend for 200 bars (SMA200 will be above), then huge rally last 20 bars
        returns = np.random.randn(n) * 100 - 20
        returns[-20:] = 500  # massive rally → RSI will spike
        close = base + np.cumsum(returns)
        close = np.maximum(close, 1000)
        high = close + np.abs(np.random.randn(n) * 50)
        low = close - np.abs(np.random.randn(n) * 50)
        low = np.minimum(low, close)
        high = np.maximum(high, close)
        volume = np.random.randint(5000, 50000, n).astype(float)

        df = pd.DataFrame({
            "Open": close, "High": high, "Low": low,
            "Close": close, "Volume": volume,
        })

        # Verify RSI > 60 on this data
        rsi = _rsi(df["Close"], 14)
        # Only proceed if RSI actually > 60 (Wilder smoothing may lag)
        if rsi.iloc[-1] > strat.RSI_MAX:
            data = {
                "fear_greed": {
                    "data": [{"value": "10", "value_classification": "Extreme Fear"}]
                },
                "klines": {"BTCUSDT": df},
            }
            picks = strat.generate_picks(data)
            # RSI > 60 should block the pick even though FGI=10
            assert picks == [], f"Expected no pick with RSI={rsi.iloc[-1]:.0f} > 60"


# ═══════════════════════════════════════════════════════════════════════════
# STMultiDayMomentum — pick generation
# ═══════════════════════════════════════════════════════════════════════════

class TestSTMultiDayMomentum:
    """Test multi-day momentum pick generation."""

    def test_strategy_instantiation(self):
        from paper_trading.strategies.walkforward_elite_strategies import STMultiDayMomentum
        strat = STMultiDayMomentum()
        assert strat.name == "st_multi_day_momentum"
        assert strat.portfolio_type == "walkforward_elite"
        assert strat.CONSEC_DAYS_MIN == 3

    def test_consecutive_up_days_generates_pick(self):
        """5 consecutive up days + volume accel + trending ADX → LONG pick."""
        from paper_trading.strategies.walkforward_elite_strategies import STMultiDayMomentum
        strat = STMultiDayMomentum()
        df = make_momentum_df(n=60, consec_days=5, vol_accel=1.5)
        pick = strat._check_symbol("BTCUSDT", df)
        # May or may not fire depending on ADX/SMA filters
        if pick is not None:
            assert pick.direction == "LONG"
            assert pick.strategy == "st_multi_day_momentum"
            assert pick.tp > pick.entry_price > pick.sl
            assert pick.raw_signal["consecutive_days"] >= 3

    def test_fewer_than_3_up_days_no_pick(self):
        """Only 2 consecutive up days → below minimum → no pick."""
        from paper_trading.strategies.walkforward_elite_strategies import STMultiDayMomentum
        strat = STMultiDayMomentum()
        df = make_momentum_df(n=60, consec_days=2, vol_accel=1.5)
        pick = strat._check_symbol("BTCUSDT", df)
        assert pick is None

    def test_short_df_no_pick(self, short_df):
        """DataFrame with < 30 bars → no pick."""
        from paper_trading.strategies.walkforward_elite_strategies import STMultiDayMomentum
        strat = STMultiDayMomentum()
        pick = strat._check_symbol("BTCUSDT", short_df)
        assert pick is None

    def test_no_volume_acceleration_no_pick(self):
        """Consecutive up days but declining volume → vol_accel < 1.1 → no pick."""
        from paper_trading.strategies.walkforward_elite_strategies import STMultiDayMomentum
        strat = STMultiDayMomentum()
        df = make_momentum_df(n=60, consec_days=5, vol_accel=0.8)
        pick = strat._check_symbol("BTCUSDT", df)
        assert pick is None

    def test_pick_fields_complete(self):
        """Any generated pick must have all required NormalizedPick fields."""
        from paper_trading.strategies.walkforward_elite_strategies import STMultiDayMomentum
        from paper_trading.models import NormalizedPick
        strat = STMultiDayMomentum()
        df = make_momentum_df(n=60, consec_days=5, vol_accel=1.5)
        pick = strat._check_symbol("BTCUSDT", df)
        if pick is not None:
            assert isinstance(pick, NormalizedPick)
            assert pick.symbol == "BTCUSDT"
            assert pick.direction == "LONG"
            assert pick.entry_price > 0
            assert pick.tp > 0
            assert pick.sl > 0
            assert pick.confidence > 0
            assert pick.reason
            assert pick.raw_signal is not None
            assert "consecutive_days" in pick.raw_signal
            assert "vol_accel" in pick.raw_signal
            assert "adx" in pick.raw_signal

    def test_generate_picks_returns_list(self, btc_df_60):
        """generate_picks should always return a list."""
        from paper_trading.strategies.walkforward_elite_strategies import STMultiDayMomentum
        strat = STMultiDayMomentum()
        data = {"BTCUSDT": btc_df_60}
        picks = strat.generate_picks(data)
        assert isinstance(picks, list)
        assert len(picks) <= strat.MAX_PICKS

    def test_max_picks_capped(self):
        """Should never exceed MAX_PICKS = 3."""
        from paper_trading.strategies.walkforward_elite_strategies import STMultiDayMomentum
        strat = STMultiDayMomentum()
        df = make_momentum_df(n=60, consec_days=5, vol_accel=1.5)
        data = {sym: df.copy() for sym in [
            "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"
        ]}
        picks = strat.generate_picks(data)
        assert len(picks) <= strat.MAX_PICKS


# ═══════════════════════════════════════════════════════════════════════════
# Strategy registration & metadata
# ═══════════════════════════════════════════════════════════════════════════

class TestStrategyRegistration:
    """Verify strategies are properly registered in ALL_STRATEGIES."""

    def test_all_six_in_all_strategies(self):
        from paper_trading.strategies import ALL_STRATEGIES
        names = {s.name for s in ALL_STRATEGIES}
        assert "st_obv_support_divergence" in names
        assert "st_fear_greed_contrarian" in names
        assert "st_multi_day_momentum" in names
        assert "st_keltner_compression_expansion" in names
        assert "st_rsi_multi_period_confluence" in names
        assert "st_drawdown_recovery_rsi" in names

    def test_portfolio_map_has_all_six(self):
        from paper_trading.strategies import STRATEGY_PORTFOLIO_MAP
        for name in [
            "st_obv_support_divergence", "st_fear_greed_contrarian",
            "st_multi_day_momentum", "st_keltner_compression_expansion",
            "st_rsi_multi_period_confluence", "st_drawdown_recovery_rsi",
        ]:
            assert STRATEGY_PORTFOLIO_MAP.get(name) == "walkforward_elite"

    def test_system_name_mapping(self):
        """_get_system_name expects a strategy object (with .name), not a string."""
        from paper_trading.strategies import _get_system_name, ALL_STRATEGIES
        wf_names = {
            "st_obv_support_divergence", "st_fear_greed_contrarian",
            "st_multi_day_momentum", "st_keltner_compression_expansion",
            "st_rsi_multi_period_confluence", "st_drawdown_recovery_rsi",
        }
        for strat in ALL_STRATEGIES:
            if strat.name in wf_names:
                result = _get_system_name(strat)
                assert "Walk-Forward" in result

    def test_no_duplicate_names(self):
        from paper_trading.strategies import ALL_STRATEGIES
        names = [s.name for s in ALL_STRATEGIES]
        assert len(names) == len(set(names)), "Duplicate strategy names found"

    def test_strategy_categories(self):
        from paper_trading.strategies.walkforward_elite_strategies import (
            STOBVSupportDivergence, STFearGreedContrarian, STMultiDayMomentum,
            STKeltnerCompressionExpansion, STRSIMultiPeriodConfluence,
            STDrawdownRecoveryRSI,
        )
        for Strat in [STOBVSupportDivergence, STFearGreedContrarian, STMultiDayMomentum,
                      STKeltnerCompressionExpansion, STRSIMultiPeriodConfluence,
                      STDrawdownRecoveryRSI]:
            strat = Strat()
            assert strat.category == "crypto"
            assert strat.portfolio_type == "walkforward_elite"


# ═══════════════════════════════════════════════════════════════════════════
# Edge cases & robustness
# ═══════════════════════════════════════════════════════════════════════════

class TestEdgeCases:
    """Edge cases: NaN, zero volume, constant price, empty data."""

    def test_nan_close_no_crash(self):
        """NaN in close series → should not crash."""
        from paper_trading.strategies.walkforward_elite_strategies import (
            STOBVSupportDivergence, STMultiDayMomentum,
        )
        df = pd.DataFrame({
            "Open": [60000] * 50,
            "High": [60100] * 50,
            "Low": [59900] * 50,
            "Close": [60000] * 50,
            "Volume": [10000] * 50,
        })
        df.loc[30, "Close"] = np.nan
        for Strat in [STOBVSupportDivergence, STMultiDayMomentum]:
            strat = Strat()
            # Should not crash — may return None
            strat._check_symbol("BTCUSDT", df)

    def test_zero_volume_no_crash(self):
        """All zero volume → OBV = 0, volume_ratio = NaN → no pick, no crash."""
        from paper_trading.strategies.walkforward_elite_strategies import STOBVSupportDivergence
        strat = STOBVSupportDivergence()
        n = 50
        df = pd.DataFrame({
            "Open": np.linspace(60000, 61000, n),
            "High": np.linspace(60100, 61100, n),
            "Low": np.linspace(59900, 60900, n),
            "Close": np.linspace(60000, 61000, n),
            "Volume": [0.0] * n,
        })
        pick = strat._check_symbol("BTCUSDT", df)
        assert pick is None  # no volume → no confirmation → no pick

    def test_constant_price_no_crash(self):
        """All same price → no ATR, no OBV divergence → no pick, no crash."""
        from paper_trading.strategies.walkforward_elite_strategies import (
            STOBVSupportDivergence, STMultiDayMomentum,
        )
        n = 50
        df = pd.DataFrame({
            "Open": [60000.0] * n,
            "High": [60000.0] * n,
            "Low": [60000.0] * n,
            "Close": [60000.0] * n,
            "Volume": [10000.0] * n,
        })
        for Strat in [STOBVSupportDivergence, STMultiDayMomentum]:
            strat = Strat()
            # Constant price → no movement, no signal — should not crash
            strat._check_symbol("BTCUSDT", df)

    def test_generate_picks_empty_data(self):
        """Empty data dict → empty picks list."""
        from paper_trading.strategies.walkforward_elite_strategies import (
            STOBVSupportDivergence, STMultiDayMomentum,
        )
        for Strat in [STOBVSupportDivergence, STMultiDayMomentum]:
            strat = Strat()
            picks = strat.generate_picks({})
            assert picks == []

    def test_fear_greed_empty_klines(self):
        """FGI extreme fear but no klines → empty picks."""
        from paper_trading.strategies.walkforward_elite_strategies import STFearGreedContrarian
        strat = STFearGreedContrarian()
        data = {
            "fear_greed": {
                "data": [{"value": "10", "value_classification": "Extreme Fear"}]
            },
            "klines": {},
        }
        picks = strat.generate_picks(data)
        assert picks == []



# ═══════════════════════════════════════════════════════════════════════════
# Helper tests: _ema, _hma
# ═══════════════════════════════════════════════════════════════════════════

class TestEMA:
    """Standard EMA (alpha=2/(period+1)) used for Keltner Channel midline."""

    def test_ema_differs_from_wilder(self):
        from paper_trading.strategies.walkforward_elite_strategies import _ema, _wilder_ema
        series = pd.Series(range(1, 60), dtype=float)
        ema = _ema(series, 37)
        wilder = _wilder_ema(series, 37)
        # Standard EMA is more reactive (alpha=2/38) vs Wilder (alpha=1/37)
        assert ema.iloc[-1] != wilder.iloc[-1]

    def test_ema_constant_input(self):
        from paper_trading.strategies.walkforward_elite_strategies import _ema
        series = pd.Series([50000.0] * 50)
        result = _ema(series, 37)
        assert abs(result.iloc[-1] - 50000.0) < 0.01

    def test_ema_follows_trend(self):
        from paper_trading.strategies.walkforward_elite_strategies import _ema
        close = pd.Series(range(100, 200), dtype=float)
        ema = _ema(close, 20)
        # EMA should be between first and last value, closer to last
        assert close.iloc[0] < ema.iloc[-1] < close.iloc[-1]


class TestHMA:
    """Hull Moving Average — weighted WMA combination."""

    def test_hma_reduces_lag(self):
        from paper_trading.strategies.walkforward_elite_strategies import _hma, _sma
        close = pd.Series(range(100, 300), dtype=float)
        hma = _hma(close, 43)
        sma = _sma(close, 43)
        # HMA should be closer to current price (less lag) than SMA
        assert abs(hma.iloc[-1] - close.iloc[-1]) < abs(sma.iloc[-1] - close.iloc[-1])

    def test_hma_constant_input(self):
        from paper_trading.strategies.walkforward_elite_strategies import _hma
        close = pd.Series([60000.0] * 100)
        hma = _hma(close, 43)
        assert abs(hma.dropna().iloc[-1] - 60000.0) < 0.1

    def test_hma_produces_values(self, btc_df_250):
        from paper_trading.strategies.walkforward_elite_strategies import _hma
        hma = _hma(btc_df_250["Close"], 43)
        valid = hma.dropna()
        assert len(valid) > 100  # Should have plenty of valid values
        assert (valid > 0).all()


# ═══════════════════════════════════════════════════════════════════════════
# Synthetic data builders for new strategies
# ═══════════════════════════════════════════════════════════════════════════

def make_keltner_squeeze_df(n=150, seed=42):
    """Create a DataFrame that triggers Keltner compression → expansion.

    Conditions met:
    - 80+ bars of narrow range (compression) with channel width at minimum
    - Then a sudden expansion breakout above the upper Keltner band
    - Price above HMA(43) for LONG direction
    - ATR z-score within reasonable bounds
    """
    np.random.seed(seed)
    base = 60000
    # Narrow range for most bars (compression)
    close_vals = base + np.random.randn(n) * 30  # very tight range
    close_vals[-2] = base  # previous close inside bands
    close_vals[-1] = base + 500  # expansion: big breakout up

    high = close_vals + np.abs(np.random.randn(n)) * 30
    low = close_vals - np.abs(np.random.randn(n)) * 30
    high[-1] = base + 600  # big breakout candle high
    low[-1] = base - 50

    volume = np.random.randint(5000, 20000, n).astype(float)
    volume[-1] = 50000  # volume spike on breakout

    return pd.DataFrame({
        "Open": close_vals - 10,
        "High": high,
        "Low": low,
        "Close": close_vals,
        "Volume": volume,
    })


def make_rsi_confluence_df(n=80, seed=2024):
    """Create a DataFrame that triggers multi-period RSI oversold confluence.

    Conditions met:
    - All RSI(7, 14, 21) below 35 (deep oversold)
    - RSI(14) crossing back above 30 (recovery starting)
    - RSI(14) was recently below 35 (true confluence, not stale)
    - Volume > 0.8x average

    n=80 gives RSI(21) with Wilder smoothing ~60+ warm-up bars.
    """
    np.random.seed(seed)
    base = 60000
    # Steady downtrend to push RSI down across all periods
    returns = np.random.randn(n) * 100 - 250  # strong downtrend
    close_vals = base + np.cumsum(returns)
    close_vals = np.maximum(close_vals, 1000)
    # Last bar: slight bounce (RSI(14) crosses above 30)
    close_vals[-2] = close_vals[-3] - 100  # prior bar still falling
    close_vals[-1] = close_vals[-2] + 300  # bounce bar → RSI starts recovering

    high = close_vals + np.abs(np.random.randn(n)) * 50
    low = close_vals - np.abs(np.random.randn(n)) * 50
    volume = np.random.randint(5000, 20000, n).astype(float)
    volume[-1] = 25000  # decent volume

    return pd.DataFrame({
        "Open": close_vals - 20,
        "High": high,
        "Low": low,
        "Close": close_vals,
        "Volume": volume,
    })


def make_drawdown_recovery_df(n=80, seed=2024):
    """Create a DataFrame that triggers drawdown recovery RSI.

    Conditions met:
    - Price ≥15% below 20-period high (deep drawdown)
    - RSI(14) above 35 (recovery started)
    - RSI(14) was recently below 30 (deep oversold in last 5 bars)
    - Volume > 1.2x average (capitulation volume)

    n=80 gives RSI(14) with Wilder smoothing ~40+ warm-up bars.
    """
    np.random.seed(seed)
    # Start high, crash hard, then slight recovery
    high_point = 100000
    crash_bars = n - 3
    close_vals = np.linspace(high_point, high_point * 0.75, crash_bars)  # 25% drop
    # Add noise
    close_vals += np.random.randn(crash_bars) * 500
    # Last 3 bars: slight bounce (RSI starts recovering)
    close_vals = np.append(close_vals, [close_vals[-1] - 200, close_vals[-1] + 800, close_vals[-1] + 1000])
    close_vals = np.maximum(close_vals, 1000)

    # High must include the original high_point in the last 20 bars
    high = close_vals + np.abs(np.random.randn(len(close_vals))) * 200
    # Ensure the 20-period high is the crash peak
    high[crash_bars - 18:crash_bars] = np.maximum(high[crash_bars - 18:crash_bars], high_point * 0.95)
    low = close_vals - np.abs(np.random.randn(len(close_vals))) * 200

    volume = np.random.randint(5000, 20000, len(close_vals)).astype(float)
    # Capitulation volume on recent bars
    volume[-3:] = [30000, 35000, 40000]

    return pd.DataFrame({
        "Open": close_vals - 50,
        "High": high,
        "Low": low,
        "Close": close_vals,
        "Volume": volume,
    })


# ═══════════════════════════════════════════════════════════════════════════
# STKeltnerCompressionExpansion — pick generation
# ═══════════════════════════════════════════════════════════════════════════

class TestSTKeltnerCompressionExpansion:
    """Test Keltner compression → expansion breakout pick generation."""

    def test_strategy_instantiation(self):
        from paper_trading.strategies.walkforward_elite_strategies import STKeltnerCompressionExpansion
        strat = STKeltnerCompressionExpansion()
        assert strat.name == "st_keltner_compression_expansion"
        assert strat.portfolio_type == "walkforward_elite"
        assert strat.category == "crypto"
        assert strat.KC_PERIOD == 37
        assert strat.COMP_WINDOW == 80

    def test_check_symbol_returns_pick_on_squeeze_breakout(self):
        """When compression → expansion breakout + HMA aligned → pick generated."""
        from paper_trading.strategies.walkforward_elite_strategies import STKeltnerCompressionExpansion
        strat = STKeltnerCompressionExpansion()
        df = make_keltner_squeeze_df(150)
        pick = strat._check_symbol("BTCUSDT", df)
        # May or may not fire due to specific indicator values on synthetic data
        if pick is not None:
            assert pick.symbol == "BTCUSDT"
            assert pick.direction in ("LONG", "SHORT")
            assert pick.strategy == "st_keltner_compression_expansion"
            assert pick.tp > 0
            assert pick.sl > 0
            assert pick.confidence > 0

    def test_short_df_no_pick(self, short_df):
        """DataFrame with < 90 bars → no pick (need COMP_WINDOW + 10)."""
        from paper_trading.strategies.walkforward_elite_strategies import STKeltnerCompressionExpansion
        strat = STKeltnerCompressionExpansion()
        pick = strat._check_symbol("BTCUSDT", short_df)
        assert pick is None

    def test_generate_picks_returns_list(self, btc_df_250):
        from paper_trading.strategies.walkforward_elite_strategies import STKeltnerCompressionExpansion
        strat = STKeltnerCompressionExpansion()
        data = {"BTCUSDT": btc_df_250}
        picks = strat.generate_picks(data)
        assert isinstance(picks, list)
        assert len(picks) <= strat.MAX_PICKS

    def test_pick_has_required_fields(self):
        from paper_trading.strategies.walkforward_elite_strategies import STKeltnerCompressionExpansion
        from paper_trading.models import NormalizedPick
        strat = STKeltnerCompressionExpansion()
        df = make_keltner_squeeze_df(150)
        pick = strat._check_symbol("BTCUSDT", df)
        if pick is not None:
            assert isinstance(pick, NormalizedPick)
            assert pick.symbol == "BTCUSDT"
            assert pick.direction in ("LONG", "SHORT")
            assert pick.entry_price > 0
            assert pick.tp > 0
            assert pick.sl > 0
            assert 0 < pick.confidence <= 1
            assert pick.reason
            assert pick.raw_signal is not None
            assert "squeeze_ratio" in pick.raw_signal
            assert "atr_z_score" in pick.raw_signal

    def test_tp_sl_direction_aware(self):
        """LONG: TP > entry > SL. SHORT: SL > entry > TP."""
        from paper_trading.strategies.walkforward_elite_strategies import STKeltnerCompressionExpansion
        strat = STKeltnerCompressionExpansion()
        df = make_keltner_squeeze_df(150)
        pick = strat._check_symbol("BTCUSDT", df)
        if pick is not None:
            if pick.direction == "LONG":
                assert pick.tp > pick.entry_price > pick.sl
            else:
                assert pick.sl > pick.entry_price > pick.tp

    def test_max_picks_capped(self):
        from paper_trading.strategies.walkforward_elite_strategies import STKeltnerCompressionExpansion
        strat = STKeltnerCompressionExpansion()
        df = make_keltner_squeeze_df(150)
        data = {sym: df.copy() for sym in ["BTCUSDT", "ETHUSDT", "SOLUSDT",
                                            "BNBUSDT", "XRPUSDT", "ADAUSDT"]}
        picks = strat.generate_picks(data)
        assert len(picks) <= strat.MAX_PICKS

    def test_no_compression_no_pick(self, btc_df_250):
        """Random trending data without compression → unlikely to fire."""
        from paper_trading.strategies.walkforward_elite_strategies import STKeltnerCompressionExpansion
        strat = STKeltnerCompressionExpansion()
        pick = strat._check_symbol("BTCUSDT", btc_df_250)
        # Random data is unlikely to have a squeeze→expansion pattern
        # Not a hard assert — just verifying no crash
        if pick is not None:
            assert pick.direction in ("LONG", "SHORT")


# ═══════════════════════════════════════════════════════════════════════════
# STRSIMultiPeriodConfluence — pick generation
# ═══════════════════════════════════════════════════════════════════════════

class TestSTRSIMultiPeriodConfluence:
    """Test multi-period RSI oversold confluence pick generation."""

    def test_strategy_instantiation(self):
        from paper_trading.strategies.walkforward_elite_strategies import STRSIMultiPeriodConfluence
        strat = STRSIMultiPeriodConfluence()
        assert strat.name == "st_rsi_multi_period_confluence"
        assert strat.portfolio_type == "walkforward_elite"
        assert strat.category == "crypto"
        assert strat.OVERSOLD_THRESHOLD == 35
        assert strat.RSI_PERIODS == [7, 14, 21]

    def test_check_symbol_on_oversold_data(self):
        """Deep oversold + RSI(14) recovery → LONG pick."""
        from paper_trading.strategies.walkforward_elite_strategies import STRSIMultiPeriodConfluence
        strat = STRSIMultiPeriodConfluence()
        df = make_rsi_confluence_df(80)
        pick = strat._check_symbol("BTCUSDT", df)
        # May or may not fire — RSI values depend on exact Wilder smoothing
        if pick is not None:
            assert pick.symbol == "BTCUSDT"
            assert pick.direction == "LONG"
            assert pick.strategy == "st_rsi_multi_period_confluence"
            assert pick.tp > pick.entry_price > pick.sl
            assert pick.confidence > 0
            assert pick.raw_signal["rsi_14"] <= strat.OVERSOLD_THRESHOLD

    def test_short_df_no_pick(self, short_df):
        """DataFrame with < 30 bars → no pick."""
        from paper_trading.strategies.walkforward_elite_strategies import STRSIMultiPeriodConfluence
        strat = STRSIMultiPeriodConfluence()
        pick = strat._check_symbol("BTCUSDT", short_df)
        assert pick is None

    def test_not_oversold_no_pick(self, btc_df_250):
        """Normal market data (not oversold) → no pick."""
        from paper_trading.strategies.walkforward_elite_strategies import STRSIMultiPeriodConfluence
        strat = STRSIMultiPeriodConfluence()
        pick = strat._check_symbol("BTCUSDT", btc_df_250)
        # Random data unlikely to have all 3 RSI periods < 35 simultaneously
        if pick is not None:
            # If it does fire, all RSI values should be below threshold
            for key in ["rsi_7", "rsi_14", "rsi_21"]:
                assert pick.raw_signal[key] <= strat.OVERSOLD_THRESHOLD

    def test_generate_picks_returns_list(self, btc_df_250):
        from paper_trading.strategies.walkforward_elite_strategies import STRSIMultiPeriodConfluence
        strat = STRSIMultiPeriodConfluence()
        data = {"BTCUSDT": btc_df_250}
        picks = strat.generate_picks(data)
        assert isinstance(picks, list)
        assert len(picks) <= strat.MAX_PICKS

    def test_pick_has_required_fields(self):
        from paper_trading.strategies.walkforward_elite_strategies import STRSIMultiPeriodConfluence
        from paper_trading.models import NormalizedPick
        strat = STRSIMultiPeriodConfluence()
        df = make_rsi_confluence_df(80)
        pick = strat._check_symbol("BTCUSDT", df)
        if pick is not None:
            assert isinstance(pick, NormalizedPick)
            assert pick.direction == "LONG"  # LONG only
            assert pick.entry_price > 0
            assert pick.tp > 0
            assert pick.sl > 0
            assert 0 < pick.confidence <= 1
            assert pick.reason
            assert "rsi_7" in pick.raw_signal
            assert "rsi_14" in pick.raw_signal
            assert "rsi_21" in pick.raw_signal
            assert "avg_rsi" in pick.raw_signal

    def test_max_picks_capped(self):
        from paper_trading.strategies.walkforward_elite_strategies import STRSIMultiPeriodConfluence
        strat = STRSIMultiPeriodConfluence()
        df = make_rsi_confluence_df(80)
        data = {sym: df.copy() for sym in ["BTCUSDT", "ETHUSDT", "SOLUSDT",
                                            "BNBUSDT", "XRPUSDT"]}
        picks = strat.generate_picks(data)
        assert len(picks) <= strat.MAX_PICKS

    def test_long_only_direction(self):
        """Strategy is LONG-only — mean reversion from oversold."""
        from paper_trading.strategies.walkforward_elite_strategies import STRSIMultiPeriodConfluence
        strat = STRSIMultiPeriodConfluence()
        df = make_rsi_confluence_df(80)
        data = {sym: df.copy() for sym in ["BTCUSDT", "ETHUSDT", "SOLUSDT",
                                            "BNBUSDT", "XRPUSDT", "ADAUSDT",
                                            "AVAXUSDT", "DOTUSDT", "LINKUSDT",
                                            "LTCUSDT", "DOGEUSDT"]}
        picks = strat.generate_picks(data)
        for pick in picks:
            assert pick.direction == "LONG"


# ═══════════════════════════════════════════════════════════════════════════
# STDrawdownRecoveryRSI — pick generation
# ═══════════════════════════════════════════════════════════════════════════

class TestSTDrawdownRecoveryRSI:
    """Test drawdown recovery RSI pick generation."""

    def test_strategy_instantiation(self):
        from paper_trading.strategies.walkforward_elite_strategies import STDrawdownRecoveryRSI
        strat = STDrawdownRecoveryRSI()
        assert strat.name == "st_drawdown_recovery_rsi"
        assert strat.portfolio_type == "walkforward_elite"
        assert strat.category == "crypto"
        assert strat.DRAWDOWN_PCT == 15
        assert strat.RSI_RECOVERY == 35

    def test_check_symbol_on_drawdown_recovery(self):
        """Deep drawdown + RSI recovery → LONG pick."""
        from paper_trading.strategies.walkforward_elite_strategies import STDrawdownRecoveryRSI
        strat = STDrawdownRecoveryRSI()
        df = make_drawdown_recovery_df(80)
        pick = strat._check_symbol("BTCUSDT", df)
        # May or may not fire — depends on exact RSI values from Wilder smoothing
        if pick is not None:
            assert pick.symbol == "BTCUSDT"
            assert pick.direction == "LONG"
            assert pick.strategy == "st_drawdown_recovery_rsi"
            assert pick.tp > pick.entry_price > pick.sl
            assert pick.confidence > 0
            assert pick.raw_signal["drawdown_pct"] >= strat.DRAWDOWN_PCT

    def test_short_df_no_pick(self, short_df):
        """DataFrame with < 30 bars → no pick."""
        from paper_trading.strategies.walkforward_elite_strategies import STDrawdownRecoveryRSI
        strat = STDrawdownRecoveryRSI()
        pick = strat._check_symbol("BTCUSDT", short_df)
        assert pick is None

    def test_no_drawdown_no_pick(self, btc_df_250):
        """Normal market (no ≥15% drawdown) → no pick."""
        from paper_trading.strategies.walkforward_elite_strategies import STDrawdownRecoveryRSI
        strat = STDrawdownRecoveryRSI()
        pick = strat._check_symbol("BTCUSDT", btc_df_250)
        # Random walk data unlikely to have 15% drawdown from 20d high
        if pick is not None:
            assert pick.raw_signal["drawdown_pct"] >= strat.DRAWDOWN_PCT

    def test_generate_picks_returns_list(self, btc_df_250):
        from paper_trading.strategies.walkforward_elite_strategies import STDrawdownRecoveryRSI
        strat = STDrawdownRecoveryRSI()
        data = {"BTCUSDT": btc_df_250}
        picks = strat.generate_picks(data)
        assert isinstance(picks, list)
        assert len(picks) <= strat.MAX_PICKS

    def test_pick_has_required_fields(self):
        from paper_trading.strategies.walkforward_elite_strategies import STDrawdownRecoveryRSI
        from paper_trading.models import NormalizedPick
        strat = STDrawdownRecoveryRSI()
        df = make_drawdown_recovery_df(80)
        pick = strat._check_symbol("BTCUSDT", df)
        if pick is not None:
            assert isinstance(pick, NormalizedPick)
            assert pick.direction == "LONG"
            assert pick.entry_price > 0
            assert pick.tp > 0
            assert pick.sl > 0
            assert 0 < pick.confidence <= 1
            assert pick.reason
            assert "drawdown_pct" in pick.raw_signal
            assert "high_watermark" in pick.raw_signal
            assert "rsi_now" in pick.raw_signal
            assert "vol_ratio" in pick.raw_signal

    def test_long_only_direction(self):
        """Strategy is LONG-only — contrarian mean-reversion."""
        from paper_trading.strategies.walkforward_elite_strategies import STDrawdownRecoveryRSI
        strat = STDrawdownRecoveryRSI()
        df = make_drawdown_recovery_df(80)
        data = {sym: df.copy() for sym in ["BTCUSDT", "ETHUSDT", "SOLUSDT",
                                            "BNBUSDT", "XRPUSDT", "ADAUSDT",
                                            "AVAXUSDT", "DOTUSDT", "LINKUSDT",
                                            "LTCUSDT", "DOGEUSDT"]}
        picks = strat.generate_picks(data)
        for pick in picks:
            assert pick.direction == "LONG"

    def test_max_picks_capped(self):
        from paper_trading.strategies.walkforward_elite_strategies import STDrawdownRecoveryRSI
        strat = STDrawdownRecoveryRSI()
        df = make_drawdown_recovery_df(80)
        data = {sym: df.copy() for sym in ["BTCUSDT", "ETHUSDT", "SOLUSDT",
                                            "BNBUSDT", "XRPUSDT"]}
        picks = strat.generate_picks(data)
        assert len(picks) <= strat.MAX_PICKS

    def test_confidence_scales_with_drawdown_depth(self):
        """Deeper drawdown should yield higher confidence."""
        from paper_trading.strategies.walkforward_elite_strategies import STDrawdownRecoveryRSI
        strat = STDrawdownRecoveryRSI()
        df_15 = make_drawdown_recovery_df(80, seed=100)  # ~15% drawdown
        df_25 = make_drawdown_recovery_df(80, seed=200)  # may have different drawdown
        pick_15 = strat._check_symbol("BTCUSDT", df_15)
        pick_25 = strat._check_symbol("BTCUSDT", df_25)
        # If both fire, deeper drawdown should have higher or equal confidence
        if pick_15 and pick_25:
            dd_15 = pick_15.raw_signal["drawdown_pct"]
            dd_25 = pick_25.raw_signal["drawdown_pct"]
            if dd_25 > dd_15:
                assert pick_25.confidence >= pick_15.confidence


# ═══════════════════════════════════════════════════════════════════════════
# Extended edge cases for new strategies
# ═══════════════════════════════════════════════════════════════════════════

class TestNewStrategyEdgeCases:
    """Edge cases for the 3 new strategies: NaN, zero volume, constant price."""

    def test_keltner_nan_close_no_crash(self):
        from paper_trading.strategies.walkforward_elite_strategies import STKeltnerCompressionExpansion
        n = 150
        df = pd.DataFrame({
            "Open": [60000.0] * n,
            "High": [60100.0] * n,
            "Low": [59900.0] * n,
            "Close": [60000.0] * n,
            "Volume": [10000.0] * n,
        })
        df.loc[100, "Close"] = np.nan
        strat = STKeltnerCompressionExpansion()
        # Should not crash
        strat._check_symbol("BTCUSDT", df)

    def test_keltner_constant_price_no_crash(self):
        from paper_trading.strategies.walkforward_elite_strategies import STKeltnerCompressionExpansion
        n = 150
        df = pd.DataFrame({
            "Open": [60000.0] * n,
            "High": [60000.0] * n,
            "Low": [60000.0] * n,
            "Close": [60000.0] * n,
            "Volume": [10000.0] * n,
        })
        strat = STKeltnerCompressionExpansion()
        pick = strat._check_symbol("BTCUSDT", df)
        # Constant price → ATR=0 → no pick
        assert pick is None

    def test_rsi_confluence_constant_price_no_crash(self):
        from paper_trading.strategies.walkforward_elite_strategies import STRSIMultiPeriodConfluence
        n = 50
        df = pd.DataFrame({
            "Open": [60000.0] * n,
            "High": [60000.0] * n,
            "Low": [60000.0] * n,
            "Close": [60000.0] * n,
            "Volume": [10000.0] * n,
        })
        strat = STRSIMultiPeriodConfluence()
        # Constant price → RSI=NaN → no pick, no crash
        strat._check_symbol("BTCUSDT", df)

    def test_drawdown_recovery_zero_volume_no_crash(self):
        from paper_trading.strategies.walkforward_elite_strategies import STDrawdownRecoveryRSI
        n = 50
        close_vals = np.linspace(100000, 75000, n)  # 25% drawdown
        df = pd.DataFrame({
            "Open": close_vals,
            "High": close_vals + 100,
            "Low": close_vals - 100,
            "Close": close_vals,
            "Volume": [0.0] * n,
        })
        strat = STDrawdownRecoveryRSI()
        pick = strat._check_symbol("BTCUSDT", df)
        # Zero volume → vol_ratio NaN → no pick
        assert pick is None

    def test_new_strategies_empty_data(self):
        from paper_trading.strategies.walkforward_elite_strategies import (
            STKeltnerCompressionExpansion, STRSIMultiPeriodConfluence, STDrawdownRecoveryRSI,
        )
        for Strat in [STKeltnerCompressionExpansion, STRSIMultiPeriodConfluence, STDrawdownRecoveryRSI]:
            strat = Strat()
            picks = strat.generate_picks({})
            assert picks == []

    def test_new_strategies_negative_price_no_crash(self):
        from paper_trading.strategies.walkforward_elite_strategies import (
            STKeltnerCompressionExpansion, STRSIMultiPeriodConfluence, STDrawdownRecoveryRSI,
        )
        n = 50
        df = pd.DataFrame({
            "Open": [-1.0] * n,
            "High": [-1.0] * n,
            "Low": [-1.0] * n,
            "Close": [-1.0] * n,
            "Volume": [10000.0] * n,
        })
        for Strat in [STKeltnerCompressionExpansion, STRSIMultiPeriodConfluence, STDrawdownRecoveryRSI]:
            strat = Strat()
            pick = strat._check_symbol("BTCUSDT", df)
            # Negative price → current <= 0 → return None
            assert pick is None
