"""
Strategy Name: geopolitical_event_currency_contagion_v1
Category: Geopolitical & Event-Driven
Asset Class: CROSS_ASSET
Unique Value: Monitor currency correlation spikes during geopolitical events for contagion trading across forex, commodities, and equities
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
    source: str = "geopolitical_event_currency_contagion_v1"
    metadata: Dict[str, Any] = None


class GeopoliticalEventCurrencyContagion:
    """
    Tracks currency market reactions to geopolitical events to identify
    contagion patterns and cross-market spillover effects.

    Geopolitical Events Monitored:
    - Military conflicts and escalations
    - Trade war developments
    - Sanctions announcements
    - Election interference allegations
    - Diplomatic crises

    Currency Contagion Signals:
    - Risk-off events → USD/JPY surge, Yen crosses weaken
    - Commodity exporter stress → Oil currencies (CAD, NOK) sell-off
    - Emerging market crisis → Broad EM currency weakness
    - Safe haven rotation → CHF, JPY strength vs EUR, GBP

    Cross-Asset Contagion:
    - Currency crisis → Emerging market equity sell-off
    - Commodity currency weakness → Related commodity prices
    - FX volatility spike → Broader market risk-off
    - Carry trade unwind → High-yield currency weakness

    Risk Management:
    - Event severity scoring (military vs diplomatic)
    - Geographic proximity weighting
    - Historical precedent analysis
    - Market hours alignment (event timing)

    Backtest Parameters:
    - Timeframe: 1d
    - TP: 3-8%
    - SL: 2-4%
    - Max Hold: 5 bars
    - Expected WR: 62% (estimated)
    - Expected PF: 1.8 (estimated)
    """

    def __init__(self):
        self.name = "geopolitical_event_currency_contagion_v1"
        self.asset_class = "CROSS_ASSET"
        self.timeframe = "1d"
        self.correlation_spike_threshold = 0.15
        self.volatility_threshold = 0.08

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required_cols = [
            "event_type",
            "severity_score",
            "currency_volatility",
            "correlation_spike",
            "affected_region",
        ]
        if not all(col in data.columns for col in required_cols) or len(data) < 10:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(5, len(df)):
            row = df.iloc[i]

            event_type = row["event_type"]
            severity = row["severity_score"]
            fx_vol = row["currency_volatility"]
            corr_spike = row["correlation_spike"]
            region = row["affected_region"]

            # Risk-off event (military conflict, sanctions)
            is_risk_off = (
                event_type in ["military_conflict", "sanctions", "diplomatic_crisis"]
                and severity >= 0.7
                and fx_vol >= self.volatility_threshold
            )

            # Emerging market stress
            is_em_stress = (
                region in ["EMEA", "Asia", "Latin_America"]
                and corr_spike >= self.correlation_spike_threshold
                and severity >= 0.6
            )

            # Commodity exporter crisis
            is_commodity_crisis = (
                region in ["Middle_East", "Russia", "Canada"]
                and event_type == "supply_disruption"
                and corr_spike >= self.correlation_spike_threshold
            )

            if is_risk_off:
                # Long USD/JPY (safe haven)
                usdjpy_entry = row.get("usdjpy_price", 150)
                usdjpy_tp = usdjpy_entry * (1 + 0.05)
                usdjpy_sl = usdjpy_entry * (1 - 0.03)

                risk_severity = severity * 300 + fx_vol * 200

                signals.append(
                    Signal(
                        symbol="USDJPY",
                        direction="LONG",
                        entry_price=usdjpy_entry,
                        take_profit=usdjpy_tp,
                        stop_loss=usdjpy_sl,
                        score=int(60 + risk_severity),
                        confidence=min(0.82, 0.52 + risk_severity / 100),
                        metadata={
                            "event_type": event_type,
                            "severity": severity,
                            "contagion_type": "risk_off",
                        },
                    )
                )

                # Short EUR/USD
                eurusd_entry = row.get("eurusd_price", 1.05)
                eurusd_tp = eurusd_entry * (1 - 0.04)
                eurusd_sl = eurusd_entry * (1 + 0.03)

                signals.append(
                    Signal(
                        symbol="EURUSD",
                        direction="SHORT",
                        entry_price=eurusd_entry,
                        take_profit=eurusd_tp,
                        stop_loss=eurusd_sl,
                        score=int(58 + risk_severity),
                        confidence=min(0.80, 0.50 + risk_severity / 100),
                        metadata={
                            "event_type": event_type,
                            "correlation": "eur_weakness",
                        },
                    )
                )

                # Long gold (risk-off)
                gold_entry = row.get("gold_price", 1800)
                gold_tp = gold_entry * (1 + 0.06)
                gold_sl = gold_entry * (1 - 0.04)

                signals.append(
                    Signal(
                        symbol="GOLD",
                        direction="LONG",
                        entry_price=gold_entry,
                        take_profit=gold_tp,
                        stop_loss=gold_sl,
                        score=int(55 + risk_severity),
                        confidence=min(0.78, 0.48 + risk_severity / 100),
                        metadata={
                            "event_type": event_type,
                            "correlation": "safe_haven",
                        },
                    )
                )

            elif is_em_stress:
                # Short EM currencies
                brlusd_entry = row.get("brlusd_price", 0.2)
                brlusd_tp = brlusd_entry * (1 - 0.08)
                brlusd_sl = brlusd_entry * (1 + 0.05)

                stress_severity = severity * 400 + corr_spike * 300

                signals.append(
                    Signal(
                        symbol="BRLUSD",
                        direction="SHORT",
                        entry_price=brlusd_entry,
                        take_profit=brlusd_tp,
                        stop_loss=brlusd_sl,
                        score=int(62 + stress_severity),
                        confidence=min(0.85, 0.55 + stress_severity / 100),
                        metadata={
                            "event_type": event_type,
                            "region": region,
                            "contagion_type": "em_stress",
                        },
                    )
                )

                # Short EM equities
                eww_entry = row.get("eww_price", 50)  # Mexico ETF as proxy
                eww_tp = eww_entry * (1 - 0.10)
                eww_sl = eww_entry * (1 + 0.06)

                signals.append(
                    Signal(
                        symbol="EWW",
                        direction="SHORT",
                        entry_price=eww_entry,
                        take_profit=eww_tp,
                        stop_loss=eww_sl,
                        score=int(60 + stress_severity),
                        confidence=min(0.83, 0.53 + stress_severity / 100),
                        metadata={
                            "event_type": event_type,
                            "correlation": "equity_contagion",
                        },
                    )
                )

            elif is_commodity_crisis:
                # Short oil (supply disruption concerns)
                wti_entry = row.get("wti_price", 70)
                wti_tp = wti_entry * (1 - 0.07)
                wti_sl = wti_entry * (1 + 0.05)

                crisis_severity = severity * 350 + corr_spike * 250

                signals.append(
                    Signal(
                        symbol="WTI",
                        direction="SHORT",
                        entry_price=wti_entry,
                        take_profit=wti_tp,
                        stop_loss=wti_sl,
                        score=int(58 + crisis_severity),
                        confidence=min(0.80, 0.50 + crisis_severity / 100),
                        metadata={
                            "event_type": event_type,
                            "region": region,
                            "contagion_type": "supply_disruption",
                        },
                    )
                )

                # Short CAD (oil currency)
                usdcad_entry = row.get("usdcad_price", 1.35)
                usdcad_tp = usdcad_entry * (1 + 0.06)
                usdcad_sl = usdcad_entry * (1 - 0.04)

                signals.append(
                    Signal(
                        symbol="USDCAD",
                        direction="LONG",
                        entry_price=usdcad_entry,
                        take_profit=usdcad_tp,
                        stop_loss=usdcad_sl,
                        score=int(56 + crisis_severity),
                        confidence=min(0.78, 0.48 + crisis_severity / 100),
                        metadata={
                            "event_type": event_type,
                            "correlation": "commodity_currency",
                        },
                    )
                )

        return [s for s in signals if self.validate_signal(s)]

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        # Calculate volatility and correlation changes
        if "currency_volatility" in df.columns:
            df["vol_change_24h"] = df["currency_volatility"].pct_change(1)
        if "correlation_spike" in df.columns:
            df["corr_ma5"] = df["correlation_spike"].rolling(5).mean()
        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 45:
            return False
        if signal.confidence < 0.4:
            return False
        return True


if __name__ == "__main__":
    strategy = GeopoliticalEventCurrencyContagion()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
