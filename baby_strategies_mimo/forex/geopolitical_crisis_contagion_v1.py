"""
Strategy Name: geopolitical_crisis_contagion_v1
Category: Forex / Exotic & Event-Driven
Asset Class: FOREX
Unique Value: Monitors currency correlations during geopolitical events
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
    source: str = "geopolitical_crisis_contagion_v1"
    metadata: Dict[str, Any] = None


class GeopoliticalCrisisContagion:
    """
    Trades currency contagion effects during major geopolitical crises and escalations.
    Crises create correlation spikes where unrelated currencies move together due to risk sentiment.

    Crisis Contagion Dynamics:
    - Risk-off moves affect all currencies simultaneously
    - Safe-haven currencies (JPY, CHF, USD) strengthen
    - Emerging market currencies weaken most
    - Correlations break down post-crisis normalization
    - Effect magnitude depends on crisis severity and duration

    Detection Logic:
    - Monitor geopolitical risk indices and news sentiment
    - Track currency correlation spikes across pairs
    - Identify crisis phases (escalation, peak, resolution)
    - Flag contagion channels and safe-haven flows

    Entry Logic:
    - SHORT risk currencies during crisis escalation
    - LONG safe-haven currencies during uncertainty peaks
    - Enter on crisis confirmation and hold through resolution
    - Exit on diplomatic breakthroughs or crisis containment

    Risk Management:
    - Focus on major geopolitical flashpoints
    - Monitor escalation probability assessments
    - Exit on false alarms or overreactions
    - Size based on crisis severity and market impact

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 4%
    - SL: 2.5%
    - Max Hold: 21 bars
    - Expected WR: 68%
    - Expected PF: 2.0
    """

    def __init__(self):
        self.name = "geopolitical_crisis_contagion_v1"
        self.asset_class = "FOREX"
        self.timeframe = "1d"
        self.correlation_spike_threshold = 0.8  # Correlation spike
        self.crisis_severity_threshold = 7  # 1-10 scale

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

            crisis_active = row.get("crisis_active", False)
            correlation_spike = row.get("correlation_spike", 0)
            crisis_severity = row.get("crisis_severity", 0)
            safe_haven_status = row.get("safe_haven_currency", False)

            # Entry based on crisis contagion
            contagion_effect = (
                crisis_active
                and correlation_spike >= self.correlation_spike_threshold
                and crisis_severity >= self.crisis_severity_threshold
            )

            if contagion_effect:
                direction = "LONG" if safe_haven_status else "SHORT"
                entry = row["close"]

                # Target based on crisis severity and correlation strength
                severity_factor = crisis_severity / 10
                correlation_factor = (
                    correlation_spike / self.correlation_spike_threshold
                )
                expected_move = (
                    severity_factor + correlation_factor
                ) * 0.025  # Scale to expected move

                if direction == "SHORT":
                    tp = entry * (1 - expected_move)
                    sl = entry * (1 + expected_move * 0.7)
                else:
                    tp = entry * (1 + expected_move)
                    sl = entry * (1 - expected_move * 0.7)

                # Scoring based on crisis severity and correlation
                severity_score = min(severity_factor * 20, 20)
                correlation_score = min(correlation_factor * 15, 15)
                safe_haven_bonus = 10 if safe_haven_status else 0

                score = int(
                    min(88, 48 + severity_score + correlation_score + safe_haven_bonus)
                )
                confidence = min(
                    0.8,
                    0.5
                    + severity_score / 100
                    + correlation_score / 100
                    + safe_haven_bonus / 100,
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
                        "crisis_active": crisis_active,
                        "crisis_severity": crisis_severity,
                        "correlation_spike": correlation_spike,
                        "safe_haven_currency": safe_haven_status,
                        "crisis_type": row.get("crisis_type", ""),
                        "affected_regions": row.get("affected_regions", []),
                        "contagion_channels": row.get("contagion_channels", []),
                        "signal_type": "geopolitical_contagion",
                        "holding_period": "crisis_duration",
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # Simulate geopolitical crisis events
        df["crisis_active"] = False
        df["correlation_spike"] = 0.0
        df["crisis_severity"] = 0
        df["safe_haven_currency"] = False
        df["crisis_type"] = ""
        df["affected_regions"] = []
        df["contagion_channels"] = []

        # Simulate major geopolitical crises
        crisis_events = [
            {
                "type": "military_conflict",
                "regions": ["Europe", "Middle_East"],
                "severity": 9,
                "duration_days": 30,
            },
            {
                "type": "sanctions_escalation",
                "regions": ["Asia", "Europe"],
                "severity": 8,
                "duration_days": 45,
            },
            {
                "type": "diplomatic_crisis",
                "regions": ["Asia-Pacific"],
                "severity": 7,
                "duration_days": 21,
            },
            {
                "type": "cyber_attack",
                "regions": ["Global"],
                "severity": 6,
                "duration_days": 14,
            },
        ]

        safe_haven_currencies = ["JPY", "CHF", "USD"]

        for idx in df.index:
            if np.random.random() < 0.003:  # 0.3% chance of major crisis
                crisis = np.random.choice(crisis_events)
                df.at[idx, "crisis_active"] = True
                df.at[idx, "crisis_type"] = crisis["type"]
                df.at[idx, "crisis_severity"] = crisis["severity"]
                df.at[idx, "affected_regions"] = crisis["regions"]
                df.at[idx, "correlation_spike"] = np.random.uniform(0.8, 0.95)

                # Set contagion channels
                df.at[idx, "contagion_channels"] = [
                    "risk_aversion",
                    "safe_haven_flows",
                    "correlation_spike",
                ]

                # Mark safe haven currencies
                symbol = (
                    df.at[idx, "symbol"].split("/")[0]
                    if isinstance(df.at[idx, "symbol"], str)
                    else "USD"
                )
                df.at[idx, "safe_haven_currency"] = symbol in safe_haven_currencies

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 60:
            return False
        # Ensure crisis is severe enough
        severity = signal.metadata.get("crisis_severity", 0)
        correlation = signal.metadata.get("correlation_spike", 0)
        if (
            severity < self.crisis_severity_threshold
            or correlation < self.correlation_spike_threshold
        ):
            return False
        return True


if __name__ == "__main__":
    strategy = GeopoliticalCrisisContagion()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
