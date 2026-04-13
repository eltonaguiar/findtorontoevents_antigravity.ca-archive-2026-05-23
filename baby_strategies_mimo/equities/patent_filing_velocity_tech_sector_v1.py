"""
Patent Filing Velocity Tech Sector v1 - Baby Strategy
====================================================

Logic:
- Track USPTO filing counts by company
- Accelerating velocity = innovation pipeline strength
- LONG when filing velocity >2x 6-month average
- Risk management: sector-relative positioning

Uses USPTO Open Data Portal API for patent data.
Institutional-grade: Innovation as leading indicator.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta

# Placeholder for USPTO API
# In production: from pyuspto import PatentDataClient


@dataclass
class Signal:
    """A trading signal - required return type."""

    symbol: str  # e.g., "NVDA"
    direction: str  # "BUY" or "SELL"
    confidence: float  # 0.0 to 1.0
    entry_price: float  # Suggested entry
    take_profit: float  # Target price
    stop_loss: float  # Stop price
    reason: str  # Why this signal


class PatentFilingVelocityTechSectorV1:
    """
    Strategy based on patent filing velocity as innovation signal.

    Key conditions:
    - Recent 3-month filings > 2x 6-month average
    - Tech sector focus (semiconductors, software, biotech)
    - Filing acceleration trend
    - LONG signal for innovation strength
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'velocity_threshold', 'lookback_months', etc.
        """
        self.params = params or {}
        self.velocity_threshold = self.params.get("velocity_threshold", 2.0)
        self.recent_months = self.params.get("recent_months", 3)
        self.baseline_months = self.params.get("baseline_months", 6)

    def _fetch_patent_data(self, symbol: str) -> Dict:
        """
        Fetch patent filing data from USPTO for the company.
        """
        # Placeholder implementation
        # Real: client = PatentDataClient(...); filings = client.search_applications(assignee=symbol)

        # Simulate patent filing data
        baseline_filings = np.random.uniform(50, 200)  # 6-month average
        recent_filings = baseline_filings * np.random.uniform(
            0.5, 3.5
        )  # Recent 3-month

        velocity_ratio = recent_filings / baseline_filings

        return {
            "recent_filings": recent_filings,
            "baseline_filings": baseline_filings,
            "velocity_ratio": velocity_ratio,
            "velocity_accelerating": velocity_ratio > self.velocity_threshold,
        }

    def _check_sector_focus(self, symbol: str) -> bool:
        """
        Check if company is in tech sector (simplified).
        """
        tech_companies = ["NVDA", "AMD", "TSLA", "GOOGL", "MSFT", "AAPL", "META"]
        return symbol.upper() in tech_companies

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "NVDA"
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

        # Check sector focus
        if not self._check_sector_focus(symbol):
            return []

        # Fetch patent data
        patent_data = self._fetch_patent_data(symbol)

        signals = []
        current_price = data["close"].iloc[-1]

        # Check for patent velocity signal
        if patent_data.get("velocity_accelerating", False):
            direction = "BUY"
            # Confidence based on velocity strength
            velocity_ratio = patent_data["velocity_ratio"]
            confidence = min(0.90, velocity_ratio / self.velocity_threshold * 0.5)

            tp = current_price * 1.20  # 20% target
            sl = current_price * 0.90  # 10% stop

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"Patent filing velocity {velocity_ratio:.1f}x baseline: {patent_data['recent_filings']:.0f} vs {patent_data['baseline_filings']:.0f} avg",
                )
            )

        return signals


if __name__ == "__main__":
    """Quick test with sample data."""
    np.random.seed(42)
    n = 50
    returns = np.random.normal(0.002, 0.025, n)
    prices = 800 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.002, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.02, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.02, n))),
            "close": prices,
            "volume": np.random.uniform(500000, 5000000, n),
        }
    )

    strategy = PatentFilingVelocityTechSectorV1()
    signals = strategy.generate_signals(sample_data, symbol="NVDA")

    print(f"Generated {len(signals)} signals from {len(sample_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
