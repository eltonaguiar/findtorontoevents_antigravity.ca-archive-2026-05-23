"""
Strategy Name: l2_bridge_flow_divergence_v1
Category: Crypto / OnChain
Asset Class: CRYPTO
Unique Value: Monitors cross-L2 bridge volume divergences to detect capital rotation between chains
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
    source: str = "l2_bridge_flow_divergence_v1"
    metadata: Dict[str, Any] = None


class L2BridgeFlowDivergence:
    """
    Analyzes cross-L2 bridge volumes (Arbitrum, Optimism, Base, zkSync, Starknet)
    to detect capital rotation patterns between Layer 2 networks.

    When bridge flows diverge significantly from their rolling averages, it signals:
    - Smart money rotating to/from specific ecosystems
    - Anticipation of chain-specific catalysts (airdrops, upgrades, TVL incentives)
    - Risk-on/off behavior at L2 level (bridging back to L1 = full derisk)

    Entry Logic:
    - LONG native L2 token (ARB/OP/STRK) when net inflow surges >2 sigma vs 30d avg
    - SHORT when sustained net outflow over 7d window with declining bridge depth
    - DIVERGENCE SIGNAL: Price moving opposite to bridge flow direction = mean revert setup
    - Cross-chain confirmation: same-direction flow on 3+ bridges = higher confidence

    Backtest Parameters:
    - Timeframe: 4h
    - TP: 5%
    - SL: 3%
    - Max Hold: 42 bars
    - Expected WR: 63% (estimated)
    - Expected PF: 1.85 (estimated)
    """

    def __init__(self):
        self.name = "l2_bridge_flow_divergence_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "4h"
        self.flow_sigma_threshold = 2.0
        self.divergence_lookback = 12
        self.confirmation_chains_needed = 2

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        bridge_cols = [
            c
            for c in data.columns
            if c.startswith("bridge_") and ("inflow" in c or "outflow" in c)
        ]
        if len(bridge_cols) < 4 or len(data) < 180:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(30, len(df)):
            row = df.iloc[i]

            inflow_surges = 0
            outflow_surges = 0
            total_net_flow = 0

            for chain in ["arbitrum", "optimism", "base", "zksync", "starknet"]:
                inflow_col = f"bridge_{chain}_inflow"
                outflow_col = f"bridge_{chain}_outflow"
                zscore_col = f"bridge_{chain}_net_zscore"

                if zscore_col in df.columns:
                    z = row.get(zscore_col, 0)
                    if z > self.flow_sigma_threshold:
                        inflow_surges += 1
                        total_net_flow += abs(z)
                    elif z < -self.flow_sigma_threshold:
                        outflow_surges += 1
                        total_net_flow -= abs(z)

            price_return = row.get("price_change_12h", 0)
            flow_direction = (
                1 if total_net_flow > 0 else -1 if total_net_flow < 0 else 0
            )
            price_direction = 1 if price_return > 0 else -1 if price_return < 0 else 0
            is_diverging = (
                flow_direction != 0
                and price_direction != 0
                and flow_direction != price_direction
            )

            if inflow_surges >= self.confirmation_chains_needed and is_diverging:
                entry = row["close"]
                tp = entry * (1 + 0.05)
                sl = entry * (1 - 0.03)
                divergence_mag = abs(total_net_flow - price_return * 10)
                score = min(91, int(56 + inflow_surges * 8 + divergence_mag * 2))
                confidence = min(0.84, 0.50 + inflow_surges * 0.10)

                sig = Signal(
                    symbol=row.get("symbol", "ARB"),
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "bridge_inflow_divergence",
                        "chains_confirming": inflow_surges,
                        "net_flow_zscore": total_net_flow,
                        "price_return": price_return,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif outflow_surges >= self.confirmation_chains_needed and is_diverging:
                entry = row["close"]
                tp = entry * (1 - 0.045)
                sl = entry * (1 + 0.03)
                score = min(87, int(54 + outflow_surges * 7 + divergence_mag * 1.8))
                confidence = min(0.80, 0.47 + outflow_surges * 0.09)

                sig = Signal(
                    symbol=row.get("symbol", "ARB"),
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "bridge_outflow_divergence",
                        "chains_confirming": outflow_surges,
                        "net_flow_zscore": total_net_flow,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        for chain in ["arbitrum", "optimism", "base", "zksync", "starknet"]:
            inflow_col = f"bridge_{chain}_inflow"
            outflow_col = f"bridge_{chain}_outflow"
            net_col = f"bridge_{chain}_net"
            zscore_col = f"bridge_{chain}_net_zscore"

            if inflow_col in df.columns and outflow_col in df.columns:
                df[net_col] = df[inflow_col] - df[outflow_col]
                df[zscore_col] = (
                    (df[net_col] - df[net_col].rolling(180).mean().shift(1))
                    / df[net_col].rolling(180).std().shift(1).replace(0, np.nan)
                ).fillna(0)

        if "close" in df.columns:
            df["price_change_12h"] = (
                df["close"].pct_change(periods=self.divergence_lookback) * 100
            )

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = L2BridgeFlowDivergence()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
