"""
Strategy Name: smart_contract_audit_score_momentum_v1
Category: Crypto / OnChain
Asset Class: CRYPTO
Unique Value: Combines GoPlus security scoring with volume surge detection for risk-adjusted entries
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
    source: str = "smart_contract_audit_score_momentum_v1"
    metadata: Dict[str, Any] = None


class SmartContractAuditScoreMomentum:
    """
    Uses GoPlus security audit scores combined with volume momentum for safer
    altcoin entries. This filters out risky tokens while catching legitimate breakouts.

    GoPlus Security Dimensions (each 0-100):
    - Contract trust score (verified source code, proxy pattern safety)
    - Token economics health (mint function ownership, tax mechanics)
    - Ownership concentration (can owner rug? honeypot check)
    - Social/website legitimacy (contract deployer history)

    The edge comes from combining:
    1. Security gate: Only consider tokens with composite score > 70
    2. Volume surge: 3x+ volume increase on improving audit trend
    3. Audit improvement momentum: Score rising over past 7 days (project maturing)
    4. Price-volume confirmation: Breakout volume aligns with improved fundamentals

    Entry Logic:
    - LONG when: audit_score > 70 AND audit_momentum_7d > 5 AND volume_ratio > 3
      AND price breaks above 20-day high (security-confirmed breakout)
    - AVOID SHORT: Strategy only generates longs (shorting low-cap alts with unknown
      contracts is asymmetrically dangerous)

    Backtest Parameters:
    - Timeframe: 4h
    - TP: 12%
    - SL: 7%
    - Max Hold: 36 bars
    - Expected WR: 58% (estimated)
    - Expected PF: 2.2 (estimated)
    """

    def __init__(self):
        self.name = "smart_contract_audit_score_momentum_v1"
        self.asset_class = "CRYPTO"
        self.timeframe = "4h"
        self.min_security_score = 70
        self.audit_momentum_threshold = 5.0
        self.volume_surge_multiple = 3.0
        self.breakout_lookback = 20

    def generate_signals(self, data: pd.DataFrame) -> List[Signal]:
        signals = []

        required = {
            "audit_composite_score",
            "audit_contract_trust",
            "audit_token_health",
            "audit_owner_risk",
            "volume",
            "close",
            "high",
            "low",
        }
        if not required.issubset(set(data.columns)) or len(data) < 180:
            return signals

        df = self.calculate_indicators(data).copy()

        for i in range(self.breakout_lookback + 10, len(df)):
            row = df.iloc[i]

            audit_score = row["audit_composite_score"]
            audit_momentum = row.get("audit_momentum_7d", 0)
            volume_ratio = row.get("volume_ratio_20", 1.0)
            contract_trust = row["audit_contract_trust"]
            owner_risk = row["audit_owner_risk"]

            passes_security_gate = (
                audit_score >= self.min_security_score
                and contract_trust >= 75
                and owner_risk <= 25
            )

            has_volume_confirmation = volume_ratio >= self.volume_surge_multiple
            has_improving_fundamentals = audit_momentum >= self.audit_momentum_threshold

            recent_high = df["high"].iloc[i - self.breakout_lookback : i].max()
            is_breakout = row["close"] > recent_high * 1.002

            if (
                passes_security_gate
                and has_improving_fundamentals
                and has_volume_confirmation
                and is_breakout
            ):
                entry = row["close"]
                atr = row.get("atr_14", entry * 0.03)
                tp = entry * (1 + 0.12)
                sl = entry * (1 - 0.07)

                security_bonus = min((audit_score - self.min_security_score) / 3, 10)
                momentum_bonus = min(audit_momentum * 0.8, 16)
                volume_confidence = min(np.log(volume_ratio) * 8, 14)

                score = int(
                    min(94, 50 + security_bonus + momentum_bonus + volume_confidence)
                )
                base_confidence = (
                    0.45
                    + audit_score / 400
                    + audit_momentum / 150
                    + min(volume_ratio / 50, 0.15)
                )
                confidence = min(0.88, base_confidence)

                sig = Signal(
                    symbol=row.get("symbol", "ALT"),
                    direction="LONG",
                    entry_price=entry,
                    take_profit=tp,
                    stop_loss=sl,
                    score=score,
                    confidence=confidence,
                    metadata={
                        "security_score": audit_score,
                        "audit_momentum": audit_momentum,
                        "volume_ratio": volume_ratio,
                        "breakout_above": recent_high,
                    },
                )
                if self.validate_signal(sig):
                    signals.append(sig)

        return signals

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        if "audit_composite_score" in df.columns:
            df["audit_momentum_7d"] = df["audit_composite_score"].diff(
                periods=42
            )  # 42 4h bars ≈ 7d

        if "volume" in df.columns:
            df["volume_ma_20"] = (
                df["volume"].rolling(window=self.breakout_lookback).mean()
            )
            df["volume_ratio_20"] = df["volume"] / df["volume_ma_20"].replace(0, np.nan)
            df["volume_ratio_20"] = df["volume_ratio_20"].fillna(1.0)

        high_low = df["high"] - df["low"]
        prev_close = df["close"].shift(1)
        tr = pd.concat(
            [high_low, abs(df["close"] - prev_close), abs(df["low"] - prev_close)],
            axis=1,
        ).max(axis=1)
        df["atr_14"] = tr.rolling(window=14).mean()

        return df

    def validate_signal(self, signal: Signal) -> bool:
        if signal.score < 40:
            return False
        if signal.direction == "LONG" and signal.confidence >= 0.90:
            return False
        return True


if __name__ == "__main__":
    strategy = SmartContractAuditScoreMomentum()
    print(
        f"{strategy.name} initialized | Asset Class: {strategy.asset_class} | TF: {strategy.timeframe}"
    )
