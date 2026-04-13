"""
Securities Lending Fee Spike Momentum v1 - Baby Strategy
========================================================

Logic:
- Monitor securities lending fee rates (cost-to-borrow)
- When lending fee spikes >10% annualized AND price is declining
- Contrarian LONG signal: pressure peaking, shorts covering
- Risk management: position size based on volatility

Uses Interactive Brokers or similar API for lending data.
Institutional-grade: Contrarian timing for short covering events.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta

# Placeholder for lending data API
# In production: from ib_insync import IB, util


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


class SecuritiesLendingFeeSpikeMomentumV1:
    """
    Contrarian strategy based on securities lending fee spikes.

    Key conditions:
    - Lending fee > 10% annualized (high borrowing cost)
    - Price declining (downtrend)
    - Volume increasing (potential covering)
    - LONG signal for contrarian entry
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'fee_spike_threshold', 'price_decline_period', etc.
        """
        self.params = params or {}
        self.fee_spike_threshold = self.params.get("fee_spike_threshold", 0.10)  # 10%
        self.price_decline_period = self.params.get("price_decline_period", 5)  # days
        self.volume_multiplier = self.params.get("volume_multiplier", 1.5)
        self.lookback_period = self.params.get("lookback_period", 20)

    def _fetch_lending_fee_data(self, symbol: str) -> Dict:
        """
        Fetch current lending fee rate for the symbol.
        In production, connect to IBKR or other lending platforms.
        Placeholder: simulate based on volatility.
        """
        # Placeholder implementation
        # Real implementation would query lending platforms
        # e.g., ib = IB(); ib.connect(); contract = Stock(symbol); borrow_rate = get_borrow_rate(contract)

        # Simulate: higher fee for volatile stocks
        base_fee = 0.05  # 5% base
        volatility_premium = np.random.uniform(0, 0.15)  # Random for demo
        current_fee = base_fee + volatility_premium

        return {
            "current_fee": current_fee,
            "avg_fee_30d": base_fee,  # Placeholder average
            "fee_spike": current_fee > (base_fee + self.fee_spike_threshold),
        }

    def _calculate_price_trend(self, data: pd.DataFrame) -> Dict:
        """Calculate price trend indicators."""
        if len(data) < self.price_decline_period:
            return {}

        close = data["close"]
        volume = data["volume"]

        # Price change over decline period
        price_change = (
            close.iloc[-1] - close.iloc[-self.price_decline_period]
        ) / close.iloc[-self.price_decline_period]
        declining = price_change < -0.02  # >2% decline

        # Volume trend
        recent_volume = volume.iloc[-self.price_decline_period :].mean()
        prior_volume = volume.iloc[
            -self.lookback_period : -self.price_decline_period
        ].mean()
        volume_increasing = recent_volume > (prior_volume * self.volume_multiplier)

        return {
            "price_change_pct": price_change,
            "declining": declining,
            "volume_increasing": volume_increasing,
            "current_price": close.iloc[-1],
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
        if len(data) < max(self.price_decline_period, self.lookback_period):
            return []  # Not enough data

        # Fetch lending fee data
        lending_data = self._fetch_lending_fee_data(symbol)

        # Calculate price trend
        trend_data = self._calculate_price_trend(data)
        if not trend_data:
            return []

        signals = []

        # Check conditions for contrarian LONG
        fee_spike = lending_data.get("fee_spike", False)
        price_declining = trend_data["declining"]
        volume_surging = trend_data["volume_increasing"]

        conditions_met = fee_spike and price_declining and volume_surging

        if conditions_met:
            direction = "BUY"
            # Confidence based on fee spike magnitude and price decline
            fee_ratio = lending_data["current_fee"] / lending_data["avg_fee_30d"]
            decline_magnitude = abs(trend_data["price_change_pct"])
            confidence = min(0.90, (fee_ratio - 1) * 0.4 + decline_magnitude * 0.6)

            current_price = trend_data["current_price"]
            tp = current_price * 1.08  # 8% target
            sl = current_price * 0.95  # 5% stop

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"Lending fee spike contrarian: {lending_data['current_fee']:.1%} fee, {trend_data['price_change_pct']:.1%} decline",
                )
            )

        return signals


if __name__ == "__main__":
    """Quick test with sample data."""
    np.random.seed(42)
    n = 50
    # Simulate declining price
    returns = np.random.normal(-0.002, 0.02, n)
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

    strategy = SecuritiesLendingFeeSpikeMomentumV1()
    signals = strategy.generate_signals(sample_data, symbol="AAPL")

    print(f"Generated {len(signals)} signals from {len(sample_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
