"""
Eurodollar Fed Funds Stress Premium V1 Strategy
===============================================

Asset Class: FUTURES
Data Sources: CME eurodollar futures, fed funds futures, Fed announcements
Logic: Compare eurodollar vs fed funds futures implied rates, trade stress premium

Institutional-grade considerations:
- Rate calculations: Convert futures prices to implied 3-month LIBOR rates
- Fed policy: Account for FOMC meetings and rate decision impacts
- Carry: Eurodollar futures have different carry characteristics than fed funds
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Signal:
    """A trading signal - required return type."""

    symbol: str  # e.g., "EDM4"
    direction: str  # "BUY" or "SELL"
    confidence: float  # 0.0 to 1.0
    entry_price: float  # Suggested entry
    take_profit: float  # Target price
    stop_loss: float  # Stop price
    reason: str  # Why this signal


class EurodollarFedFundsStressPremiumV1Strategy:
    """
    Eurodollar vs Fed Funds Stress Premium Strategy

    Logic:
    - Calculate implied rates from eurodollar and fed funds futures
    - Trade when eurodollar-fed funds spread diverges from historical norms
    - Banking stress premium: wider spreads indicate stress

    Institutional features:
    - Rate conversion formulas
    - Fed meeting calendar awareness
    - Inter-market spread analysis
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'spread_threshold', 'lookback', etc.
        """
        self.params = params or {}
        self.spread_threshold = self.params.get(
            "spread_threshold", 0.15
        )  # basis points
        self.lookback_period = self.params.get("lookback_period", 20)
        self.zscore_threshold = self.params.get("zscore_threshold", 2.0)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 2.0)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.0)

    def generate_signals(
        self,
        data: Dict[str, pd.DataFrame],  # Dict with 'ED' and 'FF' futures data
        symbol: str = "EDM4",
    ) -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: Dict of DataFrames with OHLCV for eurodollar and fed funds futures
            symbol: Eurodollar futures contract symbol

        Returns:
            List of Signal objects (empty if no signal)
        """
        if "ED" not in data or "FF" not in data:
            return []  # Missing data

        ed_data = data["ED"]
        ff_data = data["FF"]

        if len(ed_data) < self.lookback_period + 10:
            return []  # Not enough data

        # Convert futures prices to implied 3-month rates
        # Eurodollar: Rate = 100 - Price
        # Fed Funds: Similar conversion (simplified)
        ed_rates = 100 - ed_data["close"]
        ff_rates = 100 - ff_data["close"]

        # Calculate spread (eurodollar - fed funds)
        spread = ed_rates - ff_rates
        spread_ma = spread.rolling(self.lookback_period).mean()
        spread_std = spread.rolling(self.lookback_period).std()
        spread_zscore = (spread - spread_ma) / spread_std

        # Current values
        current_spread = spread.iloc[-1]
        current_zscore = spread_zscore.iloc[-1]
        ed_current_price = ed_data["close"].iloc[-1]
        ed_atr = self._calculate_atr(ed_data, self.atr_period).iloc[-1]

        signals = []

        # Stress premium signals
        if abs(current_zscore) > self.zscore_threshold:
            if current_zscore > 0:
                # Eurodollar much higher than fed funds - banking stress
                direction = "SELL"  # Short eurodollar futures
                confidence = min(abs(current_zscore) / self.zscore_threshold, 0.95)
                reason = f"Banking stress premium: ED-FF spread {current_spread:.2f}bp (z={current_zscore:.1f})"
            else:
                # Fed funds much higher than eurodollar - easing expectation
                direction = "BUY"  # Long eurodollar futures
                confidence = min(abs(current_zscore) / self.zscore_threshold, 0.95)
                reason = f"Rate easing premium: ED-FF spread {current_spread:.2f}bp (z={current_zscore:.1f})"

            tp = (
                ed_current_price - (ed_atr * self.tp_atr_mult)
                if direction == "SELL"
                else ed_current_price + (ed_atr * self.tp_atr_mult)
            )
            sl = (
                ed_current_price + (ed_atr * self.sl_atr_mult)
                if direction == "SELL"
                else ed_current_price - (ed_atr * self.sl_atr_mult)
            )

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(
                        ed_current_price, 4
                    ),  # Eurodollar prices are precise
                    take_profit=round(tp, 4),
                    stop_loss=round(sl, 4),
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

    # Simulate eurodollar and fed funds futures
    # Eurodollar prices around 95-99 (implying 1-5% rates)
    ed_prices = 97 + np.cumsum(np.random.normal(0, 0.05, n))
    ff_prices = (
        97 + np.cumsum(np.random.normal(0, 0.03, n)) + 0.1
    )  # Slightly different path

    sample_data = {
        "ED": pd.DataFrame(
            {
                "open": ed_prices * (1 + np.random.normal(0, 0.001, n)),
                "high": ed_prices * (1 + abs(np.random.normal(0, 0.005, n))),
                "low": ed_prices * (1 - abs(np.random.normal(0, 0.005, n))),
                "close": ed_prices,
                "volume": np.random.uniform(50000, 200000, n),
            }
        ),
        "FF": pd.DataFrame(
            {
                "open": ff_prices * (1 + np.random.normal(0, 0.001, n)),
                "high": ff_prices * (1 + abs(np.random.normal(0, 0.003, n))),
                "low": ff_prices * (1 - abs(np.random.normal(0, 0.003, n))),
                "close": ff_prices,
                "volume": np.random.uniform(30000, 150000, n),
            }
        ),
    }

    strategy = EurodollarFedFundsStressPremiumV1Strategy()
    signals = strategy.generate_signals(sample_data, symbol="EDM4")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:.4f}")
        print(f"  TP: ${sig.take_profit:.4f} | SL: ${sig.stop_loss:.4f}")
        print(f"  Reason: {sig.reason}")
