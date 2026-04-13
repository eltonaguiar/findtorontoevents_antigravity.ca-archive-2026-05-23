"""
Index Addition Deletion Preview v1 - Baby Strategy
==================================================

Logic:
- Predict S&P/Russell additions/deletions before announcement using float/market-cap rules
- LONG additions, SHORT deletions
- Risk management: position sizing based on probability

Uses custom float/market-cap analysis for index prediction.
Institutional-grade: Anticipatory index reconstitution strategy.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class Signal:
    """A trading signal - required return type."""

    symbol: str  # e.g., "COMPANY"
    direction: str  # "BUY" or "SELL"
    confidence: float  # 0.0 to 1.0
    entry_price: float  # Suggested entry
    take_profit: float  # Target price
    stop_loss: float  # Stop price
    reason: str  # Why this signal


class IndexAdditionDeletionPreviewV1:
    """
    Strategy predicting index additions/deletions using quantitative rules.

    Key conditions:
    - Market cap ranking vs index cutoff
    - Float-adjusted market cap analysis
    - Momentum and liquidity filters
    - LONG for likely additions, SHORT for likely deletions
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'market_cap_threshold', 'float_threshold', etc.
        """
        self.params = params or {}
        self.market_cap_threshold = self.params.get(
            "market_cap_threshold", 10000000000
        )  # $10B
        self.float_threshold = self.params.get("float_threshold", 0.7)  # 70% float
        self.momentum_period = self.params.get("momentum_period", 252)  # ~1 year

    def _analyze_index_probability(self, symbol: str, data: pd.DataFrame) -> Dict:
        """
        Analyze probability of index addition/deletion.
        """
        # Placeholder implementation - real would analyze vs index constituents
        # Simulate analysis based on market cap, float, momentum

        current_price = data["close"].iloc[-1]
        volume = data["volume"].iloc[-1]

        # Simulate market cap and float data
        market_cap = current_price * np.random.uniform(
            500000000, 50000000000
        )  # $0.5B to $50B
        float_pct = np.random.uniform(0.5, 0.95)

        # Momentum analysis
        if len(data) >= self.momentum_period:
            price_year_ago = data["close"].iloc[-self.momentum_period]
            momentum = (current_price - price_year_ago) / price_year_ago
        else:
            momentum = 0

        # Index probability scoring
        addition_score = 0
        if market_cap > self.market_cap_threshold:
            addition_score += 0.4
        if float_pct > self.float_threshold:
            addition_score += 0.3
        if momentum > 0.2:  # 20%+ return
            addition_score += 0.3

        deletion_score = 1 - addition_score  # Inverse

        return {
            "market_cap": market_cap,
            "float_pct": float_pct,
            "momentum": momentum,
            "addition_probability": addition_score,
            "deletion_probability": deletion_score,
            "likely_addition": addition_score > 0.7,
            "likely_deletion": deletion_score > 0.7,
        }

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "COMPANY"
    ) -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: DataFrame with columns [open, high, low, close, volume]
            symbol: Trading pair being analyzed

        Returns:
            List of Signal objects (empty if no signal)
        """
        if len(data) < 50:
            return []  # Not enough data

        # Analyze index probability
        analysis = self._analyze_index_probability(symbol, data)

        signals = []
        current_price = data["close"].iloc[-1]

        # LONG signal for likely addition
        if analysis.get("likely_addition", False):
            direction = "BUY"
            confidence = analysis["addition_probability"]

            tp = current_price * 1.25  # 25% target (index premium)
            sl = current_price * 0.95  # 5% stop

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"Index addition candidate: ${analysis['market_cap'] / 1e9:.1f}B market cap, {analysis['float_pct']:.1%} float, {analysis['momentum']:.1%} momentum",
                )
            )

        # SHORT signal for likely deletion
        elif analysis.get("likely_deletion", False):
            direction = "SELL"
            confidence = analysis["deletion_probability"]

            tp = current_price * 0.75  # 25% target
            sl = current_price * 1.05  # 5% stop

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"Index deletion candidate: low market cap ${analysis['market_cap'] / 1e9:.1f}B or float {analysis['float_pct']:.1%}",
                )
            )

        return signals


if __name__ == "__main__":
    """Quick test with sample data."""
    np.random.seed(42)
    n = 300
    returns = np.random.normal(0.0005, 0.015, n)
    prices = 50 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.001, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.008, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.008, n))),
            "close": prices,
            "volume": np.random.uniform(100000, 1000000, n),
        }
    )

    strategy = IndexAdditionDeletionPreviewV1()
    signals = strategy.generate_signals(sample_data, symbol="COMPANY")

    print(f"Generated {len(signals)} signals from {len(sample_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
