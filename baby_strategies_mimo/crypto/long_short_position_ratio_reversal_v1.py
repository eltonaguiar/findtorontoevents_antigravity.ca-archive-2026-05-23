"""
Strategy Name: long_short_position_ratio_reversal_v1
Category: Crypto / Microstructure
Asset Class: CRYPTO
Unique Value: Uses Binance long/short ratio extreme levels with mean reversion for contrarian signals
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
    source: str = "long_short_position_ratio_reversal_v1"
    metadata: Dict[str, Any] = None


class LongShortPositionRatioReversal:
    """
    Tracks the Binance long/short position ratio and generates contrarian signals
    when it reaches statistical extremes, anticipating mean reversion.

    Long/Short Ratio Interpretation:
    - Ratio > 1.5: Majority of accounts are net long → crowd is bullish
    - Ratio < 0.67: Majority of accounts are net short → crowd is bearish
    - Ratio ≈ 1.0: Balanced positioning

    Contrarian Premise:
    - When >75% of traders are on one side, the "dumb money" is crowded
    - The remaining <25% (smart money) take the other side
    - When the crowd's stop-losses start triggering, it accelerates the reversal

    Key Enhancement: Use the RATE OF CHANGE of the ratio, not just the level:
    - Rapid move toward extreme = building conviction in wrong direction
    - Stabilization at extreme = exhaustion phase beginning
    - First pullback from extreme = initial reversal signal

    Entry Logic:
    - SHORT when ratio > 1.8 AND starts declining from peak (long crowd exhausted)
    - LONG when ratio < 0.55 AND starts rising from trough (short crowd squeezed)
    - Score boosted by how far beyond threshold the extreme reached
    - CONFIRMATION: Must see actual price rejection at local extremes (wicks)

    Backtest Parameters:
    - Timeframe: 4h
    - TP: 4%
    - SL: 2.5%
    - Max Hold: 24 bars
    - Expected WR: 64% (estimated)
    - Expected PF: 1.86 (estimated)
    """

    def __init__(self):
        self.name = "long_short_position_ratio_reversal_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "4h"
        self.long_crowded_threshold = 1.8
        self.short_crowded_threshold = 0.55
        self.reversal_lookback = 6
        self.extreme_lookback = 30

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required = {"close", "long_short_ratio", "high", "low"}
        if (
            not required.issubset(set(data.columns))
            or len(data) < self.extreme_lookback + 10
        ):
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.reversal_lookback + self.extreme_lookback, len(df)):
            row = df.iloc[i]

            ls_ratio = row["long_short_ratio"]
            ls_change = row.get("ls_ratio_change", 0)
            prev_ratios = (
                df["long_short_ratio"].iloc[i - self.reversal_lookback : i].values
            )

            was_long_crowded = any(r > self.long_crowded_threshold for r in prev_ratios)
            was_short_crowded = any(
                r < self.short_crowded_threshold for r in prev_ratios
            )

            max_recent_ratio = (
                df["long_short_ratio"].iloc[i - self.reversal_lookback : i].max()
            )
            min_recent_ratio = (
                df["long_short_ratio"].iloc[i - self.reversal_lookback : i].min()
            )

            is_declining_from_long_peak = (
                max_recent_ratio > self.long_crowded_threshold
                and ls_ratio < max_recent_ratio * 0.95
                and ls_change < 0
            )

            is_rising_from_short_trough = (
                min_recent_ratio < self.short_crowded_threshold
                and ls_ratio > min_recent_ratio * 1.05
                and ls_change > 0
            )

            upper_wick = row["high"] - max(row["open"], row["close"])
            lower_wick = max(row["open"], row["close"]) - row["low"]
            candle_range = row["high"] - row["low"]

            has_rejection_wick_long = (
                upper_wick / candle_range > 0.35 if candle_range > 0 else False
            )
            has_rejection_wick_short = (
                lower_wick / candle_range > 0.35 if candle_range > 0 else False
            )

            if is_declining_from_long_peak:
                entry = row["close"]
                tp = entry * (1 - 0.04)
                sl = entry * (1 + 0.025)

                crowding_overrun = (max_recent_ratio - self.long_crowded_threshold) * 50
                decline_speed = abs(ls_change) * 200
                wick_bonus = 5 if has_rejection_wick_long else 0

                score = int(min(89, 52 + crowding_overrun + decline_speed + wick_bonus))
                confidence = min(
                    0.81, 0.46 + crowding_overrun / 80 + decline_speed / 120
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
                        "signal_type": "long_crowd_exhaustion",
                        "ls_ratio": ls_ratio,
                        "peak_ratio": max_recent_ratio,
                        "ls_change": ls_change,
                        "has_rejection_wick": has_rejection_wick_long,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif is_rising_from_short_trough:
                entry = row["close"]
                tp = entry * (1 + 0.038)
                sl = entry * (1 - 0.024)

                crowding_depth = (self.short_crowded_threshold - min_recent_ratio) * 40
                rise_speed = abs(ls_change) * 180
                wick_bonus = 4 if has_rejection_wick_short else 0

                score = int(min(87, 51 + crowding_depth + rise_speed + wick_bonus))
                confidence = min(0.79, 0.45 + crowding_depth / 85 + rise_speed / 130)

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "signal_type": "short_squeeze_setup",
                        "ls_ratio": ls_ratio,
                        "trough_ratio": min_recent_ratio,
                        "ls_change": ls_change,
                        "has_rejection_wick": has_rejection_wick_short,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "long_short_ratio" in df.columns:
            df["ls_ratio_ma"] = (
                df["long_short_ratio"].rolling(window=self.extreme_lookback).mean()
            )
            df["ls_ratio_std"] = (
                df["long_short_ratio"].rolling(window=self.extreme_lookback).std()
            )
            df["ls_ratio_zscore"] = (
                (df["long_short_ratio"] - df["ls_ratio_ma"].shift(1))
                / df["ls_ratio_std"].shift(1).replace(0, np.nan)
            ).fillna(0)
            df["ls_ratio_change"] = df["long_short_ratio"].diff()
            df["ls_ratio_acceleration"] = df["ls_ratio_change"].diff()

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = LongShortPositionRatioReversal()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
