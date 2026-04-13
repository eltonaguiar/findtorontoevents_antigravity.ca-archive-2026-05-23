"""
Strategy Name: real_estate_listing_inventory_signal_v1
Category: Regulatory & Institutional Flow
Asset Class: CROSS_ASSET
Unique Value: Days-on-market + new listings as housing market health proxy, with cross-asset implications for mortgage rates, homebuilders, and economic growth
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
    source: str = "real_estate_listing_inventory_signal_v1"
    metadata: Dict[str, Any] = None


class RealEstateListingInventorySignal:
    """
    Monitors real estate market dynamics through listing inventory data
    to predict housing market turns and broader economic implications.

    Key Metrics Tracked:
    - Days on market (DOM) for existing homes
    - New listing volume vs absorption rate
    - Inventory-to-sales ratio
    - Price reduction frequency
    - Foreclosure/REO listings

    Housing Market Signals:
    - DOM ↓ + New listings ↓ = Seller's market → Higher home prices
    - DOM ↑ + New listings ↑ = Buyer's market → Price pressure
    - Inventory surge >20% = Market weakening
    - Price reductions ↑ 15%+ = Capitulation signal

    Cross-Asset Implications:
    - Housing strength → Long homebuilders (LEN, PHM), Long mortgage REITs
    - Housing weakness → Short homebuilders, Long bonds (higher rates)
    - Housing crash signals → Risk-off across equities
    - Mortgage rate correlation → Fed policy expectations

    Risk Management:
    - Regional diversification (multiple MSAs)
    - Seasonal adjustment (spring selling season)
    - Luxury vs affordable segmentation
    - Government policy impact (tax incentives, regulations)

    Backtest Parameters:
    - Timeframe: 1w
    - TP: 8-15%
    - SL: 5-8%
    - Max Hold: 12 weeks
    - Expected WR: 62% (estimated)
    - Expected PF: 1.8 (estimated)
    """

    def __init__(self):
        self.name = "real_estate_listing_inventory_signal_v1"
        self.asset_class = "CROSS_ASSET"
        self.timeframe = "1w"
        self.inventory_surge_threshold = 0.20
        self.dom_improvement_threshold = -0.15
        self.price_reduction_threshold = 0.15

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required_cols = [
            "avg_dom",
            "new_listings_count",
            "inventory_sales_ratio",
            "price_reductions_pct",
            "msa_count",
        ]
        if not all(col in data.columns for col in required_cols) or len(data) < 8:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(4, len(df)):
            row = df.iloc[i]

            dom_change = row.get("dom_change_wk", 0)
            inventory_change = row.get("inventory_change_wk", 0)
            price_reductions = row["price_reductions_pct"]
            inventory_ratio = row["inventory_sales_ratio"]
            msa_count = row["msa_count"]

            if msa_count < 10:
                continue

            # Seller's market acceleration
            is_sellers_market = (
                dom_change <= self.dom_improvement_threshold
                and inventory_change <= -0.10
                and price_reductions <= 0.05
            )

            # Buyer's market deterioration
            is_buyers_market = (
                dom_change >= 0.20
                and inventory_change >= self.inventory_surge_threshold
                and price_reductions >= self.price_reduction_threshold
            )

            # Housing market capitulation
            is_capitulation = (
                inventory_change >= 0.30
                and price_reductions >= 0.25
                and inventory_ratio >= 8.0
            )

            if is_sellers_market:
                # Long homebuilders
                len_entry = row.get("len_price", 100)  # Lennar
                len_tp = len_entry * (1 + 0.12)
                len_sl = len_entry * (1 - 0.07)

                market_strength = abs(dom_change) * 400 + abs(inventory_change) * 300
                regional_coverage = min(msa_count / 50, 1) * 50

                score = int(60 + market_strength + regional_coverage)
                conf = min(0.83, 0.53 + market_strength / 100)

                signals.append(
                    Signal(
                        symbol="LEN",
                        direction="LONG",
                        entry_price=len_entry,
                        take_profit=len_tp,
                        stop_loss=len_sl,
                        score=score,
                        confidence=conf,
                        metadata={
                            "signal_type": "sellers_market",
                            "dom_change": dom_change,
                            "inventory_change": inventory_change,
                            "msa_coverage": msa_count,
                        },
                    )
                )

                # Long mortgage REITs
                mbb_entry = row.get("mbb_price", 15)  # iShares Mortgage Real Estate ETF
                mbb_tp = mbb_entry * (1 + 0.10)
                mbb_sl = mbb_entry * (1 - 0.06)

                signals.append(
                    Signal(
                        symbol="MBB",
                        direction="LONG",
                        entry_price=mbb_entry,
                        take_profit=mbb_tp,
                        stop_loss=mbb_sl,
                        score=score - 5,
                        confidence=conf * 0.95,
                        metadata={
                            "signal_type": "sellers_market",
                            "correlation": "mortgage_rates",
                        },
                    )
                )

            elif is_buyers_market:
                # Short homebuilders
                len_entry = row.get("len_price", 100)
                len_tp = len_entry * (1 - 0.10)
                len_sl = len_entry * (1 + 0.06)

                market_weakness = (
                    dom_change * 250 + inventory_change * 350 + price_reductions * 200
                )

                score = int(58 + market_weakness)
                conf = min(0.80, 0.50 + market_weakness / 100)

                signals.append(
                    Signal(
                        symbol="LEN",
                        direction="SHORT",
                        entry_price=len_entry,
                        take_profit=len_tp,
                        stop_loss=len_sl,
                        score=score,
                        confidence=conf,
                        metadata={
                            "signal_type": "buyers_market",
                            "dom_change": dom_change,
                            "inventory_change": inventory_change,
                            "price_reductions": price_reductions,
                        },
                    )
                )

                # Long bonds (expect higher mortgage rates)
                tlt_entry = row.get("tlt_price", 90)
                tlt_tp = tlt_entry * (1 + 0.08)
                tlt_sl = tlt_entry * (1 - 0.05)

                signals.append(
                    Signal(
                        symbol="TLT",
                        direction="LONG",
                        entry_price=tlt_entry,
                        take_profit=tlt_tp,
                        stop_loss=tlt_sl,
                        score=score - 3,
                        confidence=conf * 0.9,
                        metadata={
                            "signal_type": "buyers_market",
                            "correlation": "rate_expectations",
                        },
                    )
                )

            elif is_capitulation:
                # Risk-off signal - long bonds, short equities
                tlt_entry = row.get("tlt_price", 90)
                tlt_tp = tlt_entry * (1 + 0.15)
                tlt_sl = tlt_entry * (1 - 0.08)

                capitulation_severity = (
                    inventory_change * 200
                    + price_reductions * 300
                    + inventory_ratio / 10
                )

                score = int(65 + capitulation_severity)
                conf = min(0.88, 0.58 + capitulation_severity / 100)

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
                            "signal_type": "housing_capitulation",
                            "inventory_ratio": inventory_ratio,
                            "price_reductions": price_reductions,
                        },
                    )
                )

                # Short equities
                spy_entry = row.get("spy_price", 400)
                spy_tp = spy_entry * (1 - 0.12)
                spy_sl = spy_entry * (1 + 0.07)

                signals.append(
                    Signal(
                        symbol="SPY",
                        direction="SHORT",
                        entry_price=spy_entry,
                        take_profit=spy_tp,
                        stop_loss=spy_sl,
                        score=score - 5,
                        confidence=conf * 0.95,
                        metadata={
                            "signal_type": "housing_capitulation",
                            "correlation": "economic_stress",
                        },
                    )
                )

        return [s for s in signals if self.validate_signal(s)]

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "avg_dom" in df.columns:
            df["dom_change_wk"] = df["avg_dom"].pct_change(1)
        if "new_listings_count" in df.columns:
            df["inventory_change_wk"] = df["new_listings_count"].pct_change(1)
        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 45:
            return False
        if signal.confidence < 0.4:
            return False
        return True


if __name__ == "__main__":
    strategy = RealEstateListingInventorySignal()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
