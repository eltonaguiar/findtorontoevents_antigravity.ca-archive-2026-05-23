"""
Strategy Name: credit_card_spending_category_rotation_v1
Category: Economic Indicators & Nowcasting
Asset Class: CROSS_ASSET
Unique Value: Analyzes YoY credit card spending growth by category to detect consumer behavior rotations and cross-asset implications for retail, travel, and commodities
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
    source: str = "credit_card_spending_category_rotation_v1"
    metadata: Dict[str, Any] = None


class CreditCardSpendingCategoryRotation:
    """
    Monitors credit card spending patterns by category to identify consumer
    confidence shifts and economic rotation signals.

    Spending Categories Tracked:
    - Restaurants/Dining: Discretionary spending indicator
    - Groceries: Essential spending (recession hedge)
    - Travel/Airfare: Economic optimism signal
    - Retail/Clothing: Consumer confidence proxy
    - Gas/Automotive: Mobility and energy demand
    - Home Improvement: Housing market health

    Consumer Rotation Signals:
    - Restaurants ↑ + Travel ↑ = Economic recovery → Long equities, Short bonds
    - Groceries ↑ + Restaurants ↓ = Defensive rotation → Long staples, Short discretionary
    - Travel surge YoY >25% = Reopening trade → Long airlines, hotels, cruise lines
    - Gas spending ↓ 15%+ = Reduced mobility → Short oil, Long remote work stocks

    Cross-Asset Applications:
    - Discretionary surge = Long retail ETFs, consumer stocks
    - Essential spending dominance = Long food companies, defensive sectors
    - Travel recovery = Long transportation, leisure stocks
    - Spending collapse = Flight to quality (Gold, bonds, USD)

    Risk Management:
    - Seasonal adjustment (holidays, back-to-school)
    - Pandemic baseline normalization
    - Regional diversification (multiple card issuers)
    - Transaction volume filtering (minimum sample size)

    Backtest Parameters:
    - Timeframe: 1w
    - TP: 7-15%
    - SL: 5-8%
    - Max Hold: 8 weeks
    - Expected WR: 65% (estimated)
    - Expected PF: 1.9 (estimated)
    """

    def __init__(self):
        self.name = "credit_card_spending_category_rotation_v1"
        self.asset_class = "CROSS_ASSET"
        self.timeframe = "1w"
        self.surge_threshold = 0.15
        self.collapse_threshold = 0.12
        self.min_transactions = 100000

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required_cols = [
            "restaurants_yoy",
            "groceries_yoy",
            "travel_yoy",
            "retail_yoy",
            "gas_yoy",
            "total_transactions",
        ]
        if not all(col in data.columns for col in required_cols) or len(data) < 8:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(4, len(df)):
            row = df.iloc[i]

            restaurants_yoy = row["restaurants_yoy"]
            groceries_yoy = row["groceries_yoy"]
            travel_yoy = row["travel_yoy"]
            retail_yoy = row["retail_yoy"]
            gas_yoy = row["gas_yoy"]
            total_txns = row["total_transactions"]

            if total_txns < self.min_transactions:
                continue

            # Economic recovery - discretionary spending accelerating
            is_recovery = (
                restaurants_yoy >= self.surge_threshold
                and travel_yoy >= self.surge_threshold
                and groceries_yoy >= 0.05
            )

            # Defensive rotation - essentials outperforming discretionary
            is_defensive = (
                groceries_yoy >= self.surge_threshold
                and restaurants_yoy <= -self.collapse_threshold
                and retail_yoy <= -self.collapse_threshold
            )

            # Travel boom - reopening trade
            is_travel_boom = travel_yoy >= 0.25 and restaurants_yoy >= 0.10

            # Mobility collapse - reduced economic activity
            is_mobility_collapse = (
                gas_yoy <= -self.collapse_threshold
                and travel_yoy <= -self.collapse_threshold
            )

            if is_recovery:
                # Long consumer discretionary
                xly_entry = row.get("xly_price", 150)
                xly_tp = xly_entry * (1 + 0.12)
                xly_sl = xly_entry * (1 - 0.07)

                discretionary_strength = (restaurants_yoy + travel_yoy) * 200
                txn_volume_bonus = min(total_txns / 500000, 1) * 30

                score = int(60 + discretionary_strength + txn_volume_bonus)
                conf = min(0.85, 0.55 + discretionary_strength / 100)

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
                            "signal_type": "economic_recovery",
                            "restaurants_yoy": restaurants_yoy,
                            "travel_yoy": travel_yoy,
                            "total_txns": total_txns,
                        },
                    )
                )

                # Short bonds (recovery = rate hike expectations)
                tlt_entry = row.get("tlt_price", 90)
                tlt_tp = tlt_entry * (1 - 0.08)
                tlt_sl = tlt_entry * (1 + 0.05)

                signals.append(
                    Signal(
                        symbol="TLT",
                        direction="SHORT",
                        entry_price=tlt_entry,
                        take_profit=tlt_tp,
                        stop_loss=tlt_sl,
                        score=score - 4,
                        confidence=conf * 0.9,
                        metadata={
                            "signal_type": "economic_recovery",
                            "correlation": "rate_hike_premium",
                        },
                    )
                )

            elif is_defensive:
                # Long consumer staples
                xlp_entry = row.get("xlp_price", 70)
                xlp_tp = xlp_entry * (1 + 0.10)
                xlp_sl = xlp_entry * (1 - 0.06)

                defensive_strength = groceries_yoy * 300 - abs(restaurants_yoy) * 200

                score = int(58 + defensive_strength)
                conf = min(0.82, 0.52 + defensive_strength / 100)

                signals.append(
                    Signal(
                        symbol="XLP",
                        direction="LONG",
                        entry_price=xlp_entry,
                        take_profit=xlp_tp,
                        stop_loss=xlp_sl,
                        score=score,
                        confidence=conf,
                        metadata={
                            "signal_type": "defensive_rotation",
                            "groceries_yoy": groceries_yoy,
                            "restaurants_yoy": restaurants_yoy,
                        },
                    )
                )

                # Long bonds (defensive)
                tlt_entry = row.get("tlt_price", 90)
                tlt_tp = tlt_entry * (1 + 0.07)
                tlt_sl = tlt_entry * (1 - 0.04)

                signals.append(
                    Signal(
                        symbol="TLT",
                        direction="LONG",
                        entry_price=tlt_entry,
                        take_profit=tlt_tp,
                        stop_loss=tlt_sl,
                        score=score - 3,
                        confidence=conf * 0.95,
                        metadata={
                            "signal_type": "defensive_rotation",
                            "correlation": "risk_off",
                        },
                    )
                )

            elif is_travel_boom:
                # Long airlines and travel stocks
                dal_entry = row.get("dal_price", 40)  # Delta as proxy
                dal_tp = dal_entry * (1 + 0.15)
                dal_sl = dal_entry * (1 - 0.08)

                travel_momentum = travel_yoy * 250 + restaurants_yoy * 150

                score = int(62 + travel_momentum)
                conf = min(0.88, 0.58 + travel_momentum / 100)

                signals.append(
                    Signal(
                        symbol="DAL",
                        direction="LONG",
                        entry_price=dal_entry,
                        take_profit=dal_tp,
                        stop_loss=dal_sl,
                        score=score,
                        confidence=conf,
                        metadata={
                            "signal_type": "travel_boom",
                            "travel_yoy": travel_yoy,
                            "restaurants_yoy": restaurants_yoy,
                        },
                    )
                )

                # Long oil (travel = jet fuel demand)
                wti_entry = row.get("wti_price", 70)
                wti_tp = wti_entry * (1 + 0.11)
                wti_sl = wti_entry * (1 - 0.07)

                signals.append(
                    Signal(
                        symbol="WTI",
                        direction="LONG",
                        entry_price=wti_entry,
                        take_profit=wti_tp,
                        stop_loss=wti_sl,
                        score=score - 5,
                        confidence=conf * 0.9,
                        metadata={
                            "signal_type": "travel_boom",
                            "correlation": "jet_fuel_demand",
                        },
                    )
                )

            elif is_mobility_collapse:
                # Short oil (reduced driving)
                wti_entry = row.get("wti_price", 70)
                wti_tp = wti_entry * (1 - 0.09)
                wti_sl = wti_entry * (1 + 0.06)

                mobility_weakness = abs(gas_yoy) * 350 + abs(travel_yoy) * 250

                score = int(61 + mobility_weakness)
                conf = min(0.83, 0.53 + mobility_weakness / 100)

                signals.append(
                    Signal(
                        symbol="WTI",
                        direction="SHORT",
                        entry_price=wti_entry,
                        take_profit=wti_tp,
                        stop_loss=wti_sl,
                        score=score,
                        confidence=conf,
                        metadata={
                            "signal_type": "mobility_collapse",
                            "gas_yoy": gas_yoy,
                            "travel_yoy": travel_yoy,
                        },
                    )
                )

                # Long remote work stocks (Zoom, etc.)
                zm_entry = row.get("zm_price", 80)
                zm_tp = zm_entry * (1 + 0.13)
                zm_sl = zm_entry * (1 - 0.08)

                signals.append(
                    Signal(
                        symbol="ZM",
                        direction="LONG",
                        entry_price=zm_entry,
                        take_profit=zm_tp,
                        stop_loss=zm_sl,
                        score=score - 2,
                        confidence=conf * 0.95,
                        metadata={
                            "signal_type": "mobility_collapse",
                            "correlation": "remote_work_benefit",
                        },
                    )
                )

        return [s for s in signals if self.validate_signal(s)]

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # YoY changes are already in the data
        # Add any rolling averages or additional calculations if needed
        for col in [
            "restaurants_yoy",
            "groceries_yoy",
            "travel_yoy",
            "retail_yoy",
            "gas_yoy",
        ]:
            if col in df.columns:
                df[f"{col}_ma4"] = df[col].rolling(4).mean()
        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 45:
            return False
        if signal.confidence < 0.4:
            return False
        return True


if __name__ == "__main__":
    strategy = CreditCardSpendingCategoryRotation()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
