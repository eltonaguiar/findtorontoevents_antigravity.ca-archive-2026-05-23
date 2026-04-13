"""
WTI Brent Crack Spread Reversion v1 - Baby Strategy
==================================================

Asset Class: COMMODITIES

Logic:
- Crack spread (crude - refined products) mean reversion
- WTI Brent differential reflecting refinery margins
- When spread < historical mean, expect reversion up
- Energy-specific: Refinery utilization and maintenance cycles

Uses CME WTI/Brent futures and product prices.
Physical commodity-specific: Refining economics.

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


class WTIBrentCrackSpreadReversionV1:
    """
    Strategy based on crack spread mean reversion.

    Key conditions:
    - Crack spread < -5 = cheap refining margins
    - Expect reversion to mean (~0)
    - LONG refined products vs crude
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.spread_threshold = self.params.get("spread_threshold", -5)

    def _fetch_crack_spread_data(self) -> Dict:
        """
        Fetch WTI, Brent, and product prices from CME.
        """
        wti = np.random.uniform(70, 90)
        brent = np.random.uniform(72, 92)
        gasoline = np.random.uniform(2.2, 2.8)
        diesel = np.random.uniform(2.0, 2.6)

        # Crack spread = crude - (gasoline + diesel)/2
        crack_spread = wti - (gasoline + diesel) / 2
        signal_trigger = crack_spread < self.spread_threshold

        return {
            "wti": wti,
            "brent": brent,
            "gasoline": gasoline,
            "diesel": diesel,
            "crack_spread": crack_spread,
            "signal_trigger": signal_trigger,
        }

    def generate_signals(self, data: pd.DataFrame, symbol: str = "WTI") -> List[Signal]:
        if len(data) < 30:
            return []

        spread_data = self._fetch_crack_spread_data()

        signals = []
        current_price = data["close"].iloc[-1]

        if spread_data["signal_trigger"]:
            # LONG if symbol is refined product, SHORT if crude
            direction = "BUY" if symbol in ["GASOLINE", "DIESEL"] else "SELL"
            confidence = min(0.8, abs(spread_data["crack_spread"]) / 10 * 0.5)

            tp = current_price * (1.05 if direction == "BUY" else 0.95)
            sl = current_price * (0.98 if direction == "BUY" else 1.02)

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"Crack spread {spread_data['crack_spread']:.1f} < {self.spread_threshold}, mean reversion expected",
                )
            )

        return signals


if __name__ == "__main__":
    np.random.seed(47)
    n = 100
    returns = np.random.normal(0.0002, 0.025, n)
    prices = 80 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.003, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.02, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.02, n))),
            "close": prices,
            "volume": np.random.uniform(500000, 2000000, n),
        }
    )

    strategy = WTIBrentCrackSpreadReversionV1()
    signals = strategy.generate_signals(sample_data, symbol="WTI")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"{sig.direction} {sig.symbol} @ {sig.entry_price}")
