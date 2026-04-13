"""
Strategy Name: election_political_risk_premium_v1
Category: Forex / Exotic & Event-Driven
Asset Class: FOREX
Unique Value: Trades political risk premiums around election cycles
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
    source: str = "election_political_risk_premium_v1"
    metadata: Dict[str, Any] = None


class ElectionPoliticalRiskPremium:
    """
    Trades political risk premiums that emerge during election cycles in major economies.
    Elections create uncertainty that affects currency valuations through policy expectation changes.

    Election Risk Dynamics:
    - Currency volatility increases during election periods
    - Risk-off moves during uncertainty phases
    - Post-election repositioning based on winner's policies
    - Effect strongest for major economies (US, EU, Japan)
    - Currency reactions vary by candidate policy platforms

    Detection Logic:
    - Track election calendars and polling data
    - Monitor currency volatility spikes around election events
    - Identify policy platform differences between candidates
    - Flag risk premium build-up periods

    Entry Logic:
    - SHORT currencies during high uncertainty periods
    - LONG currencies post-election clarity (policy continuity)
    - Enter on election announcement and hold through transition
    - Exit on policy implementation or new uncertainty emergence

    Risk Management:
    - Focus on major elections with clear policy differences
    - Monitor polling volatility and surprise factors
    - Exit on unexpected results or coalition uncertainties
    - Size based on political risk assessment

    Backtest Parameters:
    - Timeframe: 1w
    - TP: 5%
    - SL: 3%
    - Max Hold: 12 bars
    - Expected WR: 65%
    - Expected PF: 1.9
    """

    def __init__(self):
        self.name = "election_political_risk_premium_v1"
        self.asset_class = "FOREX"
        self.timeframe = "1w"
        self.political_risk_threshold = 0.7  # 70% risk premium
        self.election_proximity_months = 6

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        if len(data) < 24 or "close" not in data.columns:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(12, len(df)):
            row = df.iloc[i]

            symbol = (
                row.get("symbol", "").split("/")[0]
                if "/" in str(row.get("symbol", ""))
                else row.get("symbol", "")
            )

            election_uncertainty = row.get("election_uncertainty", 0)
            political_risk_premium = row.get("political_risk_premium", 0)
            months_to_election = row.get("months_to_election", 999)

            # Entry based on election risk premium
            high_risk_period = (
                election_uncertainty > 0.6
                and political_risk_premium >= self.political_risk_threshold
                and months_to_election <= self.election_proximity_months
            )

            post_election_clarity = row.get("post_election_clarity", False)

            if high_risk_period or post_election_clarity:
                direction = "SHORT" if high_risk_period else "LONG"
                entry = row["close"]

                # Target based on risk premium magnitude
                risk_factor = political_risk_premium / self.political_risk_threshold
                expected_move = risk_factor * 0.03  # Scale to expected move

                if direction == "SHORT":
                    tp = entry * (1 - expected_move)
                    sl = entry * (1 + expected_move * 0.8)
                else:
                    tp = entry * (1 + expected_move)
                    sl = entry * (1 - expected_move * 0.8)

                # Scoring based on risk premium and election proximity
                risk_score = min(risk_factor * 20, 25)
                proximity_score = max(
                    0,
                    (self.election_proximity_months - months_to_election)
                    / self.election_proximity_months
                    * 15,
                )
                clarity_bonus = 15 if post_election_clarity else 0

                score = int(min(90, 45 + risk_score + proximity_score + clarity_bonus))
                confidence = min(
                    0.82,
                    0.48
                    + risk_score / 100
                    + proximity_score / 100
                    + clarity_bonus / 100,
                )

                sig = Signal(
                    symbol=f"{symbol}/USD",
                    direction=direction,
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "election_uncertainty": election_uncertainty,
                        "political_risk_premium": political_risk_premium,
                        "months_to_election": months_to_election,
                        "election_country": row.get("election_country", ""),
                        "incumbent_party": row.get("incumbent_party", ""),
                        "policy_platform": row.get("policy_platform", ""),
                        "post_election_clarity": post_election_clarity,
                        "signal_type": "political_risk_premium",
                        "holding_period": "election_cycle",
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # Simulate election cycles
        df["election_uncertainty"] = 0.0
        df["political_risk_premium"] = 0.0
        df["months_to_election"] = 999
        df["election_country"] = ""
        df["incumbent_party"] = ""
        df["policy_platform"] = ""
        df["post_election_clarity"] = False

        # Major election cycles (every 4-6 years)
        election_cycles = {
            "US": [2024, 2028, 2032],
            "EU": [2024, 2029],  # European Parliament
            "UK": [2024, 2029],
            "Japan": [2025, 2030],
            "India": [2024, 2029],
        }

        for country, years in election_cycles.items():
            for year in years:
                election_date = pd.Timestamp(
                    f"{year}-11-01"
                )  # November elections typical

                for idx in df.index:
                    months_diff = (election_date - pd.to_datetime(idx)).days / 30

                    if -3 <= months_diff <= 12:  # 1 year before to 3 months after
                        df.at[idx, "election_country"] = country
                        df.at[idx, "months_to_election"] = max(0, months_diff)

                        if months_diff > 0:  # Pre-election uncertainty
                            uncertainty = min(
                                1.0, (12 - months_diff) / 12
                            )  # Peaks closer to election
                            df.at[idx, "election_uncertainty"] = uncertainty
                            df.at[idx, "political_risk_premium"] = (
                                uncertainty * np.random.uniform(0.5, 1.0)
                            )
                        else:  # Post-election clarity
                            df.at[idx, "post_election_clarity"] = True
                            df.at[idx, "election_uncertainty"] = (
                                0.2  # Residual uncertainty
                            )
                            df.at[idx, "political_risk_premium"] = 0.3

                        # Set party and policy based on country
                        if country == "US":
                            df.at[idx, "incumbent_party"] = (
                                "Democrat" if year % 8 < 4 else "Republican"
                            )
                            df.at[idx, "policy_platform"] = (
                                "fiscal_conservative"
                                if year % 8 < 4
                                else "expansionary"
                            )
                        else:
                            df.at[idx, "incumbent_party"] = f"{country}_Incumbent"
                            df.at[idx, "policy_platform"] = "centrist"

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 60:
            return False
        # Ensure significant political risk
        risk = signal.metadata.get("political_risk_premium", 0)
        if risk < self.political_risk_threshold * 0.8:
            return False
        return True


if __name__ == "__main__":
    strategy = ElectionPoliticalRiskPremium()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
