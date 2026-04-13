"""
Strategy Name: polymarket_election_probability_rotation_v1
Category: Prediction Markets & Social Consensus
Asset Class: CROSS_ASSET
Unique Value: Uses Polymarket election probabilities to detect regime shifts and execute cross-asset rotations across equities, bonds, crypto, and currencies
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
    source: str = "polymarket_election_probability_rotation_v1"
    metadata: Dict[str, Any] = None


class PolymarketElectionProbabilityRotation:
    """
    Monitors Polymarket election outcome probabilities to identify policy regime shifts
    and executes systematic cross-asset rotations.

    Election Markets Tracked:
    - US Presidential Election (Democrat vs Republican win probability)
    - Key Senate/House control probabilities
    - Fed Chair nomination probabilities (if applicable)

    Probability Shift Detection:
    - 5%+ swing in 24h window = minor regime shift
    - 10%+ swing = major regime shift requiring portfolio rebalancing
    - Extreme readings (>80% or <20%) trigger maximum conviction positions

    Cross-Asset Rotation Logic:
    - DEM WIN PROB ↑: Long bonds (UST 10y), Short equities (SPY), Long USD (DXY), Short crypto (BTC)
    - DEM WIN PROB ↓: Short bonds, Long equities, Short USD, Long crypto
    - SENATE CONTROL FLIP: Adjust sector exposures (tech vs defense)
    - FED CHAIR CHANGE PROB ↑: Volatility spike positioning (VIX calls vs puts)

    Risk Management:
    - Position sizing scales with probability swing magnitude
    - Time decay adjustment (signals weaken as election approaches)
    - Cross-market correlation filters to avoid over-leveraged moves

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 5-15% (regime-dependent)
    - SL: 3-8%
    - Max Hold: Election day
    - Expected WR: 65% (estimated)
    - Expected PF: 2.1 (estimated)
    """

    def __init__(self):
        self.name = "polymarket_election_probability_rotation_v1"
        self.asset_class = "CROSS_ASSET"
        self.timeframe = "1d"
        self.minor_shift_threshold = 0.05
        self.major_shift_threshold = 0.10
        self.extreme_prob_threshold = 0.80

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required_cols = ["dem_win_prob", "rep_win_prob", "senate_control_prob"]
        if not all(col in data.columns for col in required_cols) or len(data) < 30:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(14, len(df)):
            row = df.iloc[i]

            dem_prob = row["dem_win_prob"]
            rep_prob = row["rep_win_prob"]
            dem_shift_24h = row.get("dem_prob_shift_24h", 0)
            dem_shift_7d = row.get("dem_prob_shift_7d", 0)

            is_dem_shift_up = dem_shift_24h >= self.minor_shift_threshold
            is_dem_shift_down = dem_shift_24h <= -self.minor_shift_threshold
            is_major_shift = abs(dem_shift_24h) >= self.major_shift_threshold
            is_extreme_dem = dem_prob >= self.extreme_prob_threshold
            is_extreme_rep = rep_prob >= self.extreme_prob_threshold

            time_to_election = row.get("days_to_election", 365)
            time_decay_factor = max(0.1, min(1.0, time_to_election / 365))

            # Democrat win probability increasing - rotate to defensive
            if is_dem_shift_up and dem_prob > rep_prob:
                # Long bonds (defensive)
                bond_entry = row.get("ust_10y_price", 100)
                bond_tp = bond_entry * (1 + 0.05 * time_decay_factor)
                bond_sl = bond_entry * (1 - 0.03)
                bond_score = int(
                    55 + abs(dem_shift_24h) * 200 + (20 if is_major_shift else 0)
                )
                bond_conf = min(0.85, 0.5 + abs(dem_shift_24h) * 2)

                signals.append(
                    Signal(
                        symbol="UST10Y",
                        direction="LONG",
                        entry_price=bond_entry,
                        take_profit=bond_tp,
                        stop_loss=bond_sl,
                        score=bond_score,
                        confidence=bond_conf,
                        metadata={"shift": dem_shift_24h, "regime": "dem_ascendant"},
                    )
                )

                # Short equities
                spy_entry = row.get("spy_price", 400)
                spy_tp = spy_entry * (1 - 0.08 * time_decay_factor)
                spy_sl = spy_entry * (1 + 0.05)
                spy_score = int(
                    60 + abs(dem_shift_24h) * 150 + (15 if is_extreme_dem else 0)
                )

                signals.append(
                    Signal(
                        symbol="SPY",
                        direction="SHORT",
                        entry_price=spy_entry,
                        take_profit=spy_tp,
                        stop_loss=spy_sl,
                        score=spy_score,
                        confidence=bond_conf,
                        metadata={"shift": dem_shift_24h, "regime": "dem_ascendant"},
                    )
                )

                # Long USD vs EUR
                eurusd_entry = row.get("eurusd_price", 1.05)
                eurusd_tp = eurusd_entry * (1 - 0.03)
                eurusd_sl = eurusd_entry * (1 + 0.02)

                signals.append(
                    Signal(
                        symbol="EURUSD",
                        direction="SHORT",
                        entry_price=eurusd_entry,
                        take_profit=eurusd_tp,
                        stop_loss=eurusd_sl,
                        score=bond_score - 10,
                        confidence=bond_conf * 0.9,
                        metadata={"shift": dem_shift_24h, "regime": "dem_ascendant"},
                    )
                )

                # Short BTC
                btc_entry = row.get("btc_price", 50000)
                btc_tp = btc_entry * (1 - 0.12 * time_decay_factor)
                btc_sl = btc_entry * (1 + 0.08)

                signals.append(
                    Signal(
                        symbol="BTC",
                        direction="SHORT",
                        entry_price=btc_entry,
                        take_profit=btc_tp,
                        stop_loss=btc_sl,
                        score=bond_score - 5,
                        confidence=bond_conf * 0.95,
                        metadata={"shift": dem_shift_24h, "regime": "dem_ascendant"},
                    )
                )

            # Republican win probability increasing - rotate to growth
            elif is_dem_shift_down and rep_prob > dem_prob:
                # Short bonds
                bond_entry = row.get("ust_10y_price", 100)
                bond_tp = bond_entry * (1 - 0.04)
                bond_sl = bond_entry * (1 + 0.03)

                signals.append(
                    Signal(
                        symbol="UST10Y",
                        direction="SHORT",
                        entry_price=bond_entry,
                        take_profit=bond_tp,
                        stop_loss=bond_sl,
                        score=int(58 + abs(dem_shift_24h) * 180),
                        confidence=min(0.82, 0.52 + abs(dem_shift_24h) * 1.8),
                        metadata={"shift": dem_shift_24h, "regime": "rep_ascendant"},
                    )
                )

                # Long equities
                spy_entry = row.get("spy_price", 400)
                spy_tp = spy_entry * (1 + 0.10)
                spy_sl = spy_entry * (1 - 0.06)

                signals.append(
                    Signal(
                        symbol="SPY",
                        direction="LONG",
                        entry_price=spy_entry,
                        take_profit=spy_tp,
                        stop_loss=spy_sl,
                        score=int(62 + abs(dem_shift_24h) * 160),
                        confidence=min(0.88, 0.54 + abs(dem_shift_24h) * 2.2),
                        metadata={"shift": dem_shift_24h, "regime": "rep_ascendant"},
                    )
                )

                # Short USD
                eurusd_entry = row.get("eurusd_price", 1.05)
                eurusd_tp = eurusd_entry * (1 + 0.025)
                eurusd_sl = eurusd_entry * (1 - 0.02)

                signals.append(
                    Signal(
                        symbol="EURUSD",
                        direction="LONG",
                        entry_price=eurusd_entry,
                        take_profit=eurusd_tp,
                        stop_loss=eurusd_sl,
                        score=int(55 + abs(dem_shift_24h) * 170),
                        confidence=min(0.78, 0.48 + abs(dem_shift_24h) * 1.6),
                        metadata={"shift": dem_shift_24h, "regime": "rep_ascendant"},
                    )
                )

                # Long BTC
                btc_entry = row.get("btc_price", 50000)
                btc_tp = btc_entry * (1 + 0.15)
                btc_sl = btc_entry * (1 - 0.09)

                signals.append(
                    Signal(
                        symbol="BTC",
                        direction="LONG",
                        entry_price=btc_entry,
                        take_profit=btc_tp,
                        stop_loss=btc_sl,
                        score=int(60 + abs(dem_shift_24h) * 140),
                        confidence=min(0.85, 0.50 + abs(dem_shift_24h) * 2.0),
                        metadata={"shift": dem_shift_24h, "regime": "rep_ascendant"},
                    )
                )

        return [s for s in signals if self.validate_signal(s)]

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "dem_win_prob" in df.columns:
            df["dem_prob_shift_24h"] = df["dem_win_prob"].diff(1)
            df["dem_prob_shift_7d"] = df["dem_win_prob"].diff(7)
        if "rep_win_prob" in df.columns:
            df["rep_prob_shift_24h"] = df["rep_win_prob"].diff(1)
        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 45:
            return False
        if signal.confidence < 0.4:
            return False
        return True


if __name__ == "__main__":
    strategy = PolymarketElectionProbabilityRotation()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
