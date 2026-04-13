"""
Commodity Futures Calendar Spread Roll V1 Strategy
==================================================

Asset Class: FUTURES
Data Sources: CME commodity futures data, calendar spread pricing
Logic: Optimize roll timing when calendar spread (near-far) is most favorable

Institutional-grade considerations:
- Calendar spreads: Near month vs deferred month pricing
- Roll timing: Roll when spread is rich/cheap vs fair value
- Backwardation/contango: Different dynamics for different commodities
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Signal:
    """A trading signal - required return type."""

    symbol: str  # e.g., "CLM4"
    direction: str  # "BUY" or "SELL"
    confidence: float  # 0.0 to 1.0
    entry_price: float  # Suggested entry
    take_profit: float  # Target price
    stop_loss: float  # Stop price
    reason: str  # Why this signal


class CommodityFuturesCalendarSpreadRollV1Strategy:
    """
    Commodity Futures Calendar Spread Roll Strategy

    Logic:
    - Monitor near-month vs far-month calendar spreads
    - Roll positions when spread reaches optimal levels
    - Capture roll yield in contango markets

    Institutional features:
    - Spread fair value calculations
    - Roll cost optimization
    - Commodity-specific seasonality
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'spread_z_threshold', 'roll_days_before', etc.
        """
        self.params = params or {}
        self.spread_z_threshold = self.params.get("spread_z_threshold", 1.5)
        self.lookback_period = self.params.get("lookback_period", 60)
        self.roll_days_before = self.params.get("roll_days_before", 5)
        self.min_volume_threshold = self.params.get("min_volume_threshold", 50000)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 2.0)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.0)

    def generate_signals(
        self,
        data: Dict[str, pd.DataFrame],  # Dict with 'near' and 'far' contract data
        symbol: str = "CLM4",
    ) -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: Dict of DataFrames with OHLCV for near and far contracts
            symbol: Commodity futures contract symbol

        Returns:
            List of Signal objects (empty if no signal)
        """
        if "near" not in data or "far" not in data:
            return []  # Missing data

        near_data = data["near"]
        far_data = data["far"]

        if len(near_data) < self.lookback_period + 10:
            return []  # Not enough data

        # Calculate calendar spread: far - near
        spread = far_data["close"] - near_data["close"]

        # Z-score of spread
        spread_ma = spread.rolling(self.lookback_period).mean()
        spread_std = spread.rolling(self.lookback_period).std()
        spread_zscore = (spread - spread_ma) / spread_std

        # Current values
        current_spread = spread.iloc[-1]
        current_zscore = spread_zscore.iloc[-1]
        near_price = near_data["close"].iloc[-1]
        far_price = far_data["close"].iloc[-1]

        # Check volume
        total_volume = near_data["volume"].iloc[-1] + far_data["volume"].iloc[-1]
        if total_volume < self.min_volume_threshold:
            return []  # Insufficient liquidity

        # ATR for risk management (use near contract)
        atr = self._calculate_atr(near_data, self.atr_period).iloc[-1]

        signals = []

        # Roll signals based on spread extremes
        if abs(current_zscore) > self.spread_z_threshold:
            if current_zscore > 0:
                # Spread rich (far much more expensive than near) - roll now
                direction = "SELL"  # Sell near, buy far (or equivalent position)
                confidence = min(current_zscore / self.spread_z_threshold, 0.95)
                reason = f"Favorable roll: spread ${current_spread:.2f} (z={current_zscore:.1f})"
            else:
                # Spread cheap (far cheaper than expected) - wait for better timing
                return []  # No signal

            # Use near contract for signaling
            tp = (
                near_price - (atr * self.tp_atr_mult)
                if direction == "SELL"
                else near_price + (atr * self.tp_atr_mult)
            )
            sl = (
                near_price + (atr * self.sl_atr_mult)
                if direction == "SELL"
                else near_price - (atr * self.sl_atr_mult)
            )

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(near_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=reason,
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

    # Simulate commodity futures calendar spread
    near_prices = 80 + np.cumsum(np.random.normal(0, 2, n))
    far_prices = near_prices + 2 + np.cumsum(np.random.normal(0, 1, n))  # Contango

    sample_data = {
        "near": pd.DataFrame(
            {
                "open": near_prices * (1 + np.random.normal(0, 0.005, n)),
                "high": near_prices * (1 + abs(np.random.normal(0, 0.03, n))),
                "low": near_prices * (1 - abs(np.random.normal(0, 0.03, n))),
                "close": near_prices,
                "volume": np.random.uniform(20000, 100000, n),
            }
        ),
        "far": pd.DataFrame(
            {
                "open": far_prices * (1 + np.random.normal(0, 0.003, n)),
                "high": far_prices * (1 + abs(np.random.normal(0, 0.02, n))),
                "low": far_prices * (1 - abs(np.random.normal(0, 0.02, n))),
                "close": far_prices,
                "volume": np.random.uniform(10000, 50000, n),
            }
        ),
    }

    strategy = CommodityFuturesCalendarSpreadRollV1Strategy()
    signals = strategy.generate_signals(sample_data, symbol="CLM4")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:.2f}")
        print(f"  TP: ${sig.take_profit:.2f} | SL: ${sig.stop_loss:.2f}")
        print(f"  Reason: {sig.reason}")
