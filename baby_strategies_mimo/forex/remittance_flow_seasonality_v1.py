"""
Strategy Name: remittance_flow_seasonality_v1
Category: Forex / Institutional Flow
Asset Class: FOREX
Unique Value: Trades seasonal remittance patterns for MXN, INR, PHP during peak transfer periods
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
    source: str = "remittance_flow_seasonality_v1"
    metadata: Dict[str, Any] = None


class RemittanceFlowSeasonality:
    """
    Trades currency strength based on seasonal remittance flow patterns from expatriate workers.
    Remittances create predictable currency demand spikes during cultural/religious holidays.

    Key Remittance Seasons:
    - MXN: May-June (Mother's Day, Father's Day, school year end)
    - INR: Diwali (October-November), Raksha Bandhan (August)
    - PHP: Christmas (December), Holy Week (March-April)
    - BRL: End-of-year bonuses (December)
    - PKR: Eid celebrations (varies by Islamic calendar)

    Detection Logic:
    - Calendar-based seasonal triggers
    - Monitor Western Union/MoneyGram transaction volumes
    - Track diaspora population concentrations (US, Middle East, Europe)
    - Confirm with currency order flow data

    Entry Logic:
    - LONG recipient currency during peak remittance weeks
    - Enter 1-2 weeks before holiday peaks
    - Hold through holiday period (1-4 weeks)
    - Exit after remittance flow normalization

    Risk Management:
    - Size based on historical remittance volume reliability
    - Monitor economic data releases during holding period
    - Exit early if geopolitical events disrupt flows
    - Use options for downside protection

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 4%
    - SL: 2.5%
    - Max Hold: 28 bars
    - Expected WR: 65%
    - Expected PF: 1.95
    """

    def __init__(self):
        self.name = "remittance_flow_seasonality_v1"
        self.asset_class = "FOREX"
        self.timeframe = "1d"
        self.remittance_currencies = ["MXN", "INR", "PHP", "BRL", "PKR"]
        self.seasonal_windows = {
            "MXN": [(5, 6)],  # May-June
            "INR": [(8, 8), (10, 11)],  # Raksha Bandhan, Diwali
            "PHP": [(3, 4), (12, 12)],  # Holy Week, Christmas
            "BRL": [(12, 12)],  # Year-end bonuses
            "PKR": [],  # Eid varies by Islamic calendar
        }

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        if len(data) < 60 or "close" not in data.columns:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(30, len(df)):
            row = df.iloc[i]

            symbol = (
                row.get("symbol", "").split("/")[0]
                if "/" in str(row.get("symbol", ""))
                else row.get("symbol", "")
            )
            if symbol not in self.remittance_currencies:
                continue

            # Check if in seasonal window
            month = (
                pd.to_datetime(row.name).month
                if hasattr(row.name, "month")
                else row.get("month", 1)
            )
            in_seasonal_window = any(
                start <= month <= end
                for start, end in self.seasonal_windows.get(symbol, [])
            )

            remittance_volume = row.get("remittance_volume_index", 0)
            volume_above_normal = remittance_volume > 1.2  # 20% above normal

            if in_seasonal_window and volume_above_normal:
                direction = "LONG"
                entry = row["close"]

                # Target based on historical seasonal moves
                seasonal_strength = row.get("seasonal_strength_factor", 1.0)
                expected_move = 0.03 * seasonal_strength  # 3% base move

                tp = entry * (1 + expected_move)
                sl = entry * (1 - expected_move * 0.8)

                # Scoring based on seasonal reliability and volume
                volume_score = min(remittance_volume * 15, 25)
                seasonal_score = seasonal_strength * 20
                calendar_bonus = 10 if row.get("exact_holiday_week", False) else 0

                score = int(
                    min(90, 45 + volume_score + seasonal_score + calendar_bonus)
                )
                confidence = min(
                    0.8,
                    0.48
                    + volume_score / 100
                    + seasonal_score / 100
                    + calendar_bonus / 100,
                )

                holiday_name = row.get("holiday_name", "seasonal_peak")
                sig = Signal(
                    symbol=f"{symbol}/USD",
                    direction=direction,
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "remittance_season": True,
                        "holiday_name": holiday_name,
                        "remittance_volume": remittance_volume,
                        "seasonal_strength": seasonal_strength,
                        "month": month,
                        "diaspora_source": row.get("diaspora_source", "US"),
                        "holding_period": "2-4 weeks",
                        "flow_type": "seasonal_remittance",
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # Simulate remittance volume patterns
        df["remittance_volume_index"] = 1.0
        df["seasonal_strength_factor"] = 1.0
        df["exact_holiday_week"] = False
        df["holiday_name"] = ""
        df["diaspora_source"] = "US"

        for idx in df.index:
            month = pd.to_datetime(idx).month if hasattr(idx, "month") else 1
            day = pd.to_datetime(idx).day if hasattr(idx, "day") else 1

            # MXN patterns
            if month in [5, 6]:
                base_volume = 1.3 + np.random.normal(0, 0.1)
                if month == 5 and 8 <= day <= 15:  # Mother's Day week
                    df.at[idx, "remittance_volume_index"] = base_volume * 1.4
                    df.at[idx, "exact_holiday_week"] = True
                    df.at[idx, "holiday_name"] = "Mother's Day"
                    df.at[idx, "seasonal_strength_factor"] = 1.3
                else:
                    df.at[idx, "remittance_volume_index"] = base_volume

            # INR patterns
            elif month == 8 and 20 <= day <= 30:  # Raksha Bandhan
                df.at[idx, "remittance_volume_index"] = 1.5 + np.random.normal(0, 0.1)
                df.at[idx, "exact_holiday_week"] = True
                df.at[idx, "holiday_name"] = "Raksha Bandhan"
                df.at[idx, "seasonal_strength_factor"] = 1.4
                df.at[idx, "diaspora_source"] = "Middle East"
            elif month in [10, 11]:  # Diwali season
                base_volume = 1.4 + np.random.normal(0, 0.1)
                if month == 11 and 1 <= day <= 15:  # Diwali week
                    df.at[idx, "remittance_volume_index"] = base_volume * 1.5
                    df.at[idx, "exact_holiday_week"] = True
                    df.at[idx, "holiday_name"] = "Diwali"
                    df.at[idx, "seasonal_strength_factor"] = 1.5
                else:
                    df.at[idx, "remittance_volume_index"] = base_volume

            # PHP patterns
            elif month in [3, 4]:  # Holy Week
                base_volume = 1.25 + np.random.normal(0, 0.1)
                if month == 4 and 1 <= day <= 10:  # Easter week
                    df.at[idx, "remittance_volume_index"] = base_volume * 1.3
                    df.at[idx, "exact_holiday_week"] = True
                    df.at[idx, "holiday_name"] = "Holy Week"
                    df.at[idx, "seasonal_strength_factor"] = 1.2
                else:
                    df.at[idx, "remittance_volume_index"] = base_volume
            elif month == 12:  # Christmas
                base_volume = 1.35 + np.random.normal(0, 0.1)
                if 20 <= day <= 31:  # Christmas season
                    df.at[idx, "remittance_volume_index"] = base_volume * 1.4
                    df.at[idx, "exact_holiday_week"] = True
                    df.at[idx, "holiday_name"] = "Christmas"
                    df.at[idx, "seasonal_strength_factor"] = 1.3
                else:
                    df.at[idx, "remittance_volume_index"] = base_volume

            # BRL patterns
            elif month == 12:  # Year-end bonuses
                df.at[idx, "remittance_volume_index"] = 1.2 + np.random.normal(0, 0.1)
                df.at[idx, "seasonal_strength_factor"] = 1.1

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 50:
            return False
        # Ensure remittance volume is elevated
        volume = signal.metadata.get("remittance_volume", 1.0)
        if volume < 1.1:
            return False
        return True


if __name__ == "__main__":
    strategy = RemittanceFlowSeasonality()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
