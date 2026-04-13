"""
Short Interest Squeeze Setup Scanner v1 - Baby Strategy
=======================================================

Logic:
- Screen for stocks with Short Interest (SI) > 30% of float
- Cost-to-borrow > 20% annualized
- Days-to-cover > 5
- Price breaking above 20-day high
- LONG signal when all conditions met + volume spike

Uses FINRA data via finrashortdata library for short interest.
Institutional-grade: Filters for high-conviction squeeze setups.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta
import asyncio
from finrashortdata import daily_shorts

# These imports are provided by the incubator
# from incubator.shared_infra.data_bridge import MarketDataSnapshot


@dataclass
class Signal:
    """A trading signal - required return type."""

    symbol: str  # e.g., "AAPL"
    direction: str  # "BUY" or "SELL"
    confidence: float  # 0.0 to 1.0
    entry_price: float  # Suggested entry
    take_profit: float  # Target price
    stop_loss: float  # Stop price
    reason: str  # Why this signal


class ShortInterestSqueezeSetupScannerV1:
    """
    Scans for potential short squeeze setups using FINRA short interest data.

    Key conditions:
    - SI > 30% float (high short interest)
    - Cost-to-borrow > 20% (expensive to maintain shorts)
    - Days-to-cover > 5 (significant short position)
    - Price breakout above 20-day high
    - Volume > 2x average (confirmation)
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'si_threshold', 'borrow_cost_min', etc.
        """
        self.params = params or {}
        self.si_threshold = self.params.get("si_threshold", 0.30)  # 30% of float
        self.borrow_cost_min = self.params.get("borrow_cost_min", 0.20)  # 20%
        self.days_to_cover_min = self.params.get("days_to_cover_min", 5)
        self.lookback_period = self.params.get("lookback_period", 20)  # days
        self.volume_multiplier = self.params.get("volume_multiplier", 2.0)

    async def _fetch_short_interest_data(self, symbol: str) -> Dict:
        """
        Fetch latest short interest data from FINRA.
        In production, this would use data_bridge or cached data.
        """
        try:
            # Get recent short interest data
            df = await daily_shorts(offset=7)  # Last 7 days
            if df.empty:
                return {}

            # Filter for symbol
            symbol_data = df[df["symbol"].str.upper() == symbol.upper()]
            if symbol_data.empty:
                return {}

            latest = symbol_data.iloc[-1]
            return {
                "short_interest": latest.get("total_volume_short", 0),
                "days_to_cover": latest.get("days_to_cover", 0),
                "borrow_cost": latest.get(
                    "borrow_cost", 0
                ),  # Placeholder, may not be in data
                "float_shares": latest.get("float_shares", 0),
            }
        except Exception as e:
            print(f"Error fetching short interest for {symbol}: {e}")
            return {}

    def _calculate_indicators(self, data: pd.DataFrame) -> Dict:
        """Calculate technical indicators from price data."""
        if len(data) < self.lookback_period:
            return {}

        close = data["close"]
        volume = data["volume"]

        # 20-day high
        high_20d = data["high"].rolling(self.lookback_period).max().iloc[-1]

        # Average volume
        avg_volume = volume.rolling(self.lookback_period).mean().iloc[-1]

        # Current values
        current_price = close.iloc[-1]
        current_volume = volume.iloc[-1]

        # Breakout check
        breakout = current_price > high_20d

        # Volume spike
        volume_spike = current_volume > (avg_volume * self.volume_multiplier)

        return {
            "high_20d": high_20d,
            "breakout": breakout,
            "volume_spike": volume_spike,
            "current_price": current_price,
        }

    async def generate_signals(
        self, data: pd.DataFrame, symbol: str = "AAPL"
    ) -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: DataFrame with columns [open, high, low, close, volume]
            symbol: Trading pair being analyzed

        Returns:
            List of Signal objects (empty if no signal)
        """
        if len(data) < self.lookback_period:
            return []  # Not enough data

        # Fetch short interest data (async)
        si_data = await self._fetch_short_interest_data(symbol)
        if not si_data:
            return []

        # Calculate technical indicators
        tech_indicators = self._calculate_indicators(data)
        if not tech_indicators:
            return []

        signals = []

        # Check all conditions for LONG signal
        si_pct = si_data.get("short_interest", 0) / si_data.get("float_shares", 1)
        borrow_cost = si_data.get("borrow_cost", 0)
        days_to_cover = si_data.get("days_to_cover", 0)

        conditions_met = (
            si_pct > self.si_threshold
            and borrow_cost > self.borrow_cost_min
            and days_to_cover > self.days_to_cover_min
            and tech_indicators["breakout"]
            and tech_indicators["volume_spike"]
        )

        if conditions_met:
            direction = "BUY"
            confidence = min(
                0.95,
                (si_pct / self.si_threshold) * 0.5
                + (borrow_cost / self.borrow_cost_min) * 0.3
                + (days_to_cover / self.days_to_cover_min) * 0.2,
            )

            current_price = tech_indicators["current_price"]
            tp = current_price * 1.15  # 15% target
            sl = current_price * 0.90  # 10% stop

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"SI squeeze setup: {si_pct:.1%} SI, {borrow_cost:.1%} borrow, {days_to_cover:.1f} DTC, breakout + volume",
                )
            )

        return signals


if __name__ == "__main__":
    """Quick test with sample data."""

    async def test():
        np.random.seed(42)
        n = 50
        returns = np.random.normal(0.001, 0.02, n)
        prices = 100 * np.exp(np.cumsum(returns))

        sample_data = pd.DataFrame(
            {
                "open": prices * (1 + np.random.normal(0, 0.001, n)),
                "high": prices * (1 + abs(np.random.normal(0, 0.01, n))),
                "low": prices * (1 - abs(np.random.normal(0, 0.01, n))),
                "close": prices,
                "volume": np.random.uniform(100000, 1000000, n),
            }
        )

        strategy = ShortInterestSqueezeSetupScannerV1()
        signals = await strategy.generate_signals(sample_data, symbol="AAPL")

        print(f"Generated {len(signals)} signals from {len(sample_data)} bars")
        for sig in signals[:3]:
            print(f"\n{sig.direction} {sig.symbol}")
            print(f"  Confidence: {sig.confidence:.1%}")
            print(f"  Entry: ${sig.entry_price:,.2f}")
            print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
            print(f"  Reason: {sig.reason}")

    asyncio.run(test())
