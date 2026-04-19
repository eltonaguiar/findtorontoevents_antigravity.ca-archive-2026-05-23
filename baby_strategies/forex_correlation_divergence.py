"""
ForexCorrelationDivergenceStrategy - Baby Strat
================================================

Strategy: Trade the breakdown in normally high correlation between
          GBP/USD and EUR/USD (or similar correlated pairs).

Hypothesis:
    EUR/USD and GBP/USD typically share a correlation of ~0.85.  When the
    rolling 20-period correlation drops below 0.5 one pair has diverged
    from the other, creating a mean-reversion opportunity: the diverging
    pair tends to converge back.  We sell the outperformer and buy the
    underperformer within the pair basket.

Suitable for: EURUSD vs GBPUSD, AUDUSD vs NZDUSD.

Parameters:
    corr_period      (default 20)  — rolling correlation window
    div_threshold    (default 0.5) — correlation below this = divergence
    mom_period       (default 10)  — short momentum to identify diverger
    atr_period       (default 14)
    tp_mult          (default 1.8)
    sl_mult          (default 0.9)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import pandas as pd
import numpy as np

PAIR_BASKETS: List[Tuple[str, str]] = [
    ("EURUSD", "GBPUSD"),
    ("AUDUSD", "NZDUSD"),
]


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class ForexCorrelationDivergenceStrategy:
    """Trade correlated FX pair divergence for mean-reversion entries."""

    def __init__(self, params: Optional[Dict] = None) -> None:
        p = params or {}
        self.corr_period = int(p.get("corr_period", 20))
        self.div_threshold = float(p.get("div_threshold", 0.5))
        self.mom_period = int(p.get("mom_period", 10))
        self.atr_period = int(p.get("atr_period", 14))
        self.tp_mult = float(p.get("tp_mult", 1.8))
        self.sl_mult = float(p.get("sl_mult", 0.9))

    # ------------------------------------------------------------------
    def generate_signals(
        self,
        data_a: pd.DataFrame,
        data_b: pd.DataFrame,
        sym_a: str = "EURUSD",
        sym_b: str = "GBPUSD",
    ) -> List[Signal]:
        min_len = max(self.corr_period, self.mom_period, self.atr_period) + 5
        if len(data_a) < min_len or len(data_b) < min_len:
            return []

        close_a = data_a["close"].astype(float)
        close_b = data_b["close"].astype(float)

        ret_a = close_a.pct_change()
        ret_b = close_b.pct_change()

        # Rolling correlation
        rolling_corr = ret_a.rolling(self.corr_period).corr(ret_b)
        current_corr = float(rolling_corr.iloc[-1])

        if current_corr >= self.div_threshold or np.isnan(current_corr):
            return []  # Pairs are still correlated — no divergence trade

        # Identify which pair has diverged via short-term momentum
        mom_a = float(close_a.iloc[-1] / close_a.iloc[-self.mom_period] - 1)
        mom_b = float(close_b.iloc[-1] / close_b.iloc[-self.mom_period] - 1)

        confidence = min(0.78, 0.5 + (self.div_threshold - current_corr) * 0.8)
        signals: List[Signal] = []

        # Trade the outperformer (mean revert back)
        if mom_a > mom_b:
            # A outperformed — sell A, expecting reversion
            price_a = float(close_a.iloc[-1])
            atr_a = float(self._atr(data_a, self.atr_period).iloc[-1])
            signals.append(Signal(
                symbol=sym_a,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(price_a, 5),
                take_profit=round(price_a - self.tp_mult * atr_a, 5),
                stop_loss=round(price_a + self.sl_mult * atr_a, 5),
                reason=f"Corr divergence {sym_a}/{sym_b}={current_corr:.2f}; {sym_a} overperformed",
            ))
        else:
            # B outperformed — sell B
            price_b = float(close_b.iloc[-1])
            atr_b = float(self._atr(data_b, self.atr_period).iloc[-1])
            signals.append(Signal(
                symbol=sym_b,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(price_b, 5),
                take_profit=round(price_b - self.tp_mult * atr_b, 5),
                stop_loss=round(price_b + self.sl_mult * atr_b, 5),
                reason=f"Corr divergence {sym_a}/{sym_b}={current_corr:.2f}; {sym_b} overperformed",
            ))

        return signals

    # ------------------------------------------------------------------
    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()
