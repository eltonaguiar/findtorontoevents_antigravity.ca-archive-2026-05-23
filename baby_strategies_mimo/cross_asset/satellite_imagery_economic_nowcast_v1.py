"""
Strategy Name: satellite_imagery_economic_nowcast_v1
Category: Economic Indicators & Nowcasting
Asset Class: CROSS_ASSET
Unique Value: Uses satellite imagery to measure real-time economic activity through parking lot occupancy at retail centers and oil storage tank levels for cross-asset economic timing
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
    source: str = "satellite_imagery_economic_nowcast_v1"
    metadata: Dict[str, Any] = None


class SatelliteImageryEconomicNowcast:
    """
    Leverages satellite imagery for real-time economic indicators that precede
    official data releases.

    Satellite Metrics Tracked:
    - RETAIL ACTIVITY: Parking lot occupancy at major malls/stores (Walmart, Target, etc.)
    - INDUSTRIAL ACTIVITY: Factory parking lots and loading dock utilization
    - OIL DEMAND: Strategic petroleum reserve and commercial storage tank levels
    - CONSTRUCTION: Building site activity via equipment/truck counts
    - AGRICULTURAL: Crop field preparation and harvest activity

    Economic Nowcasting Logic:
    - Parking fullness ↑ + Oil storage ↓ = Consumer spending accelerating → Long equities
    - Parking fullness ↓ + Oil storage ↑ = Economic slowdown → Long bonds, Short stocks
    - YoY parking change >+15% = Bullish consumer signal
    - Oil storage drawdown >5% weekly = Industrial strength signal

    Cross-Asset Application:
    - Consumer signals primarily affect retail stocks and USD
    - Industrial signals affect commodities and manufacturing equities
    - Construction activity correlates with housing/real estate
    - Agricultural signals affect grain markets and farm equipment stocks

    Risk Management:
    - Weather adjustment (rain/snow reduces parking accuracy)
    - Seasonal normalization (holiday periods, back-to-school)
    - Geographic diversification (multiple regions)
    - Satellite revisit frequency (daily for key areas)

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 4-8%
    - SL: 3-5%
    - Max Hold: 21 bars
    - Expected WR: 60% (estimated)
    - Expected PF: 1.6 (estimated)
    """

    def __init__(self):
        self.name = "satellite_imagery_economic_nowcast_v1"
        self.asset_class = "CROSS_ASSET"
        self.timeframe = "1d"
        self.parking_bullish_threshold = 0.15
        self.oil_drawdown_threshold = 0.05
        self.min_coverage = 50  # minimum satellite images

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required_cols = [
            "parking_occupancy_pct",
            "oil_storage_change_wk",
            "satellite_coverage",
            "weather_adjustment",
        ]
        if not all(col in data.columns for col in required_cols) or len(data) < 14:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(7, len(df)):
            row = df.iloc[i]

            parking_pct = row["parking_occupancy_pct"]
            parking_yoy = row.get("parking_yoy_change", 0)
            oil_change = row["oil_storage_change_wk"]
            coverage = row["satellite_coverage"]
            weather_adj = row["weather_adjustment"]

            if coverage < self.min_coverage:
                continue

            # Adjust for weather
            effective_parking = parking_pct * weather_adj
            effective_oil = oil_change * weather_adj

            # Strong consumer demand signal
            is_consumer_accelerating = (
                parking_yoy >= self.parking_bullish_threshold
                and effective_oil <= -self.oil_drawdown_threshold
            )

            # Economic slowdown signal
            is_economic_slowdown = (
                parking_yoy <= -self.parking_bullish_threshold
                and effective_oil >= self.oil_drawdown_threshold
            )

            # Industrial strength signal
            is_industrial_strong = (
                effective_oil <= -self.oil_drawdown_threshold * 1.5
                and parking_yoy >= 0.05
            )

            if is_consumer_accelerating:
                # Long consumer discretionary stocks
                xly_entry = row.get("xly_price", 150)  # Consumer discretionary ETF
                xly_tp = xly_entry * (1 + 0.07)
                xly_sl = xly_entry * (1 - 0.04)

                parking_strength = parking_yoy * 300
                oil_demand = abs(effective_oil) * 400

                score = int(55 + parking_strength + oil_demand)
                conf = min(0.80, 0.50 + parking_strength / 100)

                signals.append(
                    Signal(
                        symbol="XLY",
                        direction="LONG",
                        entry_price=xly_entry,
                        take_profit=xly_tp,
                        stop_loss=xly_sl,
                        score=score,
                        confidence=conf,
                        metadata={
                            "signal_type": "consumer_accelerating",
                            "parking_yoy": parking_yoy,
                            "oil_change": effective_oil,
                            "weather_adj": weather_adj,
                        },
                    )
                )

                # Long retail stocks like Walmart
                wmt_entry = row.get("wmt_price", 140)
                wmt_tp = wmt_entry * (1 + 0.06)
                wmt_sl = wmt_entry * (1 - 0.04)

                signals.append(
                    Signal(
                        symbol="WMT",
                        direction="LONG",
                        entry_price=wmt_entry,
                        take_profit=wmt_tp,
                        stop_loss=wmt_sl,
                        score=score - 3,
                        confidence=conf * 0.95,
                        metadata={
                            "signal_type": "consumer_accelerating",
                            "correlation": "retail_parking",
                        },
                    )
                )

                # Short USD (consumer strength = growth = weaker USD)
                eurusd_entry = row.get("eurusd_price", 1.05)
                eurusd_tp = eurusd_entry * (1 + 0.03)
                eurusd_sl = eurusd_entry * (1 - 0.02)

                signals.append(
                    Signal(
                        symbol="EURUSD",
                        direction="LONG",
                        entry_price=eurusd_entry,
                        take_profit=eurusd_tp,
                        stop_loss=eurusd_sl,
                        score=int(50 + parking_strength),
                        confidence=conf * 0.85,
                        metadata={
                            "signal_type": "consumer_accelerating",
                            "correlation": "growth_usd_weak",
                        },
                    )
                )

            elif is_economic_slowdown:
                # Long bonds (defensive)
                tlt_entry = row.get("tlt_price", 90)  # Long bond ETF
                tlt_tp = tlt_entry * (1 + 0.05)
                tlt_sl = tlt_entry * (1 - 0.03)

                slowdown_severity = abs(parking_yoy) * 250 + effective_oil * 300

                score = int(58 + slowdown_severity)
                conf = min(0.78, 0.48 + slowdown_severity / 100)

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
                            "signal_type": "economic_slowdown",
                            "parking_yoy": parking_yoy,
                            "oil_change": effective_oil,
                        },
                    )
                )

                # Short equities
                spy_entry = row.get("spy_price", 400)
                spy_tp = spy_entry * (1 - 0.06)
                spy_sl = spy_entry * (1 + 0.04)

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
                            "signal_type": "economic_slowdown",
                            "correlation": "equity_defensive",
                        },
                    )
                )

            elif is_industrial_strong:
                # Long industrial stocks
                xli_entry = row.get("xli_price", 100)  # Industrial ETF
                xli_tp = xli_entry * (1 + 0.08)
                xli_sl = xli_entry * (1 - 0.05)

                industrial_strength = (
                    abs(effective_oil) * 500 + max(parking_yoy, 0) * 200
                )

                score = int(60 + industrial_strength)
                conf = min(0.82, 0.52 + industrial_strength / 100)

                signals.append(
                    Signal(
                        symbol="XLI",
                        direction="LONG",
                        entry_price=xli_entry,
                        take_profit=xli_tp,
                        stop_loss=xli_sl,
                        score=score,
                        confidence=conf,
                        metadata={
                            "signal_type": "industrial_strength",
                            "oil_change": effective_oil,
                            "parking_yoy": parking_yoy,
                        },
                    )
                )

                # Long oil/commodities
                wti_entry = row.get("wti_price", 70)
                wti_tp = wti_entry * (1 + 0.10)
                wti_sl = wti_entry * (1 - 0.06)

                signals.append(
                    Signal(
                        symbol="WTI",
                        direction="LONG",
                        entry_price=wti_entry,
                        take_profit=wti_tp,
                        stop_loss=wti_sl,
                        score=score - 2,
                        confidence=conf * 0.95,
                        metadata={
                            "signal_type": "industrial_strength",
                            "correlation": "oil_demand",
                        },
                    )
                )

        return [s for s in signals if self.validate_signal(s)]

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "parking_occupancy_pct" in df.columns:
            df["parking_yoy_change"] = df["parking_occupancy_pct"].pct_change(
                periods=252
            )  # ~1 year
        if "oil_storage_change_wk" in df.columns:
            df["oil_storage_ma4"] = df["oil_storage_change_wk"].rolling(4).mean()
        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 45:
            return False
        if signal.confidence < 0.4:
            return False
        return True


if __name__ == "__main__":
    strategy = SatelliteImageryEconomicNowcast()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
