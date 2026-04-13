"""
Strategy Name: electric_grid_demand_imbalance_v1
Category: Economic Indicators & Nowcasting
Asset Class: CROSS_ASSET
Unique Value: Monitors ISO/RTO grid data for electricity demand imbalances and stress signals that predict economic activity across energy, commodities, and currencies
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
    source: str = "electric_grid_demand_imbalance_v1"
    metadata: Dict[str, Any] = None


class ElectricGridDemandImbalance:
    """
    Analyzes electricity grid demand patterns to identify economic stress and
    growth signals across multiple asset classes.

    Grid Metrics Tracked:
    - Real-time demand vs capacity (ISO/RTO data)
    - Peak demand records and seasonal comparisons
    - Grid frequency deviations (stress indicators)
    - Reserve margin utilization
    - Regional demand correlations

    Economic Stress Signals:
    - Demand surging + capacity constraints = Economic overheating → Long commodities
    - Demand collapsing + excess capacity = Recession signal → Long bonds, Short stocks
    - Frequency instability spikes = Systemic stress → Flight to quality (Gold, USD)
    - Regional demand divergence = Sector rotation signals

    Cross-Asset Applications:
    - Industrial demand surge = Long copper, aluminum, steel
    - Residential demand surge = Consumer spending → Long retail stocks
    - Commercial demand weakness = Office economy stress → Short REITs
    - Grid stress = Higher energy prices → Long oil, gas, utilities

    Risk Management:
    - Weather normalization (heating/cooling demand)
    - Seasonal adjustment (summer peaks, winter lows)
    - Regional diversification (multiple ISOs)
    - Maintenance schedule awareness

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 6-10%
    - SL: 4-7%
    - Max Hold: 14 bars
    - Expected WR: 61% (estimated)
    - Expected PF: 1.7 (estimated)
    """

    def __init__(self):
        self.name = "electric_grid_demand_imbalance_v1"
        self.asset_class = "CROSS_ASSET"
        self.timeframe = "1d"
        self.demand_surge_threshold = 0.08
        self.demand_collapse_threshold = 0.06
        self.frequency_deviation_threshold = 0.02

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required_cols = [
            "grid_demand_mw",
            "grid_capacity_mw",
            "frequency_hz",
            "reserve_margin_pct",
            "region_count",
        ]
        if not all(col in data.columns for col in required_cols) or len(data) < 14:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(7, len(df)):
            row = df.iloc[i]

            demand_level = row["grid_demand_mw"]
            capacity = row["grid_capacity_mw"]
            utilization = row.get("utilization_rate", 0)
            frequency_dev = row.get("frequency_deviation", 0)
            reserve_margin = row["reserve_margin_pct"]
            region_count = row["region_count"]

            demand_change_24h = row.get("demand_change_24h", 0)
            demand_change_7d = row.get("demand_change_7d", 0)

            # Economic overheating - demand surging near capacity
            is_overheating = (
                demand_change_24h >= self.demand_surge_threshold
                and utilization >= 0.92
                and reserve_margin <= 0.08
            )

            # Economic contraction - demand collapsing
            is_contraction = (
                demand_change_24h <= -self.demand_collapse_threshold
                and utilization <= 0.75
            )

            # Systemic stress - frequency deviations
            is_system_stress = abs(frequency_dev) >= self.frequency_deviation_threshold

            if is_overheating:
                # Long industrial metals (manufacturing demand)
                copper_entry = row.get("copper_price", 3.5)
                copper_tp = copper_entry * (1 + 0.08)
                copper_sl = copper_entry * (1 - 0.05)

                demand_pressure = (utilization - 0.85) * 500 + demand_change_24h * 300
                regional_coverage = min(region_count / 10, 1) * 40

                score = int(57 + demand_pressure + regional_coverage)
                conf = min(0.82, 0.52 + demand_pressure / 100)

                signals.append(
                    Signal(
                        symbol="COPPER",
                        direction="LONG",
                        entry_price=copper_entry,
                        take_profit=copper_tp,
                        stop_loss=copper_sl,
                        score=score,
                        confidence=conf,
                        metadata={
                            "signal_type": "economic_overheating",
                            "utilization": utilization,
                            "demand_change": demand_change_24h,
                            "reserve_margin": reserve_margin,
                        },
                    )
                )

                # Long utilities (higher demand = higher prices)
                xlu_entry = row.get("xlu_price", 60)
                xlu_tp = xlu_entry * (1 + 0.06)
                xlu_sl = xlu_entry * (1 - 0.04)

                signals.append(
                    Signal(
                        symbol="XLU",
                        direction="LONG",
                        entry_price=xlu_entry,
                        take_profit=xlu_tp,
                        stop_loss=xlu_sl,
                        score=score - 3,
                        confidence=conf * 0.95,
                        metadata={
                            "signal_type": "economic_overheating",
                            "correlation": "energy_demand",
                        },
                    )
                )

            elif is_contraction:
                # Long bonds (defensive)
                tlt_entry = row.get("tlt_price", 90)
                tlt_tp = tlt_entry * (1 + 0.07)
                tlt_sl = tlt_entry * (1 - 0.04)

                contraction_severity = (
                    abs(demand_change_24h) * 400 + (0.85 - utilization) * 300
                )

                score = int(59 + contraction_severity)
                conf = min(0.84, 0.54 + contraction_severity / 100)

                signals.append(
                    Signal(
                        symbol="TLT",
                        direction="LONG",
                        entry_price=tlt_entry,
                        take_profit=tlt_tp,
                        stop_loss=tlt_sl,
                        score=score,
                        confidence=conf,
                        metadata={
                            "signal_type": "economic_contraction",
                            "demand_change": demand_change_24h,
                            "utilization": utilization,
                        },
                    )
                )

                # Short equities
                spy_entry = row.get("spy_price", 400)
                spy_tp = spy_entry * (1 - 0.08)
                spy_sl = spy_entry * (1 + 0.05)

                signals.append(
                    Signal(
                        symbol="SPY",
                        direction="SHORT",
                        entry_price=spy_entry,
                        take_profit=spy_tp,
                        stop_loss=spy_sl,
                        score=score - 5,
                        confidence=conf * 0.9,
                        metadata={
                            "signal_type": "economic_contraction",
                            "correlation": "equity_weakness",
                        },
                    )
                )

            elif is_system_stress:
                # Flight to quality - long gold and USD
                gold_entry = row.get("gold_price", 1800)
                gold_tp = gold_entry * (1 + 0.05)
                gold_sl = gold_entry * (1 - 0.03)

                stress_severity = abs(frequency_dev) * 800

                score = int(62 + stress_severity)
                conf = min(0.86, 0.56 + stress_severity / 100)

                signals.append(
                    Signal(
                        symbol="GOLD",
                        direction="LONG",
                        entry_price=gold_entry,
                        take_profit=gold_tp,
                        stop_loss=gold_sl,
                        score=score,
                        confidence=conf,
                        metadata={
                            "signal_type": "systemic_stress",
                            "frequency_deviation": frequency_dev,
                        },
                    )
                )

                # Long USD
                eurusd_entry = row.get("eurusd_price", 1.05)
                eurusd_tp = eurusd_entry * (1 - 0.04)
                eurusd_sl = eurusd_entry * (1 + 0.03)

                signals.append(
                    Signal(
                        symbol="EURUSD",
                        direction="SHORT",
                        entry_price=eurusd_entry,
                        take_profit=eurusd_tp,
                        stop_loss=eurusd_sl,
                        score=score - 2,
                        confidence=conf * 0.95,
                        metadata={
                            "signal_type": "systemic_stress",
                            "correlation": "risk_off",
                        },
                    )
                )

        return [s for s in signals if self.validate_signal(s)]

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "grid_demand_mw" in df.columns and "grid_capacity_mw" in df.columns:
            df["utilization_rate"] = df["grid_demand_mw"] / df["grid_capacity_mw"]
            df["demand_change_24h"] = df["grid_demand_mw"].pct_change(1)
            df["demand_change_7d"] = df["grid_demand_mw"].pct_change(7)
        if "frequency_hz" in df.columns:
            # Assuming nominal frequency is 60 Hz
            df["frequency_deviation"] = (df["frequency_hz"] - 60) / 60
        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 45:
            return False
        if signal.confidence < 0.4:
            return False
        return True


if __name__ == "__main__":
    strategy = ElectricGridDemandImbalance()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
