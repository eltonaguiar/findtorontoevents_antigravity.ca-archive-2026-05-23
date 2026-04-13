"""
Strategy Name: whale_wallet_cluster_tracking_v1
Category: Crypto / CrossAsset
Asset Class: CRYPTO
Unique Value: Tracks known whale wallet clusters via labels API to follow smart money positioning patterns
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
    source: str = "whale_wallet_cluster_tracking_v1"
    metadata: Dict[str, Any] = None


class WhaleWalletClusterTracking:
    """
    Tracks known whale wallet clusters through blockchain label APIs to monitor
    smart money accumulation, distribution, and rotation patterns.

    Whale Categories Tracked:
    - EXCHANGE HOT WALLETS: Known exchange deposit addresses (inflow/outflow monitoring)
    - WHALE ACCUMULATORS: Historically profitable wallets that buy dips consistently
    - EARLY ADOPTERS: Genesis wallets, ICO participants, long-term holders
    - PROTOCOL TREASURIES: DAO treasuries, foundation wallets (selling = funding concern)
    - MINING POOLS: Large mining operations (selling pressure indicator)
    - INSTITUTIONAL CUSTODY: Coinbase Custody, Gemini Trust labeled addresses

    Cluster-Level Signals:
    - ACCUMULATION CLUSTER: Multiple whale wallets adding positions simultaneously
    - DISTRIBUTION CLUSTER: Multiple whale wallets reducing holdings
    - ROTATION SIGNAL: One cluster selling while another cluster buying (sector rotation)
    - EXCHANGE INFLOW SURGE: Large transfers TO exchanges (pre-sale preparation)
    - EXCHANGE OUTFLOW SURGE: Large withdrawals FROM exchanges (post-buy custody taking)

    Tracking Methodology:
    - Aggregate balance changes across all wallets in a cluster
    - Weight by wallet size (larger whales = more influence)
    - Track 1d, 7d, and 30d change windows
    - Compute cluster sentiment index (-1 to +1) based on net flow direction

    Entry Logic:
    - LONG when whale accumulator cluster adds >5% combined AND no corresponding
      exchange inflow spike (genuine holding, not flip-selling prep)
    - SHORT when early adopter/protocol treasury cluster reduces >3% AND
      exchange hot wallet inflow confirms (smart money distributing to retail)
    - STRONG LONG when BOTH accumulator AND institutional custody clusters are adding
      (broad smart money consensus bullish)
    - Score weighted by cluster size, change magnitude, and cross-cluster confirmation

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 8%
    - SL: 5%
    - Max Hold: 21 bars
    - Expected WR: 61% (estimated)
    - Expected PF: 1.9 (estimated)
    """

    def __init__(self):
        self.name = "whale_wallet_cluster_tracking_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1d"
        self.clusters = [
            "accumulator",
            "early_adopter",
            "protocol_treasury",
            "institutional_custody",
            "exchange_hot",
            "mining_pool",
        ]
        self.accumulator_buy_threshold = 0.05
        self.distributor_sell_threshold = 0.03
        self.exchange_inflow_warning = 0.08

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        cluster_cols = [
            f"cluster_{c}" for c in self.clusters if f"cluster_{c}" in data.columns
        ]
        if len(cluster_cols) < 4 or len(data) < 60:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(30, len(df)):
            row = df.iloc[i]

            accumulator_change = row.get("cluster_accumulator_change_7d", 0)
            insti_change = row.get("cluster_institutional_custody_change_7d", 0)
            distributor_change = row.get("cluster_early_adopter_change_7d", 0)
            treasury_change = row.get("cluster_protocol_treasury_change_7d", 0)
            exchange_inflow = row.get("cluster_exchange_hot_change_7d", 0)

            cluster_sentiment = row.get("cluster_sentiment_index", 0)
            prev_sentiment = (
                df["cluster_sentiment_index"].iloc[i - 7]
                if i >= 7
                else cluster_sentiment
            )

            is_accumulating = (
                accumulator_change >= self.accumulator_buy_threshold
                and exchange_inflow < self.exchange_inflow_warning
            )

            is_distributing = (
                distributor_change <= -self.distributor_sell_threshold
                and exchange_inflow > 0.02
            )

            is_smart_consenus_long = (
                accumulator_change >= 0.03
                and insti_change >= 0.02
                and exchange_inflow < self.exchange_inflow_warning
            )

            is_treasury_selling = treasury_change <= -0.02

            sentiment_improving = cluster_sentiment > prev_sentiment + 0.1
            sentiment_declining = cluster_sentiment < prev_sentiment - 0.1

            if (is_accumulating or is_smart_consenus_long) and sentiment_improving:
                entry = row["close"]
                tp = entry * (1 + 0.08)
                sl = entry * (1 - 0.05)

                accum_strength = (
                    accumulator_change - self.accumulator_buy_threshold
                ) * 400
                insti_boost = min(insti_change * 300, 12)
                consensus_bonus = 10 if is_smart_consenus_long else 0
                sentiment_momentum = (cluster_sentiment - prev_sentiment) * 150

                score = int(
                    min(
                        92,
                        52
                        + accum_strength
                        + insti_boost
                        + consensus_bonus
                        + sentiment_momentum,
                    )
                )
                confidence = min(
                    0.85,
                    0.48
                    + accumulator_change / 2
                    + (insti_change if is_smart_consense_long else 0) / 3,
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
                        "regime": "whale_accumulation",
                        "accumulator_change": accumulator_change,
                        "insti_change": insti_change,
                        "sentiment_index": cluster_sentiment,
                        "exchange_inflow": exchange_inflow,
                        "consensus_mode": is_smart_consenus_long,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif is_distributing and sentiment_declining:
                entry = row["close"]
                tp = entry * (1 - 0.07)
                sl = entry * (1 + 0.05)

                dist_severity = (
                    abs(distributor_change + self.distributor_sell_threshold) * 350
                )
                exchange_confirm = min(exchange_inflow * 200, 10)
                treasury_penalty = 5 if is_treasury_selling else 0

                score = int(
                    min(86, 50 + dist_severity + exchange_confirm - treasury_penalty)
                )
                confidence = min(0.79, 0.44 + dist_severity / 120)

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "whale_distribution",
                        "distributor_change": distributor_change,
                        "exchange_inflow": exchange_inflow,
                        "treasury_selling": is_treasury_selling,
                        "sentiment_index": cluster_sentiment,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        for cluster in self.clusters:
            col = f"cluster_{cluster}"
            if col in df.columns:
                change_col = f"{col}_change_7d"
                df[change_col] = df[col].pct_change(periods=7)

        weight_map = {
            "accumulator": 3.0,
            "institutional_custody": 2.5,
            "early_adopter": 2.0,
            "protocol_treasury": 1.5,
            "exchange_hot": -1.5,
            "mining_pool": -1.0,
        }

        weighted_sum_parts = []
        for cluster, weight in weight_map.items():
            col = f"cluster_{cluster}"
            if col in df.columns:
                weighted_sum_parts.append(
                    f"df['{col}'].pct_change(periods=7) * {weight}"
                )

        if weighted_sum_parts:
            df["cluster_sentiment_index"] = eval(" + ".join(weighted_sum_parts)) / sum(
                abs(w) for w in weight_map.values()
            )
            df["cluster_sentiment_index"] = (
                df["cluster_sentiment_index"].clip(-1, 1).fillna(0)
            )

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = WhaleWalletClusterTracking()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
