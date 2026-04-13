"""
ETF Premium Discount NAV Reversion v1 - Baby Strategy
====================================================

Logic:
- Track ETF share price vs NAV (Net Asset Value)
- Trade when premium/discount exceeds 2x historical range
- LONG when discount >2x std dev (undervalued)
- SHORT when premium >2x std dev (overvalued)

Uses ETF NAV data from providers like Bloomberg or ETF.com.
Institutional-grade: Statistical arbitrage approach.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta

# Placeholder for ETF data API
# In production: from yfinance import download or similar


@dataclass
class Signal:
    """A trading signal - required return type."""

    symbol: str  # e.g., "SPY"
    direction: str  # "BUY" or "SELL"
    confidence: float  # 0.0 to 1.0
    entry_price: float  # Suggested entry
    take_profit: float  # Target price
    stop_loss: float  # Stop price
    reason: str  # Why this signal


class ETFPremiumDiscountNAVReversionV1:
    """
    Statistical arbitrage strategy for ETF premium/discount to NAV.

    Key conditions:
    - Calculate premium/discount: (Price - NAV) / NAV
    - Track historical std dev of premium/discount
    - LONG when discount > 2x std dev
    - SHORT when premium > 2x std dev
    - Reversion to mean expected
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'std_dev_threshold', 'lookback_period', etc.
        """
        self.params = params or {}
        self.std_dev_threshold = self.params.get("std_dev_threshold", 2.0)
        self.lookback_period = self.params.get("lookback_period", 252)  # ~1 year
        self.min_history = self.params.get("min_history", 100)

    def _fetch_etf_nav_data(self, symbol: str, data: pd.DataFrame) -> pd.Series:
        """
        Fetch or calculate ETF NAV data.
        For simplicity, simulate NAV as price with some tracking error.
        In production, get actual NAV from data provider.
        """
        # Placeholder: simulate NAV with small tracking error
        price = data["close"]
        tracking_error = np.random.normal(0, 0.001, len(price))
        nav = price * (1 + tracking_error)
        return nav

    def _calculate_premium_discount(
        self, price: pd.Series, nav: pd.Series
    ) -> pd.Series:
        """Calculate premium/discount series."""
        return (price - nav) / nav

    def _analyze_reversion_signal(self, premium_discount: pd.Series) -> Dict:
        """Analyze if current premium/discount signals reversion."""
        if len(premium_discount) < self.min_history:
            return {}

        # Historical stats
        hist_pd = premium_discount.iloc[:-1]  # Exclude current
        mean_pd = hist_pd.mean()
        std_pd = hist_pd.std()

        current_pd = premium_discount.iloc[-1]

        # Check for extreme deviation
        z_score = (current_pd - mean_pd) / std_pd

        discount_signal = z_score < -self.std_dev_threshold
        premium_signal = z_score > self.std_dev_threshold

        return {
            "current_pd": current_pd,
            "z_score": z_score,
            "discount_signal": discount_signal,
            "premium_signal": premium_signal,
            "mean_pd": mean_pd,
            "std_pd": std_pd,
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
        if len(data) < self.lookback_period:
            return []  # Not enough data

        # Fetch NAV data
        nav = self._fetch_etf_nav_data(symbol, data)

        # Calculate premium/discount
        price = data["close"]
        premium_discount = self._calculate_premium_discount(price, nav)

        # Analyze for reversion signals
        analysis = self._analyze_reversion_signal(premium_discount)
        if not analysis:
            return []

        signals = []
        current_price = price.iloc[-1]

        # LONG signal for discount reversion
        if analysis["discount_signal"]:
            direction = "BUY"
            confidence = min(0.95, abs(analysis["z_score"]) / self.std_dev_threshold)

            tp = current_price * 1.05  # 5% target (reversion)
            sl = current_price * 0.97  # 3% stop

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"ETF discount reversion: {analysis['current_pd']:.2%} discount, z-score {analysis['z_score']:.2f}",
                )
            )

        # SHORT signal for premium reversion
        elif analysis["premium_signal"]:
            direction = "SELL"
            confidence = min(0.95, abs(analysis["z_score"]) / self.std_dev_threshold)

            tp = current_price * 0.95  # 5% target
            sl = current_price * 1.03  # 3% stop

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"ETF premium reversion: {analysis['current_pd']:.2%} premium, z-score {analysis['z_score']:.2f}",
                )
            )

        return signals


if __name__ == "__main__":
    """Quick test with sample data."""
    np.random.seed(42)
    n = 300
    returns = np.random.normal(0.0002, 0.01, n)
    prices = 400 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.001, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.005, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.005, n))),
            "close": prices,
            "volume": np.random.uniform(1000000, 10000000, n),
        }
    )

    strategy = ETFPremiumDiscountNAVReversionV1()
    signals = strategy.generate_signals(sample_data, symbol="SPY")

    print(f"Generated {len(signals)} signals from {len(sample_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
