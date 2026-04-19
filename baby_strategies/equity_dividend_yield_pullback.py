"""
EquityDividendYieldPullbackStrategy - Baby Strat
=================================================

Strategy: Buy high-dividend-yield equities during pullbacks in uptrends.

Hypothesis:
    High-yield stocks (DIV yield > 3%) act as bond proxies but also
    retain equity upside.  When a stock with a strong 200-day uptrend
    pulls back to its 20-day Bollinger lower band with RSI < 45 it
    offers an attractive risk-adjusted entry: yield cushions downside
    while the trend provides mean-reversion upside.

Suitable for: individual dividend stocks, income ETFs (daily).

Parameters:
    sma_trend      (default 200) — uptrend filter SMA
    bb_period      (default 20)  — Bollinger period
    bb_std         (default 2.0) — Bollinger std multiplier
    rsi_period     (default 14)
    rsi_pullback   (default 45)  — RSI must be below this for entry
    min_yield      (default 0.03)— minimum dividend yield (annual)
    atr_period     (default 14)
    tp_mult        (default 2.5)
    sl_mult        (default 1.2)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

# Approximate annual dividend yields (update quarterly in production)
DIVIDEND_YIELDS: Dict[str, float] = {
    "T": 0.065,    # AT&T ~6.5%
    "VZ": 0.065,   # Verizon
    "MO": 0.085,   # Altria ~8.5%
    "PM": 0.056,   # Philip Morris
    "KO": 0.030,   # Coca-Cola
    "PEP": 0.028,  # PepsiCo
    "JNJ": 0.030,  # J&J
    "XOM": 0.035,  # ExxonMobil
    "CVX": 0.040,  # Chevron
    "VYM": 0.030,  # Vanguard High Dividend ETF
    "SCHD": 0.034, # Schwab US Dividend ETF
    "DVY": 0.040,  # iShares Select Dividend ETF
}

SYMBOLS = list(DIVIDEND_YIELDS.keys())


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class EquityDividendYieldPullbackStrategy:
    """High-yield dividend pullback to Bollinger lower band in uptrend."""

    def __init__(self, params: Optional[Dict] = None) -> None:
        p = params or {}
        self.sma_trend = int(p.get("sma_trend", 200))
        self.bb_period = int(p.get("bb_period", 20))
        self.bb_std = float(p.get("bb_std", 2.0))
        self.rsi_period = int(p.get("rsi_period", 14))
        self.rsi_pullback = float(p.get("rsi_pullback", 45))
        self.min_yield = float(p.get("min_yield", 0.03))
        self.atr_period = int(p.get("atr_period", 14))
        self.tp_mult = float(p.get("tp_mult", 2.5))
        self.sl_mult = float(p.get("sl_mult", 1.2))

    # ------------------------------------------------------------------
    def generate_signals(
        self,
        data: pd.DataFrame,
        symbol: str = "VYM",
    ) -> List[Signal]:
        min_len = max(self.sma_trend, self.bb_period, self.rsi_period, self.atr_period) + 5
        if len(data) < min_len:
            return []

        div_yield = DIVIDEND_YIELDS.get(symbol.upper(), 0.0)
        if div_yield < self.min_yield:
            return []

        close = data["close"].astype(float)
        price = float(close.iloc[-1])

        sma200 = float(close.rolling(self.sma_trend).mean().iloc[-1])
        if price < sma200:
            return []  # Only trade uptrend stocks

        bb_ma = close.rolling(self.bb_period).mean()
        bb_lower = bb_ma - self.bb_std * close.rolling(self.bb_period).std()

        rsi = float(self._rsi(close, self.rsi_period).iloc[-1])
        atr = float(self._atr(data, self.atr_period).iloc[-1])
        current_lower = float(bb_lower.iloc[-1])

        signals: List[Signal] = []

        # Pullback to lower BB while in uptrend
        if price <= current_lower * 1.005 and rsi <= self.rsi_pullback:
            yield_bonus = min(0.10, div_yield * 2)
            confidence = min(0.82, 0.50 + yield_bonus + (self.rsi_pullback - rsi) / 100)
            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(price, 2),
                take_profit=round(price + self.tp_mult * atr, 2),
                stop_loss=round(price - self.sl_mult * atr, 2),
                reason=(
                    f"Dividend pullback: yield={div_yield:.1%}, "
                    f"price at lower BB, RSI={rsi:.1f}, above SMA200"
                ),
            ))

        return signals

    # ------------------------------------------------------------------
    def _rsi(self, series: pd.Series, period: int) -> pd.Series:
        delta = series.diff()
        gains = delta.clip(lower=0)
        losses = (-delta).clip(lower=0)
        avg_g = gains.rolling(period, min_periods=1).mean()
        avg_l = losses.rolling(period, min_periods=1).mean()
        rs = avg_g / avg_l.replace(0, np.nan)
        return 100 - (100 / (1 + rs))

    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()
