"""
Strategy Name: defi_tvl_sector_rotation_v1
Category: Crypto / CrossAsset
Asset Class: CRYPTO
Unique Value: Tracks TVL flows between DeFi sectors (DEX/lending/stablecoin/derivatives) for sector rotation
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
    source: str = "defi_tvl_sector_rotation_v1"
    metadata: Dict[str, Any] = None


class DeFiTVLSectorRotation:
    """
    Monitors Total Value Locked (TVL) flows across DeFi sub-sectors to detect
    capital rotation patterns that predict which protocol tokens will outperform.

    DeFi Sectors Tracked:
    - DEX (Uniswap, Curve, Balancer, etc.) - benefits from high volatility/trading
    - Lending (Aave, Compound, Morpho) - benefits from stable yields/carry trades
    - Stablecoin protocols (Maker, Liquidity, crvUSD) - benefits from risk-off
    - Derivatives (dYdX, GMX, Lyra) - benefits from speculative interest
    - Yield/LSDF (Lido, Rocket Pool, Pendle) - benefits from ETH-staking demand
    - Bridge/Cross-chain (LayerZero, Wormhole) - benefits from multi-chain activity

    Rotation Signals:
    - INTO DEX: DEX TVL growing >15% in 14d while lending flat → volatility expected → LONG DEX tokens
    - INTO LENDING: Lending TVL surging while DEX flat → yield-seeking behavior → LONG lender tokens
    - INTO YIELD: LSDF TVL accelerating → ETH staking narrative strengthening → LONG LSD tokens
    - OUT OF SECTOR: Sector TVL declining >10% with outflow acceleration → AVOID/SHORT sector leaders

    Cross-Sector Flow Analysis:
    - Net flow = inflow to one sector - outflow from another (zero-sum within DeFi)
    - Leading indicator: TVL changes often precede price changes by 3-7 days
    - Strongest signal: Money rotating FROM mature sectors TO emerging sectors

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 10%
    - SL: 6%
    - Max Hold: 14 bars
    - Expected WR: 59% (estimated)
    - Expected PF: 1.82 (estimated)
    """

    def __init__(self):
        self.name = "defi_tvl_sector_rotation_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1d"
        self.sectors = ["dex", "lending", "stablecoin", "derivatives", "lsdf", "bridge"]
        self.inflow_threshold = 0.15
        self.outflow_threshold = -0.10
        self.rotation_lookback = 14
        self.sector_token_map = {
            "dex": ["UNI", "CRV", "BAL"],
            "lending": ["AAVE", "COMP", "MKR"],
            "stablecoin": ["MKR", "FXS"],
            "derivatives": ["DYDX", "GMX", "LYRA"],
            "lsdf": ["LDO", "RPL", "PENDLE"],
            "bridge": ["STG", "ZRO"],
        }

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        tvl_cols = [f"tvl_{s}" for s in self.sectors if f"tvl_{s}" in data.columns]
        if len(tvl_cols) < 4 or len(data) < 60:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.rotation_lookback + 5, len(df)):
            row = df.iloc[i]
            symbol = row.get("symbol", "")

            best_inflow_sector = None
            best_inflow_pct = -999
            worst_outflow_sector = None
            worst_outflow_pct = 999

            for sector in self.sectors:
                change_col = f"tvl_{sector}_change_{self.rotation_lookback}d"
                if change_col in df.columns:
                    change_val = row.get(change_col, 0)
                    if change_val > best_inflow_pct:
                        best_inflow_pct = change_val
                        best_inflow_sector = sector
                    if change_val < worst_outflow_pct:
                        worst_outflow_pct = change_val
                        worst_outflow_sector = sector

            symbol_belongs_to_best = symbol in self.sector_token_map.get(
                best_inflow_sector, []
            )
            symbol_belongs_to_worst = symbol in self.sector_token_map.get(
                worst_outflow_sector, []
            )

            if (
                best_inflow_sector
                and best_inflow_pct >= self.inflow_threshold
                and symbol_belongs_to_best
            ):
                entry = row["close"]
                tp = entry * (1 + 0.10)
                sl = entry * (1 - 0.06)

                inflow_strength = (best_inflow_pct - self.inflow_threshold) * 150
                sector_rank = (
                    list(self.sectors).index(best_inflow_sector)
                    if best_inflow_sector in self.sectors
                    else 3
                )

                other_sectors_weak = sum(
                    1
                    for s in self.sectors
                    if s != best_inflow_sector
                    and row.get(f"tvl_{s}_change_{self.rotation_lookback}d", 0) < 0.02
                )
                breadth_bonus = other_sectors_weak * 3

                score = int(min(90, 52 + inflow_strength + breadth_bonus))
                confidence = min(0.81, 0.46 + best_inflow_pct / 3 + breadth_bonus / 18)

                sig = Signal(
                    symbol=symbol,
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "sector_rotation_inflow",
                        "target_sector": best_inflow_sector,
                        "sector_tvl_change_pct": best_inflow_pct,
                        "weak_sectors_count": other_sectors_weak,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif (
                worst_outflow_sector
                and worst_outflow_pct <= self.outflow_threshold
                and symbol_belongs_to_worst
            ):
                entry = row["close"]
                tp = entry * (1 - 0.08)
                sl = entry * (1 + 0.055)

                outflow_severity = (
                    abs(worst_outflow_pct) - abs(self.outflow_threshold)
                ) * 120
                score = int(min(83, 49 + outflow_severity))
                confidence = min(0.75, 0.43 + outflow_severity / 140)

                sig = Signal(
                    symbol=symbol,
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "sector_rotation_outflow",
                        "exiting_sector": worst_outflow_sector,
                        "sector_tvl_change_pct": worst_outflow_pct,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        for sector in self.sectors:
            col = f"tvl_{sector}"
            if col in df.columns:
                change_col = f"{col}_change_{self.rotation_lookback}d"
                df[change_col] = df[col].pct_change(periods=self.rotation_lookback)
                accel_col = f"{col}_acceleration"
                df[accel_col] = df[change_col].diff()

        tvl_cols_present = [
            f"tvl_{s}" for s in self.sectors if f"tvl_{s}" in df.columns
        ]
        if len(tvl_cols_present) >= 3:
            df["total_defi_tvl"] = df[tvl_cols_present].sum(axis=1)
            df["total_defi_tvl_change"] = df["total_defi_tvl"].pct_change(
                periods=self.rotation_lookback
            )

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = DeFiTVLSectorRotation()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
