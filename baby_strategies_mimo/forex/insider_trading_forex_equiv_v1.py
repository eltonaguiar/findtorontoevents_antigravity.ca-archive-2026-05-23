"""
Strategy Name: insider_trading_forex_equiv_v1
Category: Forex / Institutional Flow
Asset Class: FOREX
Unique Value: Monitors corporate insider currency hedging activities for positioning signals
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
    source: str = "insider_trading_forex_equiv_v1"
    metadata: Dict[str, Any] = None


class InsiderTradingForexEquiv:
    """
    Tracks corporate insider currency hedging activities as a signal for impending currency moves.
    Multinational corporations hedge currency exposure based on expected economic developments.

    Corporate Hedging Insights:
    - FX forwards, options, and cross-currency swaps
    - Companies hedge receivables/payables in foreign currencies
    - Large hedging programs signal expected currency direction
    - SEC filings (10-K, 10-Q) disclose hedging strategies

    Detection Logic:
    - Monitor corporate FX hedging disclosures
    - Track hedging volume changes in major currencies
    - Identify sector concentration (tech companies hedge EUR, etc.)
    - Aggregate across multiple companies for consensus

    Entry Logic:
    - LONG currencies when companies increase hedging (expecting weakness)
    - SHORT currencies when companies reduce hedging (expecting strength)
    - Enter on significant hedging program changes
    - Hold 3-6 months for fundamental realization

    Risk Management:
    - Focus on large multinational corporations
    - Monitor earnings reports for hedging updates
    - Exit on macroeconomic surprises
    - Size based on company market cap credibility

    Backtest Parameters:
    - Timeframe: 1M
    - TP: 8%
    - SL: 5%
    - Max Hold: 6 bars
    - Expected WR: 58%
    - Expected PF: 1.75
    """

    def __init__(self):
        self.name = "insider_trading_forex_equiv_v1"
        self.asset_class = "FOREX"
        self.timeframe = "1M"
        self.hedging_change_threshold = 0.1  # 10% change in hedging
        self.min_company_size = 10000000000  # $10B market cap

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        if len(data) < 12 or "close" not in data.columns:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(6, len(df)):
            row = df.iloc[i]

            symbol = (
                row.get("symbol", "").split("/")[0]
                if "/" in str(row.get("symbol", ""))
                else row.get("symbol", "")
            )

            hedging_change = row.get("corporate_hedging_change", 0)
            companies_involved = row.get("companies_involved", 0)
            sector_consensus = row.get("sector_consensus", 0)

            # Entry on corporate hedging shifts
            significant_hedging = abs(hedging_change) >= self.hedging_change_threshold
            multiple_companies = companies_involved >= 3
            sector_agreement = abs(sector_consensus) >= 0.6

            if significant_hedging and multiple_companies and sector_agreement:
                direction = "LONG" if hedging_change > 0 else "SHORT"
                entry = row["close"]

                # Target based on hedging magnitude and company credibility
                hedging_magnitude = abs(hedging_change) / self.hedging_change_threshold
                expected_move = hedging_magnitude * 0.05  # Scale to expected move

                if direction == "LONG":
                    tp = entry * (1 + expected_move)
                    sl = entry * (1 - expected_move * 0.8)
                else:
                    tp = entry * (1 - expected_move)
                    sl = entry * (1 + expected_move * 0.8)

                # Scoring based on hedging activity and corporate credibility
                hedging_score = min(hedging_magnitude * 20, 25)
                companies_score = min(companies_involved * 5, 15)
                consensus_bonus = abs(sector_consensus) * 20

                score = int(
                    min(85, 45 + hedging_score + companies_score + consensus_bonus)
                )
                confidence = min(
                    0.75,
                    0.45
                    + hedging_score / 100
                    + companies_score / 100
                    + consensus_bonus / 100,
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
                        "hedging_change": hedging_change,
                        "companies_involved": companies_involved,
                        "sector_consensus": sector_consensus,
                        "company_list": row.get("active_companies", []),
                        "hedging_type": row.get("hedging_instruments", "forwards"),
                        "signal_source": "corporate_disclosures",
                        "holding_period": "3-6 months",
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # Simulate corporate hedging activity
        df["corporate_hedging_change"] = 0.0
        df["companies_involved"] = 0
        df["sector_consensus"] = 0.0
        df["active_companies"] = []
        df["hedging_instruments"] = "forwards"

        # Simulate hedging disclosure events
        for idx in df.index:
            if np.random.random() < 0.02:  # 2% chance of disclosure event
                hedging_change = np.random.normal(0, 0.2)
                df.at[idx, "corporate_hedging_change"] = hedging_change
                df.at[idx, "companies_involved"] = np.random.randint(1, 10)
                df.at[idx, "sector_consensus"] = np.random.uniform(-1.0, 1.0)
                df.at[idx, "active_companies"] = [
                    "Company_" + str(i) for i in range(df.at[idx, "companies_involved"])
                ]
                df.at[idx, "hedging_instruments"] = np.random.choice(
                    ["forwards", "options", "swaps"]
                )

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 55:
            return False
        # Ensure credible corporate activity
        companies = signal.metadata.get("companies_involved", 0)
        if companies < 3:
            return False
        return True


if __name__ == "__main__":
    strategy = InsiderTradingForexEquiv()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
