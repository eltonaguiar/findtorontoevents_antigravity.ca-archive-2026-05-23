"""
VwapVolumeMeanReversionStrategy - Baby Strat
=============================================

Created by: Perplexity AI Strategy Bundle
Date: 2026-02-28

Practitioner Source: VWAP mean-reversion systems used by institutional
  intraday traders. Volume-weighting captures real traded prices, making
  the "fair value" signal more robust than pure price SMA.

Strategy Logic:
- Compute rolling VWAP over N bars
- Z-score price deviation from VWAP
- LONG when z <= -2.0 (price far below VWAP)
- SHORT when z >= +2.0 (price far above VWAP)
- Exit: ATR-based TP/SL only

Why it works:
- Institutional flows and market makers gravitate around VWAP benchmarks
- Price is pulled back toward VWAP after extreme deviations
- Volume-weighting adapts to actual traded levels, not just close prices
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


class VwapVolumeMeanReversionStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.vwap_length = self.params.get("vwap_length", 20)
        self.z_threshold = self.params.get("z_threshold", 2.0)
        self.std_window = self.params.get("std_window", 20)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 3.0)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 2.0)

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "BTCUSDT"
    ) -> List[Signal]:
        min_bars = max(self.vwap_length, self.std_window) + 15
        if len(data) < min_bars:
            return []

        close = data["close"].astype(float)
        high = data["high"].astype(float)
        low = data["low"].astype(float)
        volume = data["volume"].astype(float)

        # Rolling VWAP: sum(price * volume) / sum(volume) over window
        typical_price = (high + low + close) / 3
        pv = typical_price * volume
        cum_pv = pv.rolling(self.vwap_length, min_periods=5).sum()
        cum_vol = volume.rolling(self.vwap_length, min_periods=5).sum()
        vwap = cum_pv / cum_vol.replace(0, np.nan)

        # Deviation from VWAP
        deviation = close - vwap
        dev_std = deviation.rolling(self.std_window, min_periods=10).std()
        vwap_z = deviation / dev_std.replace(0, np.nan)

        # ATR
        tr = pd.concat(
            [high - low, (high - close.shift()).abs(), (low - close.shift()).abs()],
            axis=1,
        ).max(axis=1)
        atr = tr.rolling(self.atr_period, min_periods=1).mean()

        current_price = float(close.iloc[-1])
        current_z = float(vwap_z.iloc[-1]) if np.isfinite(vwap_z.iloc[-1]) else 0
        current_atr = float(atr.iloc[-1])
        current_vwap = float(vwap.iloc[-1]) if np.isfinite(vwap.iloc[-1]) else 0

        if current_atr <= 0 or not np.isfinite(current_z) or current_vwap <= 0:
            return []

        signals = []

        # LONG: price far below VWAP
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
                    reason=f"VWAP mean-reversion: price {current_price:.2f} vs VWAP {current_vwap:.2f} (z={current_z:.2f}), oversold",
                )
            )

        # SHORT: price far above VWAP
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
                    reason=f"VWAP mean-reversion: price {current_price:.2f} vs VWAP {current_vwap:.2f} (z={current_z:.2f}), overbought",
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

    strategy = VwapVolumeMeanReversionStrategy()
    signals = strategy.generate_signals(test_data, symbol="BTCUSDT")

    print(f"Generated {len(signals)} signals from {len(test_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
