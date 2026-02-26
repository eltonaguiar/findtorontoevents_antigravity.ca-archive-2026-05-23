"""
Regime-Adaptive RSI Mean Reversion Strategy
============================================

Created by: claude_opus_01
Date: 2026-02-26
Baby Strat #5

Strategy Logic:
- Calculate rolling Hurst exponent (R/S method, 100-bar window)
- RSI mean reversion ONLY fires when market is mean-reverting (Hurst < 0.45)
- BUY when: Hurst < 0.45 AND RSI < 25 (deeply oversold)
- SELL when: Hurst < 0.45 AND RSI > 75 (deeply overbought)
- TP: 2.0x ATR, SL: 1.2x ATR (tight SL since regime filter improves accuracy)

Unique Value Proposition:
Eliminates the #1 failure mode of RSI strategies: applying them in trending markets
where oversold keeps going down. The Hurst exponent acts as a regime gate, only
allowing RSI signals when the market is statistically mean-reverting.

Academic backing: Hurst (1951), Mandelbrot (1971). RSI mean reversion only works
in mean-reverting regimes (H < 0.5).

Parameters (5): hurst_window=100, hurst_threshold=0.45, rsi_period=14,
                tp_atr_mult=2.0, sl_atr_mult=1.2
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Signal:
    """A trading signal - required return type."""
    symbol: str           # e.g., "BTCUSDT"
    direction: str        # "BUY" or "SELL"
    confidence: float     # 0.0 to 1.0
    entry_price: float    # Suggested entry
    take_profit: float    # Target price
    stop_loss: float      # Stop price
    reason: str           # Why this signal


class RegimeAdaptiveRSIStrategy:
    """
    Regime-Adaptive RSI Mean Reversion Strategy

    Only fires RSI mean-reversion signals when the Hurst exponent confirms
    the market is in a mean-reverting regime (H < 0.45). This eliminates
    the catastrophic failure mode of RSI in trending markets.

    Logic:
    - Compute rolling Hurst exponent via Rescaled Range (R/S) method
    - When Hurst < threshold: market is mean-reverting, RSI signals are valid
    - When Hurst >= threshold: market is trending or random walk, skip RSI
    - BUY: Hurst < 0.45 AND RSI < 25
    - SELL: Hurst < 0.45 AND RSI > 75
    - Confidence weighted by Hurst extremity + RSI extremity
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dictionary with keys like 'hurst_window', 'rsi_period', etc.
        """
        self.params = params or {}
        self.hurst_window = self.params.get('hurst_window', 100)
        self.hurst_threshold = self.params.get('hurst_threshold', 0.45)
        self.rsi_period = self.params.get('rsi_period', 14)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.2)
        self.rsi_oversold = self.params.get('rsi_oversold', 25)
        self.rsi_overbought = self.params.get('rsi_overbought', 75)

    def generate_signals(
        self,
        data: pd.DataFrame,
        symbol: str = "BTCUSDT"
    ) -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: DataFrame with columns [open, high, low, close, volume]
            symbol: Trading pair being analyzed

        Returns:
            List of Signal objects (empty if no signal)
        """
        min_bars = max(self.hurst_window, self.rsi_period + 10, self.atr_period + 5)
        if len(data) < min_bars:
            return []

        # Calculate indicators
        rsi = self._calculate_rsi(data['close'])
        atr = self._calculate_atr(data)
        hurst = self._hurst_exponent(data['close'].iloc[-self.hurst_window:].values)

        if np.isnan(hurst) or np.isnan(rsi.iloc[-1]) or np.isnan(atr.iloc[-1]):
            return []

        current_price = float(data['close'].iloc[-1])
        current_rsi = float(rsi.iloc[-1])
        current_atr = float(atr.iloc[-1])

        signals = []

        # Only fire signals in mean-reverting regimes
        if hurst >= self.hurst_threshold:
            return []  # Market is trending or random walk -- RSI is unreliable

        # --- BUY: deeply oversold in mean-reverting regime ---
        if current_rsi < self.rsi_oversold:
            # Confidence: lower Hurst = more mean-reverting, lower RSI = more oversold
            hurst_score = (self.hurst_threshold - hurst) / self.hurst_threshold
            rsi_score = (self.rsi_oversold - current_rsi) / self.rsi_oversold
            confidence = 0.4 * hurst_score + 0.6 * rsi_score
            confidence = float(np.clip(confidence, 0.05, 0.95))

            tp = current_price + (current_atr * self.tp_atr_mult)
            sl = current_price - (current_atr * self.sl_atr_mult)

            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2),
                stop_loss=round(sl, 2),
                reason=(
                    f"Regime-adaptive RSI oversold: RSI={current_rsi:.1f} < {self.rsi_oversold} "
                    f"in mean-reverting regime (Hurst={hurst:.3f} < {self.hurst_threshold})"
                )
            ))

        # --- SELL: deeply overbought in mean-reverting regime ---
        elif current_rsi > self.rsi_overbought:
            hurst_score = (self.hurst_threshold - hurst) / self.hurst_threshold
            rsi_score = (current_rsi - self.rsi_overbought) / (100 - self.rsi_overbought)
            confidence = 0.4 * hurst_score + 0.6 * rsi_score
            confidence = float(np.clip(confidence, 0.05, 0.95))

            tp = current_price - (current_atr * self.tp_atr_mult)
            sl = current_price + (current_atr * self.sl_atr_mult)

            signals.append(Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2),
                stop_loss=round(sl, 2),
                reason=(
                    f"Regime-adaptive RSI overbought: RSI={current_rsi:.1f} > {self.rsi_overbought} "
                    f"in mean-reverting regime (Hurst={hurst:.3f} < {self.hurst_threshold})"
                )
            ))

        return signals

    def _hurst_exponent(self, series: np.ndarray) -> float:
        """
        Calculate Hurst exponent using Rescaled Range (R/S) method.

        H < 0.5: mean-reverting
        H = 0.5: random walk
        H > 0.5: trending

        Based on Hurst (1951) and Mandelbrot (1971).
        """
        x = np.asarray(series, dtype=float)
        if len(x) < 20:
            return np.nan
        lags = np.arange(2, 20)
        tau = [np.std(x[lag:] - x[:-lag]) for lag in lags]
        tau = [t if t > 0 else 1e-8 for t in tau]
        poly = np.polyfit(np.log(lags), np.log(tau), 1)
        return float(np.clip(poly[0], 0.0, 1.0))

    def _calculate_rsi(self, prices: pd.Series) -> pd.Series:
        """Calculate Relative Strength Index."""
        delta = prices.diff()
        gains = delta.where(delta > 0, 0)
        losses = -delta.where(delta < 0, 0)
        avg_gains = gains.rolling(window=self.rsi_period, min_periods=1).mean()
        avg_losses = losses.rolling(window=self.rsi_period, min_periods=1).mean()
        rs = avg_gains / avg_losses
        rsi = 100 - (100 / (1 + rs))
        return rsi

    def _calculate_atr(self, data: pd.DataFrame) -> pd.Series:
        """Calculate Average True Range."""
        high = data['high']
        low = data['low']
        close = data['close']
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=self.atr_period, min_periods=1).mean()
        return atr


