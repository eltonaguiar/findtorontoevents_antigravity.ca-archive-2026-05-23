"""
Strategy Name: utxo_age_band_realization_v1
Category: Crypto / OnChain
Asset Class: CRYPTO
Unique Value: Only strategy using BTC UTXO age band analysis with HODL wave behavior as signal generator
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
    source: str = "utxo_age_band_realization_v1"
    metadata: Dict[str, Any] = None


class UTXOAgeBandRealization:
    """
    Analyzes Bitcoin UTXO (Unspent Transaction Output) distribution across age bands
    to detect holder behavior changes that precede price movements.

    UTXO Age Bands tracked:
    - 1w-1m: Short-term holders (speculators, new entrants)
    - 1m-6m: Medium-term holders (swing traders, mid-cycle buyers)
    - 6m-24m: Long-term holders approaching realization zone
    - 24m+: True HODLers / diamond hands (strongest conviction)

    Key Signals:
    - OLD UTXO SPENDING: When 24m+ band shrinks sharply → smart money distributing → BEARISH
    - YOUNG BAND SATURATION: When 1w-1m band exceeds 25% → euphoria top signal → BEARISH
    - REALIZATION CAP DIV: Realization price vs market cap divergence → accumulation/distribution
    - HODL WAVE INFLECTION: Band transitions crossing key thresholds

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 8%
    - SL: 5%
    - Max Hold: 21 bars
    - Expected WR: 61% (estimated)
    - Expected PF: 1.95 (estimated)
    """

    def __init__(self):
        self.name = "utxo_age_band_realization_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1d"
        self.age_bands = ["band_1w_1m", "band_1m_6m", "band_6m_24m", "band_24m_plus"]
        self.old_band_sell_threshold = 3.0
        self.young_band_euphoria_threshold = 28.0
        self.realization_divergence_threshold = 0.08

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required = set(self.age_bands) | {"realization_price", "market_cap"}
        if not required.issubset(set(data.columns)) or len(data) < 120:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(30, len(df)):
            row = df.iloc[i]

            old_band_pct = row["band_24m_plus"]
            young_band_pct = row["band_1w_1m"]
            realization_price = row["realization_price"]
            market_cap = row["market_cap"]
            current_price = row["close"]

            old_band_change = (
                old_band_pct - df["band_24m_plus"].iloc[i - 7] if i >= 7 else 0
            )

            realization_ratio = (
                realization_price / current_price if current_price > 0 else 1
            )
            prev_realization_ratio = (
                (df["realization_price"].iloc[i - 7] / df["close"].iloc[i - 7])
                if i >= 7 and df["close"].iloc[i - 7] > 0
                else 1
            )

            realization_diverging_up = (
                realization_ratio > 1 + self.realization_divergence_threshold
                and current_price > df["close"].iloc[i - 7]
            )

            realization_diverging_down = (
                realization_ratio < 1 - self.realization_divergence_threshold
                and current_price < df["close"].iloc[i - 7]
            )

            old_utxo_spending = old_band_change < -self.old_band_sell_threshold
            young_euphoria = young_band_pct > self.young_band_euphoria_threshold

            if (old_utxo_spending or young_euphoria) and realization_diverging_up:
                entry = current_price
                tp = entry * (1 - 0.08)
                sl = entry * (1 + 0.05)

                sell_pressure = abs(old_band_change) + max(
                    0, young_band_pct - self.young_band_euphoria_threshold
                )
                score = min(91, int(54 + sell_pressure * 2))
                confidence = min(0.84, 0.50 + sell_pressure / 40)

                sig = Signal(
                    symbol="BTC",
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "signal_type": "hodler_distribution",
                        "old_band_change": old_band_change,
                        "young_band_pct": young_band_pct,
                        "realization_ratio": realization_ratio,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif realization_diverging_down and old_band_change > 1.0:
                entry = current_price
                tp = entry * (1 + 0.075)
                sl = entry * (1 - 0.048)

                accumulation_signal = abs(realization_ratio - 1) * 100 + old_band_change
                score = min(87, int(52 + accumulation_signal))
                confidence = min(0.79, 0.46 + accumulation_signal / 80)

                sig = Signal(
                    symbol="BTC",
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "signal_type": "accumulation_below_realization",
                        "old_band_change": old_band_change,
                        "realization_ratio": realization_ratio,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        for band in self.age_bands:
            if band in df.columns:
                df[f"{band}_ma7"] = df[band].rolling(window=7).mean()
                df[f"{band}_change_7d"] = df[band] - df[f"{band}_ma7"]
                df[f"{band}_velocity"] = df[f"{band}_change_7d"].diff()

        if "realization_price" in df.columns and "close" in df.columns:
            df["realization_ratio"] = df["realization_price"] / df["close"].replace(
                0, np.nan
            )
            df["realization_ratio"] = df["realization_ratio"].fillna(1)
            df["realization_divergence"] = df["realization_ratio"].pct_change(periods=7)

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = UTXOAgeBandRealization()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
