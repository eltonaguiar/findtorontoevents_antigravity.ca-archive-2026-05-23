"""
Strategy Name: governance_token_vote_concentration_v1
Category: Crypto / OnChain
Asset Class: CRYPTO
Unique Value: Uses DAO governance voting power concentration as leading indicator of token price action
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
    source: str = "governance_token_vote_concentration_v1"
    metadata: Dict[str, Any] = None


class GovernanceTokenVoteConcentration:
    """
    Tracks whale voting power concentration on DAO proposals as a smart money signal.

    When large token holders concentrate votes in one direction on governance proposals,
    it often precedes their trading activity due to:
    - Information advantage from proposal analysis
    - Alignment of interests before executing larger positions
    - Governance outcomes affecting token utility/value

    Entry Logic:
    - LONG when whale vote concentration (>51% by top 10 wallets) aligns with YES votes
      AND proposal passes (whales positioned for positive outcome realization)
    - SHORT when high concentration opposes the majority (whales exiting ahead of negative outcome)
    - Signal strength scales with Herfindahl-Hirschman Index (HHI) of vote distribution

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 8%
    - SL: 5%
    - Max Hold: 21 bars (3 weeks around governance cycle)
    - Expected WR: 58% (estimated)
    - Expected PF: 1.9 (estimated)
    """

    def __init__(self):
        self.name = "governance_token_vote_concentration_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1d"
        self.whale_threshold_pct = 51.0
        self.hhi_concentration_threshold = 2500
        self.min_proposal_participation = 10_000_000

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required_cols = {
            "top10_vote_pct",
            "yes_vote_pct",
            "total_votes",
            "proposal_status",
            "hhi_index",
            "days_until_expiry",
        }
        if not required_cols.issubset(set(data.columns)) or len(data) < 20:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(10, len(df)):
            row = df.iloc[i]

            if row["total_votes"] < self.min_proposal_participation:
                continue

            whale_aligned_yes = (
                row["top10_vote_pct"] >= self.whale_threshold_pct
                and row["yes_vote_pct"] > 55.0
                and row["proposal_status"] == "passed"
                and row["hhi_index"] >= self.hhi_concentration_threshold
            )

            whale_opposes_majority = (
                row["top10_vote_pct"] >= self.whale_threshold_pct
                and row["yes_vote_pct"] < 45.0
                and row["hhi_index"] >= self.hhi_concentration_threshold
            )

            days_remaining = row.get("days_until_expiry", 7)

            if whale_aligned_yes and 0 <= days_remaining <= 3:
                entry = row["close"]
                tp = entry * (1 + 0.08)
                sl = entry * (1 - 0.05)
                hhi_boost = min(
                    (row["hhi_index"] - self.hhi_concentration_threshold) / 1000, 15
                )
                participation_boost = min(np.log10(max(row["total_votes"], 1)) * 3, 12)
                score = int(min(92, 52 + hhi_boost + participation_boost))
                confidence = min(0.82, 0.50 + row["top10_vote_pct"] / 300)

                sig = Signal(
                    symbol=row.get("symbol", "UNI"),
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "top10_vote_pct": row["top10_vote_pct"],
                        "hhi_index": row["hhi_index"],
                        "proposal_id": row.get("proposal_id", ""),
                        "total_votes": row["total_votes"],
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif whale_opposes_majority and days_remaining <= 2:
                entry = row["close"]
                tp = entry * (1 - 0.07)
                sl = entry * (1 + 0.05)
                score = int(min(85, 48 + hhi_boost))
                confidence = min(0.78, 0.48 + row["top10_vote_pct"] / 350)

                sig = Signal(
                    symbol=row.get("symbol", "UNI"),
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "signal_type": "whale_opposition",
                        "top10_vote_pct": row["top10_vote_pct"],
                        "hhi_index": row["hhi_index"],
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "hhi_index" not in df.columns and "top10_vote_pct" in df.columns:
            df["hhi_estimate"] = df["top10_vote_pct"] ** 2 * 100

        if "vote_momentum" not in df.columns and "total_votes" in df.columns:
            df["vote_momentum"] = df["total_votes"].pct_change(periods=7)

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = GovernanceTokenVoteConcentration()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
