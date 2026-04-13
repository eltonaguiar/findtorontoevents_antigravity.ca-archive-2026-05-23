"""
Strategy Name: miner_hashrate_profitability_v1
Category: Crypto / CrossAsset
Asset Class: CRYPTO
Unique Value: Uses hashprice/hashcost ratio to detect miner capitulation cycles unique to PoW assets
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
    source: str = "miner_hashrate_profitability_v1"
    metadata: Dict[str, Any] = None


class MinerHashrateProfitability:
    """
    Tracks Bitcoin miner profitability through hashprice (revenue per TH/s) vs
    hashcost (operational cost per TH/s) to identify capitulation and recovery phases.

    Key Metrics:
    - Hashprice: Daily BTC revenue per terahash (BTC_price * BTC_per_day / network_HH)
    - Hashcost: Estimated operational cost per terahash ($0.04-0.08 depending on energy)
    - Hashprice/Hashcost Ratio: Profitability multiple (<1 = miners losing money)
    - Hashrate Change: 7-day and 30-day hashrate trends (capitulation = hashrate dropping)

    Miner Lifecycle Phases:
    1. PROFITABLE (ratio > 1.5): Miners expanding, selling BTC to cover costs & reinvesting
    2. BREAK-EVEN (ratio 1.0-1.5): Margin compression, selective selling pressure
    3. UNPROFITABLE (ratio 0.7-1.0): Some miners shutting down, forced BTC selling
    4. CAPITULATION (ratio < 0.7): Mass shutdowns, panic selling, hashrate dropping sharply
    5. RECOVERY (ratio rising from <0.7 with hashrate stabilizing): Bottom signal!

    Entry Logic:
    - LONG BTC when hashprice/hcost ratio rises above 0.8 from below AND hashrate
      decline slows/stabilizes (capitulation ending, selling exhaustion)
    - AVOID/LIGHT SHORT when ratio drops below 1.2 from above (margin compression starting)
    - STRONG LONG when ratio < 0.6 then recovers +15% within 7 days (classic capitulation bounce)
    - CONFIRMATION: Hash ribbon compression (short-term MA crossing below long-term MA = historical buy signal)

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 12%
    - SL: 7%
    - Max Hold: 28 bars (miner cycle ~1 month)
    - Expected WR: 67% (estimated)
    - Expected PF: 2.1 (estimated)
    """

    def __init__(self):
        self.name = "miner_hashrate_profitability_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1d"
        self.capitulation_threshold = 0.70
        self.recovery_entry_threshold = 0.80
        self.hashcost_estimate = 0.055
        self.hashrate_lookback_short = 7
        self.hashrate_lookback_long = 60

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required = {
            "close",
            "hashprice_usd",
            "network_hashrate",
            "hashrate_7d_ma",
            "hashrate_30d_ma",
        }
        if not required.issubset(set(data.columns)) or len(data) < 90:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.hashrate_lookback_long + 5, len(df)):
            row = df.iloc[i]

            hashprice = row["hashprice_usd"]
            profitability_ratio = row.get("profitability_ratio", 0)
            prev_ratio = (
                df["profitability_ratio"].iloc[i - 7] if i >= 7 else profitability_ratio
            )
            hashrate = row["network_hashrate"]
            hashrate_change_7d = row.get("hashrate_change_7d_pct", 0)
            hashrate_change_30d = row.get("hashrate_change_30d_pct", 0)

            was_capitulating = (
                i >= 14
                and df["profitability_ratio"].iloc[i - 14 : i].min()
                < self.capitulation_threshold
            )

            is_recovering_from_capitulation = (
                was_capitulating
                and profitability_ratio > self.recovery_entry_threshold
                and profitability_ratio > prev_ratio
            )

            is_hashrate_stabilizing = (
                hashrate_change_7d > hashrate_change_30d and hashrate_change_30d < -0.05
            )

            is_deep_capitulation_recovery = (
                prev_ratio < 0.55
                and profitability_ratio > prev_ratio * 1.15
                and profitability_ratio < 0.95
            )

            if (
                is_recovering_from_capitulation or is_deep_capitulation_recovery
            ) and is_hashrate_stabilizing:
                entry = row["close"]
                tp = entry * (1 + 0.12)
                sl = entry * (1 - 0.07)

                cap_depth = min(
                    (
                        self.capitulation_threshold
                        - min(
                            df["profitability_ratio"].iloc[max(0, i - 14) : i].min(),
                            0.3,
                        )
                    )
                    * 100,
                    20,
                )
                recovery_strength = (profitability_ratio - max(prev_ratio, 0.4)) * 80
                stabilization_bonus = min(
                    abs(hashrate_change_7d - hashrate_change_30d) * 200, 12
                )
                deep_bonus = 8 if is_deep_capitulation_recovery else 0

                score = int(
                    min(
                        93,
                        54
                        + cap_depth
                        + recovery_strength
                        + stabilization_bonus
                        + deep_bonus,
                    )
                )
                confidence = min(0.87, 0.50 + recovery_strength / 100 + cap_depth / 50)

                sig = Signal(
                    symbol="BTC",
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "miner_capitulation_recovery",
                        "profitability_ratio": profitability_ratio,
                        "prev_ratio": prev_ratio,
                        "hashrate_change_7d": hashrate_change_7d,
                        "hashrate_change_30d": hashrate_change_30d,
                        "hashprice": hashprice,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "hashprice_usd" in df.columns:
            df["profitability_ratio"] = df["hashprice_usd"] / self.hashcost_estimate
            df["profitability_zscore"] = (
                (
                    df["profitability_ratio"]
                    - df["profitability_ratio"].rolling(180).mean().shift(1)
                )
                / df["profitability_ratio"]
                .rolling(180)
                .std()
                .shift(1)
                .replace(0, np.nan)
            ).fillna(0)
            df["profitability_change_7d"] = df["profitability_ratio"].diff(periods=7)

        if "network_hashrate" in df.columns:
            df["hashrate_change_7d_pct"] = df["network_hashrate"].pct_change(periods=7)
            df["hashrate_change_30d_pct"] = df["network_hashrate"].pct_change(
                periods=30
            )
            df["hash_acceleration"] = (
                df["hashrate_change_7d_pct"] - df["hashrate_change_30d_pct"]
            )

        if "hashrate_7d_ma" in df.columns and "hashrate_30d_ma" in df.columns:
            df["hash_spread"] = (df["hashrate_7d_ma"] - df["hashrate_30d_ma"]) / df[
                "hashrate_30d_ma"
            ].replace(0, np.nan)
            df["hash_spread"] = df["hash_spread"].fillna(0)

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = MinerHashrateProfitability()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
