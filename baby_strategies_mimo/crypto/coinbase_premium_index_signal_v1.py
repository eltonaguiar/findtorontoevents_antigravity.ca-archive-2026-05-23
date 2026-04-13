"""
Strategy Name: coinbase_premium_index_signal_v1
Category: Crypto / Microstructure
Asset Class: CRYPTO
Unique Value: Uses Coinbase premium over global average as US retail sentiment proxy for directional trades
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
    source: str = "coinbase_premium_index_signal_v1"
    metadata: Dict[str, Any] = None


class CoinbasePremiumIndexSignal:
    """
    Monitors the Coinbase Premium Index (Coinbase price minus global weighted average)
    as a proxy for US retail investor sentiment and institutional flow.

    The Coinbase Premium Index (CPI) works because:
    - Coinbase has higher proportion of US-based retail and institutional capital
    - During risk-on periods, US investors bid up prices relative to global average
    - During risk-off or regulatory fear, premium compresses or goes negative
    - Large sustained premiums often precede corrections (retail FOMO topping)
    - Sustained discounts can indicate accumulation by smart non-US capital

    Index Calculation:
    - CPI = (Coinbase_BTC_USD - BTC_Weighted_Global_Avg) / BTC_Weighted_Global_Avg × 100
    - Positive CPI: Coinbase trading at premium (US demand strong)
    - Negative CPI: Coinbase at discount (US selling / foreign buying)

    Entry Logic:
    - SHORT when CPI > +1.5% (extreme premium) AND showing signs of rolling over
      (premium declining from >3-day high while still positive = FOMO exhaustion)
    - LONG when CPI < -0.8% (discount) AND starting to recover toward zero
      (foreign accumulation complete, US re-entering)
    - DIVERGENCE SHORT: Price making new highs but CPI declining (weakening US participation)
    - Score weighted by premium magnitude and speed of change

    Backtest Parameters:
    - Timeframe: 1h
    - TP: 3%
    - SL: 2%
    - Max Hold: 36 bars
    - Expected WR: 62% (estimated)
    - Expected PF: 1.78 (estimated)
    """

    def __init__(self):
        self.name = "coinbase_premium_index_signal_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1h"
        self.premium_extreme_high = 0.015
        self.discount_extreme_low = -0.008
        self.rollback_threshold = 0.003
        self.divergence_window = 24

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required = {"close", "coinbase_premium_index", "global_avg_price", "volume"}
        if not required.issubset(set(data.columns)) or len(data) < 168:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.divergence_window + 10, len(df)):
            row = df.iloc[i]

            cpi = row["coinbase_premium_index"]
            cpi_change = row.get("cpi_change", 0)
            cpi_velocity = row.get("cpi_velocity", 0)
            current_price = row["close"]

            cpi_max_recent = (
                df["coinbase_premium_index"].iloc[i - 12 : i + 1].max()
                if i >= 12
                else cpi
            )
            cpi_min_recent = (
                df["coinbase_premium_index"].iloc[i - 12 : i + 1].min()
                if i >= 12
                else cpi
            )

            price_new_high = (
                current_price
                >= df["high"].iloc[i - self.divergence_window : i].max() * 0.998
            )
            cpi_declining = cpi < cpi_max_recent - self.rollback_threshold

            is_premium_rolling_over = (
                cpi_max_recent > self.premium_extreme_high
                and cpi > 0
                and cpi_declining
                and cpi_change < 0
            )

            is_discount_recovering = (
                cpi_min_recent < self.discount_extreme_low
                and cpi > cpi_min_recent
                and cpi_change > 0
            )

            is_diverging_bearish = (
                price_new_high
                and cpi < df["coinbase_premium_index"].iloc[i - self.divergence_window]
            )

            if is_premium_rolling_over:
                entry = current_price
                tp = entry * (1 - 0.03)
                sl = entry * (1 + 0.02)

                overrun = (cpi_max_recent - self.premium_extreme_high) * 3000
                rollback_speed = abs(cpi_change) * 5000
                velocity_penalty = min(max(0, cpi_velocity) * 100, 6)

                score = int(min(88, 53 + overrun + rollback_speed - velocity_penalty))
                confidence = min(0.80, 0.47 + overrun / 90 + rollback_speed / 150)

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "signal_type": "coinbase_fomo_exhaustion",
                        "cpi": cpi,
                        "cpi_peak": cpi_max_recent,
                        "cpi_change": cpi_change,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif is_discount_recovering:
                entry = current_price
                tp = entry * (1 + 0.03)
                sl = entry * (1 - 0.02)

                discount_depth = abs(cpi_min_recent - self.discount_extreme_low) * 2500
                recovery_speed = cpi_change * 4000

                score = int(min(85, 51 + discount_depth + recovery_speed))
                confidence = min(
                    0.77, 0.45 + discount_depth / 95 + recovery_speed / 160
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
                        "signal_type": "coinbase_discount_recovery",
                        "cpi": cpi,
                        "cpi_trough": cpi_min_recent,
                        "cpi_change": cpi_change,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif is_diverging_bearish and cpi < 0:
                entry = current_price
                tp = entry * (1 - 0.028)
                sl = entry * (1 + 0.02)

                divergence_mag = abs(
                    cpi - df["coinbase_premium_index"].iloc[i - self.divergence_window]
                )
                score = int(min(80, 49 + divergence_mag * 2000))
                confidence = min(0.73, 0.43 + divergence_mag * 12)

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "signal_type": "price_cpi_bearish_divergence",
                        "cpi": cpi,
                        "divergence_magnitude": divergence_mag,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "coinbase_premium_index" in df.columns:
            df["cpi_ma"] = df["coinbase_premium_index"].rolling(window=168).mean()
            df["cpi_std"] = df["coinbase_premium_index"].rolling(window=168).std()
            df["cpi_zscore"] = (
                (df["coinbase_premium_index"] - df["cpi_ma"].shift(1))
                / df["cpi_std"].shift(1).replace(0, np.nan)
            ).fillna(0)
            df["cpi_change"] = df["coinbase_premium_index"].diff()
            df["cpi_velocity"] = df["cpi_change"].diff()

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = CoinbasePremiumIndexSignal()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
