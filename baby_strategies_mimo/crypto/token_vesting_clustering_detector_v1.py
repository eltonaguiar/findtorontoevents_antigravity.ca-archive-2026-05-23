"""
Strategy Name: token_vesting_clustering_detector_v1
Category: Crypto / OnChain
Asset Class: CRYPTO
Unique Value: Detects temporal clustering of $500M+ token unlock events to predict supply shock windows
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
    source: str = "token_vesting_clustering_detector_v1"
    metadata: Dict[str, Any] = None


class TokenVestingClusteringDetector:
    """
    Aggregates upcoming token unlock/vesting events and detects when multiple
    large unlocks ($500M+) cluster within a narrow time window (7-14 days).

    Clustering of vesting events creates predictable supply overhangs because:
    - Early investors / team members have lockup expirations on known schedules
    - Multiple projects from same vintage (2021 ICOs, 2022 IDOs) unlock together
    - Markets often underprice clustered supply vs individual unlocks

    Entry Logic:
    - SHORT target token when it has $100M+ unlock within 7 days AND sector clustering score > 3
      (multiple related tokens unlocking simultaneously = sector-wide sell pressure)
    - PRE-UNLOCK SHORT: Enter 3-5 days before actual unlock date (front-run the selling)
    - POST-UNLOCK LONG: If price holds above support after unlock day (absorption complete)
    - Cluster score = sum of (unlock_value / 500M) for all unlocks in the window

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 6%
    - SL: 4%
    - Max Hold: 14 bars (pre-unlock), 7 bars (post-unlock)
    - Expected WR: 62% (estimated)
    - Expected PF: 1.85 (estimated)
    """

    def __init__(self):
        self.name = "token_vesting_clustering_detector_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1d"
        self.unlock_threshold_usd = 100_000_000
        self.cluster_window_days = 14
        self.min_cluster_score = 3.0
        self.pre_unlock_entry_days = 5
        self.sector_mapping = {
            "L1": ["ETH", "SOL", "AVAX", "NEAR", "FTM"],
            "DeFi": ["UNI", "AAVE", "CRV", "COMP", "MKR"],
            "Infrastructure": ["LINK", "GRT", "BAND", "API3"],
            "Gaming": ["IMX", "GMT", "AXS", "SAND", "MANA"],
        }

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required = {
            "symbol",
            "upcoming_unlock_usd",
            "days_to_unlock",
            "sector_cluster_score",
            "unlock_type",
            "circulating_supply",
        }
        if not required.issubset(set(data.columns)) or len(data) < 60:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(30, len(df)):
            row = df.iloc[i]

            unlock_value = row["upcoming_unlock_usd"]
            days_to_unlock = row["days_to_unlock"]
            cluster_score = row["sector_cluster_score"]
            unlock_type = row["unlock_type"]
            circulating = row["circulating_supply"]

            unlock_pct_of_circulating = (
                (unlock_value / circulating) if circulating > 0 else 0
            )

            is_large_unlock = unlock_value >= self.unlock_threshold_usd
            is_pre_unlock_window = 0 <= days_to_unlock <= self.pre_unlock_entry_days
            is_clustered = cluster_score >= self.min_cluster_score

            is_team_or_investor = unlock_type in ("team", "investor", "ecosystem")

            if (
                is_large_unlock
                and is_pre_unlock_window
                and is_clustered
                and is_team_or_investor
            ):
                entry = row["close"]
                tp = entry * (1 - 0.06)
                sl = entry * (1 + 0.04)

                urgency_factor = (
                    max(0, (self.pre_unlock_entry_days - days_to_unlock))
                    / self.pre_unlock_entry_days
                )
                size_factor = min(np.log10(max(unlock_value, 1)) - 7, 3) * 5
                cluster_boost = min(cluster_score * 5, 25)
                type_penalty = 5 if unlock_type == "team" else 0

                score = int(
                    min(
                        92,
                        52
                        + urgency_factor * 15
                        + size_factor
                        + cluster_boost
                        - type_penalty,
                    )
                )
                confidence = min(
                    0.85, 0.48 + urgency_factor * 0.18 + cluster_score * 0.06
                )

                sig = Signal(
                    symbol=row["symbol"],
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "signal_type": "pre_unlock_clustering_short",
                        "unlock_usd": unlock_value,
                        "days_to_unlock": days_to_unlock,
                        "cluster_score": cluster_score,
                        "unlock_pct_circulating": unlock_pct_of_circulating,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            is_post_unlock = -3 <= days_to_unlock <= 0
            prev_was_short_setup = (
                i > 5
                and df["days_to_unlock"].iloc[i - 5] > 0
                and df["upcoming_unlock_usd"].iloc[i - 5] >= self.unlock_threshold_usd
            )

            if is_post_unlock and prev_was_short_setup:
                drawdown_from_prev_high = (
                    row["close"] - df["high"].iloc[max(0, i - 5) : i].max()
                ) / df["high"].iloc[max(0, i - 5) : i].max()

                if drawdown_from_prev_high > -0.03:
                    entry = row["close"]
                    tp = entry * (1 + 0.05)
                    sl = entry * (1 - 0.035)
                    absorption_strength = (drawdown_from_prev_high + 0.03) * 1000

                    sig = Signal(
                        symbol=row["symbol"],
                        direction="LONG",
                        entry_price=entry,
                        take_profit=tp,
                        stop_loss=sl,
                        score=int(min(80, 55 + absorption_strength)),
                        confidence=min(0.72, 0.42 + absorption_strength / 200),
                        metadata={"signal_type": "post_unlock_absorption_long"},
                    )
                    if self.validate_signal(sig):
                        signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if (
            "unlock_density_14d" not in df.columns
            and "upcoming_unlock_usd" in df.columns
        ):
            df["unlock_density_14d"] = (
                df["upcoming_unlock_usd"].rolling(window=self.cluster_window_days).sum()
            )

        if "unlock_velocity" not in df.columns and "upcoming_unlock_usd" in df.columns:
            df["unlock_velocity"] = df["upcoming_unlock_usd"].diff().rolling(3).mean()

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = TokenVestingClusteringDetector()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
