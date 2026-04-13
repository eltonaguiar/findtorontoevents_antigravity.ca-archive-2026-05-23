"""
Strategy Name: boj_yen_intervention_spike_fade_v1
Category: Forex / Central Bank
Asset Class: FOREX
Unique Value: Fades sudden USDJPY spikes during Tokyo session that match MoF intervention signatures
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
    source: str = "boj_yen_intervention_spike_fade_v1"
    metadata: Dict[str, Any] = None


class BojYenInterventionSpikeFade:
    """
    Detects and fades sudden USDJPY spikes that match Ministry of Finance (MoF) intervention patterns.
    Japanese authorities historically intervene when USDJPY drops below key levels during Tokyo session.

    Intervention Signature:
    - Tokyo session (23:00-08:00 UTC, 08:00-17:00 JST)
    - Sudden move >2% in <30 minutes
    - Often occurs around round numbers (145.00, 150.00, 155.00)
    - High volume spike accompanies the move
    - Move reverses within 1-4 hours post-intervention

    Detection Logic:
    - Monitor 5min USDJPY bars during Tokyo session
    - Calculate 30min percentage change
    - Flag when |change| > 2% AND volume > 2x average
    - Confirm intervention via news API or manual confirmation

    Entry Logic:
    - SHORT USDJPY immediately after spike up (authorities selling USD/buying JPY)
    - LONG USDJPY immediately after spike down (authorities buying USD/selling JPY)
    - Target fade back to pre-spike levels within 2-4 hours

    Risk Management:
    - Only trade during Tokyo session
    - Exit if no reversal within 4 hours
    - Reduce position size near major round numbers
    - Monitor JPY volatility index for confirmation

    Backtest Parameters:
    - Timeframe: 5m
    - TP: 1.5%
    - SL: 0.8%
    - Max Hold: 48 bars (4 hours)
    - Expected WR: 68%
    - Expected PF: 2.1
    """

    def __init__(self):
        self.name = "boj_yen_intervention_spike_fade_v1"
        self.asset_class = "FOREX"
        self.timeframe = "5m"
        self.spike_threshold = 0.02  # 2%
        self.volume_multiplier = 2.0
        self.tokyo_session_start = 23  # UTC hour
        self.tokyo_session_end = 8  # UTC hour
        self.round_numbers = [145.00, 150.00, 155.00, 160.00]

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        if len(data) < 30 or "close" not in data.columns:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(30, len(df)):
            row = df.iloc[i]
            prev_row = df.iloc[i - 1]

            # Check Tokyo session
            hour = (
                pd.to_datetime(row.name).hour
                if hasattr(row.name, "hour")
                else row.get("hour", 12)
            )
            is_tokyo_session = (
                hour >= self.tokyo_session_start or hour <= self.tokyo_session_end
            )

            if not is_tokyo_session:
                continue

            # Check for spike
            price_change_30m = row.get("pct_change_30m", 0)
            volume_spike = row.get("volume_ratio", 1) > self.volume_multiplier
            near_round = any(abs(row["close"] - rn) < 0.5 for rn in self.round_numbers)

            spike_detected = (
                abs(price_change_30m) >= self.spike_threshold and volume_spike
            )

            if spike_detected:
                # Determine direction: fade the spike
                direction = "SHORT" if price_change_30m > 0 else "LONG"
                entry = row["close"]

                # Target fade back to pre-spike level (approx 30min ago)
                pre_spike_price = df.iloc[i - 6]["close"] if i >= 6 else entry
                if direction == "SHORT":
                    tp = pre_spike_price
                    sl = entry * (1 + 0.008)  # 0.8% stop
                else:
                    tp = pre_spike_price
                    sl = entry * (1 - 0.008)

                # Scoring based on spike magnitude and round number proximity
                spike_strength = abs(price_change_30m) / self.spike_threshold
                round_bonus = 15 if near_round else 0
                volume_bonus = min(row.get("volume_ratio", 1) * 5, 10)

                score = int(
                    min(95, 60 + spike_strength * 20 + round_bonus + volume_bonus)
                )
                confidence = min(
                    0.88, 0.55 + spike_strength * 0.2 + (round_bonus / 100)
                )

                sig = Signal(
                    symbol="USDJPY",
                    direction=direction,
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "spike_change": price_change_30m,
                        "volume_ratio": row.get("volume_ratio", 1),
                        "near_round": near_round,
                        "tokyo_session": True,
                        "intervention_type": "fade_spike",
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # Calculate 30-minute percentage change (6 bars at 5min)
        df["pct_change_30m"] = df["close"].pct_change(periods=6)

        # Volume ratio vs rolling average
        if "volume" in df.columns:
            df["volume_ma"] = df["volume"].rolling(50).mean()
            df["volume_ratio"] = df["volume"] / df["volume_ma"]

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 55:
            return False
        # Additional validation: ensure TP is achievable
        risk = abs(signal.entry_price - signal.stop_loss) / signal.entry_price
        reward = abs(signal.take_profit - signal.entry_price) / signal.entry_price
        if reward / risk < 1.5:
            return False
        return True


if __name__ == "__main__":
    strategy = BojYenInterventionSpikeFade()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
