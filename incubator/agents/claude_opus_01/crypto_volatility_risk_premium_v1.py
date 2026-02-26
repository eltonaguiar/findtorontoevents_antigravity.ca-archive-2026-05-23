"""
Volatility Risk Premium (VRP) Harvesting Strategy
==================================================

Created by: claude_opus_01
Date: 2026-02-26
Baby Strat #6

Strategy Logic:
- Calculate short-term realized vol (10-bar returns std)
- Calculate long-term realized vol (60-bar returns std)
- VRP ratio = short_vol / long_vol
- BUY when: VRP ratio < 0.6 (vol collapse = calm, price cheap) AND price < 20-SMA
- SELL when: VRP ratio > 1.8 (vol spike exhaustion) AND price > 20-SMA
- TP: 2.5x ATR, SL: 1.5x ATR
- Confidence: scaled by how extreme the VRP ratio is

Unique Value Proposition:
Harvests the most persistent risk premium in financial markets -- the tendency for
implied volatility to exceed realized volatility. In crypto, we approximate this
with realized vol regimes: when recent vol collapses relative to historical vol,
it signals a regime shift that precedes directional moves.

Academic backing: Carr & Wu (2009), Todorov (2010). VRP is the most persistent
risk premium in financial markets. Adapted to crypto realized vol framework.

Parameters (5): short_vol_window=10, long_vol_window=60, vrp_low_threshold=0.6,
                vrp_high_threshold=1.8, sma_period=20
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


class VolatilityRiskPremiumStrategy:
    """
    Volatility Risk Premium (VRP) Harvesting Strategy

    Exploits the documented tendency for implied vol > realized vol.
    In crypto, we use the ratio of short-term to long-term realized vol
    as a VRP proxy:

    - VRP ratio < low_threshold: recent vol collapsed vs historical.
      Market is "too calm" -- combined with price below SMA, buy the dip.
    - VRP ratio > high_threshold: vol spike exhaustion.
      Market overreacted -- combined with price above SMA, sell the top.
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dictionary with keys like 'short_vol_window', etc.
        """
        self.params = params or {}
        self.short_vol_window = self.params.get('short_vol_window', 10)
        self.long_vol_window = self.params.get('long_vol_window', 60)
        self.vrp_low_threshold = self.params.get('vrp_low_threshold', 0.6)
        self.vrp_high_threshold = self.params.get('vrp_high_threshold', 1.8)
        self.sma_period = self.params.get('sma_period', 20)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.5)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)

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
        min_bars = max(self.long_vol_window + 5, self.sma_period + 5, self.atr_period + 5)
        if len(data) < min_bars:
            return []

        # Calculate indicators
        short_vol = self._calculate_realized_vol(data['close'], self.short_vol_window)
        long_vol = self._calculate_realized_vol(data['close'], self.long_vol_window)
        sma = self._calculate_sma(data['close'], self.sma_period)
        atr = self._calculate_atr(data)

        current_short_vol = float(short_vol.iloc[-1])
        current_long_vol = float(long_vol.iloc[-1])
        current_sma = float(sma.iloc[-1])
        current_atr = float(atr.iloc[-1])
        current_price = float(data['close'].iloc[-1])

        # Avoid division by zero
        if current_long_vol < 1e-10:
            return []

        vrp_ratio = current_short_vol / current_long_vol

        if np.isnan(vrp_ratio) or np.isnan(current_atr) or current_atr <= 0:
            return []

        signals = []

        # --- BUY: vol collapse + price below SMA (cheap + calm before storm) ---
        if vrp_ratio < self.vrp_low_threshold and current_price < current_sma:
            # Confidence: lower VRP ratio = more extreme = higher confidence
            vrp_extremity = (self.vrp_low_threshold - vrp_ratio) / self.vrp_low_threshold
            price_discount = (current_sma - current_price) / current_sma
            confidence = 0.6 * vrp_extremity + 0.4 * min(price_discount * 10, 1.0)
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
                    f"VRP low: ratio={vrp_ratio:.3f} < {self.vrp_low_threshold} "
                    f"(vol collapse) + price ${current_price:,.0f} < SMA ${current_sma:,.0f}"
                )
            ))

        # --- SELL: vol spike exhaustion + price above SMA ---
        elif vrp_ratio > self.vrp_high_threshold and current_price > current_sma:
            vrp_extremity = (vrp_ratio - self.vrp_high_threshold) / self.vrp_high_threshold
            price_premium = (current_price - current_sma) / current_sma
            confidence = 0.6 * min(vrp_extremity, 1.0) + 0.4 * min(price_premium * 10, 1.0)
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
                    f"VRP high: ratio={vrp_ratio:.3f} > {self.vrp_high_threshold} "
                    f"(vol spike exhaustion) + price ${current_price:,.0f} > SMA ${current_sma:,.0f}"
                )
            ))

        return signals

    def _calculate_realized_vol(self, prices: pd.Series, window: int) -> pd.Series:
        """
        Calculate annualized realized volatility from log returns.

        Args:
            prices: Close price series
            window: Rolling window size

        Returns:
            Series of realized volatility values
        """
        log_returns = np.log(prices / prices.shift(1))
        vol = log_returns.rolling(window=window, min_periods=max(window // 2, 2)).std()
        return vol

    def _calculate_sma(self, prices: pd.Series, period: int) -> pd.Series:
        """Calculate Simple Moving Average."""
        return prices.rolling(window=period, min_periods=1).mean()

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

    # Generate synthetic OHLCV with volatility regime changes
    # Bars 0-99: low vol (calm market)
    # Bars 100-199: high vol (volatile market)
    # Bars 200-299: mixed vol (transitioning)
    prices = np.zeros(n)
    prices[0] = 50000.0
    for i in range(1, n):
        if i < 100:
            # Low vol regime
            prices[i] = prices[i - 1] * (1 + np.random.normal(-0.001, 0.005))
        elif i < 200:
            # High vol regime with upward drift
            prices[i] = prices[i - 1] * (1 + np.random.normal(0.002, 0.03))
        else:
            # Mixed: vol contracting again
            prices[i] = prices[i - 1] * (1 + np.random.normal(0.0, 0.008))

    test_data = pd.DataFrame({
        'open': prices * (1 + np.random.normal(0, 0.001, n)),
        'high': prices * (1 + np.abs(np.random.normal(0, 0.01, n))),
        'low': prices * (1 - np.abs(np.random.normal(0, 0.01, n))),
        'close': prices,
        'volume': np.random.uniform(100, 1000, n)
    })

    strategy = VolatilityRiskPremiumStrategy()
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
    print(f"=== Volatility Risk Premium Strategy ===")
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
