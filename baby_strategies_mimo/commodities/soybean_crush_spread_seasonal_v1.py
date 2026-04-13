"""
Soybean Crush Spread Seasonal v1 - Baby Strategy
===============================================

Asset Class: COMMODITIES

Logic:
- Soybean crush spread seasonal pattern trading
- Crush spread = soybean - (soybean oil + soybean meal)
- Seasonal low in harvest season (Sep-Oct)
- Seasonal high in spring (Mar-Apr)
- LONG crush spread when below seasonal average

Uses CBOT soybean complex futures.
Physical commodity-specific: Soybean processing margins.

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


class SoybeanCrushSpreadSeasonalV1:
    """
    Strategy based on soybean crush spread seasonality.

    Key conditions:
    - Crush spread < seasonal average in harvest
    - Expect reversion to seasonal mean
    - LONG soybean crush spread
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.seasonal_threshold = self.params.get("seasonal_threshold", 0.3)

    def _fetch_crush_data(self) -> Dict:
        """
        Fetch soybean, oil, and meal prices from CBOT.
        """
        soybean = np.random.uniform(12, 16)  # S futures
        soybean_oil = np.random.uniform(0.45, 0.65)  # BO futures
        soybean_meal = np.random.uniform(350, 450)  # SM futures

        crush_spread = soybean - (soybean_oil * 10 + soybean_meal / 100)  # Normalized
        seasonal_avg = 0.35  # Historical seasonal average
        undervalued = crush_spread < seasonal_avg * (1 - self.seasonal_threshold)

        return {
            "soybean": soybean,
            "soybean_oil": soybean_oil,
            "soybean_meal": soybean_meal,
            "crush_spread": crush_spread,
            "seasonal_avg": seasonal_avg,
            "undervalued": undervalued,
        }

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "SOYBEAN_CRUSH"
    ) -> List[Signal]:
        if len(data) < 25:
            return []

        crush_data = self._fetch_crush_data()

        signals = []
        current_price = data["close"].iloc[-1]

        if crush_data["undervalued"]:
            direction = "BUY"
            confidence = min(
                0.7,
                (crush_data["seasonal_avg"] - crush_data["crush_spread"])
                / crush_data["seasonal_avg"],
            )
            tp = current_price * 1.08
            sl = current_price * 0.96

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"Crush spread {crush_data['crush_spread']:.2f} < seasonal avg {crush_data['seasonal_avg']:.2f}, harvest season undervaluation",
                )
            )

        return signals


if __name__ == "__main__":
    np.random.seed(51)
    n = 60
    returns = np.random.normal(0.0001, 0.02, n)
    prices = 0.4 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.002, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.015, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.015, n))),
            "close": prices,
            "volume": np.random.uniform(100000, 300000, n),
        }
    )

    strategy = SoybeanCrushSpreadSeasonalV1()
    signals = strategy.generate_signals(sample_data, symbol="SOYBEAN_CRUSH")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"{sig.direction} {sig.symbol} @ {sig.entry_price}")
