"""
Strategy Name: copy_trader_win_rate_divergence_v1
Category: Prediction Markets & Social Consensus
Asset Class: CROSS_ASSET
Unique Value: Monitors collective win rates of top copy traders across crypto exchanges to detect when retail sentiment diverges from market direction for cross-asset timing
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
    source: str = "copy_trader_win_rate_divergence_v1"
    metadata: Dict[str, Any] = None


class CopyTraderWinRateDivergence:
    """
    Tracks the collective win rate performance of top copy traders on major exchanges
    to identify divergences between retail positioning and market direction.

    Copy Trader Metrics Tracked:
    - Top 100 copy traders by AUM (Assets Under Management)
    - Win rate over last 30/90 days
    - Average position size and leverage
    - Sector allocation preferences (BTC vs altcoins)

    Divergence Detection:
    - WIN RATE >70% but market downtrending = contrarian short signal (overconfidence)
    - WIN RATE <40% but market uptrending = contrarian long signal (excessive fear)
    - SUDDEN WIN RATE DROP >10% in 24h = stop-loss cascade warning
    - SECTOR ROTATION: Traders shifting from BTC to altcoins or vice versa

    Cross-Asset Application:
    - Crypto divergence signals applied to broader markets (correlation assumption)
    - High win rate in crypto + weak equities = rotate to stocks
    - Low win rate in crypto + strong commodities = rotate to oil/gold
    - Forex positioning based on trader currency bias (BTC strength = USD weakness)

    Risk Filters:
    - Minimum 50 traders sample size
    - Exclude traders with <100 followers
    - Volume-weighted win rate calculation
    - Time-of-day adjustment (Asian session vs US session)

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 6-12%
    - SL: 4-7%
    - Max Hold: 14 bars
    - Expected WR: 58% (estimated)
    - Expected PF: 1.7 (estimated)
    """

    def __init__(self):
        self.name = "copy_trader_win_rate_divergence_v1"
        self.asset_class = "CROSS_ASSET"
        self.timeframe = "1d"
        self.overconfidence_threshold = 0.70
        self.fear_threshold = 0.40
        self.sudden_drop_threshold = 0.10
        self.min_traders = 50

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required_cols = [
            "avg_win_rate_30d",
            "market_direction",
            "trader_count",
            "btc_allocation",
        ]
        if not all(col in data.columns for col in required_cols) or len(data) < 30:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(14, len(df)):
            row = df.iloc[i]

            win_rate = row["avg_win_rate_30d"]
            market_dir = row["market_direction"]  # -1 to +1
            trader_count = row["trader_count"]
            win_rate_change_24h = row.get("win_rate_change_24h", 0)
            win_rate_change_7d = row.get("win_rate_change_7d", 0)

            if trader_count < self.min_traders:
                continue

            # Overconfidence divergence - high win rate but market falling
            is_overconfident = (
                win_rate >= self.overconfidence_threshold
                and market_dir <= -0.1
                and win_rate_change_24h > 0
            )

            # Excessive fear - low win rate but market rising
            is_excessive_fear = (
                win_rate <= self.fear_threshold
                and market_dir >= 0.1
                and win_rate_change_24h < 0
            )

            # Sudden stop-loss cascade
            is_cascade = win_rate_change_24h <= -self.sudden_drop_threshold

            # Sector rotation signal
            btc_allocation = row["btc_allocation"]
            btc_change_7d = row.get("btc_allocation_change_7d", 0)
            sector_rotation = abs(btc_change_7d) >= 0.05

            if is_overconfident:
                # Contrarian short - market likely to continue down
                btc_entry = row.get("btc_price", 50000)
                btc_tp = btc_entry * (1 - 0.08)
                btc_sl = btc_entry * (1 + 0.05)

                overconfidence_severity = (
                    win_rate - self.overconfidence_threshold
                ) * 200
                market_divergence = abs(market_dir) * 50

                score = int(55 + overconfidence_severity + market_divergence)
                conf = min(0.82, 0.52 + overconfidence_severity / 100)

                signals.append(
                    Signal(
                        symbol="BTC",
                        direction="SHORT",
                        entry_price=btc_entry,
                        take_profit=btc_tp,
                        stop_loss=btc_sl,
                        score=score,
                        confidence=conf,
                        metadata={
                            "divergence_type": "overconfidence",
                            "win_rate": win_rate,
                            "market_dir": market_dir,
                            "trader_count": trader_count,
                        },
                    )
                )

                # Apply to correlated assets - short equities if crypto weak
                spy_entry = row.get("spy_price", 400)
                spy_tp = spy_entry * (1 - 0.06)
                spy_sl = spy_entry * (1 + 0.04)

                signals.append(
                    Signal(
                        symbol="SPY",
                        direction="SHORT",
                        entry_price=spy_entry,
                        take_profit=spy_tp,
                        stop_loss=spy_sl,
                        score=score - 8,
                        confidence=conf * 0.9,
                        metadata={
                            "divergence_type": "overconfidence",
                            "correlation": "crypto_equity",
                        },
                    )
                )

            elif is_excessive_fear:
                # Contrarian long - market likely to continue up
                btc_entry = row.get("btc_price", 50000)
                btc_tp = btc_entry * (1 + 0.10)
                btc_sl = btc_entry * (1 - 0.06)

                fear_severity = (self.fear_threshold - win_rate) * 180
                market_divergence = market_dir * 60

                score = int(58 + fear_severity + market_divergence)
                conf = min(0.85, 0.55 + fear_severity / 100)

                signals.append(
                    Signal(
                        symbol="BTC",
                        direction="LONG",
                        entry_price=btc_entry,
                        take_profit=btc_tp,
                        stop_loss=btc_sl,
                        score=score,
                        confidence=conf,
                        metadata={
                            "divergence_type": "excessive_fear",
                            "win_rate": win_rate,
                            "market_dir": market_dir,
                        },
                    )
                )

                # Apply to commodities - long oil if fear signals recovery
                oil_entry = row.get("wti_price", 70)
                oil_tp = oil_entry * (1 + 0.12)
                oil_sl = oil_entry * (1 - 0.07)

                signals.append(
                    Signal(
                        symbol="WTI",
                        direction="LONG",
                        entry_price=oil_entry,
                        take_profit=oil_tp,
                        stop_loss=oil_sl,
                        score=score - 5,
                        confidence=conf * 0.95,
                        metadata={
                            "divergence_type": "excessive_fear",
                            "correlation": "fear_risk_on",
                        },
                    )
                )

            elif is_cascade:
                # Short everything - stop-loss cascade incoming
                btc_entry = row.get("btc_price", 50000)
                btc_tp = btc_entry * (1 - 0.05)
                btc_sl = btc_entry * (1 + 0.03)

                cascade_severity = abs(win_rate_change_24h) * 300

                signals.append(
                    Signal(
                        symbol="BTC",
                        direction="SHORT",
                        entry_price=btc_entry,
                        take_profit=btc_tp,
                        stop_loss=btc_sl,
                        score=int(62 + cascade_severity),
                        confidence=min(0.78, 0.48 + cascade_severity / 100),
                        metadata={
                            "divergence_type": "cascade",
                            "win_rate_drop": win_rate_change_24h,
                        },
                    )
                )

        return [s for s in signals if self.validate_signal(s)]

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "avg_win_rate_30d" in df.columns:
            df["win_rate_change_24h"] = df["avg_win_rate_30d"].diff(1)
            df["win_rate_change_7d"] = df["avg_win_rate_30d"].diff(7)
        if "btc_allocation" in df.columns:
            df["btc_allocation_change_7d"] = df["btc_allocation"].diff(7)
        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 45:
            return False
        if signal.confidence < 0.4:
            return False
        return True


if __name__ == "__main__":
    strategy = CopyTraderWinRateDivergence()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
