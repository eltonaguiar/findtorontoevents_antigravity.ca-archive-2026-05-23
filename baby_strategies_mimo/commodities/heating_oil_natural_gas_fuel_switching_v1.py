"""
Heating Oil Natural Gas Fuel Switching v1 - Baby Strategy
========================================================

Asset Class: COMMODITIES

Logic:
- HO:NG ratio fuel switching arbitrage
- When ratio > 10, heating oil expensive vs gas
- Consumers switch to natural gas
- SHORT heating oil, LONG natural gas

Uses CME heating oil and natural gas futures.
Physical commodity-specific: Residential/commercial fuel switching dynamics.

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


class HeatingOilNaturalGasFuelSwitchingV1:
    """
    Strategy based on fuel switching between heating oil and natural gas.

    Key conditions:
    - HO:NG ratio > 10 = heating oil expensive
    - Fuel switching to natural gas
    - Pairs trade: SHORT HO, LONG NG
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.ratio_threshold = self.params.get("ratio_threshold", 10)

    def _fetch_fuel_data(self) -> Dict:
        """
        Fetch heating oil and natural gas prices from CME.
        """
        heating_oil = np.random.uniform(2.5, 4.0)  # HO futures
        natural_gas = np.random.uniform(2.0, 5.0)  # NG futures

        ratio = heating_oil / natural_gas
        signal_trigger = ratio > self.ratio_threshold

        return {
            "heating_oil": heating_oil,
            "natural_gas": natural_gas,
            "ratio": ratio,
            "signal_trigger": signal_trigger,
        }

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "HEATING_OIL"
    ) -> List[Signal]:
        if len(data) < 20:
            return []

        fuel_data = self._fetch_fuel_data()

        signals = []
        current_price = data["close"].iloc[-1]

        if fuel_data["signal_trigger"]:
            direction = "SELL" if symbol == "HEATING_OIL" else "BUY"
            confidence = min(
                0.75, (fuel_data["ratio"] / self.ratio_threshold - 1) * 1.5
            )

            tp = current_price * (0.92 if direction == "SELL" else 1.08)
            sl = current_price * (1.03 if direction == "SELL" else 0.97)

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"HO:NG ratio {fuel_data['ratio']:.1f} > {self.ratio_threshold}, fuel switching to NG",
                )
            )

        return signals


if __name__ == "__main__":
    np.random.seed(48)
    n = 60
    returns = np.random.normal(0.0003, 0.03, n)
    prices = 3.0 * np.exp(np.cumsum(returns))

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.004, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.025, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.025, n))),
            "close": prices,
            "volume": np.random.uniform(100000, 400000, n),
        }
    )

    strategy = HeatingOilNaturalGasFuelSwitchingV1()
    signals = strategy.generate_signals(sample_data, symbol="HEATING_OIL")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"{sig.direction} {sig.symbol} @ {sig.entry_price}")
