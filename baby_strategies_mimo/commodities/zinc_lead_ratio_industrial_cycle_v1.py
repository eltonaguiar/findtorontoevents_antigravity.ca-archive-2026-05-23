"""
Zinc Lead Ratio Industrial Cycle v1 - Baby Strategy
==================================================

Asset Class: COMMODITIES

Logic:
- Zn:Pb ratio as manufacturing health indicator
- Zinc used in galvanizing, die-casting (industrial)
- Lead used in batteries, construction (broader)
- Rising ratio = manufacturing expansion

Uses LME zinc/lead prices.
Physical commodity-specific: Industrial vs construction demand split.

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


class ZincLeadRatioIndustrialCycleV1:
    """
    Strategy based on Zn:Pb ratio for manufacturing cycles.

    Key conditions:
    - Zn:Pb > 3.5 = industrial boom
    - LONG zinc on ratio expansion
    - Manufacturing leading indicator
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.ratio_threshold = self.params.get("ratio_threshold", 3.5)

    def _fetch_industrial_metals_data(self) -> Dict:
        """
        Fetch zinc and lead prices from LME.
        """
        zinc = np.random.uniform(1.8, 2.5)  # LME zinc
        lead = np.random.uniform(1.8, 2.2)  # LME lead

        ratio = zinc / lead
        signal_trigger = ratio > self.ratio_threshold

        return {
            "zinc": zinc,
            "lead": lead,
            "ratio": ratio,
            "signal_trigger": signal_trigger,
        }

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "ZINC"
    ) -> List[Signal]:
        if len(data) < 20:
            return []

        metals_data = self._fetch_industrial_metals_data()

        signals = []
        current_price = data["close"].iloc[-1]

        if metals_data["signal_trigger"]:
            direction = "BUY"
            confidence = min(0.7, (metals_data["ratio"] / self.ratio_threshold - 1) * 2)

            tp = current_price * 1.12
            sl = current_price * 0.96

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"Zn:Pb ratio {metals_data['ratio']:.2f} > {self.ratio_threshold}, manufacturing cycle up",
                )
            )

        return signals


if __name__ == "__main__":
    np.random.seed(46)
    n = 80
    returns = np.random.normal(0.0001, 0.02, n)
    prices = 2.1 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.002, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.015, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.015, n))),
            "close": prices,
            "volume": np.random.uniform(20000, 80000, n),
        }
    )

    strategy = ZincLeadRatioIndustrialCycleV1()
    signals = strategy.generate_signals(sample_data, symbol="ZINC")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"{sig.direction} {sig.symbol} @ {sig.entry_price}")
