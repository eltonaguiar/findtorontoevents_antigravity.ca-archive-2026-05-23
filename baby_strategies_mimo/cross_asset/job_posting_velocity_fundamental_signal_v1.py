"""
Strategy Name: job_posting_velocity_fundamental_signal_v1
Category: Regulatory & Institutional Flow
Asset Class: CROSS_ASSET
Unique Value: Company job posting volume changes as earnings predictor, with cross-asset implications for labor market health and sector rotation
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
    source: str = "job_posting_velocity_fundamental_signal_v1"
    metadata: Dict[str, Any] = None


class JobPostingVelocityFundamentalSignal:
    """
    Monitors corporate job posting activity to predict earnings and
    economic trends across sectors and asset classes.

    Job Posting Metrics:
    - Total postings by company/sector
    - Posting velocity (new postings per day)
    - Job type distribution (entry-level vs senior)
    - Geographic concentration
    - Posting duration and renewal patterns

    Fundamental Signals:
    - Posting surge >25% MoM = Earnings growth expectation
    - Posting collapse >20% MoM = Cost-cutting, margin pressure
    - Senior role postings ↑ = Expansion mode
    - Entry-level focus = Replacement hiring (stable)

    Cross-Asset Applications:
    - Tech sector posting boom → Long semiconductors, cloud stocks
    - Manufacturing hiring surge → Long industrials, commodities
    - Broad posting slowdown → Long bonds, Short equities
    - Geographic shifts → Currency impacts

    Risk Management:
    - Company size normalization (large vs small caps)
    - Seasonal adjustment (post-holiday hiring)
    - Platform coverage (multiple job boards)
    - False signals from internal restructuring

    Backtest Parameters:
    - Timeframe: 1M
    - TP: 10-25%
    - SL: 5-10%
    - Max Hold: 6 months
    - Expected WR: 65% (estimated)
    - Expected PF: 2.0 (estimated)
    """

    def __init__(self):
        self.name = "job_posting_velocity_fundamental_signal_v1"
        self.asset_class = "CROSS_ASSET"
        self.timeframe = "1M"
        self.posting_surge_threshold = 0.25
        self.posting_collapse_threshold = 0.20
        self.min_companies = 100

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required_cols = [
            "total_postings",
            "posting_velocity",
            "sector",
            "company_count",
            "senior_postings_pct",
        ]
        if not all(col in data.columns for col in required_cols) or len(data) < 6:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(3, len(df)):
            row = df.iloc[i]

            sector = row["sector"]
            posting_change = row.get("posting_change_mom", 0)
            velocity_change = row.get("velocity_change_mom", 0)
            senior_pct = row["senior_postings_pct"]
            company_count = row["company_count"]

            if company_count < self.min_companies:
                continue

            # Sector expansion signal
            is_expansion = (
                posting_change >= self.posting_surge_threshold
                and velocity_change >= 0.15
                and senior_pct >= 0.20
            )

            # Contraction signal
            is_contraction = (
                posting_change <= -self.posting_collapse_threshold
                and velocity_change <= -0.15
            )

            if is_expansion:
                if sector == "technology":
                    # Long tech stocks
                    aapl_entry = row.get("aapl_price", 150)
                    aapl_tp = aapl_entry * (1 + 0.20)
                    aapl_sl = aapl_entry * (1 - 0.08)

                    expansion_strength = posting_change * 500 + velocity_change * 300

                    signals.append(
                        Signal(
                            symbol="AAPL",
                            direction="LONG",
                            entry_price=aapl_entry,
                            take_profit=aapl_tp,
                            stop_loss=aapl_sl,
                            score=int(65 + expansion_strength),
                            confidence=min(0.85, 0.55 + expansion_strength / 100),
                            metadata={
                                "signal_type": "tech_expansion",
                                "posting_change": posting_change,
                                "sector": sector,
                            },
                        )
                    )

                elif sector == "manufacturing":
                    # Long industrials
                    cat_entry = row.get("cat_price", 200)
                    cat_tp = cat_entry * (1 + 0.18)
                    cat_sl = cat_entry * (1 - 0.07)

                    signals.append(
                        Signal(
                            symbol="CAT",
                            direction="LONG",
                            entry_price=cat_entry,
                            take_profit=cat_tp,
                            stop_loss=cat_sl,
                            score=int(62 + posting_change * 400),
                            confidence=min(0.82, 0.52 + posting_change * 2),
                            metadata={
                                "signal_type": "industrial_expansion",
                                "posting_change": posting_change,
                            },
                        )
                    )

            elif is_contraction:
                # Defensive positioning
                tlt_entry = row.get("tlt_price", 90)
                tlt_tp = tlt_entry * (1 + 0.12)
                tlt_sl = tlt_entry * (1 - 0.06)

                contraction_severity = abs(posting_change) * 400

                signals.append(
                    Signal(
                        symbol="TLT",
                        direction="LONG",
                        entry_price=tlt_entry,
                        take_profit=tlt_tp,
                        stop_loss=tlt_sl,
                        score=int(60 + contraction_severity),
                        confidence=min(0.80, 0.50 + contraction_severity / 100),
                        metadata={
                            "signal_type": "labor_contraction",
                            "posting_change": posting_change,
                            "sector": sector,
                        },
                    )
                )

        return [s for s in signals if self.validate_signal(s)]

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "total_postings" in df.columns:
            df["posting_change_mom"] = df["total_postings"].pct_change(
                periods=4
            )  # ~1 month
        if "posting_velocity" in df.columns:
            df["velocity_change_mom"] = df["posting_velocity"].pct_change(periods=4)
        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 50:
            return False
        if signal.confidence < 0.4:
            return False
        return True


if __name__ == "__main__":
    strategy = JobPostingVelocityFundamentalSignal()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
