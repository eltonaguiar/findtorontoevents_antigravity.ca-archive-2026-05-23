"""
Earnings Whisper Dispersion Alpha v1 - Baby Strategy
===================================================

Logic:
- Compare whisper numbers (street estimates) to actual earnings
- Trade extreme dispersion (>5% or <-5%) for post-announcement drift
- LONG when actual beats whisper significantly
- SHORT when actual misses whisper significantly

Uses earnings data from providers like Alpha Vantage or Zacks.
Institutional-grade: Exploits behavioral biases in expectations.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta

# Placeholder for earnings data API
# In production: from alpha_vantage.fundamentaldata import FundamentalData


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


class EarningsWhisperDispersionAlphaV1:
    """
    Strategy exploiting earnings surprise dispersion.

    Key conditions:
    - Calculate surprise: (Actual - Whisper) / |Whisper|
    - LONG when surprise > 5% (positive drift expected)
    - SHORT when surprise < -5% (negative drift expected)
    - Trade in first 5 days post-earnings
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'surprise_threshold', 'drift_window', etc.
        """
        self.params = params or {}
        self.surprise_threshold = self.params.get("surprise_threshold", 0.05)  # 5%
        self.drift_window = self.params.get("drift_window", 5)  # days
        self.min_volume_multiplier = self.params.get("min_volume_multiplier", 1.5)

    def _fetch_earnings_data(self, symbol: str) -> Dict:
        """
        Fetch recent earnings data including actual and whisper estimates.
        """
        # Placeholder implementation
        # Real: fd = FundamentalData(key); earnings = fd.get_earnings(symbol)

        # Simulate recent earnings
        whisper_eps = np.random.uniform(1.0, 5.0)
        actual_eps = whisper_eps * (
            1 + np.random.normal(0, 0.10)
        )  # 10% std dev surprise

        surprise_pct = (actual_eps - whisper_eps) / abs(whisper_eps)

        days_since_earnings = np.random.randint(0, 10)  # Within window

        return {
            "whisper_eps": whisper_eps,
            "actual_eps": actual_eps,
            "surprise_pct": surprise_pct,
            "days_since_earnings": days_since_earnings,
            "within_window": days_since_earnings <= self.drift_window,
        }

    def _analyze_post_earnings_drift(
        self, data: pd.DataFrame, earnings_data: Dict
    ) -> Dict:
        """Analyze post-earnings price action."""
        if not earnings_data.get("within_window", False):
            return {}

        close = data["close"]
        volume = data["volume"]

        # Check volume spike post-earnings
        recent_volume = volume.iloc[-5:].mean() if len(volume) >= 5 else volume.mean()
        prior_volume = (
            volume.iloc[-10:-5].mean() if len(volume) >= 10 else volume.mean()
        )
        volume_spike = recent_volume > (prior_volume * self.min_volume_multiplier)

        surprise_pct = earnings_data["surprise_pct"]

        return {
            "volume_spike": volume_spike,
            "surprise_pct": surprise_pct,
            "current_price": close.iloc[-1],
            "signal_type": "long"
            if surprise_pct > self.surprise_threshold
            else ("short" if surprise_pct < -self.surprise_threshold else None),
        }

    def generate_signals(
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
        if len(data) < 20:
            return []  # Not enough data

        # Fetch earnings data
        earnings_data = self._fetch_earnings_data(symbol)

        # Analyze for drift signal
        analysis = self._analyze_post_earnings_drift(data, earnings_data)
        if not analysis or not analysis.get("signal_type"):
            return []

        signals = []
        current_price = analysis["current_price"]
        surprise_pct = analysis["surprise_pct"]

        if analysis["signal_type"] == "long":
            direction = "BUY"
            confidence = min(0.90, abs(surprise_pct) / self.surprise_threshold)

            tp = current_price * 1.10  # 10% target
            sl = current_price * 0.95  # 5% stop

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"Earnings beat drift: {surprise_pct:.1%} surprise, positive momentum expected",
                )
            )

        elif analysis["signal_type"] == "short":
            direction = "SELL"
            confidence = min(0.90, abs(surprise_pct) / self.surprise_threshold)

            tp = current_price * 0.90  # 10% target
            sl = current_price * 1.05  # 5% stop

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"Earnings miss drift: {surprise_pct:.1%} surprise, negative momentum expected",
                )
            )

        return signals


if __name__ == "__main__":
    """Quick test with sample data."""
    np.random.seed(42)
    n = 50
    returns = np.random.normal(0.001, 0.025, n)  # Volatile post-earnings
    prices = 150 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.002, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.015, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.015, n))),
            "close": prices,
            "volume": np.random.uniform(200000, 2000000, n),  # Higher volume
        }
    )

    strategy = EarningsWhisperDispersionAlphaV1()
    signals = strategy.generate_signals(sample_data, symbol="AAPL")

    print(f"Generated {len(signals)} signals from {len(sample_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
