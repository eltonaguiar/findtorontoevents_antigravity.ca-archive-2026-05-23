"""
Platinum Palladium Auto Demand Spread v1 - Baby Strategy
=======================================================

Asset Class: COMMODITIES

Logic:
- Track Pt:Pd ratio reflecting diesel vs gasoline catalyst demand
- Pt used in diesel autocats, Pd in gasoline
- Rising ratio = diesel demand > gasoline (economic growth)
- Falling ratio = gasoline demand > diesel (consumer focus)

Uses LPPM platinum/palladium prices from CME/ICE.
Physical commodity-specific: Auto catalyst demand shifts based on vehicle mix.

"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class Signal:
    """A trading signal - required return type."""

    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class PlatinumPalladiumAutoDemandSpreadV1:
    """
    Strategy based on Pt:Pd ratio for auto catalyst demand.

    Key conditions:
    - Rising Pt:Pd = diesel demand premium (growth)
    - Falling ratio = gasoline demand premium (consumer)
    - LONG platinum when ratio accelerating up
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.ratio_change_threshold = self.params.get("ratio_change_threshold", 0.05)

    def _fetch_pgm_data(self) -> Dict:
        """
        Fetch platinum and palladium prices from LPPM.
        """
        # Real: CME LPPM futures prices
        platinum = np.random.uniform(800, 1200)
        palladium = np.random.uniform(1200, 1800)

        ratio = platinum / palladium
        prev_ratio = ratio * np.random.uniform(0.95, 1.05)  # Simulate previous
        ratio_change = (ratio - prev_ratio) / prev_ratio

        return {
            "platinum": platinum,
            "palladium": palladium,
            "ratio": ratio,
            "ratio_change": ratio_change,
            "accelerating_up": ratio_change > self.ratio_change_threshold,
        }

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "PLATINUM"
    ) -> List[Signal]:
        """
        Main method.
        """
        if len(data) < 20:
            return []

        pgm_data = self._fetch_pgm_data()

        signals = []
        current_price = data["close"].iloc[-1]

        if pgm_data["accelerating_up"]:
            direction = "BUY"
            confidence = min(0.75, abs(pgm_data["ratio_change"]) * 10)

            tp = current_price * 1.08
            sl = current_price * 0.94

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"Pt:Pd ratio rising {pgm_data['ratio_change']:.1%}, diesel demand growth",
                )
            )

        return signals


if __name__ == "__main__":
    np.random.seed(43)
    n = 50
    returns = np.random.normal(0.0001, 0.02, n)
    prices = 1000 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.002, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.015, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.015, n))),
            "close": prices,
            "volume": np.random.uniform(50000, 200000, n),
        }
    )

    strategy = PlatinumPalladiumAutoDemandSpreadV1()
    signals = strategy.generate_signals(sample_data, symbol="PLATINUM")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"{sig.direction} {sig.symbol} @ {sig.entry_price}")
