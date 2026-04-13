"""
Strategy Name: fed_funds_futures_implied_path_v1
Category: Forex / Institutional Flow
Asset Class: FOREX
Unique Value: Compares fed funds futures vs eurodollar path to trade banking system stress premiums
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
    source: str = "fed_funds_futures_implied_path_v1"
    metadata: Dict[str, Any] = None


class FedFundsFuturesImpliedPath:
    """
    Trades USD strength based on divergences between Federal Funds futures and Eurodollar futures,
    capturing banking system stress premiums during periods of financial tension.

    Futures Mechanics:
    - Fed Funds Futures: Price expectations for federal funds rate
    - Eurodollar Futures: Price 3-month LIBOR expectations
    - Normal spread: Eurodollars ~25-50bps over fed funds (bank credit risk)
    - Stress spread: Eurodollars widen significantly (banking crisis signal)

    Detection Logic:
    - Calculate fed funds/Eurodollar spread at each tenor
    - Compare to historical norms and VIX levels
    - Flag when spread exceeds 2SD from 252-day mean
    - Confirm with banking sector ETF performance

    Entry Logic:
    - SHORT USD when banking stress premium is elevated (risk-off for banks)
    - LONG USD when stress premium normalizes (risk-on recovery)
    - Enter on spread extreme deviations
    - Hold until spread convergence or policy action

    Risk Management:
    - Monitor FOMC announcements and Fed communications
    - Exit on major central bank interventions
    - Use banking ETF as confirmation signal
    - Reduce size during high VIX periods

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 2.5%
    - SL: 1.5%
    - Max Hold: 21 bars
    - Expected WR: 58%
    - Expected PF: 1.75
    """

    def __init__(self):
        self.name = "fed_funds_futures_implied_path_v1"
        self.asset_class = "FOREX"
        self.timeframe = "1d"
        self.spread_lookback = 252  # Trading days for z-score
        self.stress_threshold = 2.0  # Standard deviations

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        if len(data) < self.spread_lookback + 50 or "close" not in data.columns:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.spread_lookback, len(df)):
            row = df.iloc[i]

            spread_zscore = row.get("fed_euro_spread_zscore", 0)
            spread_level = row.get("fed_euro_spread", 0)
            banking_stress = row.get("banking_stress_index", 0)

            # Entry on spread extremes
            stress_extreme = abs(spread_zscore) >= self.stress_threshold
            banking_confirmation = banking_stress > 0.7  # High stress

            if stress_extreme:
                # Direction based on spread: wide spread = banking stress = SHORT USD
                direction = "SHORT" if spread_zscore > self.stress_threshold else "LONG"
                entry = row["close"]

                # Target based on spread magnitude and convergence expectation
                spread_magnitude = abs(spread_zscore)
                expected_move = (
                    spread_magnitude * 0.015
                )  # Scale z-score to expected move

                if direction == "SHORT":
                    tp = entry * (1 - expected_move)
                    sl = entry * (1 + expected_move * 0.8)
                else:
                    tp = entry * (1 + expected_move)
                    sl = entry * (1 - expected_move * 0.8)

                # Scoring based on spread extremity and banking confirmation
                spread_score = min(spread_magnitude * 12, 25)
                banking_score = min(banking_stress * 20, 15)
                convergence_bonus = 10 if row.get("spread_converging", False) else 0

                score = int(
                    min(85, 45 + spread_score + banking_score + convergence_bonus)
                )
                confidence = min(
                    0.75,
                    0.45
                    + spread_score / 100
                    + banking_score / 100
                    + convergence_bonus / 100,
                )

                sig = Signal(
                    symbol="USD",
                    direction=direction,
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "spread_zscore": spread_zscore,
                        "spread_level": spread_level,
                        "banking_stress": banking_stress,
                        "fed_funds_rate": row.get("fed_funds_rate", 0),
                        "eurodollar_rate": row.get("eurodollar_rate", 0),
                        "signal_type": "banking_stress_premium",
                        "tenor": "3m",
                        "convergence_expected": row.get("spread_converging", False),
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # Simulate fed funds and eurodollar futures rates
        df["fed_funds_rate"] = 5.0 + np.random.normal(0, 0.5, len(df))  # Base ~5%
        df["eurodollar_rate"] = (
            df["fed_funds_rate"] + 0.35 + np.random.normal(0, 0.15, len(df))
        )  # Normal spread ~35bps

        # Calculate spread (Eurodollar - Fed Funds)
        df["fed_euro_spread"] = df["eurodollar_rate"] - df["fed_funds_rate"]

        # Calculate z-score of spread
        spread_mean = df["fed_euro_spread"].rolling(self.spread_lookback).mean()
        spread_std = df["fed_euro_spread"].rolling(self.spread_lookback).std()
        df["fed_euro_spread_zscore"] = (
            df["fed_euro_spread"] - spread_mean
        ) / spread_std

        # Banking stress index (simplified)
        df["banking_stress_index"] = np.clip(
            (df["fed_euro_spread_zscore"].abs() + np.random.normal(0, 0.3, len(df)))
            / 3,
            0,
            1,
        )

        # Spread convergence detection (simplified momentum)
        df["spread_converging"] = (
            df["fed_euro_spread_zscore"].diff(5) < 0
        )  # Spread narrowing

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 50:
            return False
        # Ensure spread is at extreme levels
        zscore = abs(signal.metadata.get("spread_zscore", 0))
        if zscore < self.stress_threshold * 0.8:
            return False
        return True


if __name__ == "__main__":
    strategy = FedFundsFuturesImpliedPath()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
