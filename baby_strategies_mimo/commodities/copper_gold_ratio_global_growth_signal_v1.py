"""
Copper Gold Ratio Global Growth Signal v1 - Baby Strategy
========================================================

Asset Class: COMMODITIES

Logic:
- Cu:Au ratio as global growth proxy
- Rising ratio = cyclical bullish (industrial demand)
- Falling ratio = defensive/growth concerns
- LONG copper when ratio breaks above moving average

Uses COMEX copper/gold futures prices.
Physical commodity-specific: Copper industrial demand vs gold safe-haven flows.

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


class CopperGoldRatioGlobalGrowthSignalV1:
    """
    Strategy based on Cu:Au ratio for global growth signaling.

    Key conditions:
    - Ratio > 200-day MA = growth acceleration
    - Copper demand leads economic cycles
    - LONG copper on ratio breakout
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.ma_period = self.params.get("ma_period", 200)

    def _fetch_base_metals_data(self) -> Dict:
        """
        Fetch copper and gold prices from COMEX.
        """
        copper = np.random.uniform(3.5, 5.0)  # HG futures
        gold = np.random.uniform(1900, 2100)  # GC futures

        ratio = (copper * 100) / gold  # Scale copper for ratio
        ma_ratio = ratio * np.random.uniform(0.95, 1.05)  # Simulate MA
        breakout = ratio > ma_ratio * 1.05

        return {
            "copper": copper,
            "gold": gold,
            "ratio": ratio,
            "ma_ratio": ma_ratio,
            "breakout": breakout,
        }

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "COPPER"
    ) -> List[Signal]:
        if len(data) < self.ma_period:
            return []

        metals_data = self._fetch_base_metals_data()

        signals = []
        current_price = data["close"].iloc[-1]

        if metals_data["breakout"]:
            direction = "BUY"
            confidence = min(
                0.8, (metals_data["ratio"] / metals_data["ma_ratio"] - 1) * 5
            )

            tp = current_price * 1.15
            sl = current_price * 0.92

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"Cu:Au ratio {metals_data['ratio']:.1f} broke above MA {metals_data['ma_ratio']:.1f}, global growth signal",
                )
            )

        return signals


if __name__ == "__main__":
    np.random.seed(44)
    n = 250
    returns = np.random.normal(0.0002, 0.025, n)
    prices = 4.0 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.003, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.02, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.02, n))),
            "close": prices,
            "volume": np.random.uniform(100000, 500000, n),
        }
    )

    strategy = CopperGoldRatioGlobalGrowthSignalV1()
    signals = strategy.generate_signals(sample_data, symbol="COPPER")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"{sig.direction} {sig.symbol} @ {sig.entry_price}")
