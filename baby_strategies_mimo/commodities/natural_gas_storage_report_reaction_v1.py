"""
Natural Gas Storage Report Reaction v1 - Baby Strategy
=====================================================

Asset Class: COMMODITIES

Logic:
- Weekly EIA storage report: actual vs consensus
- Bullish surprise (actual > consensus) = LONG NG
- Bearish surprise (actual < consensus) = SHORT NG
- Focus on absolute surprise magnitude

Uses EIA weekly natural gas storage data.
Physical commodity-specific: Storage inventory swings drive prices.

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


class NaturalGasStorageReportReactionV1:
    """
    Strategy based on EIA storage report surprises.

    Key conditions:
    - Actual > consensus by >50 Bcf = bullish
    - Actual < consensus by >50 Bcf = bearish
    - Trade on report release
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.surprise_threshold = self.params.get("surprise_threshold", 50)  # Bcf

    def _fetch_storage_data(self) -> Dict:
        """
        Fetch EIA storage report data.
        """
        # Simulate EIA report
        consensus = np.random.uniform(80, 120)  # Bcf
        actual = consensus + np.random.normal(0, 30)  # With surprise

        surprise = actual - consensus
        bullish_surprise = surprise > self.surprise_threshold
        bearish_surprise = surprise < -self.surprise_threshold

        return {
            "consensus": consensus,
            "actual": actual,
            "surprise": surprise,
            "bullish_surprise": bullish_surprise,
            "bearish_surprise": bearish_surprise,
        }

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "NATURAL_GAS"
    ) -> List[Signal]:
        if len(data) < 5:
            return []

        storage_data = self._fetch_storage_data()

        signals = []
        current_price = data["close"].iloc[-1]

        if storage_data["bullish_surprise"]:
            direction = "BUY"
            confidence = min(0.9, storage_data["surprise"] / 100)
            tp = current_price * 1.05
            sl = current_price * 0.98
        elif storage_data["bearish_surprise"]:
            direction = "SELL"
            confidence = min(0.9, abs(storage_data["surprise"]) / 100)
            tp = current_price * 0.95
            sl = current_price * 1.02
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
                reason=f"EIA storage surprise: {storage_data['surprise']:.0f} Bcf vs consensus {storage_data['consensus']:.0f}",
            )
        )

        return signals


if __name__ == "__main__":
    np.random.seed(49)
    n = 30
    returns = np.random.normal(0.0004, 0.04, n)
    prices = 3.5 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.005, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.03, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.03, n))),
            "close": prices,
            "volume": np.random.uniform(200000, 800000, n),
        }
    )

    strategy = NaturalGasStorageReportReactionV1()
    signals = strategy.generate_signals(sample_data, symbol="NATURAL_GAS")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"{sig.direction} {sig.symbol} @ {sig.entry_price}")
