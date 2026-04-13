"""
Strategy Name: nft_floor_price_lead_indicator_v1
Category: Crypto / OnChain
Asset Class: CRYPTO
Unique Value: Constructs NFT blue-chip floor price index denominated in ETH as leading risk appetite gauge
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
    source: str = "nft_floor_price_lead_indicator_v1"
    metadata: Dict[str, Any] = None


class NFTFloorPriceLeadIndicator:
    """
    Constructs an equal-weighted index of top-20 NFT collection floor prices
    denominated in ETH to serve as a leading indicator of crypto risk appetite.

    NFT floors lead spot prices because:
    - Whale sentiment shows first in discretionary/luxury asset class
    - Floor prices are more sensitive to liquidity changes than tokens
    - NFT holders often overlap with large-cap token holders

    Index Components (example): BAYC, MAYC, Azuki, Pudgy Penguins, DeGods,
    Doodles, CloneX, Moonbirds, Otherdeed, PUNK (wrapped), etc.

    Entry Logic:
    - LONG ETH when NFT floor index turns up from >2 sigma low (sentiment bottoming)
    - SHORT ETH when index rolls over from >2 sigma high while ETH still rising (divergence)
    - Index momentum acceleration (2nd derivative positive) confirms entry timing
    - Score weighted by number of collections participating in the move (breadth)

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 6%
    - SL: 4%
    - Max Hold: 14 bars
    - Expected WR: 59% (estimated)
    - Expected PF: 1.75 (estimated)
    """

    def __init__(self):
        self.name = "nft_floor_price_lead_indicator_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1d"
        self.index_sigma_entry = 2.0
        self.breadth_min = 12
        self.lookback_window = 90

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        nft_floor_cols = [c for c in data.columns if c.startswith("nft_floor_")]
        if len(nft_floor_cols) < 10 or len(data) < self.lookback_window + 10:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.lookback_window, len(df)):
            row = df.iloc[i]
            index_value = row.get("nft_index", 0)
            index_zscore = row.get("nft_index_zscore", 0)
            index_momentum = row.get("nft_index_momentum", 0)
            index_accel = row.get("nft_index_acceleration", 0)
            breadth = row.get("nft_breadth", 0)
            eth_return = row.get("eth_return_3d", 0)

            prev_zscore = df["nft_index_zscore"].iloc[i - 1] if i > 0 else 0

            index_turning_up_from_low = (
                index_zscore < -self.index_sigma_entry
                and index_zscore > prev_zscore
                and index_momentum > 0
                and index_accel > 0
            )

            index_diverging_down = (
                index_zscore > self.index_sigma_entry
                and index_zscore < prev_zscore
                and eth_return > 1.0
                and breadth < 8
            )

            if index_turning_up_from_low and breadth >= self.breadth_min:
                entry = row["eth_close"] if "eth_close" in df.columns else row["close"]
                tp = entry * (1 + 0.06)
                sl = entry * (1 - 0.04)
                zscore_depth = abs(index_zscore)
                breadth_boost = min(breadth * 1.2, 18)
                accel_boost = min(index_accel * 5, 10)
                score = min(
                    93, int(52 + zscore_depth * 10 + breadth_boost + accel_boost)
                )
                confidence = min(0.83, 0.48 + zscore_depth * 0.10 + breadth * 0.02)

                sig = Signal(
                    symbol="ETH",
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "nft_index_zscore": index_zscore,
                        "breadth": breadth,
                        "index_momentum": index_momentum,
                        "signal_type": "nft_sentiment_bottom",
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif index_diverging_down:
                entry = row["eth_close"] if "eth_close" in df.columns else row["close"]
                tp = entry * (1 - 0.055)
                sl = entry * (1 + 0.04)
                divergence_score = abs(index_zscore - eth_return / 5)
                score = min(
                    86,
                    int(50 + divergence_score * 8 + (self.breadth_min - breadth) * 1.5),
                )
                confidence = min(0.79, 0.46 + divergence_score * 0.06)

                sig = Signal(
                    symbol="ETH",
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "signal_type": "nft_eth_divergence",
                        "nft_index_zscore": index_zscore,
                        "eth_return_3d": eth_return,
                        "breadth": breadth,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        nft_cols = [c for c in df.columns if c.startswith("nft_floor_")]

        if nft_cols:
            df["nft_index"] = df[nft_cols].mean(axis=1)
        else:
            df["nft_index"] = 0

        df["nft_index_ma"] = df["nft_index"].rolling(self.lookback_window).mean()
        df["nft_index_std"] = df["nft_index"].rolling(self.lookback_window).std()
        df["nft_index_zscore"] = (
            (df["nft_index"] - df["nft_index_ma"].shift(1))
            / df["nft_index_std"].shift(1).replace(0, np.nan)
        ).fillna(0)

        df["nft_index_momentum"] = df["nft_index"].pct_change(periods=3) * 100
        df["nft_index_acceleration"] = df["nft_index_momentum"].diff()

        rising_floors = (
            (df[nft_cols].diff() > 0).sum(axis=1)
            if nft_cols
            else pd.Series(0, index=df.index)
        )
        df["nft_breadth"] = rising_floors

        if "eth_close" in df.columns:
            df["eth_return_3d"] = df["eth_close"].pct_change(periods=3) * 100

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = NFTFloorPriceLeadIndicator()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
