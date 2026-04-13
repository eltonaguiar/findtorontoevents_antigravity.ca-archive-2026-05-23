"""
VIX Futures Contango Decay Harvest V1 Strategy
==============================================

Asset Class: FUTURES
Data Sources: CFE VIX futures data, term structure calculations
Logic: SHORT VIX futures in steep contango, capture theta decay and roll-down

Institutional-grade considerations:
- Term structure: VIX futures typically in contango (except spikes)
- Roll management: Roll short positions to maintain exposure
- Volatility risk: Delta hedging and gamma management
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Signal:
    """A trading signal - required return type."""

    symbol: str  # e.g., "VXM4"
    direction: str  # "BUY" or "SELL"
    confidence: float  # 0.0 to 1.0
    entry_price: float  # Suggested entry
    take_profit: float  # Target price
    stop_loss: float  # Stop price
    reason: str  # Why this signal


class VixFuturesContangoDecayHarvestV1Strategy:
    """
    VIX Futures Contango Decay Harvest Strategy

    Logic:
    - Calculate VIX futures term structure (near vs far months)
    - Short futures when contango is steep (> historical average)
    - Harvest theta decay as futures converge to spot

    Institutional features:
    - Term structure slope calculations
    - Roll timing optimization
    - Volatility regime awareness
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'contango_threshold', 'roll_days', etc.
        """
        self.params = params or {}
        self.contango_threshold = self.params.get(
            "contango_threshold", 0.05
        )  # 5% contango
        self.lookback_period = self.params.get("lookback_period", 20)
        self.min_vix_level = self.params.get(
            "min_vix_level", 15
        )  # Avoid very low vol periods
        self.max_vix_level = self.params.get(
            "max_vix_level", 40
        )  # Avoid extreme vol spikes
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 2.5)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.2)

    def generate_signals(
        self,
        data: pd.DataFrame,  # OHLCV + term_structure columns
        symbol: str = "VXM4",
    ) -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: DataFrame with columns [open, high, low, close, volume, contango, vix_spot]
            symbol: VIX futures contract symbol

        Returns:
            List of Signal objects (empty if no signal)
        """
        required_cols = [
            "open",
            "high",
            "low",
            "close",
            "volume",
            "contango",
            "vix_spot",
        ]
        if not all(col in data.columns for col in required_cols):
            return []  # Missing data

        if len(data) < self.lookback_period + 10:
            return []  # Not enough data

        # Current market conditions
        current_contango = data["contango"].iloc[-1]
        current_vix = data["vix_spot"].iloc[-1]
        current_price = data["close"].iloc[-1]

        # Check VIX level bounds
        if not (self.min_vix_level <= current_vix <= self.max_vix_level):
            return []  # Outside volatility regime

        # Historical contango levels
        contango_ma = data["contango"].rolling(self.lookback_period).mean()
        contango_std = data["contango"].rolling(self.lookback_period).std()
        contango_zscore = (current_contango - contango_ma.iloc[-1]) / contango_std.iloc[
            -1
        ]

        # ATR for risk management
        atr = self._calculate_atr(data, self.atr_period).iloc[-1]

        signals = []

        # Contango harvest signal: Short when contango is steep
        if current_contango > self.contango_threshold and contango_zscore > 1.0:
            direction = "SELL"  # Short VIX futures to harvest decay
            confidence = min(contango_zscore / 2.0, 0.95)  # Scale confidence

            tp = current_price - (atr * self.tp_atr_mult)
            sl = current_price + (atr * self.sl_atr_mult)

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"Contango harvest: {current_contango:.1%} contango (z={contango_zscore:.1f}), VIX {current_vix:.1f}",
                )
            )

        return signals

    def _calculate_atr(self, data: pd.DataFrame, period: int = 14) -> pd.Series:
        """Calculate Average True Range."""
        high = data["high"]
        low = data["low"]
        close = data["close"]
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=period, min_periods=1).mean()
        return atr


if __name__ == "__main__":
    """Quick test with sample data."""
    np.random.seed(42)
    n = 100

    # Simulate VIX futures data
    vix_spot = 20 + np.random.normal(0, 5, n).clip(10, 50)
    # Contango typically 5-15% for VIX
    contango = 0.08 + np.random.normal(0, 0.03, n)
    prices = vix_spot * (
        1 + contango * np.random.uniform(0.5, 1.5, n)
    )  # Futures price > spot

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.01, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.05, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.05, n))),
            "close": prices,
            "volume": np.random.uniform(10000, 50000, n),
            "contango": contango,
            "vix_spot": vix_spot,
        }
    )

    strategy = VixFuturesContangoDecayHarvestV1Strategy()
    signals = strategy.generate_signals(sample_data, symbol="VXM4")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:.2f}")
        print(f"  TP: ${sig.take_profit:.2f} | SL: ${sig.stop_loss:.2f}")
        print(f"  Reason: {sig.reason}")
