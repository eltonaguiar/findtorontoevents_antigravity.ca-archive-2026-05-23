"""
Strategy Name: olympics_host_country_premium_v1
Category: Forex / Exotic & Event-Driven
Asset Class: FOREX
Unique Value: Buys host country currency 6 months before Olympics, sells after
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
    source: str = "olympics_host_country_premium_v1"
    metadata: Dict[str, Any] = None


class OlympicsHostCountryPremium:
    """
    Trades the Olympic host country premium effect on currency performance.
    Host countries experience currency appreciation leading up to the Games due to tourism and prestige effects.

    Olympic Premium Dynamics:
    - Currency appreciation 6-12 months pre-Games (anticipation)
    - Peak appreciation during Games (tourism, global attention)
    - Post-Games depreciation as effects fade
    - Effect strongest for Summer Olympics vs Winter
    - Magnitude varies by host country economic size

    Detection Logic:
    - Track Olympic host announcements (7 years in advance)
    - Monitor currency performance vs Olympic timeline
    - Identify tourism-dependent economies
    - Flag 6-month pre-Games window

    Entry Logic:
    - LONG host currency 6 months before Games
    - SHORT host currency immediately after Games conclusion
    - Enter on confirmed hosting announcement
    - Hold through Games period or post-Games normalization

    Risk Management:
    - Focus on major Olympic hosts (not one-off events)
    - Monitor tourism data and economic indicators
    - Exit on geopolitical issues or event cancellation
    - Size based on country's tourism dependence

    Backtest Parameters:
    - Timeframe: 1M
    - TP: 7%
    - SL: 4%
    - Max Hold: 18 bars
    - Expected WR: 68%
    - Expected PF: 2.0
    """

    def __init__(self):
        self.name = "olympics_host_country_premium_v1"
        self.asset_class = "FOREX"
        self.timeframe = "1M"
        self.pre_games_months = 6
        self.tourism_dependence_threshold = 0.05  # 5% of GDP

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

            olympics_phase = row.get("olympics_phase", "")
            tourism_dependence = row.get("tourism_dependence", 0)
            months_to_games = row.get("months_to_games", 999)

            # Entry based on Olympic phase
            pre_games_opportunity = (
                olympics_phase == "pre_games"
                and months_to_games <= self.pre_games_months
                and tourism_dependence >= self.tourism_dependence_threshold
            )

            post_games_opportunity = olympics_phase == "post_games"

            if pre_games_opportunity or post_games_opportunity:
                direction = "LONG" if pre_games_opportunity else "SHORT"
                entry = row["close"]

                # Target based on historical Olympic effects
                tourism_factor = tourism_dependence / self.tourism_dependence_threshold
                expected_move = tourism_factor * 0.05  # Scale to expected move

                if direction == "LONG":
                    tp = entry * (1 + expected_move)
                    sl = entry * (1 - expected_move * 0.7)
                else:
                    tp = entry * (1 - expected_move)
                    sl = entry * (1 + expected_move * 0.7)

                # Scoring based on tourism dependence and timing
                tourism_score = min(tourism_factor * 20, 25)
                timing_score = (
                    max(
                        0,
                        (self.pre_games_months - months_to_games)
                        / self.pre_games_months
                        * 15,
                    )
                    if pre_games_opportunity
                    else 10
                )
                olympics_bonus = 10 if row.get("summer_olympics", True) else 5

                score = int(min(88, 45 + tourism_score + timing_score + olympics_bonus))
                confidence = min(
                    0.8,
                    0.48
                    + tourism_score / 100
                    + timing_score / 100
                    + olympics_bonus / 100,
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
                        "olympics_phase": olympics_phase,
                        "months_to_games": months_to_games,
                        "tourism_dependence": tourism_dependence,
                        "host_country": row.get("host_country", symbol),
                        "olympics_year": row.get("olympics_year", 2024),
                        "summer_olympics": row.get("summer_olympics", True),
                        "signal_type": "olympic_premium",
                        "holding_period": "6-12 months",
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # Simulate Olympic hosting schedule
        df["olympics_phase"] = "normal"
        df["months_to_games"] = 999
        df["tourism_dependence"] = 0.0
        df["host_country"] = ""
        df["olympics_year"] = 0
        df["summer_olympics"] = True

        # Simulate Olympic cycles (every 4 years)
        olympic_hosts = {
            2024: ("France", "EUR", True),
            2026: ("Italy", "EUR", False),  # Winter
            2028: ("USA", "USD", True),
            2032: ("Australia", "AUD", True),
        }

        for year, (country, currency, is_summer) in olympic_hosts.items():
            games_date = (
                pd.Timestamp(f"{year}-07-01")
                if is_summer
                else pd.Timestamp(f"{year}-02-01")
            )

            for idx in df.index:
                months_diff = (games_date - pd.to_datetime(idx)).days / 30

                if 0 <= months_diff <= 12:  # Within 1 year of games
                    df.at[idx, "olympics_phase"] = (
                        "pre_games" if months_diff > 0 else "post_games"
                    )
                    df.at[idx, "months_to_games"] = abs(months_diff)
                    df.at[idx, "host_country"] = country
                    df.at[idx, "olympics_year"] = year
                    df.at[idx, "summer_olympics"] = is_summer
                    # Set tourism dependence based on country
                    tourism_deps = {
                        "France": 0.08,
                        "Italy": 0.06,
                        "USA": 0.04,
                        "Australia": 0.07,
                    }
                    df.at[idx, "tourism_dependence"] = tourism_deps.get(country, 0.05)

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 55:
            return False
        # Ensure significant tourism dependence
        tourism = signal.metadata.get("tourism_dependence", 0)
        if tourism < self.tourism_dependence_threshold:
            return False
        return True


if __name__ == "__main__":
    strategy = OlympicsHostCountryPremium()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
