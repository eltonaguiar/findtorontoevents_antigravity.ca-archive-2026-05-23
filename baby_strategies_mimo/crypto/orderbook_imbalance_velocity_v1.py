"""
Strategy Name: orderbook_imbalance_velocity_v1
Category: Crypto / Microstructure
Asset Class: CRYPTO
Unique Value: First strategy using rate of change of bid/ask imbalance rather than absolute levels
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
    source: str = "orderbook_imbalance_velocity_v1"
    metadata: Dict[str, Any] = None


class OrderbookImbalanceVelocity:
    """
    Tracks the VELOCITY (rate of change) of orderbook bid/ask imbalance rather than
    just the static imbalance level. Static imbalance can be spoofed; rapid changes
    in imbalance are harder to fake and more predictive.

    Orderbook Imbalance Ratio (OIR):
    - OIR = (bid_depth - ask_depth) / (bid_depth + ask_depth)
    - Range: [-1, +1], where +1 = all bids, -1 = all asks

    Velocity Metrics:
    - OIR velocity = d(OIR)/dt (first derivative)
    - OIR acceleration = d²(OIR)/dt² (second derivative)
    - Imbalance momentum = rolling sum of velocity (persistent pressure)

    Why velocity matters:
    - Static imbalance can be stale orders or spoofed walls
    - Rapidly changing imbalance indicates real order flow intent
    - Acceleration in one direction predicts continuation better than level alone

    Entry Logic:
    - LONG when OIR velocity crosses above +2 sigma threshold AND acceleration positive
      (buying pressure rapidly intensifying)
    - SHORT when OIR velocity crosses below -2 sigma threshold AND acceleration negative
      (selling pressure rapidly intensifying)
    - CONFIRMATION: Actual trade flow must align (taker buy ratio confirming direction)
    - Score boosted when velocity spike follows period of low volatility (breakout context)

    Backtest Parameters:
    - Timeframe: 5m (orderbook resolution)
    - TP: 0.8%
    - SL: 0.5%
    - Max Hold: 48 bars (4 hours)
    - Expected WR: 58% (estimated)
    - Expected PF: 1.65 (estimated)
    """

    def __init__(self):
        self.name = "orderbook_imbalance_velocity_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "5m"
        self.velocity_sigma_threshold = 2.0
        self.velocity_lookback = 288  # 24h of 5m bars for baseline
        self.min_depth_confidence = 500_000

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required = {"close", "bid_depth_10", "ask_depth_10", "taker_buy_ratio"}
        if (
            not required.issubset(set(data.columns))
            or len(data) < self.velocity_lookback + 10
        ):
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.velocity_lookback, len(df)):
            row = df.iloc[i]

            oir = row.get("oir", 0)
            oir_velocity = row.get("oir_velocity", 0)
            oir_acceleration = row.get("oir_acceleration", 0)
            oir_velocity_zscore = row.get("oir_velocity_zscore", 0)
            taker_ratio = row["taker_buy_ratio"]

            total_depth = row.get("bid_depth_10", 0) + row.get("ask_depth_10", 0)
            has_sufficient_depth = total_depth >= self.min_depth_confidence

            velocity_spike_up = (
                oir_velocity_zscore > self.velocity_sigma_threshold
                and oir_acceleration > 0
                and has_sufficient_depth
            )

            velocity_spike_down = (
                oir_velocity_zscore < -self.velocity_sigma_threshold
                and oir_acceleration < 0
                and has_sufficient_depth
            )

            taker_confirming_long = taker_ratio > 0.55
            taker_confirming_short = taker_ratio < 0.45

            if velocity_spike_up and taker_confirming_long:
                entry = row["close"]
                tp = entry * (1 + 0.008)
                sl = entry * (1 - 0.005)

                zscore_mag = abs(oir_velocity_zscore)
                accel_boost = min(abs(oir_acceleration) * 10000, 10)
                depth_bonus = min(np.log10(max(total_depth, 1)) - 5, 5) * 2

                score = min(86, int(51 + zscore_mag * 7 + accel_boost + depth_bonus))
                confidence = min(
                    0.78, 0.44 + zscore_mag * 0.09 + taker_ratio * 0.25 - 0.14
                )

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "oir_velocity_zscore": oir_velocity_zscore,
                        "oir_acceleration": oir_acceleration,
                        "oir_level": oir,
                        "taker_buy_ratio": taker_ratio,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif velocity_spike_down and taker_confirming_short:
                entry = row["close"]
                tp = entry * (1 - 0.0075)
                sl = entry * (1 + 0.005)

                zscore_mag = abs(oir_velocity_zscore)
                accel_boost = min(abs(oir_acceleration) * 9000, 9)
                score = min(83, int(49 + zscore_mag * 6.5 + accel_boost))
                confidence = min(
                    0.75, 0.42 + zscore_mag * 0.08 + (1 - taker_ratio) * 0.22 - 0.11
                )

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "oir_velocity_zscore": oir_velocity_zscore,
                        "oir_acceleration": oir_acceleration,
                        "oir_level": oir,
                        "taker_buy_ratio": taker_ratio,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "bid_depth_10" in df.columns and "ask_depth_10" in df.columns:
            total = df["bid_depth_10"] + df["ask_depth_10"]
            df["oir"] = (df["bid_depth_10"] - df["ask_depth_10"]) / total.replace(
                0, np.nan
            )
            df["oir"] = df["oir"].fillna(0)

            df["oir_velocity"] = df["oir"].diff()
            df["oir_acceleration"] = df["oir_velocity"].diff()

            vel_mean = df["oir_velocity"].rolling(window=self.velocity_lookback).mean()
            vel_std = df["oir_velocity"].rolling(window=self.velocity_lookback).std()
            df["oir_velocity_zscore"] = (
                df["oir_velocity"] - vel_mean.shift(1)
            ) / vel_std.shift(1).replace(0, np.nan)
            df["oir_velocity_zscore"] = df["oir_velocity_zscore"].fillna(0)

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = OrderbookImbalanceVelocity()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
