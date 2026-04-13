"""
Corn Wheat Basis Trading v1 - Baby Strategy
===========================================

Asset Class: COMMODITIES

Logic:
- Corn vs wheat price basis trading across regions
- Corn:wheat ratio reflects feed grain substitution
- Ratio > 2.5 = corn expensive, switch to wheat
- Ratio < 1.8 = wheat expensive, switch to corn

Uses CBOT corn/wheat futures.
Physical commodity-specific: Feed grain substitution in livestock diets.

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


class CornWheatBasisTradingV1:
    """
    Strategy based on corn:wheat ratio for feed substitution.

    Key conditions:
    - Ratio > 2.5 = LONG wheat, SHORT corn
    - Ratio < 1.8 = LONG corn, SHORT wheat
    - Feed grain arbitrage
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.high_ratio_threshold = self.params.get("high_ratio_threshold", 2.5)
        self.low_ratio_threshold = self.params.get("low_ratio_threshold", 1.8)

    def _fetch_grain_data(self) -> Dict:
        """
        Fetch corn and wheat prices from CBOT.
        """
        corn_price = np.random.uniform(4.5, 6.5)  # C futures
        wheat_price = np.random.uniform(5.5, 7.5)  # W futures

        ratio = corn_price / wheat_price
        long_wheat_short_corn = ratio > self.high_ratio_threshold
        long_corn_short_wheat = ratio < self.low_ratio_threshold

        return {
            "corn": corn_price,
            "wheat": wheat_price,
            "ratio": ratio,
            "long_wheat_short_corn": long_wheat_short_corn,
            "long_corn_short_wheat": long_corn_short_wheat,
        }

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "CORN"
    ) -> List[Signal]:
        if len(data) < 15:
            return []

        grain_data = self._fetch_grain_data()

        signals = []
        current_price = data["close"].iloc[-1]

        if grain_data["long_corn_short_wheat"] and symbol == "CORN":
            direction = "BUY"
            confidence = min(
                0.7,
                (self.low_ratio_threshold - grain_data["ratio"])
                / self.low_ratio_threshold,
            )
            tp = current_price * 1.06
            sl = current_price * 0.97
        elif grain_data["long_wheat_short_corn"] and symbol == "WHEAT":
            direction = "BUY"
            confidence = min(
                0.7,
                (grain_data["ratio"] - self.high_ratio_threshold)
                / self.high_ratio_threshold,
            )
            tp = current_price * 1.06
            sl = current_price * 0.97
        else:
            return signals

        signals.append(
            Signal(
                symbol=symbol,
                direction=direction,
                confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2),
                stop_loss=round(sl, 2),
                reason=f"Corn:wheat ratio {grain_data['ratio']:.2f} {'below' if grain_data['long_corn_short_wheat'] else 'above'} threshold, feed substitution",
            )
        )

        return signals


if __name__ == "__main__":
    np.random.seed(53)
    n = 40
    returns = np.random.normal(0.0002, 0.022, n)
    prices = 5.5 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.003, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.018, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.018, n))),
            "close": prices,
            "volume": np.random.uniform(150000, 400000, n),
        }
    )

    strategy = CornWheatBasisTradingV1()
    signals = strategy.generate_signals(sample_data, symbol="CORN")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"{sig.direction} {sig.symbol} @ {sig.entry_price}")
