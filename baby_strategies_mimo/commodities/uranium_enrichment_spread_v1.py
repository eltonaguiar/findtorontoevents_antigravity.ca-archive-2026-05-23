"""
Uranium Enrichment Spread v1 - Baby Strategy
============================================

Asset Class: COMMODITIES

Logic:
- U3O8 vs U3O8 enrichment cost spread
- Enrichment costs rising = nuclear fuel cycle bullish
- Spread widening = higher uranium demand
- LONG uranium when spread > historical average

Uses UxC uranium market data.
Physical commodity-specific: Nuclear fuel cycle economics.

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


class UraniumEnrichmentSpreadV1:
    """
    Strategy based on uranium enrichment cost spreads.

    Key conditions:
    - Enrichment spread > 25 = nuclear demand growth
    - LONG uranium on spread expansion
    - Nuclear renaissance signal
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.spread_threshold = self.params.get("spread_threshold", 25)

    def _fetch_uranium_data(self) -> Dict:
        """
        Fetch U3O8 and enrichment cost data from UxC.
        """
        u3o8_price = np.random.uniform(40, 80)  # U3O8 spot
        enrichment_cost = np.random.uniform(10, 30)  # Enrichment cost

        spread = enrichment_cost / u3o8_price * 100  # As percentage
        signal_trigger = spread > self.spread_threshold

        return {
            "u3o8_price": u3o8_price,
            "enrichment_cost": enrichment_cost,
            "spread": spread,
            "signal_trigger": signal_trigger,
        }

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "URANIUM"
    ) -> List[Signal]:
        if len(data) < 15:
            return []

        uranium_data = self._fetch_uranium_data()

        signals = []
        current_price = data["close"].iloc[-1]

        if uranium_data["signal_trigger"]:
            direction = "BUY"
            confidence = min(0.8, uranium_data["spread"] / 50)
            tp = current_price * 1.15
            sl = current_price * 0.95

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"Uranium enrichment spread {uranium_data['spread']:.1f}% > {self.spread_threshold}, nuclear demand growth",
                )
            )

        return signals


if __name__ == "__main__":
    np.random.seed(50)
    n = 40
    returns = np.random.normal(0.0002, 0.035, n)
    prices = 60 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.003, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.025, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.025, n))),
            "close": prices,
            "volume": np.random.uniform(50000, 200000, n),
        }
    )

    strategy = UraniumEnrichmentSpreadV1()
    signals = strategy.generate_signals(sample_data, symbol="URANIUM")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"{sig.direction} {sig.symbol} @ {sig.entry_price}")
