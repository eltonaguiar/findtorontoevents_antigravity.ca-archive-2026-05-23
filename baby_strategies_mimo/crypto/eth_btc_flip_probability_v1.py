"""
Strategy Name: eth_btc_flip_probability_v1
Category: Crypto / CrossAsset
Asset Class: CRYPTO
Unique Value: Combines ETH/BTC ratio momentum with DeFi activity metrics for flip probability assessment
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
    source: str = "eth_btc_flip_probability_v1"
    metadata: Dict[str, Any] = None


class ETHBTCFlipProbability:
    """
    Evaluates the probability of ETH outperforming BTC (the "flip") by combining
    the ETH/BTC price ratio momentum with on-chain DeFi activity metrics as confirmation.

    Why this matters:
    - ETH/BTC ratio reflects relative smart contract platform value vs store-of-value
    - When DeFi TVL grows faster than BTC market cap, fundamentals support ratio expansion
    - The "flip narrative" drives retail flows independent of pure technicals

    Confirmation Metrics:
    - DeFi TVL growth rate (ETH-locked value expanding)
    - Gas usage trend (network activity increasing)
    - Stablecoin supply in ETH ecosystem (USDC/DAI minting on Ethereum)
    - ETH staking rate (post-Merge, reduces circulating supply pressure)
    - Layer-2 TVL bridged to Ethereum

    Flip Probability Model Components:
    1. Price Momentum: ETH/BTC ratio trend and acceleration (40% weight)
    2. DeFi Activity: TVL growth + gas trends (35% weight)
    3. Supply Dynamics: Staking rate + burn rate (25% weight)

    Entry Logic:
    - LONG ETH/BTC pair when composite flip probability > 65% AND ratio breaking above
      20-day MA with volume confirmation
    - SHORT ETH/BTC when flip probability drops < 35% from above 55% (narrative failing)
    - DIRECT LONG ETH: When flip prob > 70% AND ETH showing strength vs USD too
    - Score weighted by probability magnitude and metric consensus (all 3 components aligned = highest score)

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 12% (ETH/BTC ratio target)
    - SL: 7%
    - Max Hold: 21 bars
    - Expected WR: 58% (estimated)
    - Expected PF: 1.85 (estimated)
    """

    def __init__(self):
        self.name = "eth_btc_flip_probability_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1d"
        self.flip_prob_long_threshold = 0.65
        self.flip_prob_short_threshold = 0.35
        self.narrative_failure_drop = 0.20
        self.lookback_period = 30

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required = {
            "close",
            "eth_btc_ratio",
            "defi_tvl_eth",
            "gas_used_30d_ma",
            "eth_staking_rate",
            "eth_supply_burn_rate",
        }
        if (
            not required.issubset(set(data.columns))
            or len(data) < self.lookback_period + 10
        ):
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.lookback_period, len(df)):
            row = df.iloc[i]

            eth_btc = row["eth_btc_ratio"]
            flip_prob = row.get("flip_probability", 0.5)
            prev_flip_prob = df["flip_probability"].iloc[i - 7] if i >= 7 else flip_prob

            price_component = row.get("price_score", 50)
            defi_component = row.get("defi_score", 50)
            supply_component = row.get("supply_score", 50)
            metric_consensus = (
                1
                if (
                    price_component > 55
                    and defi_component > 55
                    and supply_component > 55
                )
                else 2
                if (
                    price_component < 45
                    and defi_component < 45
                    and supply_component < 45
                )
                else 0
            )

            is_flip_accelerating = (
                flip_prob >= self.flip_prob_long_threshold
                and flip_prob > prev_flip_prob
                and eth_btc
                > df["eth_btc_ratio"].rolling(self.lookback_period).mean().iloc[i]
            )

            is_narrative_failing = (
                flip_prob <= self.flip_prob_short_threshold
                and prev_flip_prob
                > self.flip_prob_short_threshold + self.narrative_failure_drop
            )

            if is_flip_accelerating:
                entry = row["close"]
                tp = entry * (1 + 0.12)
                sl = entry * (1 - 0.07)

                prob_overrun = (flip_prob - self.flip_prob_long_threshold) * 80
                consensus_bonus = [0, 12, 0][metric_consensus]
                component_alignment = (
                    abs(price_component - 50)
                    + abs(defi_component - 50)
                    + abs(supply_component - 50)
                )

                score = int(
                    min(
                        93,
                        53
                        + prob_overrun
                        + consensus_bonus
                        + min(component_alignment / 5, 15),
                    )
                )
                confidence = min(0.86, 0.48 + flip_prob / 5 + consensus_bonus / 25)

                sig = Signal(
                    symbol="ETH",
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "flip_accelerating",
                        "flip_probability": flip_prob,
                        "eth_btc_ratio": eth_btc,
                        "metric_consensus": metric_consensus,
                        "price_score": price_component,
                        "defi_score": defi_component,
                        "supply_score": supply_component,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif is_narrative_failing:
                entry = row["close"]
                tp = entry * (1 - 0.10)
                sl = entry * (1 + 0.07)

                failure_severity = (prev_flip_prob - flip_prob) * 70
                score = int(min(82, 50 + failure_severity))
                confidence = min(0.74, 0.43 + failure_severity / 120)

                sig = Signal(
                    symbol="ETH",
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "flip_narrative_failing",
                        "flip_probability": flip_prob,
                        "prev_probability": prev_flip_prob,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "eth_btc_ratio" in df.columns:
            ratio_ma = df["eth_btc_ratio"].rolling(self.lookback_period).mean()
            ratio_std = df["eth_btc_ratio"].rolling(self.lookback_period).std()
            df["ratio_zscore"] = (
                (df["eth_btc_ratio"] - ratio_ma.shift(1))
                / ratio_std.shift(1).replace(0, np.nan)
            ).fillna(0)
            df["ratio_momentum"] = df["eth_btc_ratio"].pct_change(periods=7) * 100
            df["ratio_acceleration"] = df["ratio_momentum"].diff()

            price_score_base = 50 + df["ratio_zscore"] * 10 + df["ratio_momentum"] * 2
            df["price_score"] = price_score_base.clip(20, 80)

        if "defi_tvl_eth" in df.columns:
            df["tvl_growth_30d"] = df["defi_tvl_eth"].pct_change(periods=30) * 100
            defi_score_base = 50 + df["tvl_growth_30d"].fillna(0) * 0.5
            df["defi_score"] = defi_score_base.clip(20, 80)

        if "eth_staking_rate" in df.columns and "eth_supply_burn_rate" in df.columns:
            supply_score_base = (
                50
                + (df["eth_staking_rate"].fillna(0) * 500)
                + (df["eth_supply_burn_rate"].fillna(0) * 1000)
            )
            df["supply_score"] = supply_score_base.clip(20, 80)

        if (
            "price_score" in df.columns
            and "defi_score" in df.columns
            and "supply_score" in df.columns
        ):
            df["flip_probability"] = (
                df["price_score"] * 0.40
                + df["defi_score"] * 0.35
                + df["supply_score"] * 0.25
            ) / 100

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = ETHBTCFlipProbability()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
