"""
Strategy Name: defi_liquidation_queue_depth_v1
Category: Crypto / OnChain
Asset Class: CRYPTO
Unique Value: Aggregates liquidation queue depths across Aave/Compound/Morpho to detect cascading risk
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
    source: str = "defi_liquidation_queue_depth_v1"
    metadata: Dict[str, Any] = None


class DeFiLiquidationQueueDepth:
    """
    Tracks aggregate liquidation queue lengths across major DeFi lending protocols.

    When liquidation queues build up across Aave v3, Compound V3, and Morpho simultaneously,
    it signals systemic leverage stress that precedes sharp moves.

    Entry Logic:
    - SHORT when cross-protocol queue depth exceeds 3-sigma threshold (cascading liq incoming)
    - LONG after queue depth normalizes below 1-sigma post-cascade (oversold bounce)
    - Score increases with protocol count showing elevated queues (more protocols = higher conviction)

    The key insight is that single-protocol queue spikes are noise, but cross-protocol
    synchronization indicates market-wide margin compression.

    Backtest Parameters:
    - Timeframe: 4h
    - TP: 3.5%
    - SL: 2.0%
    - Max Hold: 36 bars
    - Expected WR: 65% (estimated)
    - Expected PF: 1.8 (estimated)
    """

    def __init__(self):
        self.name = "defi_liquidation_queue_depth_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "4h"
        self.queue_spike_threshold = 2.5
        self.protocol_min_count = 2
        self.normalization_threshold = 0.5

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required_cols = {"aave_liq_depth", "compound_liq_depth", "morpho_liq_depth"}
        if not required_cols.issubset(set(data.columns)) or len(data) < 72:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(30, len(df)):
            row = df.iloc[i]

            protocols_elevated = sum(
                [
                    row.get("aave_zscore", 0) > self.queue_spike_threshold,
                    row.get("compound_zscore", 0) > self.queue_spike_threshold,
                    row.get("morpho_zscore", 0) > self.queue_spike_threshold,
                ]
            )

            total_queue_depth = (
                row.get("aave_liq_depth", 0)
                + row.get("compound_liq_depth", 0)
                + row.get("morpho_liq_depth", 0)
            )

            prev_total = (
                (
                    df["aave_liq_depth"].iloc[i - 1]
                    + df["compound_liq_depth"].iloc[i - 1]
                    + df["morpho_liq_depth"].iloc[i - 1]
                )
                if i > 0
                else 0
            )

            queue_acceleration = (total_queue_depth - prev_total) / max(prev_total, 1)

            if (
                protocols_elevated >= self.protocol_min_count
                and queue_acceleration > 0.1
            ):
                entry = row["close"]
                tp = entry * (1 - 0.035)
                sl = entry * (1 + 0.020)
                base_score = (
                    50 + protocols_elevated * 12 + min(queue_acceleration * 200, 28)
                )
                confidence = min(0.88, 0.45 + protocols_elevated * 0.14)

                sig = Signal(
                    symbol=row.get("symbol", "ETH"),
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=min(98, int(base_score)),
                    confidence=confidence,
                    metadata={
                        "protocols_elevated": protocols_elevated,
                        "total_queue_depth": total_queue_depth,
                        "queue_acceleration": queue_acceleration,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            all_normalizing = all(
                [
                    abs(row.get("aave_zscore", 0)) < self.normalization_threshold,
                    abs(row.get("compound_zscore", 0)) < self.normalization_threshold,
                    abs(row.get("morpho_zscore", 0)) < self.normalization_threshold,
                ]
            )

            prev_all_high = (
                all(
                    [
                        abs(df["aave_zscore"].iloc[i - 5]) > 2.0 if i >= 5 else False,
                        abs(df["compound_zscore"].iloc[i - 5]) > 2.0
                        if i >= 5
                        else False,
                    ]
                )
                if i >= 5
                else False
            )

            if all_normalizing and prev_all_high:
                entry = row["close"]
                tp = entry * (1 + 0.03)
                sl = entry * (1 - 0.018)
                sig = Signal(
                    symbol=row.get("symbol", "ETH"),
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=62,
                    confidence=0.65,
                    metadata={"signal_type": "post_cascade_bounce"},
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        lookback = 168

        for col in ["aave_liq_depth", "compound_liq_depth", "morpho_liq_depth"]:
            if col in df.columns:
                ma_col = f"{col}_ma"
                std_col = f"{col}_std"
                zscore_col = col.replace("_liq_depth", "_zscore")
                df[ma_col] = df[col].rolling(window=lookback).mean()
                df[std_col] = df[col].rolling(window=lookback).std()
                df[zscore_col] = (df[col] - df[ma_col].shift(1)) / df[std_col].shift(
                    1
                ).replace(0, np.nan)
                df[zscore_col] = df[zscore_col].fillna(0)

        df["aggregate_queue"] = df[
            ["aave_liq_depth", "compound_liq_depth", "morpho_liq_depth"]
        ].sum(axis=1)
        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = DeFiLiquidationQueueDepth()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
