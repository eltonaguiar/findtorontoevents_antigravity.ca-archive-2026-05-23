"""
Strategy Name: perpetual_funding_cross_exchange_arb_v1
Category: Crypto / OnChain
Asset Class: CRYPTO
Unique Value: Only strategy that cross-references funding rates across 4+ exchanges for arb signal generation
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
    source: str = "perpetual_funding_cross_exchange_arb_v1"
    metadata: Dict[str, Any] = None


class PerpetualFundingCrossExchangeArb:
    """
    Compares perpetual funding rates across Binance, Bybit, OKX, and Deribit
    to identify cross-exchange arbitrage opportunities and sentiment extremes.

    Funding rate divergence across exchanges indicates:
    - Regional sentiment differences (Asian vs US vs European sessions)
    - Exchange-specific liquidity imbalances (large positions on one exchange)
    - Market structure inefficiencies exploitable for basis trades

    Entry Logic:
    - LONG when 3+ exchanges show negative funding > -0.05% simultaneously
      (excess shorts being punished → long entry)
    - SHORT when 3+ exchanges show positive funding > +0.05% simultaneously
      (excessive longs paying premium → short entry)
    - ARB SIGNAL: When one exchange diverges by >2x from cross-exchange mean,
      trade the mean-reversion on that specific exchange's perp
    - Score weighted by exchange count agreement and magnitude of divergence

    Backtest Parameters:
    - Timeframe: 8h (aligned with standard funding intervals)
    - TP: 3%
    - SL: 2%
    - Max Hold: 12 bars (~4 days)
    - Expected WR: 64% (estimated)
    - Expected PF: 1.9 (estimated)
    """

    def __init__(self):
        self.name = "perpetual_funding_cross_exchange_arb_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "8h"
        self.funding_extreme_threshold = 0.0005
        self.divergence_multiplier = 2.0
        self.min_exchanges_agreeing = 3

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required = {
            "binance_funding",
            "bybit_funding",
            "okx_funding",
            "deribit_funding",
        }
        if not required.issubset(set(data.columns)) or len(data) < 48:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(24, len(df)):
            row = df.iloc[i]

            funding_rates = {
                "binance": row.get("binance_funding", 0),
                "bybit": row.get("bybit_funding", 0),
                "okx": row.get("okx_funding", 0),
                "deribit": row.get("deribit_funding", 0),
            }

            cross_mean = row.get("funding_cross_mean", 0)
            cross_std = row.get("funding_cross_std", 0.0001)
            max_divergence = row.get("max_funding_divergence", 0)
            divergent_exchange = row.get("divergent_exchange", "")

            negative_count = sum(
                1 for r in funding_rates.values() if r < -self.funding_extreme_threshold
            )
            positive_count = sum(
                1 for r in funding_rates.values() if r > self.funding_extreme_threshold
            )

            if negative_count >= self.min_exchanges_agreeing:
                avg_negative = (
                    np.mean([r for r in funding_rates.values() if r < 0])
                    if negative_count > 0
                    else 0
                )
                entry = row["close"]
                tp = entry * (1 + 0.03)
                sl = entry * (1 - 0.02)
                intensity_score = min(abs(avg_negative) * 10000, 30)
                consensus_boost = negative_count * 8
                score = min(90, int(50 + intensity_score + consensus_boost))
                confidence = min(
                    0.82, 0.45 + negative_count * 0.09 + abs(avg_negative) * 20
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
                        "regime": "cross_exchange_short_squeeze_setup",
                        "exchanges_negative": negative_count,
                        "avg_funding": avg_negative,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif positive_count >= self.min_exchanges_agreeing:
                avg_positive = np.mean([r for r in funding_rates.values() if r > 0])
                entry = row["close"]
                tp = entry * (1 - 0.028)
                sl = entry * (1 + 0.02)
                score = min(
                    88,
                    int(48 + min(abs(avg_positive) * 10000, 28) + positive_count * 7),
                )
                confidence = min(0.80, 0.44 + positive_count * 0.085)

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "cross_exchange_long_crowd",
                        "exchanges_positive": positive_count,
                        "avg_funding": avg_positive,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif (
                max_divergence > self.divergence_multiplier
                and cross_std != 0
                and divergent_exchange
            ):
                div_rate = funding_rates.get(divergent_exchange, 0)
                direction = "SHORT" if div_rate > cross_mean else "LONG"
                entry = row["close"]
                tp_mult = 1 + 0.02 if direction == "LONG" else 1 - 0.02
                sl_mult = 1 - 0.015 if direction == "LONG" else 1 + 0.015
                score = min(78, int(45 + max_divergence * 15))
                confidence = min(0.72, 0.40 + max_divergence * 0.12)

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction=direction,
                    entry_price=entry,
                    take_profit=entry * tp_mult,
                    stop_loss=entry * sl_mult,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "single_exchange_divergence_arb",
                        "divergent_exchange": divergent_exchange,
                        "divergence_sigma": max_divergence,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        funding_cols = [
            "binance_funding",
            "bybit_funding",
            "okx_funding",
            "deribit_funding",
        ]

        df["funding_cross_mean"] = df[funding_cols].mean(axis=1)
        df["funding_cross_std"] = df[funding_cols].std(axis=1).replace(0, 0.0001)

        for col in funding_cols:
            div_col = f"{col}_divergence"
            df[div_col] = abs(df[col] - df["funding_cross_mean"]) / df[
                "funding_cross_std"
            ].replace(0, np.nan)
            df[div_col] = df[div_col].fillna(0)

        div_cols = [f"{c}_divergence" for c in funding_cols]
        df["max_funding_divergence"] = df[div_cols].max(axis=1)

        def get_max_div_exch(row):
            vals = {c.replace("_divergence", ""): row[c] for c in div_cols}
            return max(vals.items(), key=lambda x: x[1])[0] if vals else ""

        df["divergent_exchange"] = df.apply(get_max_div_exch, axis=1)
        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = PerpetualFundingCrossExchangeArb()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
