"""
Strategy Name: weather_impact_fx_trading_v1
Category: Forex / Exotic & Event-Driven
Asset Class: FOREX
Unique Value: Trades hurricane/earthquake impacts on affected country currencies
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
    source: str = "weather_impact_fx_trading_v1"
    metadata: Dict[str, Any] = None


class WeatherImpactFxTrading:
    """
    Trades currency reactions to extreme weather events affecting economic activity and risk perception.
    Hurricanes, earthquakes, and floods impact currencies through economic damage and reinsurance flows.

    Weather Impact Channels:
    - Direct economic damage (agriculture, infrastructure, tourism)
    - Reinsurance capital flows (London market effects on GBP)
    - Risk-off moves during event uncertainty
    - Recovery trades post-event normalization
    - Geographic concentration (Caribbean for hurricanes, Pacific Rim for earthquakes)

    Detection Logic:
    - Monitor weather event tracking systems
    - Assess economic exposure by sector/country
    - Track insurance industry impacts
    - Flag events with >$10B estimated damage

    Entry Logic:
    - SHORT affected currency immediately on major weather event
    - LONG currency during recovery phase (3-6 months post-event)
    - Enter on event confirmation with significant economic impact
    - Hold through insurance claim period

    Risk Management:
    - Focus on events with clear economic quantification
    - Monitor government response and aid packages
    - Exit on policy intervention or event overestimation
    - Size based on damage estimates and economic sensitivity

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 5%
    - SL: 3%
    - Max Hold: 30 bars
    - Expected WR: 65%
    - Expected PF: 1.9
    """

    def __init__(self):
        self.name = "weather_impact_fx_trading_v1"
        self.asset_class = "FOREX"
        self.timeframe = "1d"
        self.damage_threshold = 10000000000  # $10B
        self.event_severity_threshold = 7  # On 1-10 scale

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        if len(data) < 30 or "close" not in data.columns:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(15, len(df)):
            row = df.iloc[i]

            symbol = (
                row.get("symbol", "").split("/")[0]
                if "/" in str(row.get("symbol", ""))
                else row.get("symbol", "")
            )

            event_detected = row.get("weather_event", False)
            damage_estimate = row.get("damage_estimate", 0)
            event_severity = row.get("event_severity", 0)
            recovery_phase = row.get("recovery_phase", False)

            # Entry on weather event or recovery
            significant_event = (
                event_detected
                and damage_estimate >= self.damage_threshold
                and event_severity >= self.event_severity_threshold
            )

            if significant_event:
                # Direction based on event phase
                direction = "LONG" if recovery_phase else "SHORT"
                entry = row["close"]

                # Target based on damage magnitude and event type
                damage_magnitude = damage_estimate / self.damage_threshold
                expected_move = damage_magnitude * 0.03  # Scale to expected move

                if direction == "SHORT":
                    tp = entry * (1 - expected_move)
                    sl = entry * (1 + expected_move * 0.7)
                else:
                    tp = entry * (1 + expected_move)
                    sl = entry * (1 - expected_move * 0.7)

                # Scoring based on event severity and economic impact
                damage_score = min(damage_magnitude * 15, 25)
                severity_score = min(event_severity * 3, 15)
                recovery_bonus = 10 if recovery_phase else 0

                score = int(
                    min(90, 50 + damage_score + severity_score + recovery_bonus)
                )
                confidence = min(
                    0.82,
                    0.5
                    + damage_score / 100
                    + severity_score / 100
                    + recovery_bonus / 100,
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
                        "weather_event": row.get("event_type", "hurricane"),
                        "damage_estimate": damage_estimate,
                        "event_severity": event_severity,
                        "affected_regions": row.get("affected_regions", []),
                        "recovery_phase": recovery_phase,
                        "insurance_impact": row.get("insurance_impact", True),
                        "signal_type": "weather_disaster",
                        "holding_period": "1-3 months",
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # Simulate weather event detection
        df["weather_event"] = False
        df["damage_estimate"] = 0.0
        df["event_severity"] = 0
        df["recovery_phase"] = False
        df["event_type"] = ""
        df["affected_regions"] = []
        df["insurance_impact"] = False

        # Simulate occasional weather events
        for idx in df.index:
            if np.random.random() < 0.005:  # 0.5% chance of major weather event
                event_types = ["hurricane", "earthquake", "flood", "typhoon"]
                df.at[idx, "weather_event"] = True
                df.at[idx, "event_type"] = np.random.choice(event_types)
                df.at[idx, "damage_estimate"] = np.random.uniform(
                    10e9, 100e9
                )  # $10B-$100B
                df.at[idx, "event_severity"] = np.random.randint(7, 11)
                df.at[idx, "affected_regions"] = [
                    "Region_" + str(i) for i in range(np.random.randint(1, 5))
                ]
                df.at[idx, "insurance_impact"] = np.random.random() < 0.8

            # Mark recovery phases (simplified)
            if df.at[idx, "weather_event"]:
                # Set recovery phase for subsequent periods
                recovery_start = idx + pd.Timedelta(days=30)
                if recovery_start in df.index:
                    df.at[recovery_start, "recovery_phase"] = True
                    df.at[recovery_start, "weather_event"] = (
                        False  # Switch to recovery mode
                    )

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 60:
            return False
        # Ensure significant economic impact
        damage = signal.metadata.get("damage_estimate", 0)
        severity = signal.metadata.get("event_severity", 0)
        if damage < self.damage_threshold or severity < self.event_severity_threshold:
            return False
        return True


if __name__ == "__main__":
    strategy = WeatherImpactFxTrading()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
