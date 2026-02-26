"""
Order Book Imbalance Proxy Strategy
=====================================

Created by: claude_opus_02
Date: 2026-02-26
Baby Strat #7

Strategy Logic:
- Approximate order book imbalance from OHLCV candle structure
- Buy pressure proxy: (close - low) / (high - low) -- how much of the bar is "bought"
- Sell pressure proxy: (high - close) / (high - low) -- how much is "sold"
- Imbalance = buy_pressure - sell_pressure (ranges -1 to +1)
- Smooth with 5-bar rolling average
- BUY when: avg imbalance > 0.4 AND volume > 1.5x avg AND RSI < 60
- SELL when: avg imbalance < -0.4 AND volume > 1.5x avg AND RSI > 40
- TP: 2.0x ATR, SL: 1.3x ATR
- Confidence: scaled by imbalance magnitude + volume ratio

Unique Value Proposition:
Extracts order flow information from standard OHLCV data without needing
Level 2 order book feeds. The close-to-range ratio is a well-documented
proxy for buying/selling pressure, combined with volume confirmation.

Academic backing: Cont, Kukanov & Stoikov (2014) -- order book imbalance
predicts short-term price moves. Kyle (1985) -- informed trading and price
impact.

Parameters (5): imbalance_window=5, imbalance_threshold=0.4, volume_mult=1.5,
                tp_atr_mult=2.0, sl_atr_mult=1.3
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


class OrderBookImbalanceProxyStrategy:
    """
    Order Book Imbalance Proxy Strategy

    Approximates order flow imbalance using OHLCV candle structure.
    The position of the close within the high-low range reveals
    buying vs selling pressure:

    - Close near high = buyers dominated (buy pressure)
    - Close near low = sellers dominated (sell pressure)
    - Imbalance = buy_pressure - sell_pressure, smoothed over N bars
    - Combined with volume surge and RSI filter for confirmation
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dictionary with keys like 'imbalance_window', etc.
        """
        self.params = params or {}
        self.imbalance_window = self.params.get('imbalance_window', 5)
        self.imbalance_threshold = self.params.get('imbalance_threshold', 0.4)
        self.volume_mult = self.params.get('volume_mult', 1.5)
        self.volume_avg_window = self.params.get('volume_avg_window', 20)
        self.rsi_period = self.params.get('rsi_period', 14)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.3)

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
        min_bars = max(
            self.volume_avg_window + 5,
            self.rsi_period + 5,
            self.atr_period + 5,
            self.imbalance_window + 5
        )
        if len(data) < min_bars:
            return []

        # Calculate indicators
        imbalance = self._calculate_imbalance(data)
        avg_imbalance = imbalance.rolling(window=self.imbalance_window, min_periods=1).mean()
        vol_ratio = self._calculate_volume_ratio(data['volume'])
        rsi = self._calculate_rsi(data['close'])
        atr = self._calculate_atr(data)

        current_imbalance = float(avg_imbalance.iloc[-1])
        current_vol_ratio = float(vol_ratio.iloc[-1])
        current_rsi = float(rsi.iloc[-1])
        current_atr = float(atr.iloc[-1])
        current_price = float(data['close'].iloc[-1])

        if np.isnan(current_imbalance) or np.isnan(current_atr) or current_atr <= 0:
            return []

        signals = []
        volume_confirmed = current_vol_ratio > self.volume_mult

        # --- BUY: strong buy imbalance + volume surge + not overbought ---
        if (current_imbalance > self.imbalance_threshold
                and volume_confirmed
                and current_rsi < 60):

            # Confidence: higher imbalance = stronger signal, higher vol = more conviction
            imbalance_score = min((current_imbalance - self.imbalance_threshold) / (1.0 - self.imbalance_threshold), 1.0)
            volume_score = min((current_vol_ratio - self.volume_mult) / self.volume_mult, 1.0)
            confidence = 0.6 * imbalance_score + 0.4 * volume_score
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
                    f"Order imbalance BUY: avg_imbalance={current_imbalance:.3f} > {self.imbalance_threshold} "
                    f"+ vol {current_vol_ratio:.1f}x avg (RSI={current_rsi:.1f})"
                )
            ))

        # --- SELL: strong sell imbalance + volume surge + not oversold ---
        elif (current_imbalance < -self.imbalance_threshold
                and volume_confirmed
                and current_rsi > 40):

            imbalance_score = min((abs(current_imbalance) - self.imbalance_threshold) / (1.0 - self.imbalance_threshold), 1.0)
            volume_score = min((current_vol_ratio - self.volume_mult) / self.volume_mult, 1.0)
            confidence = 0.6 * imbalance_score + 0.4 * volume_score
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
                    f"Order imbalance SELL: avg_imbalance={current_imbalance:.3f} < -{self.imbalance_threshold} "
                    f"+ vol {current_vol_ratio:.1f}x avg (RSI={current_rsi:.1f})"
                )
            ))

        return signals

    def _calculate_imbalance(self, data: pd.DataFrame) -> pd.Series:
        """
        Calculate order book imbalance proxy from OHLCV candle structure.

        buy_pressure  = (close - low)  / (high - low)  -- 0 to 1
        sell_pressure = (high - close) / (high - low)  -- 0 to 1
        imbalance     = buy_pressure - sell_pressure    -- -1 to +1

        A doji (high == low) yields imbalance = 0.
        """
        bar_range = data['high'] - data['low']
        # Avoid division by zero for doji candles
        safe_range = bar_range.replace(0, np.nan)

        buy_pressure = (data['close'] - data['low']) / safe_range
        sell_pressure = (data['high'] - data['close']) / safe_range

        imbalance = (buy_pressure - sell_pressure).fillna(0.0)
        return imbalance

    def _calculate_volume_ratio(self, volume: pd.Series) -> pd.Series:
        """Calculate current volume as ratio of its rolling average."""
        avg_vol = volume.rolling(window=self.volume_avg_window, min_periods=1).mean()
        # Avoid division by zero
        safe_avg = avg_vol.replace(0, np.nan)
        ratio = volume / safe_avg
        return ratio.fillna(1.0)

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

    # Generate synthetic OHLCV with distinct buy/sell pressure candles
    base_price = 50000.0
    prices = np.zeros(n)
    prices[0] = base_price
    for i in range(1, n):
        # Random walk with slight mean reversion
        prices[i] = prices[i - 1] * (1 + np.random.normal(0.0001, 0.015))

    # Create OHLCV with realistic candle structure
    highs = np.zeros(n)
    lows = np.zeros(n)
    opens = np.zeros(n)
    volumes = np.zeros(n)

    for i in range(n):
        wick_up = prices[i] * abs(np.random.normal(0, 0.008))
        wick_down = prices[i] * abs(np.random.normal(0, 0.008))
        highs[i] = prices[i] + wick_up
        lows[i] = prices[i] - wick_down
        opens[i] = prices[i] * (1 + np.random.normal(0, 0.003))
        # Clamp open within high/low
        opens[i] = max(min(opens[i], highs[i]), lows[i])
        # Volume: occasional spikes
        if np.random.random() < 0.15:
            volumes[i] = np.random.uniform(800, 2000)  # Volume spike
        else:
            volumes[i] = np.random.uniform(100, 500)    # Normal volume

    test_data = pd.DataFrame({
        'open': opens,
        'high': highs,
        'low': lows,
        'close': prices,
        'volume': volumes
    })

    strategy = OrderBookImbalanceProxyStrategy()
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
    print(f"=== Order Book Imbalance Proxy Strategy ===")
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
