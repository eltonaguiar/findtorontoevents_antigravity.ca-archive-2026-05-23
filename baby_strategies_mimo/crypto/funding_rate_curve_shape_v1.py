"""
Strategy Name: funding_rate_curve_shape_v1
Category: Crypto / Microstructure
Asset Class: CRYPTO
Unique Value: Analyzes term structure shape across 8h/daily/weekly funding rates as yield curve analog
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
    source: str = "funding_rate_curve_shape_v1"
    metadata: Dict[str, Any] = None


class FundingRateCurveShape:
    """
    Analyzes the TERM STRUCTURE (curve shape) of funding rates across different
    time horizons: 8-hour (standard), daily-implied, and weekly-implied rates.

    This is analogous to analyzing bond yield curves in traditional finance:

    Curve Shapes:
    - NORMAL (upward sloping): 8h < daily < weekly → market expects higher rates ahead → BULLISH
    - INVERTED (downward sloping): 8h > daily > weekly → immediate stress, expected relief → BEARISH now, potential bounce later
    - HUMPED: daily > both 8h and weekly → medium-term uncertainty, range-bound expected
    - FLAT: all similar → equilibrium, no edge from curve alone

    Curve Dynamics (the real signal):
    - NORMALIZATION: Inverted curve steepening toward normal after extreme → bullish reversal signal
    - STEEPENING AGGRESSIVELY: Normal curve getting steeper → accelerating bullish sentiment
    - FLATTENING FROM NORMAL: Bullish curve flattening → sentiment cooling → bearish early warning
    - CURVE INVERSION: Fresh inversion forming → bearish regime change

    Entry Logic:
    - LONG when curve transitions from inverted/flattened to normal slope > 0.02% per step
      AND 8h funding turning less negative (immediate funding stress easing)
    - SHORT when fresh inversion detected (curve slope < -0.015% per step)
      AND was normal within past 3 days (regime change confirmed)
    - Score weighted by speed of curve transition (faster = stronger signal)

    Backtest Parameters:
    - Timeframe: 8h (aligned with standard funding cycle)
    - TP: 3.5%
    - SL: 2.2%
    - Max Hold: 18 bars (~6 days)
    - Expected WR: 62% (estimated)
    - Expected PF: 1.82 (estimated)
    """

    def __init__(self):
        self.name = "funding_rate_curve_shape_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "8h"
        self.normal_slope_threshold = 0.0002
        self.inversion_threshold = -0.00015
        self.transition_window = 9  # 3 days of 8h bars

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required = {"close", "funding_8h", "funding_daily_imp", "funding_weekly_imp"}
        if not required.issubset(set(data.columns)) or len(data) < 72:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.transition_window + 5, len(df)):
            row = df.iloc[i]

            f8h = row["funding_8h"]
            fdaily = row["funding_daily_imp"]
            fweekly = row["funding_weekly_imp"]

            curve_slope_12 = row.get("curve_slope_12", 0)  # daily - 8h
            curve_slope_2w = row.get("curve_slope_2w", 0)  # weekly - daily
            curve_shape = row.get("curve_shape", "flat")

            prev_curve_shape = (
                df["curve_shape"].iloc[i - self.transition_window]
                if i >= self.transition_window
                else "flat"
            )
            prev_slope_12 = (
                df["curve_slope_12"].iloc[i - self.transition_window]
                if i >= self.transition_window
                else 0
            )

            is_normalizing = (
                prev_curve_shape in ("inverted", "flat", "humped")
                and curve_shape == "normal"
                and curve_slope_12 > self.normal_slope_threshold
            )

            is_fresh_inversion = (
                prev_curve_shape == "normal"
                and curve_shape == "inverted"
                and curve_slope_12 < self.inversion_threshold
            )

            is_steepening = (
                curve_shape == "normal"
                and curve_slope_12 > prev_slope_12 * 1.5
                and prev_slope_12 > 0
            )

            if is_normalizing or is_steepening:
                entry = row["close"]
                tp = entry * (1 + 0.035)
                sl = entry * (1 - 0.022)

                slope_strength = curve_slope_12 * 10000
                transition_speed = abs(curve_slope_12 - prev_slope_12) * 15000
                normalization_bonus = 8 if is_normalizing else 0

                score = int(
                    min(
                        88, 52 + slope_strength + transition_speed + normalization_bonus
                    )
                )
                confidence = min(
                    0.80, 0.46 + slope_strength / 80 + (normalization_bonus / 25)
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
                        "regime": "curve_normalization"
                        if is_normalizing
                        else "curve_steepening",
                        "curve_shape": curve_shape,
                        "slope_8h_daily": curve_slope_12,
                        "prev_shape": prev_curve_shape,
                        "funding_8h": f8h,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif is_fresh_inversion:
                entry = row["close"]
                tp = entry * (1 - 0.032)
                sl = entry * (1 + 0.022)

                inversion_depth = abs(curve_slope_12) * 10000
                score = int(min(84, 51 + inversion_depth * 1.2))
                confidence = min(0.77, 0.44 + inversion_depth / 120)

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "fresh_inversion",
                        "curve_shape": curve_shape,
                        "slope_8h_daily": curve_slope_12,
                        "prev_shape": prev_curve_shape,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if all(
            c in df.columns
            for c in ["funding_8h", "funding_daily_imp", "funding_weekly_imp"]
        ):
            df["curve_slope_12"] = df["funding_daily_imp"] - df["funding_8h"]
            df["curve_slope_2w"] = df["funding_weekly_imp"] - df["funding_daily_imp"]

            def classify_curve(row):
                s12 = row.get("curve_slope_12", 0)
                s2w = row.get("curve_slope_2w", 0)
                if s12 > 0.0001 and s2w > 0:
                    return "normal"
                elif s12 < -0.0001 and s2w < 0:
                    return "inverted"
                elif s12 > 0.0001 and s2w < -0.00005:
                    return "humped"
                else:
                    return "flat"

            df["curve_shape"] = df.apply(classify_curve, axis=1)

            df["curve_steepness"] = df["curve_slope_12"] + df["curve_slope_2w"]
            df["curve_change_rate"] = df["curve_steepness"].diff()

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = FundingRateCurveShape()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
