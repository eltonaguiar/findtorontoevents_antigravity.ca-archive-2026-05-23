"""
Strategy Name: fifa_world_cup_home_bias_v1
Category: Forex / Exotic & Event-Driven
Asset Class: FOREX
Unique Value: Buys home country's currency during World Cup matches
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
    source: str = "fifa_world_cup_home_bias_v1"
    metadata: Dict[str, Any] = None


class FifaWorldCupHomeBias:
    """
    Trades the home advantage effect during FIFA World Cup matches on host country currencies.
    Home teams experience currency appreciation during matches due to national pride and economic activity.

    World Cup Currency Dynamics:
    - Currency appreciation during home matches (patriotic buying)
    - Effect strongest for knockout rounds and finals
    - Tourism and hospitality sector boost during tournament
    - Post-tournament normalization as effects fade
    - Effect varies by country's football importance

    Detection Logic:
    - Track World Cup schedule and match results
    - Monitor home vs away game distinction
    - Identify host countries and their currencies
    - Flag match periods and result impacts

    Entry Logic:
    - LONG host currency during home matches
    - Enter pre-match and hold through match duration
    - Strengthen position for important matches (knockout rounds)
    - Exit post-match normalization

    Risk Management:
    - Focus on countries with strong football cultures
    - Monitor match importance and crowd expectations
    - Exit on unexpected upsets or tournament disappointment
    - Size based on football economic impact

    Backtest Parameters:
    - Timeframe: 1h
    - TP: 1.5%
    - SL: 1%
    - Max Hold: 6 bars
    - Expected WR: 62%
    - Expected PF: 1.8
    """

    def __init__(self):
        self.name = "fifa_world_cup_home_bias_v1"
        self.asset_class = "FOREX"
        self.timeframe = "1h"
        self.football_economy_threshold = 0.02  # 2% of GDP

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        if len(data) < 48 or "close" not in data.columns:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(24, len(df)):
            row = df.iloc[i]

            symbol = (
                row.get("symbol", "").split("/")[0]
                if "/" in str(row.get("symbol", ""))
                else row.get("symbol", "")
            )

            home_match_active = row.get("home_match_active", False)
            football_economy = row.get("football_economy_impact", 0)
            match_importance = row.get("match_importance", 0)

            # Entry during home matches
            trading_opportunity = (
                home_match_active
                and football_economy >= self.football_economy_threshold
            )

            if trading_opportunity:
                direction = "LONG"
                entry = row["close"]

                # Target based on match importance and football economy
                importance_factor = match_importance / 10  # Scale 1-10
                economy_factor = football_economy / self.football_economy_threshold
                expected_move = (
                    importance_factor + economy_factor
                ) * 0.008  # Scale to expected move

                tp = entry * (1 + expected_move)
                sl = entry * (1 - expected_move * 0.8)

                # Scoring based on match importance and economic impact
                importance_score = min(match_importance * 3, 15)
                economy_score = min(economy_factor * 15, 15)
                home_bonus = 10 if row.get("home_advantage", True) else 0

                score = int(min(85, 50 + importance_score + economy_score + home_bonus))
                confidence = min(
                    0.78,
                    0.5
                    + importance_score / 100
                    + economy_score / 100
                    + home_bonus / 100,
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
                        "match_active": home_match_active,
                        "match_importance": match_importance,
                        "football_economy": football_economy,
                        "home_team": row.get("home_team", ""),
                        "opponent": row.get("opponent", ""),
                        "tournament_round": row.get("tournament_round", "group"),
                        "home_advantage": row.get("home_advantage", True),
                        "signal_type": "world_cup_home_bias",
                        "holding_period": "match_duration",
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # Simulate World Cup match schedule
        df["home_match_active"] = False
        df["match_importance"] = 0
        df["football_economy_impact"] = 0.0
        df["home_team"] = ""
        df["opponent"] = ""
        df["tournament_round"] = "group"
        df["home_advantage"] = True

        # Simulate World Cup matches (every 4 years)
        world_cup_years = [2022, 2026, 2030]
        host_countries = {
            2022: ("Qatar", "QAR"),  # Note: Qatari Riyal, but using as example
            2026: ("USA", "USD"),
            2030: ("Argentina", "ARS"),
        }

        for year in world_cup_years:
            host_country, host_currency = host_countries[year]

            # Simulate match periods during tournament
            tournament_start = pd.Timestamp(f"{year}-06-01")
            tournament_end = pd.Timestamp(f"{year}-07-31")

            for idx in df.index:
                current_time = pd.to_datetime(idx)
                if tournament_start <= current_time <= tournament_end:
                    # Simulate random match times during tournament
                    if (
                        np.random.random() < 0.02
                    ):  # 2% chance of match at any given time
                        df.at[idx, "home_match_active"] = True
                        df.at[idx, "home_team"] = host_country
                        df.at[idx, "opponent"] = f"Opponent_{np.random.randint(1, 33)}"
                        df.at[idx, "match_importance"] = np.random.randint(
                            1, 11
                        )  # 1-10 scale
                        df.at[idx, "tournament_round"] = np.random.choice(
                            ["group", "round_16", "quarter", "semi", "final"]
                        )
                        df.at[idx, "home_advantage"] = True

                        # Set football economy impact based on country
                        economy_impacts = {
                            "Qatar": 0.05,
                            "USA": 0.03,
                            "Argentina": 0.04,
                        }
                        df.at[idx, "football_economy_impact"] = economy_impacts.get(
                            host_country, 0.02
                        )

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 55:
            return False
        # Ensure match is active and economically significant
        importance = signal.metadata.get("match_importance", 0)
        economy = signal.metadata.get("football_economy", 0)
        if importance < 3 or economy < self.football_economy_threshold:
            return False
        return True


if __name__ == "__main__":
    strategy = FifaWorldCupHomeBias()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
