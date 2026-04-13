"""
Strategy Name: trade_size_distribution_shift_v1
Category: Crypto / Microstructure
Asset Class: CRYPTO
Unique Value: Detects shifts from retail to institutional trade size distributions as smart money proxy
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
    source: str = "trade_size_distribution_shift_v1"
    metadata: Dict[str, Any] = None


class TradeSizeDistributionShift:
    """
    Monitors the distribution of trade sizes to detect when market participation
    shifts between retail and institutional size brackets.

    Trade Size Buckets:
    - Retail: <$1K per trade (noise, sentiment-driven)
    - Mid-tier: $1K-$50K (experienced traders, some alpha)
    - Whale: $50K-$500K (smart money, informed traders)
    - Institutional: $500K+ (algorithmic, market makers, funds)

    The key insight: When whale/institutional share of total volume increases
    significantly while price hasn't moved much yet, it often precedes a directional move
    because these participants have information or conviction advantages.

    Distribution Shift Signals:
    - WHALE ACCUMULATION: Whale % rising from <15% to >30% over 5 days → LONG signal
    - INSTITUTIONAL ENTRY: Insti % jumping >10% in single day → STRONG LONG signal
    - RETAIL FOMO: Retail % spiking >70% while price near highs → contrarian SHORT
    - DISTRIBUTION MODE: Whale % declining from high levels while price flat → SHORT

    Backtest Parameters:
    - Timeframe: 1h
    - TP: 4%
    - SL: 2.5%
    - Max Hold: 36 bars
    - Expected WR: 61% (estimated)
    - Expected PF: 1.78 (estimated)
    """

    def __init__(self):
        self.name = "trade_size_distribution_shift_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1h"
        self.whale_rise_threshold = 0.15
        self.whale_target_level = 0.30
        self.insti_jump_threshold = 0.10
        self.retail_fomo_threshold = 0.70
        self.distribution_lookback = 120  # 5 days of hourly data

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required = {
            "close",
            "volume",
            "retail_volume_pct",
            "mid_tier_volume_pct",
            "whale_volume_pct",
            "insti_volume_pct",
        }
        if (
            not required.issubset(set(data.columns))
            or len(data) < self.distribution_lookback + 10
        ):
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.distribution_lookback, len(df)):
            row = df.iloc[i]

            retail_pct = row["retail_volume_pct"]
            whale_pct = row["whale_volume_pct"]
            insti_pct = row["insti_volume_pct"]

            whale_pct_prev = df["whale_volume_pct"].iloc[i - self.distribution_lookback]
            insti_pct_prev = df["insti_volume_pct"].iloc[i - self.distribution_lookback]
            insti_pct_1d_ago = (
                df["insti_volume_pct"].iloc[max(0, i - 24)]
                if i >= 24
                else insti_pct_prev
            )

            whale_rising = (whale_pct - whale_pct_prev) > self.whale_rise_threshold
            whale_above_target = whale_pct >= self.whale_target_level
            insti_jump = (insti_pct - insti_pct_1d_ago) > self.insti_jump_threshold
            retail_fomo = retail_pct > self.retail_fomo_threshold
            price_near_highs = row.get("price_vs_high_5d", 0.5) > 0.95
            whale_declining_from_high = (
                whale_pct_prev > 0.35 and whale_pct < whale_pct_prev * 0.85
            )

            if (whale_rising or insti_jump) and whale_above_target:
                entry = row["close"]
                tp = entry * (1 + 0.04)
                sl = entry * (1 - 0.025)

                whale_shift = max(0, whale_pct - whale_pct_prev)
                insti_shift = max(0, insti_pct - insti_pct_1d_ago)
                shift_score = whale_shift * 200 + insti_shift * 350
                base = int(min(89, 53 + shift_score))
                confidence = min(0.81, 0.48 + shift_score / 150)

                sig = Signal(
                    symbol=row.get("symbol", "ETH"),
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=base,
                    confidence=confidence,
                    metadata={
                        "signal_type": "smart_money_entry",
                        "whale_pct_now": whale_pct,
                        "whale_pct_before": whale_pct_prev,
                        "insti_jump": insti_shift,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif retail_fomo and price_near_highs:
                entry = row["close"]
                tp = entry * (1 - 0.035)
                sl = entry * (1 + 0.025)

                fomo_intensity = (retail_pct - self.retail_fomo_threshold) * 100
                score = int(min(80, 50 + fomo_intensity * 0.8))
                confidence = min(0.74, 0.42 + fomo_intensity / 150)

                sig = Signal(
                    symbol=row.get("symbol", "ETH"),
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "signal_type": "retail_fomo_top",
                        "retail_pct": retail_pct,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif (
                whale_declining_from_high
                and abs(row.get("price_pct_change_5d", 0)) < 0.03
            ):
                entry = row["close"]
                tp = entry * (1 - 0.03)
                sl = entry * (1 + 0.022)

                decline_severity = (whale_pct_prev - whale_pct) / whale_pct_prev
                score = int(min(76, 48 + decline_severity * 60))
                confidence = min(0.71, 0.43 + decline_severity * 0.28)

                sig = Signal(
                    symbol=row.get("symbol", "ETH"),
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "signal_type": "whale_distribution",
                        "whale_decline_pct": decline_severity * 100,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "high" in df.columns:
            df["high_5d"] = df["high"].rolling(window=self.distribution_lookback).max()
            df["price_vs_high_5d"] = df["close"] / df["high_5d"].replace(0, np.nan)
            df["price_vs_high_5d"] = df["price_vs_high_5d"].fillna(0.5)

        if "close" in df.columns:
            df["price_pct_change_5d"] = df["close"].pct_change(
                periods=self.distribution_lookback
            )

        for col in ["whale_volume_pct", "insti_volume_pct"]:
            if col in df.columns:
                df[f"{col}_zscore"] = (
                    (df[col] - df[col].rolling(168).mean().shift(1))
                    / df[col].rolling(168).std().shift(1).replace(0, np.nan)
                ).fillna(0)

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = TradeSizeDistributionShift()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
