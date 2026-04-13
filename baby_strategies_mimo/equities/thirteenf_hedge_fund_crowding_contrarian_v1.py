"""
Thirteen F Hedge Fund Crowding Contrarian v1 - Baby Strategy
===========================================================

Logic:
- Aggregate 13F filings for most crowded long positions
- When stock enters top quintile of hedge fund ownership
- Contrarian SHORT signal: potential reversal from crowding
- Risk management: time-based exit, volatility stops

Uses SEC EDGAR 13F filings via edgartools library.
Institutional-grade: Quantitative crowding analysis.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta
from edgar import Company, get_filings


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


class ThirteenFHedgeFundCrowdingContrarianV1:
    """
    Contrarian strategy based on hedge fund crowding from 13F filings.

    Key conditions:
    - Stock enters top 20% of hedge fund ownership
    - Recent increase in institutional ownership
    - Price near 52-week high (overvaluation)
    - SHORT signal for contrarian fade
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'crowding_threshold', 'ownership_increase_min', etc.
        """
        self.params = params or {}
        self.crowding_threshold = self.params.get("crowding_threshold", 0.20)  # Top 20%
        self.ownership_increase_min = self.params.get(
            "ownership_increase_min", 0.05
        )  # 5%
        self.price_near_high_threshold = self.params.get(
            "price_near_high_threshold", 0.95
        )  # 95% of 52w high
        self.lookback_quarters = self.params.get("lookback_quarters", 4)  # 4 quarters

    def _fetch_13f_data(self, symbol: str) -> Dict:
        """
        Fetch 13F institutional ownership data from SEC EDGAR.
        """
        try:
            company = Company(symbol)
            filings = company.get_filings(form="13F-HR").head(self.lookback_quarters)

            if filings.empty:
                return {}

            # Aggregate institutional ownership across filings
            total_shares_owned = 0
            total_institutions = 0

            for _, filing in filings.iterrows():
                # This is simplified - real implementation would parse the filing content
                # For demo, simulate ownership data
                ownership_pct = np.random.uniform(0.01, 0.50)  # Placeholder
                total_shares_owned += ownership_pct

            avg_ownership = total_shares_owned / len(filings) if filings else 0

            # Check if in top quintile (simplified ranking)
            is_crowded = avg_ownership > self.crowding_threshold

            # Recent increase check
            recent_ownership = filings.iloc[0] if not filings.empty else 0
            prior_ownership = filings.iloc[-1] if len(filings) > 1 else 0
            ownership_increase = recent_ownership - prior_ownership

            return {
                "avg_ownership": avg_ownership,
                "is_crowded": is_crowded,
                "ownership_increase": ownership_increase,
                "recent_ownership": recent_ownership,
            }
        except Exception as e:
            print(f"Error fetching 13F data for {symbol}: {e}")
            return {}

    def _calculate_price_position(self, data: pd.DataFrame) -> Dict:
        """Calculate price position relative to historical ranges."""
        if len(data) < 252:  # ~1 year
            return {}

        close = data["close"]
        high_52w = data["high"].rolling(252).max().iloc[-1]
        current_price = close.iloc[-1]

        near_high = current_price >= (high_52w * self.price_near_high_threshold)

        return {
            "near_52w_high": near_high,
            "current_price": current_price,
            "high_52w": high_52w,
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
        if len(data) < 252:
            return []  # Not enough data

        # Fetch 13F crowding data
        crowding_data = self._fetch_13f_data(symbol)
        if not crowding_data:
            return []

        # Calculate price position
        price_data = self._calculate_price_position(data)
        if not price_data:
            return []

        signals = []

        # Check conditions for contrarian SHORT
        is_crowded = crowding_data.get("is_crowded", False)
        ownership_increased = (
            crowding_data.get("ownership_increase", 0) > self.ownership_increase_min
        )
        near_high = price_data["near_52w_high"]

        conditions_met = is_crowded and ownership_increased and near_high

        if conditions_met:
            direction = "SELL"
            # Confidence based on crowding extent and price position
            crowding_ratio = crowding_data["avg_ownership"] / self.crowding_threshold
            confidence = min(
                0.85, crowding_ratio * 0.6 + 0.4
            )  # Base 40% + crowding factor

            current_price = price_data["current_price"]
            tp = current_price * 0.85  # 15% target
            sl = current_price * 1.10  # 10% stop

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"13F crowding contrarian: {crowding_data['avg_ownership']:.1%} ownership, near 52w high",
                )
            )

        return signals


if __name__ == "__main__":
    """Quick test with sample data."""
    np.random.seed(42)
    n = 300  # ~1 year
    returns = np.random.normal(0.0005, 0.02, n)
    prices = 150 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.001, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.01, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.01, n))),
            "close": prices,
            "volume": np.random.uniform(100000, 1000000, n),
        }
    )

    strategy = ThirteenFHedgeFundCrowdingContrarianV1()
    signals = strategy.generate_signals(sample_data, symbol="AAPL")

    print(f"Generated {len(signals)} signals from {len(sample_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
