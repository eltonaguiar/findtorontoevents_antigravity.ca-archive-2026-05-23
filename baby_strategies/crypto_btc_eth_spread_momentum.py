"""
CryptoBTCETHSpreadMomentumStrategy - Baby Strat
================================================

Strategy: Momentum breakout on the BTC-ETH relative-strength spread.

Hypothesis:
    When BTC outperforms ETH on a 20-period MA basis AND the composite
    RSI is below 60, BTC is entering a momentum leg that tends to persist
    for several bars.  The reverse (ETH outperforms) signals an alt-season
    rotation worth trading from the ETH side.

Required data: close, high, low, volume (OHLCV) for both BTC and ETH.
Parameters:
    spread_ma   (default 20)  — period for spread MA
    rsi_period  (default 14)  — RSI period on the spread
    rsi_long    (default 55)  — RSI threshold for LONG entry
    rsi_short   (default 45)  — RSI threshold for SHORT entry
    atr_period  (default 14)  — ATR period for TP/SL
    tp_mult     (default 2.5) — ATR multiple for take-profit
    sl_mult     (default 1.2) — ATR multiple for stop-loss
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
    "AVAXUSDT", "DOTUSDT", "LINKUSDT", "ADAUSDT", "MATICUSDT",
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


class CryptoBTCETHSpreadMomentumStrategy:
    """BTC-ETH spread momentum breakout with RSI confirmation."""

    def __init__(self, params: Optional[Dict] = None) -> None:
        p = params or {}
        self.spread_ma = int(p.get("spread_ma", 20))
        self.rsi_period = int(p.get("rsi_period", 14))
        self.rsi_long = float(p.get("rsi_long", 55))
        self.rsi_short = float(p.get("rsi_short", 45))
        self.atr_period = int(p.get("atr_period", 14))
        self.tp_mult = float(p.get("tp_mult", 2.5))
        self.sl_mult = float(p.get("sl_mult", 1.2))

    # ------------------------------------------------------------------
    def generate_signals(
        self,
        btc_data: pd.DataFrame,
        eth_data: pd.DataFrame,
        symbol: str = "BTCUSDT",
    ) -> List[Signal]:
        min_len = max(self.spread_ma, self.rsi_period, self.atr_period) + 5
        if len(btc_data) < min_len or len(eth_data) < min_len:
            return []

        btc_ret = btc_data["close"].pct_change()
        eth_ret = eth_data["close"].pct_change()
        spread = (btc_ret - eth_ret).dropna()

        spread_ma = spread.rolling(self.spread_ma).mean()
        rsi = self._rsi(spread, self.rsi_period)

        current_spread = float(spread.iloc[-1])
        current_ma = float(spread_ma.iloc[-1])
        current_rsi = float(rsi.iloc[-1])

        price = float(btc_data["close"].iloc[-1])
        atr = float(self._atr(btc_data, self.atr_period).iloc[-1])

        signals: List[Signal] = []

        # BTC momentum leg: spread > MA + RSI confirms
        if current_spread > current_ma and current_rsi > self.rsi_long:
            confidence = min(0.85, 0.5 + (current_rsi - 50) / 100)
            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(price, 2),
                take_profit=round(price + self.tp_mult * atr, 2),
                stop_loss=round(price - self.sl_mult * atr, 2),
                reason=(
                    f"BTC-ETH spread above MA ({current_spread:.4f}>{current_ma:.4f}), "
                    f"RSI={current_rsi:.1f}"
                ),
            ))

        # ETH rotation leg: spread below MA + RSI weak
        elif current_spread < current_ma and current_rsi < self.rsi_short:
            confidence = min(0.80, 0.5 + (50 - current_rsi) / 100)
            signals.append(Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(price, 2),
                take_profit=round(price - self.tp_mult * atr, 2),
                stop_loss=round(price + self.sl_mult * atr, 2),
                reason=(
                    f"ETH rotation: spread below MA ({current_spread:.4f}<{current_ma:.4f}), "
                    f"RSI={current_rsi:.1f}"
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
