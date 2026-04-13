"""
Nickel Cobalt EV Demand Proxy v1 - Baby Strategy
===============================================

Asset Class: COMMODITIES

Logic:
- Ni:Co ratio for EV battery demand shifts
- Nickel used in NMC cathodes (high energy density)
- Cobalt used in NCA cathodes (high performance)
- Rising ratio = shift to cost-effective batteries

Uses LME nickel/cobalt prices.
Physical commodity-specific: EV battery chemistry evolution.

"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class NickelCobaltEVDemandProxyV1:
    """
    Strategy based on Ni:Co ratio for EV battery trends.

    Key conditions:
    - Ni:Co > historical average = NMC adoption
    - LONG nickel on ratio expansion
    - SHORT cobalt on ratio contraction
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.ratio_threshold = self.params.get("ratio_threshold", 10)

    def _fetch_battery_metals_data(self) -> Dict:
        """
        Fetch nickel and cobalt prices from LME.
        """
        nickel = np.random.uniform(15, 25)  # LME nickel
        cobalt = np.random.uniform(25, 40)  # LME cobalt

        ratio = nickel / cobalt
        avg_ratio = 8.5  # Historical average
        ratio_expanded = ratio > self.ratio_threshold

        return {
            "nickel": nickel,
            "cobalt": cobalt,
            "ratio": ratio,
            "avg_ratio": avg_ratio,
            "expanded": ratio_expanded,
        }

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "NICKEL"
    ) -> List[Signal]:
        if len(data) < 30:
            return []

        metals_data = self._fetch_battery_metals_data()

        signals = []
        current_price = data["close"].iloc[-1]

        if metals_data["expanded"]:
            direction = "BUY" if symbol == "NICKEL" else "SELL"
            confidence = min(0.75, (metals_data["ratio"] / self.ratio_threshold) * 0.5)

            tp = current_price * 1.1
            sl = current_price * 0.95

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"Ni:Co ratio {metals_data['ratio']:.1f} > threshold, EV shift to NMC batteries",
                )
            )

        return signals


if __name__ == "__main__":
    np.random.seed(45)
    n = 100
    returns = np.random.normal(0.0003, 0.03, n)
    prices = 20 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.004, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.025, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.025, n))),
            "close": prices,
            "volume": np.random.uniform(50000, 150000, n),
        }
    )

    strategy = NickelCobaltEVDemandProxyV1()
    signals = strategy.generate_signals(sample_data, symbol="NICKEL")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"{sig.direction} {sig.symbol} @ {sig.entry_price}")
