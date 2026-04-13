"""
Index Futures Cash Carry Arb V1 Strategy
========================================

Asset Class: FUTURES
Data Sources: CME E-mini futures, Bloomberg cash index levels
Logic: When futures discount to cash exceeds fair value, buy futures short basket

Institutional-grade considerations:
- Fair value: Futures should trade at cash + carry - dividend yield
- Arbitrage: Exploit mispricings between cash and futures
- Basket trading: Use ETF/proxy when direct cash not available
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime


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


class IndexFuturesCashCarryArbV1Strategy:
    """
    Index Futures Cash Carry Arbitrage Strategy

    Logic:
    - Calculate fair value of futures vs cash index
    - When futures cheap vs fair value, buy futures
    - When futures rich vs fair value, sell futures

    Institutional features:
    - Fair value modeling with carry costs
    - Dividend yield adjustments
    - Expiration arbitrage near rollover
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'fair_value_threshold', 'carry_rate', etc.
        """
        self.params = params or {}
        self.fair_value_threshold = self.params.get(
            "fair_value_threshold", 0.5
        )  # points
        self.carry_rate = self.params.get("carry_rate", 0.05)  # 5% carry
        self.div_yield = self.params.get("div_yield", 0.02)  # 2% dividend yield
        self.days_to_expiry_max = self.params.get("days_to_expiry_max", 30)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 1.5)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 0.8)

    def generate_signals(
        self,
        data: pd.DataFrame,  # OHLCV + cash_index, days_to_expiry
        symbol: str = "ESM4",
    ) -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: DataFrame with columns [open, high, low, close, volume, cash_index, days_to_expiry]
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
            "cash_index",
            "days_to_expiry",
        ]
        if not all(col in data.columns for col in required_cols):
            return []  # Missing data

        if len(data) < 20:
            return []  # Not enough data

        # Calculate fair value: cash + carry - dividends
        time_factor = data["days_to_expiry"] / 365
        fair_value = (
            data["cash_index"]
            * (1 + self.carry_rate * time_factor)
            * (1 - self.div_yield * time_factor)
        )

        # Mispricing: futures - fair_value
        mispricing = data["close"] - fair_value

        # Current values
        current_mispricing = mispricing.iloc[-1]
        current_price = data["close"].iloc[-1]
        days_to_expiry = data["days_to_expiry"].iloc[-1]

        # Only trade when close to expiry
        if days_to_expiry > self.days_to_expiry_max:
            return []  # Too far from expiry

        # ATR for risk management
        atr = self._calculate_atr(data, self.atr_period).iloc[-1]

        signals = []

        # Arbitrage signals
        if abs(current_mispricing) > self.fair_value_threshold:
            if current_mispricing < 0:
                # Futures cheap vs fair value - buy futures
                direction = "BUY"
                confidence = min(
                    abs(current_mispricing) / self.fair_value_threshold, 0.95
                )
                reason = f"Cash carry arb: futures cheap by {abs(current_mispricing):.1f}pts, {days_to_expiry}d to expiry"
            else:
                # Futures rich vs fair value - sell futures
                direction = "SELL"
                confidence = min(current_mispricing / self.fair_value_threshold, 0.95)
                reason = f"Cash carry arb: futures rich by {current_mispricing:.1f}pts, {days_to_expiry}d to expiry"

            tp = (
                current_price + (atr * self.tp_atr_mult)
                if direction == "BUY"
                else current_price - (atr * self.tp_atr_mult)
            )
            sl = (
                current_price - (atr * self.sl_atr_mult)
                if direction == "BUY"
                else current_price + (atr * self.sl_atr_mult)
            )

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
    n = 50

    # Simulate index futures with cash index
    cash_index = 4500 + np.cumsum(np.random.normal(0, 10, n))
    futures_prices = cash_index + np.random.normal(0, 5, n)  # Some mispricing
    days_to_expiry = np.arange(n, 0, -1)

    sample_data = pd.DataFrame(
        {
            "open": futures_prices * (1 + np.random.normal(0, 0.001, n)),
            "high": futures_prices * (1 + abs(np.random.normal(0, 0.01, n))),
            "low": futures_prices * (1 - abs(np.random.normal(0, 0.01, n))),
            "close": futures_prices,
            "volume": np.random.uniform(100000, 500000, n),
            "cash_index": cash_index,
            "days_to_expiry": days_to_expiry,
        }
    )

    strategy = IndexFuturesCashCarryArbV1Strategy()
    signals = strategy.generate_signals(sample_data, symbol="ESM4")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:.2f}")
        print(f"  TP: ${sig.take_profit:.2f} | SL: ${sig.stop_loss:.2f}")
        print(f"  Reason: {sig.reason}")
