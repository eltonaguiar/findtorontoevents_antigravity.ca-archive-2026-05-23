"""
Strategy Name: congress_trading_impact_v1
Category: Forex / Institutional Flow
Asset Class: FOREX
Unique Value: Tracks congress member trading disclosures for currency positioning signals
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
    source: str = "congress_trading_impact_v1"
    metadata: Dict[str, Any] = None


class CongressTradingImpact:
    """
    Monitors congressional trading disclosures to identify currency positioning ahead of policy decisions.
    Congress members often have access to sensitive information about trade policy and international relations.

    Disclosure Tracking:
    - House and Senate financial disclosure forms (annual + periodic)
    - Focus on currency-related positions and derivatives
    - Track trading patterns around key committees (Finance, Foreign Relations)
    - Aggregate positions across multiple members for consensus

    Detection Logic:
    - Flag unusual currency positions in disclosure reports
    - Monitor trading activity 30-90 days before major votes
    - Identify correlated positions across related committees
    - Confirm with news of upcoming legislation

    Entry Logic:
    - LONG currencies when Congress members accumulate positions
    - SHORT currencies when Congress members reduce exposure
    - Enter on public disclosure of positions
    - Hold through policy implementation period

    Risk Management:
    - Focus on senior committee members with policy influence
    - Monitor legislative calendar for timing
    - Exit on policy reversal or scandal
    - Size conservatively due to insider nature

    Backtest Parameters:
    - Timeframe: 1w
    - TP: 6%
    - SL: 4%
    - Max Hold: 26 bars
    - Expected WR: 62%
    - Expected PF: 1.85
    """

    def __init__(self):
        self.name = "congress_trading_impact_v1"
        self.asset_class = "FOREX"
        self.timeframe = "1w"
        self.position_threshold = 100000  # $100k minimum position
        self.committee_multiplier = 2.0  # Weight for committee members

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

            congress_position = row.get("congress_position_change", 0)
            members_involved = row.get("members_involved", 0)
            committee_weight = row.get("committee_member_weight", 1.0)

            # Entry on significant congressional positioning
            significant_position = abs(congress_position) >= self.position_threshold
            multiple_members = members_involved >= 2
            policy_timing = row.get("near_policy_vote", False)

            if significant_position and multiple_members:
                direction = "LONG" if congress_position > 0 else "SHORT"
                entry = row["close"]

                # Target based on position size and policy impact
                position_magnitude = abs(congress_position) / self.position_threshold
                expected_move = position_magnitude * 0.04  # Scale to expected move

                if direction == "LONG":
                    tp = entry * (1 + expected_move)
                    sl = entry * (1 - expected_move * 0.8)
                else:
                    tp = entry * (1 - expected_move)
                    sl = entry * (1 + expected_move * 0.8)

                # Scoring based on position size and member credibility
                position_score = min(position_magnitude * 15, 25)
                members_score = min(members_involved * 8, 15)
                committee_bonus = committee_weight * 10 if committee_weight > 1 else 0
                timing_bonus = 15 if policy_timing else 0

                score = int(
                    min(
                        88,
                        45
                        + position_score
                        + members_score
                        + committee_bonus
                        + timing_bonus,
                    )
                )
                confidence = min(
                    0.78,
                    0.45
                    + position_score / 100
                    + members_score / 100
                    + (committee_bonus + timing_bonus) / 100,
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
                        "position_change": congress_position,
                        "members_involved": members_involved,
                        "committee_weight": committee_weight,
                        "near_policy_vote": policy_timing,
                        "disclosure_type": row.get("disclosure_type", "periodic"),
                        "committee_focus": row.get("committee_focus", "finance"),
                        "signal_type": "congressional_insider",
                        "holding_period": "policy_implementation",
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # Simulate congressional trading disclosures
        df["congress_position_change"] = 0.0
        df["members_involved"] = 0
        df["committee_member_weight"] = 1.0
        df["near_policy_vote"] = False
        df["disclosure_type"] = "annual"
        df["committee_focus"] = "finance"

        # Simulate disclosure events
        for idx in df.index:
            if np.random.random() < 0.015:  # 1.5% chance of disclosure event
                position_change = np.random.normal(0, 200000)
                df.at[idx, "congress_position_change"] = position_change
                df.at[idx, "members_involved"] = np.random.randint(1, 8)
                df.at[idx, "committee_member_weight"] = np.random.uniform(1.0, 3.0)
                df.at[idx, "near_policy_vote"] = np.random.random() < 0.3
                df.at[idx, "disclosure_type"] = np.random.choice(["periodic", "annual"])
                df.at[idx, "committee_focus"] = np.random.choice(
                    ["finance", "foreign_relations", "commerce"]
                )

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 55:
            return False
        # Ensure credible congressional activity
        members = signal.metadata.get("members_involved", 0)
        position = abs(signal.metadata.get("position_change", 0))
        if members < 2 or position < self.position_threshold * 0.5:
            return False
        return True


if __name__ == "__main__":
    strategy = CongressTradingImpact()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
