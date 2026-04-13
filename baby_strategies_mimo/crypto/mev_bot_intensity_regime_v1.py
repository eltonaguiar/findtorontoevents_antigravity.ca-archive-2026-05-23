"""
Strategy Name: mev_bot_intensity_regime_v1
Category: Crypto / OnChain
Asset Class: CRYPTO
Unique Value: First strategy using MEV bot extractable value intensity as market health/regime indicator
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
    source: str = "mev_bot_intensity_regime_v1"
    metadata: Dict[str, Any] = None


class MEVBotIntensityRegime:
    """
    Measures MEV (Maximal Extractable Value) bot activity intensity as a proxy for
    market health and liquidity conditions.

    High MEV extraction correlates with:
    - High volatility and spread opportunities (good for trend strategies)
    - Low latency arb opportunities (efficient markets)
    - Potential toxic flow environments

    Low MEV can indicate:
    - Dead market / low opportunity set
    - Or suppressed volatility before breakout

    Entry Logic:
    - LONG when MEV intensity drops sharply after sustained high period (volatility compression → expansion)
    - SHORT when MEV intensity spikes >3 sigma with declining volume (toxic flow / sandwich attack cluster)
    - Use MEV type breakdown: arbitrage vs sandwich vs liquidation to classify regime

    Backtest Parameters:
    - Timeframe: 1h
    - TP: 2.5%
    - SL: 1.8%
    - Max Hold: 24 bars
    - Expected WR: 61% (estimated)
    - Expected PF: 1.7 (estimated)
    """

    def __init__(self):
        self.name = "mev_bot_intensity_regime_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1h"
        self.mev_spike_sigma = 2.5
        self.mev_crash_ratio = 0.35
        self.high_mev_period = 24

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required = {
            "mev_total_usd",
            "mev_arb_usd",
            "mev_sandwich_usd",
            "mev_liquidation_usd",
            "block_count",
        }
        if not required.issubset(set(data.columns)) or len(data) < 168:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.high_mev_period + 5, len(df)):
            row = df.iloc[i]
            mev_per_block = row["mev_total_usd"] / max(row["block_count"], 1)
            mev_zscore = row.get("mev_zscore", 0)
            sandwich_ratio = row.get("sandwich_ratio", 0)
            recent_avg_mev = (
                df["mev_per_block"].iloc[i - self.high_mev_period : i].mean()
            )

            is_mev_spike = mev_zscore > self.mev_spike_sigma
            is_mev_crash = (
                (mev_per_block / recent_avg_mev) < self.mev_crash_ratio
                if recent_avg_mev > 0
                else False
            )
            was_sustained_high = (
                df["mev_zscore"].iloc[i - self.high_mev_period : i].mean() > 1.0
            )

            if is_mev_crash and was_sustained_high:
                entry = row["close"]
                tp = entry * (1 + 0.025)
                sl = entry * (1 - 0.018)
                crash_severity = 1 - (mev_per_block / recent_avg_mev)
                score = min(88, int(55 + crash_severity * 35))
                confidence = min(0.80, 0.45 + crash_severity * 0.35)

                sig = Signal(
                    symbol=row.get("symbol", "ETH"),
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "mev_compression_breakout",
                        "mev_per_block": mev_per_block,
                        "crash_ratio": mev_per_block / max(recent_avg_mev, 1),
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif is_mev_spike and sandwich_ratio > 0.4:
                vol_declining = (
                    row.get("volume", 0) < df["volume"].iloc[max(0, i - 6) : i].mean()
                    if "volume" in df.columns
                    else False
                )

                if vol_declining:
                    entry = row["close"]
                    tp = entry * (1 - 0.022)
                    sl = entry * (1 + 0.018)
                    score = min(85, int(53 + mev_zscore * 8 + sandwich_ratio * 15))
                    confidence = min(0.77, 0.42 + mev_zscore * 0.12)

                    sig = Signal(
                        symbol=row.get("symbol", "ETH"),
                        direction="SHORT",
                        entry_price=entry,
                        take_profit=tp,
                        stop_loss=sl,
                        score=score,
                        confidence=confidence,
                        metadata={
                            "regime": "toxic_mev_spike",
                            "mev_zscore": mev_zscore,
                            "sandwich_ratio": sandwich_ratio,
                        },
                    )
                    if self.validate_signal(sig):
                        signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        df["mev_per_block"] = df["mev_total_usd"] / df["block_count"].replace(0, 1)
        df["mev_ma"] = df["mev_per_block"].rolling(window=168).mean()
        df["mev_std"] = df["mev_per_block"].rolling(window=168).std()
        df["mev_zscore"] = (df["mev_per_block"] - df["ma"].shift(1)) / df[
            "mev_std"
        ].shift(1).replace(0, np.nan)
        df["mev_zscore"] = df["mev_zscore"].fillna(0)
        df["sandwich_ratio"] = df["mev_sandwich_usd"] / df["mev_total_usd"].replace(
            0, np.nan
        )
        df["sandwich_ratio"] = df["sandwich_ratio"].fillna(0)
        df["liq_ratio"] = df["mev_liquidation_usd"] / df["mev_total_usd"].replace(
            0, np.nan
        )
        df["liq_ratio"] = df["liq_ratio"].fillna(0)
        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = MEVBotIntensityRegime()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
