"""
Strategy Name: exchange_netflow_multi_source_v1
Category: Crypto / CrossAsset
Asset Class: CRYPTO
Unique Value: Aggregates net flow data from 5+ exchanges for consensus-based accumulation/distribution detection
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
    source: str = "exchange_netflow_multi_source_v1"
    metadata: Dict[str, Any] = None


class ExchangeNetflowMultiSource:
    """
    Aggregates cryptocurrency exchange net flow data from multiple sources
    (Binance, Coinbase, Kraken, Bitfinex, OKX) to build a consensus view of
    whether Bitcoin/ETH is flowing into or out of exchanges.

    Exchange Net Flow Interpretation:
    - NEGATIVE NET FLOW (outflows > inflows): Coins moving OFF exchanges
      → Accumulation behavior → BULLISH (holders taking custody, reducing sell-side supply)
    - POSITIVE NET FLOW (inflows > outflows): Coins moving ONTO exchanges
      → Distribution behavior → BEARISH (holders preparing to sell, increasing exchange reserves)

    Multi-Source Consensus Logic:
    - Single exchange outlier: Likely exchange-specific activity (noise)
    - 2+ exchanges agreeing: Growing evidence of real trend
    - 4+ exchanges agreeing: Strong consensus signal (high conviction)
    - ALL exchanges agreeing: Maximum conviction (rare but powerful)

    Flow Velocity Enhancement:
    - Not just level but ACCELERATION matters
    - Outflow accelerating = buying intensifying
    - Inflow accelerating = selling intensifying
    - Flow divergence (one exchange opposite others) can be arb opportunity

    Entry Logic:
    - STRONG LONG when 4+ exchanges show negative netflow AND aggregate outflow >2 sigma
      AND outflow accelerating (accumulation intensifying)
    - MODERATE LONG when 3 exchanges show negative netflow with moderate magnitude
    - SHORT when 4+ exchanges show positive netflow AND aggregate inflow >1.5 sigma
      AND price near resistance (distribution into strength)
    - Score scaled by exchange count agreement, flow magnitude, and velocity alignment

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 6%
    - SL: 4%
    - Max Hold: 14 bars
    - Expected WR: 64% (estimated)
    - Expected PF: 1.88 (estimated)
    """

    def __init__(self):
        self.name = "exchange_netflow_multi_source_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1d"
        self.exchanges = ["binance", "coinbase", "kraken", "bitfinex", "okx"]
        self.consensus_threshold = 3
        self.strong_consensus = 4
        self.flow_sigma_threshold = 2.0

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        netflow_cols = [
            f"{ex}_netflow" for ex in self.exchanges if f"{ex}_netflow" in data.columns
        ]
        if len(netflow_cols) < 3 or len(data) < 90:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(30, len(df)):
            row = df.iloc[i]

            negative_flow_count = sum(
                1
                for ex in self.exchanges
                if ex in [nc.replace("_netflow", "") for nc in netflow_cols]
                and row.get(f"{ex}_netflow", 0) < -row.get(f"{ex}_flow_std", 1)
            )
            positive_flow_count = sum(
                1
                for ex in self.exchanges
                if ex in [nc.replace("_netflow", "") for nc in netflow_cols]
                and row.get(f"{ex}_netflow", 0) > row.get(f"{ex}_flow_std", 1)
            )

            aggregate_netflow = row.get("aggregate_netflow", 0)
            aggregate_zscore = row.get("aggregate_flow_zscore", 0)
            flow_velocity = row.get("aggregate_flow_velocity", 0)
            flow_acceleration = row.get("aggregate_flow_acceleration", 0)

            is_strong_outflow_consensus = (
                negative_flow_count >= self.strong_consensus
                and aggregate_zscore < -self.flow_sigma_threshold
                and flow_velocity < 0
                and flow_acceleration < 0
            )

            is_moderate_outflow = (
                negative_flow_count >= self.consensus_threshold
                and aggregate_netflow < 0
                and flow_velocity < 0
            )

            is_strong_inflow_consensus = (
                positive_flow_count >= self.strong_consensus
                and aggregate_zscore > self.flow_sigma_threshold * 1.2
                and flow_velocity > 0
            )

            current_price = row["close"]
            price_vs_high = row.get("price_vs_range_high", 0.5)

            if is_strong_outflow_consensus:
                tp = current_price * (1 + 0.06)
                sl = current_price * (1 - 0.04)

                consensus_score = negative_flow_count * 8
                magnitude_score = min(abs(aggregate_zscore) * 8, 18)
                velocity_score = min(
                    abs(flow_velocity) / abs(row.get("aggregate_flow_std_vel", 1)) * 5,
                    10,
                )
                accel_bonus = min(abs(flow_acceleration) * 5000, 8)

                score = int(
                    min(
                        92,
                        52
                        + consensus_score
                        + magnitude_score
                        + velocity_score
                        + accel_bonus,
                    )
                )
                confidence = min(
                    0.86, 0.47 + negative_flow_count / 11 + abs(aggregate_zscore) / 12
                )

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="LONG",
                    entry_price=current_price,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "multi_exchange_accumulation",
                        "exchanges_agreeing_negative": negative_flow_count,
                        "aggregate_zscore": aggregate_zscore,
                        "aggregate_netflow": aggregate_netflow,
                        "flow_velocity": flow_velocity,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif is_moderate_outflow:
                tp = current_price * (1 + 0.05)
                sl = current_price * (1 - 0.035)

                score = int(
                    min(
                        84,
                        49
                        + negative_flow_count * 6
                        + min(abs(aggregate_zscore) * 6, 12),
                    )
                )
                confidence = min(0.77, 0.44 + negative_flow_count / 13)

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="LONG",
                    entry_price=current_price,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "moderate_accumulation",
                        "exchanges_agreeing_negative": negative_flow_count,
                        "aggregate_netflow": aggregate_netflow,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif is_strong_inflow_consensus and price_vs_high > 0.90:
                tp = current_price * (1 - 0.05)
                sl = current_price * (1 + 0.04)

                consensus_penalty = positive_flow_count * 6
                magnitude_score = min(aggregate_zscore * 6, 16)
                score = int(min(82, 51 + magnitude_score))
                confidence = min(0.76, 0.45 + positive_flow_count / 12)

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="SHORT",
                    entry_price=current_price,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "multi_exchange_distribution",
                        "exchanges_agreeing_positive": positive_flow_count,
                        "aggregate_zscore": aggregate_zscore,
                        "price_vs_high": price_vs_high,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        present_exchanges = [
            ex for ex in self.exchanges if f"{ex}_netflow" in df.columns
        ]

        if present_exchanges:
            netflow_list = [f"{ex}_netflow" for ex in present_exchanges]
            df["aggregate_netflow"] = df[netflow_list].sum(axis=1)

            df["aggregate_flow_mean"] = df["aggregate_netflow"].rolling(90).mean()
            df["aggregate_flow_std"] = df["aggregate_netflow"].rolling(90).std()
            df["aggregate_flow_zscore"] = (
                (df["aggregate_netflow"] - df["aggregate_flow_mean"].shift(1))
                / df["aggregate_flow_std"].shift(1).replace(0, np.nan)
            ).fillna(0)

            df["aggregate_flow_velocity"] = df["aggregate_netflow"].diff()
            df["aggregate_flow_std_vel"] = (
                df["aggregate_flow_velocity"].rolling(30).std().replace(0, np.nan)
            )
            df["aggregate_flow_acceleration"] = df["aggregate_flow_velocity"].diff()

        for ex in present_exchanges:
            col = f"{ex}_netflow"
            if col in df.columns:
                std_col = f"{ex}_flow_std"
                df[std_col] = df[col].rolling(90).std().fillna(df[col].std())

        if "high" in df.columns and "low" in df.columns:
            df["range_high_30d"] = df["high"].rolling(30).max()
            df["price_vs_range_high"] = df["close"] / df["range_high_30d"].replace(
                0, np.nan
            )
            df["price_vs_range_high"] = df["price_vs_range_high"].fillna(0.5)

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = ExchangeNetflowMultiSource()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