# ==============================================================================
# TESTING - Required: Verify your strategy works
# ==============================================================================

if __name__ == "__main__":
    """Expanding-window backtest with synthetic data."""

    np.random.seed(42)
    n = 300

    # Generate synthetic OHLCV data with regime changes
    # First 100 bars: mean-reverting (Ornstein-Uhlenbeck-like)
    # Next 100 bars: trending
    # Last 100 bars: mean-reverting again
    prices = np.zeros(n)
    prices[0] = 50000.0
    for i in range(1, n):
        if i < 100 or i >= 200:
            # Mean-reverting: pull back to 50000
            prices[i] = prices[i - 1] + 0.05 * (50000 - prices[i - 1]) + np.random.normal(0, 300)
        else:
            # Trending: steady drift up
            prices[i] = prices[i - 1] + 50 + np.random.normal(0, 200)

    test_data = pd.DataFrame({
        'open': prices * (1 + np.random.normal(0, 0.001, n)),
        'high': prices * (1 + np.abs(np.random.normal(0, 0.01, n))),
        'low': prices * (1 - np.abs(np.random.normal(0, 0.01, n))),
        'close': prices,
        'volume': np.random.uniform(100, 1000, n)
    })

    strategy = RegimeAdaptiveRSIStrategy()
    all_signals = []
    min_bars = 120

    for end_idx in range(min_bars, len(test_data)):
        window = test_data.iloc[:end_idx + 1]
        sigs = strategy.generate_signals(window, symbol="BTCUSDT")
        for s in sigs:
            all_signals.append((end_idx, s))

    # Print results
    buy_count = sum(1 for _, s in all_signals if s.direction == "BUY")
    sell_count = sum(1 for _, s in all_signals if s.direction == "SELL")
    print(f"=== Regime-Adaptive RSI Strategy ===")
    print(f"Bars analyzed: {n - min_bars}")
    print(f"Total signals: {len(all_signals)} (BUY: {buy_count}, SELL: {sell_count})")
    print(f"Signal rate: {len(all_signals) / (n - min_bars) * 100:.1f}%")

    if all_signals:
        avg_conf = np.mean([s.confidence for _, s in all_signals])
        print(f"Avg confidence: {avg_conf:.3f}")

    for bar_idx, sig in all_signals[:5]:
        print(f"\n  Bar {bar_idx}: {sig.direction} {sig.symbol}")
        print(f"    Confidence: {sig.confidence:.1%}")
        print(f"    Entry: ${sig.entry_price:,.2f}")
        print(f"    TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"    Reason: {sig.reason}")

    if len(all_signals) > 5:
        print(f"\n  ... and {len(all_signals) - 5} more signals")
