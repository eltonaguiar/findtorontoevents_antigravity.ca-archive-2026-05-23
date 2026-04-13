"""
Strategy Name: liquidation_heatmap_zone_mapper_v1
Category: Crypto / Microstructure
Asset Class: CRYPTO
Unique Value: Maps leverage concentration zones from liquidation heatmap data for cascade prediction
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
    source: str = "liquidation_heatmap_zone_mapper_v1"
    metadata: Dict[str, Any] = None


class LiquidationHeatmapZoneMapper:
    """
    Maps liquidation heatmap data from Binance and Bybit to identify leverage
    concentration zones where cascading liquidations become likely.

    The heatmap shows aggregated open interest density at different price levels.
    Dense clusters indicate where many traders have their stop-outs / liquidations.

    Zone Classification:
    - DANGER ZONE: High long liq density above current price (price up → mass long liquidations down)
    - SUPPORT ZONE: High short liq density below current price (price down → mass short liquidations up)
    - NEUTRAL: Evenly distributed or sparse liquidity

    Cascade Mechanics:
    - When price approaches a dense zone, initial liquidations push price further into the zone
    - Each liquidation fuels more liquidations (positive feedback loop)
    - Zones with >$50M aggregate liquidation value are considered "cascade capable"

    Entry Logic:
    - SHORT when price enters a dense long-liquidation zone above market (ride the cascade down after bounce fails)
    - LONG when price hits a dense short-liquidation zone below market (catch the squeeze bounce)
    - CONFIRMATION REQUIRED: Actual liquidation events must be observed (liq_flow column increasing)
    - Distance-weighted score: closer zones = higher probability of immediate trigger

    Backtest Parameters:
    - Timeframe: 15m (heatmap resolution)
    - TP: 2% (next zone level)
    - SL: 1% (opposite zone boundary)
    - Max Hold: 24 bars
    - Expected WR: 67% (estimated)
    - Expected PF: 2.0 (estimated)
    """

    def __init__(self):
        self.name = "liquidation_heatmap_zone_mapper_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "15m"
        self.zone_density_min = 50_000_000
        self.cascade_trigger_distance = 0.005
        self.liq_flow_confirm_bars = 2

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required = {
            "close",
            "nearest_long_liq_zone",
            "nearest_short_liq_zone",
            "long_liq_zone_density",
            "short_liq_zone_density",
            "long_liq_distance_pct",
            "short_liq_distance_pct",
            "active_liq_flow_1h",
        }
        if not required.issubset(set(data.columns)) or len(data) < 96:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.liq_flow_confirm_bars + 5, len(df)):
            row = df.iloc[i]

            current_price = row["close"]
            long_liq_density = row["long_liq_zone_density"]
            short_liq_density = row["short_liq_zone_density"]
            long_dist = row["long_liq_distance_pct"]
            short_dist = row["short_liq_distance_pct"]
            active_liq = row["active_liq_flow_1h"]

            prev_liq_flows = (
                df["active_liq_flow_1h"].iloc[i - self.liq_flow_confirm_bars : i].values
            )
            liq_accelerating = (
                all(
                    prev_liq_flows[j] < prev_liq_flows[j + 1] * 0.8
                    for j in range(len(prev_liq_flows) - 1)
                )
                if len(prev_liq_flows) > 1
                else False
            )

            entering_long_liq_zone = (
                long_liq_density >= self.zone_density_min
                and long_dist <= self.cascade_trigger_distance
                and long_dist > 0
            )

            entering_short_liq_zone = (
                short_liq_density >= self.zone_density_min
                and short_dist <= self.cascade_trigger_distance
                and short_dist > 0
            )

            if entering_long_liq_zone and liq_accelerating:
                entry = current_price
                zone_target = row.get("nearest_long_liq_zone", entry * 0.98)
                tp = zone_target if zone_target < entry else entry * 0.98
                opposite_zone = row.get("nearest_short_liq_zone", entry * 1.01)
                sl = opposite_zone if opposite_zone > entry else entry * 1.01

                density_log = np.log10(max(long_liq_density, 1))
                proximity_boost = (
                    (self.cascade_trigger_distance - long_dist)
                    / self.cascade_trigger_distance
                    * 20
                )
                flow_boost = min(active_liq / 1_000_000, 15)
                score = min(
                    92, int(53 + density_log * 5 + proximity_boost + flow_boost)
                )
                confidence = min(0.86, 0.48 + proximity_boost / 100 + flow_boost / 80)

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "zone_type": "long_liquidation_cascade",
                        "zone_density_usd": long_liq_density,
                        "distance_to_zone_pct": long_dist,
                        "active_liq_flow": active_liq,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif entering_short_liq_zone and liq_accelerating:
                entry = current_price
                zone_target = row.get("nearest_short_liq_zone", entry * 1.02)
                tp = zone_target if zone_target > entry else entry * 1.02
                opposite_zone = row.get("nearest_long_liq_zone", entry * 0.99)
                sl = opposite_zone if opposite_zone < entry else entry * 0.99

                density_log = np.log10(max(short_liq_density, 1))
                proximity_boost = (
                    (self.cascade_trigger_distance - short_dist)
                    / self.cascade_trigger_distance
                    * 18
                )
                score = min(89, int(51 + density_log * 4.5 + proximity_boost))
                confidence = min(0.83, 0.46 + proximity_boost / 110)

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "zone_type": "short_liquidation_squeeze",
                        "zone_density_usd": short_liq_density,
                        "distance_to_zone_pct": short_dist,
                        "active_liq_flow": active_liq,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "long_liq_zone_density" in df.columns:
            df["long_density_ma"] = (
                df["long_liq_zone_density"].rolling(window=24).mean()
            )
            df["long_density_zscore"] = (
                (df["long_liq_zone_density"] - df["long_density_ma"].shift(1))
                / df["long_liq_zone_density"]
                .rolling(24)
                .std()
                .shift(1)
                .replace(0, np.nan)
            ).fillna(0)

        if "short_liq_zone_density" in df.columns:
            df["short_density_ma"] = (
                df["short_liq_zone_density"].rolling(window=24).mean()
            )
            df["short_density_zscore"] = (
                (df["short_liq_zone_density"] - df["short_density_ma"].shift(1))
                / df["short_liq_zone_density"]
                .rolling(24)
                .std()
                .shift(1)
                .replace(0, np.nan)
            ).fillna(0)

        if "active_liq_flow_1h" in df.columns:
            df["liq_flow_ma"] = df["active_liq_flow_1h"].rolling(window=12).mean()
            df["liq_flow_ratio"] = df["active_liq_flow_1h"] / df["liq_flow_ma"].replace(
                0, np.nan
            )
            df["liq_flow_ratio"] = df["liq_flow_ratio"].fillna(1.0)

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = LiquidationHeatmapZoneMapper()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
