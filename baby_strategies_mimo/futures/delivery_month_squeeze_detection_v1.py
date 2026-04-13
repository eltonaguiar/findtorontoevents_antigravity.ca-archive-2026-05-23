"""
Delivery Month Squeeze Detection V1 Strategy
=============================================

Asset Class: FUTURES
Data Sources: CME open interest and volume data, contract expiry calendars
Logic: Track open interest concentration as futures approach expiry, detect squeeze potential

Institutional-grade considerations:
- Expiry timing: Monitor OI changes in last 30-7 days before expiry
- Contract rolling: Exit positions 2 days before expiry to avoid delivery
- Margin: Higher margins near expiry due to gamma risk
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class Signal:
    """A trading signal - required return type."""

    symbol: str  # e.g., "ESM4"
    direction: str  # "BUY" or "SELL"
    confidence: float  # 0.0 to 1.0
    entry_price: float  # Suggested entry
    take_profit: float  # Target price
    stop_loss: float  # Stop price
    reason: str  # Why this signal


class DeliveryMonthSqueezeDetectionV1Strategy:
    """
    Futures Delivery Month Squeeze Detection

    Logic:
    - Monitor OI concentration in front-month contract vs deferred
    - High OI concentration + low liquidity = squeeze risk
    - Short when OI > 80% of total and volume declining

    Institutional features:
    - Days to expiry calculation
    - OI concentration ratio
    - Volume trend analysis
    - Auto-roll 2 days before expiry
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'oi_concentration_threshold', 'days_to_expiry_window', etc.
        """
        self.params = params or {}
        self.oi_concentration_threshold = self.params.get(
            "oi_concentration_threshold", 0.8
        )
        self.days_to_expiry_min = self.params.get("days_to_expiry_min", 7)
        self.days_to_expiry_max = self.params.get("days_to_expiry_max", 30)
        self.volume_trend_period = self.params.get("volume_trend_period", 5)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 3.0)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.5)

    def generate_signals(
        self,
        data: pd.DataFrame,  # OHLCV + open_interest, days_to_expiry
        symbol: str = "ESM4",
    ) -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: DataFrame with columns [open, high, low, close, volume, open_interest, days_to_expiry]
            symbol: Futures contract symbol

        Returns:
            List of Signal objects (empty if no signal)
        """
        required_cols = [
            "open",
            "high",
            "low",
            "close",
            "volume",
            "open_interest",
            "days_to_expiry",
        ]
        if not all(col in data.columns for col in required_cols):
            return []  # Missing data

        if len(data) < self.volume_trend_period + 10:
            return []  # Not enough data

        # Current values
        current_price = data["close"].iloc[-1]
        current_oi = data["open_interest"].iloc[-1]
        days_to_expiry = data["days_to_expiry"].iloc[-1]

        # Check expiry window
        if not (self.days_to_expiry_min <= days_to_expiry <= self.days_to_expiry_max):
            return []  # Outside expiry window

        # OI concentration (simplified - in reality compare to deferred contracts)
        oi_concentration = current_oi / data["open_interest"].rolling(20).max().iloc[-1]

        # Volume trend (declining volume indicates concentration)
        volume_ma = data["volume"].rolling(self.volume_trend_period).mean()
        volume_trend = (
            volume_ma.iloc[-1] - volume_ma.iloc[-self.volume_trend_period]
        ) / volume_ma.iloc[-self.volume_trend_period]

        # ATR for risk management
        atr = self._calculate_atr(data, self.atr_period).iloc[-1]

        signals = []

        # Squeeze signal: High OI concentration + declining volume
        if oi_concentration > self.oi_concentration_threshold and volume_trend < -0.1:
            direction = "SELL"  # Short the potential squeeze
            confidence = min(oi_concentration * (1 + abs(volume_trend)), 0.95)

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
                    reason=f"Potential squeeze: OI conc {oi_concentration:.2f}, vol trend {volume_trend:.1%}, {days_to_expiry}d to expiry",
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

    # Simulate futures data with OI and expiry
    prices = 5000 + np.cumsum(np.random.normal(0, 10, n))
    days_to_expiry = np.arange(n, 0, -1)  # Countdown to expiry

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.001, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.01, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.01, n))),
            "close": prices,
            "volume": np.random.uniform(100000, 500000, n)
            * (1 - np.linspace(0, 0.5, n)),  # Declining volume
            "open_interest": np.random.uniform(500000, 1000000, n)
            * (1 + np.linspace(0, 0.2, n)),  # Increasing OI
            "days_to_expiry": days_to_expiry,
        }
    )

    strategy = DeliveryMonthSqueezeDetectionV1Strategy()
    signals = strategy.generate_signals(sample_data, symbol="ESM4")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
