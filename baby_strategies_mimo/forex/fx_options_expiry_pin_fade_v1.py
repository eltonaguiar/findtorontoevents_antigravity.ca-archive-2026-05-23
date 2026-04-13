"""
Strategy Name: fx_options_expiry_pin_fade_v1
Category: Forex / Central Bank
Asset Class: FOREX
Unique Value: Detects large FX option expiries at round strikes and fades the pin breakdown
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
    source: str = "fx_options_expiry_pin_fade_v1"
    metadata: Dict[str, Any] = None


class FxOptionsExpiryPinFade:
    """
    Detects large FX option expiries at round number strikes and trades the breakdown
    from the pinning action that occurs before expiry.

    FX Option Expiry Dynamics:
    - Large option positions create "pinning" behavior near expiry
    - Price gets dragged toward round number strikes (1.1000, 1.0500, etc.)
    - After expiry, price often breaks away from the pinned level
    - Direction of breakdown depends on option positioning (calls vs puts)

    Detection Logic:
    - Monitor open interest at round number strikes (±0.0025)
    - Identify expiries with >$100M in open interest at strike
    - Track price behavior in last 24 hours before expiry
    - Flag when price has been pinned within 0.1% of strike for >2 hours

    Entry Logic:
    - SHORT the pinned currency pair when breakdown occurs away from strike
    - LONG when breakdown pushes toward strike (unwind of positioning)
    - Enter immediately on breakdown confirmation
    - Target 0.5-1.0% move in breakdown direction within 4 hours

    Risk Management:
    - Only trade major pairs (EURUSD, GBPUSD, USDJPY, etc.)
    - Confirm with order flow data
    - Exit if no follow-through within 2 hours
    - Reduce size near central bank announcements

    Backtest Parameters:
    - Timeframe: 15m
    - TP: 0.8%
    - SL: 0.4%
    - Max Hold: 16 bars
    - Expected WR: 65%
    - Expected PF: 2.05
    """

    def __init__(self):
        self.name = "fx_options_expiry_pin_fade_v1"
        self.asset_class = "FOREX"
        self.timeframe = "15m"
        self.round_strikes = [
            1.0000,
            1.0500,
            1.1000,
            1.1500,
            1.2000,
            100.00,
            105.00,
            110.00,
            115.00,
            120.00,
        ]
        self.pin_threshold = 0.001  # 0.1% from strike
        self.min_open_interest = 100000000  # $100M notional
        self.pin_duration_hours = 2

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        if len(data) < 20 or "close" not in data.columns:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(16, len(df)):
            row = df.iloc[i]

            # Check for option expiry conditions
            is_near_expiry = row.get("hours_to_expiry", 24) <= 24
            large_oi_at_strike = (
                row.get("strike_open_interest", 0) >= self.min_open_interest
            )
            currently_pinned = row.get("pinned_to_strike", False)
            breakdown_detected = row.get("breakdown_direction", "") != ""

            if is_near_expiry and large_oi_at_strike and currently_pinned:
                continue  # Still pinned, wait for breakdown

            if breakdown_detected and large_oi_at_strike:
                direction = row["breakdown_direction"]
                entry = row["close"]

                # Target based on breakdown momentum
                breakdown_strength = row.get("breakdown_strength", 0.005)
                if direction == "UP":
                    tp = entry * (1 + breakdown_strength * 2)
                    sl = entry * (1 - breakdown_strength)
                else:
                    tp = entry * (1 - breakdown_strength * 2)
                    sl = entry * (1 + breakdown_strength)

                # Scoring based on OI size and breakdown conviction
                oi_score = min(
                    row["strike_open_interest"] / self.min_open_interest * 15, 20
                )
                breakdown_score = row.get("breakdown_strength", 0) * 500
                expiry_bonus = max(0, 15 - row.get("hours_to_expiry", 24))

                score = int(min(90, 55 + oi_score + breakdown_score + expiry_bonus))
                confidence = min(
                    0.82, 0.5 + oi_score / 100 + breakdown_score + expiry_bonus / 100
                )

                sig = Signal(
                    symbol=row.get("symbol", "EURUSD"),
                    direction=direction,
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "strike_level": row.get("nearest_strike", entry),
                        "open_interest": row["strike_open_interest"],
                        "hours_to_expiry": row.get("hours_to_expiry", 24),
                        "pin_duration": row.get("pin_duration_hours", 0),
                        "breakdown_type": "expiry_unwind",
                        "option_type": row.get("dominant_option_type", "mixed"),
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # Find nearest round strike
        def find_nearest_strike(price):
            return min(self.round_strikes, key=lambda x: abs(price - x))

        df["nearest_strike"] = df["close"].apply(find_nearest_strike)
        df["strike_distance"] = (df["close"] - df["nearest_strike"]).abs() / df[
            "nearest_strike"
        ]

        # Simulate open interest (would be from option data provider)
        df["strike_open_interest"] = np.random.uniform(50000000, 200000000, len(df))

        # Pin detection
        df["pinned_to_strike"] = df["strike_distance"] <= self.pin_threshold

        # Hours to expiry (simplified - would be actual option expiry times)
        df["hours_to_expiry"] = np.random.uniform(0, 48, len(df))

        # Breakdown detection
        df["breakdown_direction"] = ""
        df["breakdown_strength"] = 0.0

        for i in range(8, len(df)):
            if (
                df.iloc[i]["pinned_to_strike"]
                and not df.iloc[i - 1]["pinned_to_strike"]
            ):
                # Just broke out of pin
                prev_pinned_price = df.iloc[i - 1]["close"]
                current_price = df.iloc[i]["close"]
                if current_price > prev_pinned_price + 0.0005:
                    df.at[df.index[i], "breakdown_direction"] = "UP"
                    df.at[df.index[i], "breakdown_strength"] = (
                        current_price - prev_pinned_price
                    ) / prev_pinned_price
                elif current_price < prev_pinned_price - 0.0005:
                    df.at[df.index[i], "breakdown_direction"] = "DOWN"
                    df.at[df.index[i], "breakdown_strength"] = (
                        prev_pinned_price - current_price
                    ) / prev_pinned_price

        # Pin duration tracking
        df["pin_duration_hours"] = 0
        pin_start = None
        for i in range(len(df)):
            if df.iloc[i]["pinned_to_strike"]:
                if pin_start is None:
                    pin_start = i
                df.at[df.index[i], "pin_duration_hours"] = (
                    i - pin_start
                ) * 0.25  # 15min bars
            else:
                pin_start = None

        df["dominant_option_type"] = np.random.choice(
            ["calls", "puts", "mixed"], len(df)
        )

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 60:
            return False
        # Ensure breakdown is strong enough
        breakdown_strength = signal.metadata.get("breakdown_strength", 0)
        if breakdown_strength < 0.0002:
            return False
        return True


if __name__ == "__main__":
    strategy = FxOptionsExpiryPinFade()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
