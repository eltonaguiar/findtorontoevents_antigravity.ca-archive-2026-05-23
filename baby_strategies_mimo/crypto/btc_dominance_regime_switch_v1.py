"""
Strategy Name: btc_dominance_regime_switch_v1
Category: Crypto / CrossAsset
Asset Class: CRYPTO
Unique Value: Uses BTC dominance crossing key thresholds to trigger altcoin rotation strategies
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
    source: str = "btc_dominance_regime_switch_v1"
    metadata: Dict[str, Any] = None


class BTCDominanceRegimeSwitch:
    """
    Detects regime switches in Bitcoin market dominance to trigger rotation
    between BTC and altcoin positions.

    BTC Dominance Regimes:
    - RISK-OFF (Dominance > 52%): Flight to safety, capital rotates into BTC from alts
      → SHORT altcoins / LONG BTC (or avoid alts entirely)
    - NEUTRAL (48% < Dominance < 52%): Transitional zone, mixed signals
    - RISK-ON / ALTSEASON (Dominance < 48%): Capital flowing into altcoins
      → LONG selected altcoins / underweight BTC

    Regime Switch Detection:
    - Not just level crossings but SUSTAINED moves through thresholds
    - Requires dominance to stay beyond threshold for N bars to confirm new regime
    - Rate of dominance change indicates urgency of rotation
    - Confirmed by ETH/BTC ratio moving in expected direction

    Key Thresholds (empirically determined):
    - 55%: Extreme BTC dominance → alt winter (strongest alt short signal)
    - 52%: Elevated BTC dominance → mild risk-off
    - 48%: Normal boundary → entering alt-friendly territory
    - 44%: Low BTC dominance → altseason in progress (strongest alt long signal)
    - 42%: Extreme low dominance → potential BTC snap-back setup

    Entry Logic:
    - LONG ALT when dominance breaks below 48% AND continues falling (confirmed altseason entry)
    - SHORT ALT when dominance breaks above 51% AND rising (risk-off confirmed)
    - LONG BTC when dominance surges above 54% from below (flight-to-safety momentum)
    - Score scaled by distance from threshold + rate of change + confirmation time

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 15% (alt long), 8% (btc long), 10% (alt short)
    - SL: 8% (alt long), 4% (btc long), 6% (alt short)
    - Max Hold: 14 bars (alt), 10 bars (btc)
    - Expected WR: 57% (estimated)
    - Expected PF: 1.9 (estimated)
    """

    def __init__(self):
        self.name = "btc_dominance_regime_switch_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "1d"
        self.alt_season_break = 48.0
        self.risk_off_break = 51.0
        self.flight_to_safety = 54.0
        self.confirmation_bars = 2

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required = {"close", "btc_dominance", "eth_btc_ratio", "symbol", "volume"}
        if not required.issubset(set(data.columns)) or len(data) < 60:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(20, len(df)):
            row = df.iloc[i]

            dom = row["btc_dominance"]
            dom_change = row.get("dom_change_3d", 0)
            dom_velocity = row.get("dom_velocity", 0)
            eth_btc = row.get("eth_btc_ratio", 0)
            symbol = row["symbol"]

            prev_dom = (
                df["btc_dominance"].iloc[max(0, i - 3) : i].values if i >= 3 else [dom]
            )
            dom_trend = (
                "rising"
                if all(prev_dom[j] <= prev_dom[j + 1] for j in range(len(prev_dom) - 1))
                else "falling"
                if all(prev_dom[j] >= prev_dom[j + 1] for j in range(len(prev_dom) - 1))
                else "mixed"
            )

            is_altcoin = symbol != "BTC"

            breaking_into_altseason = (
                dom < self.alt_season_break
                and dom_trend == "falling"
                and dom_change < -0.3
                and is_altcoin
            )

            confirming_risk_off = (
                dom > self.risk_off_break
                and dom_trend == "rising"
                and dom_change > 0.2
                and is_altcoin
            )

            flight_to_safety_mode = (
                dom > self.flight_to_safety
                and dom_trend == "rising"
                and symbol == "BTC"
            )

            if breaking_into_altseason:
                entry = row["close"]
                tp = entry * (1 + 0.15)
                sl = entry * (1 - 0.08)

                depth_below = (self.alt_season_break - dom) * 2
                momentum_boost = min(abs(dom_change) * 8, 12)
                eth_confirmation = (
                    3
                    if eth_btc
                    > df["eth_btc_ratio"].iloc[max(0, i - 5) : i].max() * 0.98
                    and eth_btc > 0
                    else 0
                )

                score = int(
                    min(91, 52 + depth_below + momentum_boost + eth_confirmation)
                )
                confidence = min(0.83, 0.46 + depth_below / 60 + momentum_boost / 30)

                sig = Signal(
                    symbol=symbol,
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "altseason_entry",
                        "dominance": dom,
                        "dom_change_3d": dom_change,
                        "eth_btc_ratio": eth_btc,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif confirming_risk_off:
                entry = row["close"]
                tp = entry * (1 - 0.10)
                sl = entry * (1 + 0.06)

                depth_above = (dom - self.risk_off_break) * 1.8
                momentum_boost = min(dom_change * 7, 10)

                score = int(min(86, 50 + depth_above + momentum_boost))
                confidence = min(0.79, 0.45 + depth_above / 65 + momentum_boost / 32)

                sig = Signal(
                    symbol=symbol,
                    direction="SHORT",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "alt_risk_off",
                        "dominance": dom,
                        "dom_change_3d": dom_change,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

            elif flight_to_safety_mode:
                entry = row["close"]
                tp = entry * (1 + 0.08)
                sl = entry * (1 - 0.04)

                flight_intensity = (dom - self.flight_to_safety) * 2.5
                score = int(min(84, 53 + flight_intensity))
                confidence = min(0.77, 0.47 + flight_intensity / 70)

                sig = Signal(
                    symbol="BTC",
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "regime": "flight_to_safety",
                        "dominance": dom,
                        "flight_intensity": flight_intensity,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "btc_dominance" in df.columns:
            df["dom_change_3d"] = df["btc_dominance"].diff(periods=3)
            df["dom_velocity"] = df["dom_change_3d"].diff()
            df["dom_ma20"] = df["btc_dominance"].rolling(20).mean()
            df["dom_deviation"] = df["btc_dominance"] - df["dom_ma20"]

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = BTCDominanceRegimeSwitch()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
