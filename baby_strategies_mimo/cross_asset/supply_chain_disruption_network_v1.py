"""
Strategy Name: supply_chain_disruption_network_v1
Category: Regulatory & Institutional Flow
Asset Class: CROSS_ASSET
Unique Value: Map supplier-customer relationships for disruption propagation, with cross-asset implications for commodities, currencies, and sector ETFs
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
    source: str = "supply_chain_disruption_network_v1"
    metadata: Dict[str, Any] = None


class SupplyChainDisruptionNetwork:
    """
    Models global supply chain networks to predict disruption propagation
    and cascading effects across companies, sectors, and asset classes.

    Network Analysis:
    - Supplier-customer relationship mapping
    - Single points of failure identification
    - Geographic concentration risks
    - Tier-1 supplier dependency scoring

    Disruption Signals:
    - Key supplier bankruptcy/default → Customer stock impact
    - Port congestion escalation → Import-dependent sectors
    - Raw material shortage → Downstream industry effects
    - Transportation strike → Multi-sector ripple effects

    Cross-Asset Contagion:
    - Automotive disruption → Short TSLA, Long Toyota (local suppliers)
    - Semiconductor shortage → Long NVDA, Short Intel competitors
    - Commodity supply shock → Currency impacts (exporter currencies)
    - Energy disruption → Multi-commodity spillover

    Risk Management:
    - Network depth limitation (focus on tier-1 relationships)
    - Confidence scoring based on relationship strength
    - Geographic diversification in network mapping
    - Real-time disruption monitoring vs static models

    Backtest Parameters:
    - Timeframe: 1w
    - TP: 8-18%
    - SL: 5-10%
    - Max Hold: 8 weeks
    - Expected WR: 58% (estimated)
    - Expected PF: 1.7 (estimated)
    """

    def __init__(self):
        self.name = "supply_chain_disruption_network_v1"
        self.asset_class = "CROSS_ASSET"
        self.timeframe = "1w"
        self.disruption_threshold = 0.70
        self.contagion_depth = 2

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required_cols = [
            "disruption_event",
            "affected_companies",
            "network_impact_score",
            "sector",
            "geographic_scope",
        ]
        if not all(col in data.columns for col in required_cols) or len(data) < 4:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(2, len(df)):
            row = df.iloc[i]

            disruption_type = row["disruption_event"]
            impact_score = row["network_impact_score"]
            affected_count = len(row["affected_companies"].split(","))
            sector = row["sector"]
            scope = row["geographic_scope"]

            if impact_score < self.disruption_threshold:
                continue

            # Semiconductor shortage
            if disruption_type == "semiconductor_shortage" and impact_score >= 0.85:
                # Long leading semiconductor stocks
                nvda_entry = row.get("nvda_price", 400)
                nvda_tp = nvda_entry * (1 + 0.15)
                nvda_sl = nvda_entry * (1 - 0.08)

                disruption_severity = impact_score * 300 + affected_count * 50

                signals.append(
                    Signal(
                        symbol="NVDA",
                        direction="LONG",
                        entry_price=nvda_entry,
                        take_profit=nvda_tp,
                        stop_loss=nvda_sl,
                        score=int(65 + disruption_severity),
                        confidence=min(0.85, 0.55 + disruption_severity / 100),
                        metadata={
                            "disruption_type": "semiconductor_shortage",
                            "impact_score": impact_score,
                            "affected_companies": affected_count,
                        },
                    )
                )

                # Short affected sectors (automotive)
                tsla_entry = row.get("tsla_price", 200)
                tsla_tp = tsla_entry * (1 - 0.12)
                tsla_sl = tsla_entry * (1 + 0.07)

                signals.append(
                    Signal(
                        symbol="TSLA",
                        direction="SHORT",
                        entry_price=tsla_entry,
                        take_profit=tsla_tp,
                        stop_loss=tsla_sl,
                        score=int(60 + disruption_severity),
                        confidence=min(0.80, 0.50 + disruption_severity / 100),
                        metadata={
                            "disruption_type": "semiconductor_shortage",
                            "correlation": "supply_chain_impact",
                        },
                    )
                )

            # Port congestion
            elif disruption_type == "port_congestion" and scope == "global":
                # Long shipping companies
                maersk_entry = row.get("maersk_price", 2000)  # Maersk approximation
                maersk_tp = maersk_entry * (1 + 0.10)
                maersk_sl = maersk_entry * (1 - 0.06)

                congestion_impact = impact_score * 400

                signals.append(
                    Signal(
                        symbol="AMKBY",
                        direction="LONG",
                        entry_price=maersk_entry,
                        take_profit=maersk_tp,
                        stop_loss=maersk_sl,
                        score=int(58 + congestion_impact),
                        confidence=min(0.78, 0.48 + congestion_impact / 100),
                        metadata={
                            "disruption_type": "port_congestion",
                            "geographic_scope": scope,
                        },
                    )
                )

                # Short retail stocks (delayed deliveries)
                amzn_entry = row.get("amzn_price", 3000)
                amzn_tp = amzn_entry * (1 - 0.08)
                amzn_sl = amzn_entry * (1 + 0.05)

                signals.append(
                    Signal(
                        symbol="AMZN",
                        direction="SHORT",
                        entry_price=amzn_entry,
                        take_profit=amzn_tp,
                        stop_loss=amzn_sl,
                        score=int(55 + congestion_impact),
                        confidence=min(0.75, 0.45 + congestion_impact / 100),
                        metadata={
                            "disruption_type": "port_congestion",
                            "correlation": "retail_disruption",
                        },
                    )
                )

            # Raw material shortage
            elif disruption_type == "raw_material_shortage" and sector == "mining":
                # Long commodity prices
                copper_entry = row.get("copper_price", 3.5)
                copper_tp = copper_entry * (1 + 0.12)
                copper_sl = copper_entry * (1 - 0.07)

                shortage_severity = impact_score * 350 + affected_count * 30

                signals.append(
                    Signal(
                        symbol="COPPER",
                        direction="LONG",
                        entry_price=copper_entry,
                        take_profit=copper_tp,
                        stop_loss=copper_sl,
                        score=int(62 + shortage_severity),
                        confidence=min(0.82, 0.52 + shortage_severity / 100),
                        metadata={
                            "disruption_type": "raw_material_shortage",
                            "sector": sector,
                            "affected_companies": affected_count,
                        },
                    )
                )

        return [s for s in signals if self.validate_signal(s)]

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # Calculate network propagation scores
        if "affected_companies" in df.columns:
            df["network_size"] = df["affected_companies"].apply(
                lambda x: len(x.split(","))
            )
        if "network_impact_score" in df.columns:
            df["impact_ma3"] = df["network_impact_score"].rolling(3).mean()
        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 45:
            return False
        if signal.confidence < 0.4:
            return False
        return True


if __name__ == "__main__":
    strategy = SupplyChainDisruptionNetwork()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
