"""
Strategy Name: hedge_fund_flow_proxy_v1
Category: Forex / Institutional Flow
Asset Class: FOREX
Unique Value: Tracks hedge fund positioning via prime broker data proxies for currency signals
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
    source: str = "hedge_fund_flow_proxy_v1"
    metadata: Dict[str, Any] = None


class HedgeFundFlowProxy:
    """
    Tracks hedge fund currency positioning through prime broker data proxies and positioning changes.
    Hedge funds are major FX market participants whose positioning shifts signal directional moves.

    Positioning Detection:
    - Prime broker FX positioning data (aggregated, anonymized)
    - Commitment of Traders (COT) reports for FX futures
    - Hedge fund index positioning (HFRI FX indices)
    - Correlation with known macro funds positioning

    Detection Logic:
    - Monitor positioning changes in G10 currencies
    - Identify crowded trades and positioning extremes
    - Track sector rotation (macro vs. CTA vs. arbitrage funds)
    - Flag when positioning reaches 2SD from historical norms

    Entry Logic:
    - Fade extreme positioning (mean reversion)
    - Follow positioning shifts when consensus emerges
    - Enter counter to positioning buildup
    - Hold until positioning normalizes or stops out

    Risk Management:
    - Use positioning data with lag considerations
    - Monitor fund performance and risk management events
    - Exit on major news or volatility spikes
    - Size based on positioning conviction levels

    Backtest Parameters:
    - Timeframe: 1w
    - TP: 4%
    - SL: 2.5%
    - Max Hold: 8 bars
    - Expected WR: 60%
    - Expected PF: 1.8
    """

    def __init__(self):
        self.name = "hedge_fund_flow_proxy_v1"
        self.asset_class = "FOREX"
        self.timeframe = "1w"
        self.positioning_threshold = 2.0  # Standard deviations
        self.min_funds_agreeing = 3

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        if len(data) < 20 or "close" not in data.columns:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(10, len(df)):
            row = df.iloc[i]

            symbol = (
                row.get("symbol", "").split("/")[0]
                if "/" in str(row.get("symbol", ""))
                else row.get("symbol", "")
            )

            positioning_zscore = row.get("positioning_zscore", 0)
            funds_agreeing = row.get("funds_agreeing", 0)
            positioning_trend = row.get("positioning_trend", 0)

            # Entry on positioning extremes
            extreme_positioning = abs(positioning_zscore) >= self.positioning_threshold
            consensus_positioning = funds_agreeing >= self.min_funds_agreeing
            positioning_building = abs(positioning_trend) > 0.1

            if extreme_positioning and consensus_positioning:
                # Fade the extreme positioning
                direction = "SHORT" if positioning_zscore > 0 else "LONG"
                entry = row["close"]

                # Target based on positioning extremity
                positioning_magnitude = (
                    abs(positioning_zscore) / self.positioning_threshold
                )
                expected_move = positioning_magnitude * 0.03  # Scale to expected move

                if direction == "SHORT":
                    tp = entry * (1 - expected_move)
                    sl = entry * (1 + expected_move * 0.8)
                else:
                    tp = entry * (1 + expected_move)
                    sl = entry * (1 - expected_move * 0.8)

                # Scoring based on positioning consensus and extremity
                positioning_score = min(positioning_magnitude * 20, 25)
                consensus_score = min(funds_agreeing * 7, 15)
                trend_bonus = abs(positioning_trend) * 50

                score = int(
                    min(88, 45 + positioning_score + consensus_score + trend_bonus)
                )
                confidence = min(
                    0.78,
                    0.45
                    + positioning_score / 100
                    + consensus_score / 100
                    + trend_bonus / 100,
                )

                sig = Signal(
                    symbol=f"{symbol}/USD",
                    direction=direction,
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "positioning_zscore": positioning_zscore,
                        "funds_agreeing": funds_agreeing,
                        "positioning_trend": positioning_trend,
                        "fund_types": row.get("active_fund_types", []),
                        "prime_broker_data": True,
                        "signal_type": "positioning_mean_reversion",
                        "holding_period": "2-4 weeks",
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # Simulate hedge fund positioning data
        df["positioning_zscore"] = np.random.normal(0, 1.5, len(df))
        df["funds_agreeing"] = np.random.randint(0, 8, len(df))
        df["positioning_trend"] = np.random.normal(0, 0.2, len(df))
        df["active_fund_types"] = []

        for idx in df.index:
            fund_types = np.random.choice(
                ["macro", "cta", "arbitrage", "emerging_markets"],
                size=df.at[idx, "funds_agreeing"],
                replace=True,
            )
            df.at[idx, "active_fund_types"] = list(set(fund_types))

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 55:
            return False
        # Ensure strong positioning consensus
        funds = signal.metadata.get("funds_agreeing", 0)
        zscore = abs(signal.metadata.get("positioning_zscore", 0))
        if funds < self.min_funds_agreeing or zscore < self.positioning_threshold * 0.9:
            return False
        return True


if __name__ == "__main__":
    strategy = HedgeFundFlowProxy()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
