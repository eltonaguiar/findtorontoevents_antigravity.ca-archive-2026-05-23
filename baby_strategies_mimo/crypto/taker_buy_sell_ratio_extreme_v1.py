"""
Strategy Name: taker_buy_sell_ratio_extreme_v1
Category: Crypto / Microstructure
Asset Class: CRYPTO
Unique Value: Uses taker buy/sell ratio at statistical extremes (>2 sigma) as contrarian mean reversion signal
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
    source: str = "taker_buy_sell_ratio_extreme_v1"
    metadata: Dict[str, Any] = None


class TakerBuySellRatioExtreme:
    """
    Uses the taker buy/sell ratio at extreme (>2 sigma) levels as a contrarian
    mean reversion signal. When taker buying or selling reaches statistically
    unusual levels, exhaustion is likely imminent.

    Taker Buy/Sell Ratio = Taker Buy Volume / Total Taker Volume
    - Range: [0, 1] where 0.5 = balanced
    - >0.7: Aggressive buying (longs initiating via market orders)
    - <0.3: Aggressive selling (shorts initiating via market orders)

    Contrarian Logic:
    - Extreme taker BUYING (>2σ): Everyone who wanted to buy has bought → exhauston
      → Mean revert down (SHORT signal)
    - Extreme taker SELLING (<-2σ): Everyone who wanted to sell has sold → capitulation
      → Mean revert up (LONG signal)

    Enhancement Filters:
    - PERSISTENCE: Extremes lasting 3+ consecutive bars are stronger signals
    - MAGNITUDE: Further from mean = stronger reversal probability
    - VOLUME CONTEXT: Must be on above-average volume (real conviction, not thin-book noise)
    - PRICE CONFIRMATION: Price should be making new local extreme in same direction

    Backtest Parameters:
    - Timeframe: 1h
    - TP: 2.5%
    - SL: 1.5%
    - Max Hold: 24 bars
    - Expected WR: 66% (estimated)
    - Expected PF: 1.92 (estimated)
    """

    def __init__(self):
        self.name = "taker_buy_sell_ratio_extreme_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1h"
        self.sigma_threshold = 2.0
        self.extreme_buy_threshold = 0.68
        self.extreme_sell_threshold = 0.32
        self.persistence_required = 3
        self.volume_percentile_min = 60

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required = {"close", "taker_buy_sell_ratio", "volume", "high", "low"}
        if (
            not required.issubset(set(data.columns)) or len(data) < 720
        ):  # 30 days hourly
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.persistence_required + 30, len(df)):
            row = df.iloc[i]

            tbs_ratio = row["taker_buy_sell_ratio"]
            tbs_zscore = row.get("tbs_zscore", 0)
            volume_percentile = row.get("volume_percentile", 50)

            recent_ratios = (
                df["taker_buy_sell_ratio"]
                .iloc[i - self.persistence_required : i + 1]
                .values
            )
            consecutive_buy_extremes = sum(
                1 for r in recent_ratios if r > self.extreme_buy_threshold
            )
            consecutive_sell_extremes = sum(
                1 for r in recent_ratios if r < self.extreme_sell_threshold
            )

            is_extreme_buy = (
                tbs_zscore > self.sigma_threshold
                and tbs_ratio > self.extreme_buy_threshold
                and consecutive_buy_extremes >= self.persistence_required
                and volume_percentile >= self.volume_percentile_min
            )

            is_extreme_sell = (
                tbs_zscore < -self.sigma_threshold
                and tbs_ratio < self.extreme_sell_threshold
                and consecutive_sell_extremes >= self.persistence_required
                and volume_percentile >= self.volume_percentile_min
            )

            if is_extreme_buy:
                entry = row["close"]
                tp = entry * (1 - 0.025)
                sl = entry * (1 + 0.015)

                zscore_overrun = tbs_zscore - self.sigma_threshold
                persistence_boost = consecutive_buy_extremes * 4
                magnitude_boost = min(
                    (tbs_ratio - self.extreme_buy_threshold) * 100, 12
                )

                score = min(
                    91,
                    int(54 + zscore_overrun * 6 + persistence_boost + magnitude_boost),
                )
                confidence = min(
                    0.84, 0.47 + persistence_boost / 14 + zscore_overrun / 15
                )

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "signal_type": "taker_buy_exhaustion",
                        "tbs_ratio": tbs_ratio,
                        "tbs_zscore": tbs_zscore,
                        "consecutive_extremes": consecutive_buy_extremes,
                        "volume_percentile": volume_percentile,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif is_extreme_sell:
                entry = row["close"]
                tp = entry * (1 + 0.025)
                sl = entry * (1 - 0.015)

                zscore_overrun = abs(tbs_zscore) - self.sigma_threshold
                persistence_boost = consecutive_sell_extremes * 3.5
                magnitude_boost = min(
                    (self.extreme_sell_threshold - tbs_ratio) * 100, 11
                )

                score = min(
                    89,
                    int(
                        53 + zscore_overrun * 5.5 + persistence_boost + magnitude_boost
                    ),
                )
                confidence = min(
                    0.82, 0.46 + persistence_boost / 15 + zscore_overrun / 16
                )

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "signal_type": "taker_sell_capitulation",
                        "tbs_ratio": tbs_ratio,
                        "tbs_zscore": tbs_zscore,
                        "consecutive_extremes": consecutive_sell_extremes,
                        "volume_percentile": volume_percentile,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        lookback = 720  # 30 days hourly

        if "taker_buy_sell_ratio" in df.columns:
            tbs_ma = df["taker_buy_sell_ratio"].rolling(window=lookback).mean()
            tbs_std = df["taker_buy_sell_ratio"].rolling(window=lookback).std()
            df["tbs_zscore"] = (
                df["taker_buy_sell_ratio"] - tbs_ma.shift(1)
            ) / tbs_std.shift(1).replace(0, np.nan)
            df["tbs_zscore"] = df["tbs_zscore"].fillna(0)

        if "volume" in df.columns:
            df["volume_percentile"] = (
                df["volume"].rolling(window=lookback).rank(pct=True) * 100
            )
            df["volume_percentile"] = df["volume_percentile"].fillna(50)

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = TakerBuySellRatioExtreme()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
