"""
ShortTermReturnReversalStrategy - Baby Strat
=============================================

Created by: Perplexity AI Strategy Bundle
Date: 2026-02-28

Academic Source: Jegadeesh & Titman (1993) "Returns to Buying Winners
  and Selling Losers" — short-term reversal at 1-week/1-month horizons
  generates significant abnormal returns from liquidity provision and
  overreaction. NY Fed Staff Report #513 confirms order-flow reversal
  at volatility extremes.

Strategy Logic:
- Entry: Z-score of N-bar returns exceeds threshold (contrarian)
- LONG when z <= -2.0 (strong recent loser, expect bounce)
- SHORT when z >= +2.0 (strong recent winner, expect pullback)
- Exit: ATR-based TP/SL only

Why it works:
- Extreme short-term moves exhaust one side of the order book
- Reversal strategies earn the liquidity premium
- Works across equities, crypto, and FX per academic literature
"""

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class ShortTermReturnReversalStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.lookback = self.params.get("lookback", 3)
        self.z_threshold = self.params.get("z_threshold", 2.0)
        self.std_window = self.params.get("std_window", 50)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 3.0)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 2.0)

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "BTCUSDT"
    ) -> List[Signal]:
        min_bars = self.std_window + self.lookback + 10
        if len(data) < min_bars:
            return []

        close = data["close"].astype(float)
        high = data["high"].astype(float)
        low = data["low"].astype(float)

        # N-bar return
        ret = close / close.shift(self.lookback) - 1

        # Standardize returns
        ret_mean = ret.rolling(self.std_window, min_periods=20).mean()
        ret_std = ret.rolling(self.std_window, min_periods=20).std()
        ret_z = (ret - ret_mean) / ret_std.replace(0, np.nan)

        # ATR
        tr = pd.concat(
            [high - low, (high - close.shift()).abs(), (low - close.shift()).abs()],
            axis=1,
        ).max(axis=1)
        atr = tr.rolling(self.atr_period, min_periods=1).mean()

        current_price = float(close.iloc[-1])
        current_z = float(ret_z.iloc[-1]) if np.isfinite(ret_z.iloc[-1]) else 0
        current_atr = float(atr.iloc[-1])

        if current_atr <= 0 or not np.isfinite(current_z):
            return []

        signals = []

        # LONG: strong recent loser (contrarian buy)
        if current_z <= -self.z_threshold:
            tp = current_price + self.tp_atr_mult * current_atr
            sl = current_price - self.sl_atr_mult * current_atr
            confidence = min(abs(current_z) / 5.0, 0.95)

            signals.append(
                Signal(
                    symbol=symbol,
                    direction="BUY",
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 8),
                    take_profit=round(tp, 8),
                    stop_loss=round(sl, 8),
                    reason=f"Short-term reversal: {self.lookback}-bar return z={current_z:.2f} (oversold), contrarian long",
                )
            )

        # SHORT: strong recent winner (contrarian sell)
        elif current_z >= self.z_threshold:
            tp = current_price - self.tp_atr_mult * current_atr
            sl = current_price + self.sl_atr_mult * current_atr
            confidence = min(abs(current_z) / 5.0, 0.95)

            signals.append(
                Signal(
                    symbol=symbol,
                    direction="SELL",
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 8),
                    take_profit=round(tp, 8),
                    stop_loss=round(sl, 8),
                    reason=f"Short-term reversal: {self.lookback}-bar return z={current_z:.2f} (overbought), contrarian short",
                )
            )

        return signals


if __name__ == "__main__":
    np.random.seed(42)
    n = 200
    returns = np.random.normal(0.0001, 0.02, n)
    prices = 50000 * np.exp(np.cumsum(returns))

    test_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.001, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.01, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.01, n))),
            "close": prices,
            "volume": np.random.uniform(100, 1000, n),
        }
    )

    strategy = ShortTermReturnReversalStrategy()
    signals = strategy.generate_signals(test_data, symbol="BTCUSDT")

    print(f"Generated {len(signals)} signals from {len(test_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
