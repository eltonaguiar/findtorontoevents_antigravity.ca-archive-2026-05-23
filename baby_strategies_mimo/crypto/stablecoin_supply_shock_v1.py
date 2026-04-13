"""
Strategy Name: stablecoin_supply_shock_v1
Category: Crypto / CrossAsset
Asset Class: CRYPTO
Unique Value: Detects sudden stablecoin supply changes as leading indicator for crypto liquidity shifts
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
    source: str = "stablecoin_supply_shock_v1"
    metadata: Dict[str, Any] = None


class StablecoinSupplyShock:
    """
    Monitors sudden changes in USDT, USDC, DAI, and BUSD total supply as a
    leading indicator of crypto market liquidity conditions.

    Supply Dynamics:
    - MINTING SHOCK: Sudden increase in total stablecoin supply (>3% in 7 days)
      → New dry powder entering market → BULLISH (capital waiting to deploy)
    - BURN/REDEMPTION SHOCK: Sudden decrease in supply (>2.5% in 7 days)
      → Capital exiting crypto ecosystem → BEARISH (liquidity withdrawal)
    - ROTATION: One stable declining while another increases (exchange preference shift)

    The edge comes from timing:
    - Stablecoin supply changes LEAD price changes by 1-4 weeks on average
    - Large mints during dips = smart money bottom-fishing signal
    - Large redemptions at highs = early distribution signal
    - Net stablecoin growth rate vs crypto market cap growth = liquidity ratio

    Entry Logic:
    - LONG when net stablecoin supply grows >5% over 14d AND price is flat/down
      (dry powder accumulating before deployment)
    - SHORT when net stablecoin supply declines >3% over 14d while price is up
      (liquidity leaving while prices still elevated)
    - STRONG LONG: USDC + DAI (regulated stables) growing while USDT flat/declining
      (institutional capital entering vs retail exiting)
    - Score weighted by supply shock magnitude, multi-stablecoin agreement, and timing

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 7%
    - SL: 4%
    - Max Hold: 21 bars
    - Expected WR: 63% (estimated)
    - Expected PF: 1.92 (estimated)
    """

    def __init__(self):
        self.name = "stablecoin_supply_shock_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1d"
        self.stables = ["usdt_supply", "usdc_supply", "dai_supply"]
        self.mint_shock_threshold = 0.05
        self.burn_shock_threshold = -0.03
        self.shock_window_days = 14

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        stable_cols = [s for s in self.stables if s in data.columns]
        if len(stable_cols) < 2 or len(data) < 60:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.shock_window_days + 5, len(df)):
            row = df.iloc[i]

            net_change_14d = row.get("net_stable_change_14d", 0)
            regulated_change = row.get("regulated_stable_change_14d", 0)
            usdt_change = row.get("usdt_change_14d", 0)
            price_change_14d = row.get("price_change_14d", 0)
            stable_mcap_ratio = row.get("stable_to_crypto_ratio", 0)

            stables_growing = sum(
                1
                for s in self.stables
                if s in df.columns
                and row.get(f"{s.split('_')[0]}_change_14d", 0) > 0.01
            )

            is_mint_shock = net_change_14d > self.mint_shock_threshold
            is_burn_shock = net_change_14d < self.burn_shock_threshold

            is_divergent_long = (
                is_mint_shock and price_change_14d < 0.02 and regulated_change > 0.02
            )

            is_divergent_short = is_burn_shock and price_change_14d > 0.02

            is_institutional_rotation = regulated_change > 0.04 and usdt_change < -0.01

            if is_divergent_long or is_institutional_rotation:
                entry = row["close"]
                tp = entry * (1 + 0.07)
                sl = entry * (1 - 0.04)

                shock_intensity = (net_change_14d - self.mint_shock_threshold) * 600
                breadth_boost = stables_growing * 5
                institutional_bonus = 10 if is_institutional_rotation else 0

                score = int(
                    min(91, 53 + shock_intensity + breadth_boost + institutional_bonus)
                )
                confidence = min(
                    0.84, 0.48 + net_change_14d / 2 + institutional_bonus / 30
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
                        "signal_type": "stablecoin_mint_shock",
                        "net_change_14d": net_change_14d,
                        "stables_growing": stables_growing,
                        "price_change_14d": price_change_14d,
                        "is_institutional_rotation": is_institutional_rotation,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif is_divergent_short:
                entry = row["close"]
                tp = entry * (1 - 0.06)
                sl = entry * (1 + 0.04)

                burn_severity = (
                    abs(net_change_14d) - abs(self.burn_shock_threshold)
                ) * 500
                score = int(min(84, 50 + burn_severity))
                confidence = min(0.77, 0.44 + burn_severity / 130)

                sig = Signal(
                    symbol=row.get("symbol", "BTC"),
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "signal_type": "stablecoin_burn_shock",
                        "net_change_14d": net_change_14d,
                        "price_change_14d": price_change_14d,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        present_stables = [s for s in self.stables if s in df.columns]

        if present_stables:
            df["total_stable"] = df[present_stables].sum(axis=1)
            df["net_stable_change_14d"] = df["total_stable"].pct_change(
                periods=self.shock_window_days
            )

            regulated_cols = [
                c for c in ["usdc_supply", "dai_supply"] if c in df.columns
            ]
            if regulated_cols:
                df["total_regulated"] = df[regulated_cols].sum(axis=1)
                df["regulated_stable_change_14d"] = df["total_regulated"].pct_change(
                    periods=self.shock_window_days
                )

        if "usdt_supply" in df.columns:
            df["usdt_change_14d"] = df["usdt_supply"].pct_change(
                periods=self.shock_window_days
            )

        if "close" in df.columns:
            df["price_change_14d"] = df["close"].pct_change(
                periods=self.shock_window_days
            )

        for stable in self.stables:
            prefix = stable.replace("_supply", "")
            change_col = f"{prefix}_change_14d"
            if stable in df.columns and change_col not in df.columns:
                df[change_col] = df[stable].pct_change(periods=self.shock_window_days)

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = StablecoinSupplyShock()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
