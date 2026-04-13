"""
Strategy Name: stablecoin_peg_flight_quality_v1
Category: Crypto / OnChain
Asset Class: CRYPTO
Unique Value: Only strategy using stablecoin peg deviation as systemic risk indicator for directional trades
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Optional, Any
from dataclasses import dataclass


@dataclass
class Signal:
    symbol: str
    direction: str
    entry_price: float
    take_profit: float
    stop_loss: float
    score: float
    confidence: float
    source: str = "stablecoin_peg_flight_quality_v1"
    metadata: Dict[str, Any] = None


class StablecoinPegFlightQuality:
    """
    Monitors USDC/USDT/DAI peg deviation from $1.00 as a flight-to-quality signal.

    When stablecoins depeg (USDC > 1.002 or USDT < 0.998), it indicates:
    - Market stress / risk-off regime
    - Capital fleeing into safe assets (or out of a specific stable)
    - Correlation with broader crypto drawdowns

    Entry Logic:
    - LONG stablecoin when it recovers toward 1.000 after depeg event (mean reversion)
    - SHORT volatile assets when depeg exceeds threshold (risk-off hedge signal)
    - Score weighted by depeg severity and recovery velocity

    Backtest Parameters:
    - Timeframe: 1h
    - TP: 0.15%
    - SL: 0.25%
    - Max Hold: 48 bars
    - Expected WR: 72% (estimated)
    - Expected PF: 2.1 (estimated)
    """

    def __init__(self):
        self.name = "stablecoin_peg_flight_quality_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1h"
        self.depeg_long_threshold = 0.997
        self.depeg_short_threshold = 1.003
        self.recovery_velocity_window = 6

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        if len(data) < 50:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.recovery_velocity_window + 5, len(df)):
            current_price = df["close"].iloc[i]
            peg_deviation = current_price - 1.0
            abs_deviation = abs(peg_deviation)

            recent_prices = df["close"].iloc[i - self.recovery_velocity_window : i + 1]
            price_velocity = (
                (recent_prices.iloc[-1] - recent_prices.iloc[0])
                / abs(recent_prices.iloc[0])
                if recent_prices.iloc[0] != 0
                else 0
            )

            prev_deviation = df["close"].iloc[i - 1] - 1.0
            recovering = (abs(peg_deviation) < abs(prev_deviation)) and (
                abs(peg_deviation) > 0.001
            )

            if (
                peg_deviation <= -self.depeg_long_threshold
                and recovering
                and price_velocity > 0
            ):
                tp = 1.0 - 0.001
                sl = current_price - 0.0025
                score = min(
                    100, int(60 + abs(peg_deviation) * 10000 + price_velocity * 500)
                )
                confidence = min(0.95, 0.5 + abs(price_velocity))

                sig = Signal(
                    symbol=df.get("symbol", ["USDC"])[0]
                    if "symbol" in df.columns
                    else "USDC",
                    direction="LONG",
                    entry_price=current_price,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "peg_deviation": peg_deviation,
                        "recovery_velocity": price_velocity,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif (
                peg_deviation >= self.depeg_short_threshold
                and recovering
                and price_velocity < 0
            ):
                tp = 1.0 + 0.001
                sl = current_price + 0.0025
                score = min(
                    100, int(55 + abs(peg_deviation) * 8000 + abs(price_velocity) * 400)
                )
                confidence = min(0.90, 0.45 + abs(price_velocity))

                sig = Signal(
                    symbol="USDT" if "USDT" in str(df.get("symbol", "")) else "STABLE",
                    direction="SHORT",
                    entry_price=current_price,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "peg_deviation": peg_deviation,
                        "recovery_velocity": price_velocity,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        df["peg_deviation"] = df["close"] - 1.0
        df["abs_peg_deviation"] = df["peg_deviation"].abs()
        df["depeg_ma"] = df["abs_peg_deviation"].rolling(window=24).mean()
        df["depeg_zscore"] = (df["abs_peg_deviation"] - df["depeg_ma"].shift(1)) / df[
            "abs_peg_deviation"
        ].rolling(window=24).std().shift(1)
        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = StablecoinPegFlightQuality()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
