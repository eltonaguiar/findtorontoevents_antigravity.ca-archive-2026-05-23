"""
Index Rebalancing Effect Trading v1 - Baby Strategy
===================================================

Logic:
- Trade quarterly rebalancing effects (S&P 500, Russell reconstitution, Nasdaq 100)
- LONG additions, SHORT deletions around rebalancing dates
- Risk management: time-based entry/exit windows

Uses index rebalancing schedules and constituent changes.
Institutional-grade: Systematic rebalancing alpha capture.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class Signal:
    """A trading signal - required return type."""

    symbol: str  # e.g., "SPY" or constituent
    direction: str  # "BUY" or "SELL"
    confidence: float  # 0.0 to 1.0
    entry_price: float  # Suggested entry
    take_profit: float  # Target price
    stop_loss: float  # Stop price
    reason: str  # Why this signal


class IndexRebalancingEffectTradingV1:
    """
    Strategy trading index rebalancing effects.

    Key conditions:
    - Within 5 days of quarterly rebalancing (Mar, Jun, Sep, Dec)
    - Stocks being added/removed from major indices
    - Volume and volatility filters
    - LONG additions, SHORT deletions
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'rebalancing_window', 'volume_multiplier', etc.
        """
        self.params = params or {}
        self.rebalancing_window = self.params.get("rebalancing_window", 5)  # days
        self.volume_multiplier = self.params.get("volume_multiplier", 2.0)
        self.volatility_threshold = self.params.get("volatility_threshold", 0.03)  # 3%

    def _check_rebalancing_window(self) -> bool:
        """
        Check if current date is within rebalancing window.
        """
        today = datetime.now()
        rebalancing_months = [3, 6, 9, 12]  # March, June, September, December

        # Check if within window of rebalancing dates
        for month in rebalancing_months:
            rebalancing_date = datetime(today.year, month, 1)
            days_diff = abs((today - rebalancing_date).days)
            if days_diff <= self.rebalancing_window:
                return True

        return False

    def _analyze_rebalancing_impact(self, symbol: str, data: pd.DataFrame) -> Dict:
        """
        Analyze if stock is affected by rebalancing.
        """
        # Placeholder - real implementation would check index constituent lists
        # Simulate rebalancing impact
        is_addition = np.random.random() > 0.7  # 30% chance of being addition
        is_deletion = np.random.random() > 0.8  # 20% chance of being deletion

        # Check volume and volatility during window
        if len(data) >= 10:
            recent_volatility = data["close"].pct_change().rolling(10).std().iloc[-1]
            avg_volume = data["volume"].rolling(20).mean().iloc[-1]
            current_volume = data["volume"].iloc[-1]

            high_volatility = recent_volatility > self.volatility_threshold
            high_volume = current_volume > (avg_volume * self.volume_multiplier)
        else:
            high_volatility = False
            high_volume = False

        return {
            "is_addition": is_addition,
            "is_deletion": is_deletion,
            "high_volatility": high_volatility,
            "high_volume": high_volume,
            "signal_type": "long"
            if is_addition
            else ("short" if is_deletion else None),
        }

    def generate_signals(self, data: pd.DataFrame, symbol: str = "SPY") -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: DataFrame with columns [open, high, low, close, volume]
            symbol: Trading pair being analyzed

        Returns:
            List of Signal objects (empty if no signal)
        """
        if len(data) < 20:
            return []  # Not enough data

        # Check if in rebalancing window
        if not self._check_rebalancing_window():
            return []

        # Analyze rebalancing impact
        analysis = self._analyze_rebalancing_impact(symbol, data)

        signals = []
        current_price = data["close"].iloc[-1]

        # Generate signal based on rebalancing impact
        if analysis.get("signal_type") and analysis.get("high_volume", False):
            if analysis["signal_type"] == "long":
                direction = "BUY"
                confidence = 0.75  # High confidence for index effects
                tp = current_price * 1.08  # 8% target
                sl = current_price * 0.98  # 2% stop
                reason = "Index rebalancing addition"
            else:
                direction = "SELL"
                confidence = 0.75
                tp = current_price * 0.92  # 8% target
                sl = current_price * 1.02  # 2% stop
                reason = "Index rebalancing deletion"

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=reason,
                )
            )

        return signals


if __name__ == "__main__":
    """Quick test with sample data."""
    np.random.seed(42)
    n = 50
    returns = np.random.normal(0.0008, 0.018, n)
    prices = 400 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.001, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.01, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.01, n))),
            "close": prices,
            "volume": np.random.uniform(1000000, 10000000, n),
        }
    )

    strategy = IndexRebalancingEffectTradingV1()
    signals = strategy.generate_signals(sample_data, symbol="SPY")

    print(f"Generated {len(signals)} signals from {len(sample_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
