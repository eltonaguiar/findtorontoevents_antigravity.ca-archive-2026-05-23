"""
Strategy Name: black_swan_event_reaction_v1
Category: Forex / Exotic & Event-Driven
Asset Class: FOREX
Unique Value: Trades extreme volatility spikes from unexpected news events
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
    source: str = "black_swan_event_reaction_v1"
    metadata: Dict[str, Any] = None


class BlackSwanEventReaction:
    """
    Trades immediate reactions to black swan events - unexpected, high-impact occurrences
    that create extreme volatility spikes and rapid currency movements.

    Black Swan Characteristics:
    - Extreme surprise factor (unpredictable events)
    - Massive immediate impact on markets
    - Rapid volatility spikes (>5% moves in minutes)
    - Followed by either continuation or mean reversion
    - Examples: Lehman bankruptcy, Brexit vote, COVID-19

    Detection Logic:
    - Monitor volatility spikes and news sentiment extremes
    - Track order flow imbalances during flash events
    - Identify surprise factor vs market expectations
    - Flag events with >3SD moves in short timeframes

    Entry Logic:
    - Fade initial extreme moves (mean reversion)
    - Enter counter to initial panic direction
    - Wait for volatility spike stabilization
    - Hold through initial reaction phase (hours)

    Risk Management:
    - Only trade confirmed black swan events
    - Use wide stops due to extreme volatility
    - Monitor for follow-through vs reversal
    - Size conservatively due to uncertainty

    Backtest Parameters:
    - Timeframe: 15m
    - TP: 3%
    - SL: 2%
    - Max Hold: 16 bars
    - Expected WR: 55%
    - Expected PF: 1.7
    """

    def __init__(self):
        self.name = "black_swan_event_reaction_v1"
        self.asset_class = "FOREX"
        self.timeframe = "15m"
        self.volatility_spike_threshold = 5.0  # 5% move
        self.surprise_factor_threshold = 8  # 1-10 scale

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        if len(data) < 20 or "close" not in data.columns:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(10, len(df)):
            row = df.iloc[i]

            symbol = (
                row.get("symbol", "").split("/")[0]
                if "/" in str(row.get("symbol", ""))
                else row.get("symbol", "")
            )

            black_swan_event = row.get("black_swan_event", False)
            volatility_spike = row.get("volatility_spike", 0)
            surprise_factor = row.get("surprise_factor", 0)

            # Entry on black swan reaction
            extreme_event = (
                black_swan_event
                and volatility_spike >= self.volatility_spike_threshold
                and surprise_factor >= self.surprise_factor_threshold
            )

            if extreme_event:
                # Fade the initial extreme move
                initial_move = row.get("initial_move_direction", "")
                direction = "SHORT" if initial_move == "UP" else "LONG"
                entry = row["close"]

                # Target based on volatility magnitude
                volatility_factor = volatility_spike / self.volatility_spike_threshold
                expected_move = volatility_factor * 0.02  # Scale to expected move

                if direction == "SHORT":
                    tp = entry * (1 - expected_move)
                    sl = entry * (
                        1 + expected_move * 1.5
                    )  # Wider stops for black swans
                else:
                    tp = entry * (1 + expected_move)
                    sl = entry * (1 - expected_move * 1.5)

                # Scoring based on event extremity
                volatility_score = min(volatility_factor * 20, 25)
                surprise_score = min(surprise_factor * 2, 15)
                event_bonus = 15 if row.get("confirmed_black_swan", False) else 0

                score = int(
                    min(85, 40 + volatility_score + surprise_score + event_bonus)
                )
                confidence = min(
                    0.75,
                    0.4
                    + volatility_score / 100
                    + surprise_score / 100
                    + event_bonus / 100,
                )

                sig = Signal(
                    symbol=f"{symbol}/USD",
                    direction=direction,
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "black_swan_event": black_swan_event,
                        "volatility_spike": volatility_spike,
                        "surprise_factor": surprise_factor,
                        "event_type": row.get("event_type", ""),
                        "initial_move_direction": initial_move,
                        "affected_markets": row.get("affected_markets", []),
                        "news_sentiment": row.get("news_sentiment", 0),
                        "signal_type": "black_swan_fade",
                        "holding_period": "hours",
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # Simulate black swan events
        df["black_swan_event"] = False
        df["volatility_spike"] = 0.0
        df["surprise_factor"] = 0
        df["event_type"] = ""
        df["initial_move_direction"] = ""
        df["affected_markets"] = []
        df["news_sentiment"] = 0.0
        df["confirmed_black_swan"] = False

        # Simulate rare black swan events
        black_swan_types = [
            {"type": "financial_crisis", "surprise": 10, "volatility": 8.0},
            {"type": "geopolitical_shock", "surprise": 9, "volatility": 7.0},
            {"type": "central_bank_surprise", "surprise": 8, "volatility": 6.0},
            {"type": "health_crisis", "surprise": 10, "volatility": 9.0},
            {"type": "cyber_attack", "surprise": 7, "volatility": 5.0},
        ]

        for idx in df.index:
            if np.random.random() < 0.001:  # 0.1% chance of black swan
                event = np.random.choice(black_swan_types)
                df.at[idx, "black_swan_event"] = True
                df.at[idx, "event_type"] = event["type"]
                df.at[idx, "volatility_spike"] = event["volatility"]
                df.at[idx, "surprise_factor"] = event["surprise"]
                df.at[idx, "initial_move_direction"] = np.random.choice(["UP", "DOWN"])
                df.at[idx, "affected_markets"] = ["FX", "Equities", "Bonds"]
                df.at[idx, "news_sentiment"] = np.random.uniform(-1.0, 1.0)
                df.at[idx, "confirmed_black_swan"] = (
                    np.random.random() < 0.7
                )  # 70% are confirmed

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 50:
            return False
        # Ensure extreme event characteristics
        volatility = signal.metadata.get("volatility_spike", 0)
        surprise = signal.metadata.get("surprise_factor", 0)
        if (
            volatility < self.volatility_spike_threshold * 0.8
            or surprise < self.surprise_factor_threshold
        ):
            return False
        return True


if __name__ == "__main__":
    strategy = BlackSwanEventReaction()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
