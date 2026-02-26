"""
Crypto ADX Pullback Trend Resume - Baby Strat
=============================================

Created by: codex_gpt5
Date: 2026-02-26
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class CryptoADXPullbackTrendResumeStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.ema_fast = self.params.get("ema_fast", 20)
        self.ema_slow = self.params.get("ema_slow", 50)
        self.adx_period = self.params.get("adx_period", 14)
        self.adx_threshold = self.params.get("adx_threshold", 22)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 2.2)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.3)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < max(self.ema_slow, self.adx_period, self.atr_period) + 5:
            return []

        close, high, low = data["close"], data["high"], data["low"]
        ema_fast = close.ewm(span=self.ema_fast, adjust=False).mean()
        ema_slow = close.ewm(span=self.ema_slow, adjust=False).mean()
        adx = self._adx(data, self.adx_period)
        atr = self._atr(data, self.atr_period)

        px = close.iloc[-1]
        prev_px = close.iloc[-2]
        ef, es = ema_fast.iloc[-1], ema_slow.iloc[-1]
        prev_ef = ema_fast.iloc[-2]
        cur_adx = adx.iloc[-1]
        cur_atr = atr.iloc[-1]

        bullish_trend = ef > es and cur_adx > self.adx_threshold
        bearish_trend = ef < es and cur_adx > self.adx_threshold
        pullback_long = low.iloc[-1] <= ef and prev_px < prev_ef and px > ef
        pullback_short = high.iloc[-1] >= ef and prev_px > prev_ef and px < ef

        signals: List[Signal] = []
        if bullish_trend and pullback_long:
            conf = min(0.95, 0.35 + (cur_adx - self.adx_threshold) / 35)
            signals.append(self._signal(symbol, "BUY", px, cur_atr, conf, f"ADX trend pullback resume (ADX={cur_adx:.1f})"))
        elif bearish_trend and pullback_short:
            conf = min(0.95, 0.35 + (cur_adx - self.adx_threshold) / 35)
            signals.append(self._signal(symbol, "SELL", px, cur_atr, conf, f"ADX trend pullback resume (ADX={cur_adx:.1f})"))
        return signals

    def _signal(self, symbol: str, direction: str, px: float, atr: float, conf: float, reason: str) -> Signal:
        if direction == "BUY":
            tp, sl = px + self.tp_atr_mult * atr, px - self.sl_atr_mult * atr
        else:
            tp, sl = px - self.tp_atr_mult * atr, px + self.sl_atr_mult * atr
        return Signal(symbol, direction, round(conf, 3), round(px, 2), round(tp, 2), round(sl, 2), reason)

    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([(h - l), (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()

    def _adx(self, data: pd.DataFrame, period: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        up = h.diff()
        dn = -l.diff()
        plus_dm = np.where((up > dn) & (up > 0), up, 0.0)
        minus_dm = np.where((dn > up) & (dn > 0), dn, 0.0)
        tr = pd.concat([(h - l), (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        atr = tr.rolling(period, min_periods=1).mean()
        plus_di = 100 * pd.Series(plus_dm, index=data.index).rolling(period, min_periods=1).mean() / (atr + 1e-12)
        minus_di = 100 * pd.Series(minus_dm, index=data.index).rolling(period, min_periods=1).mean() / (atr + 1e-12)
        dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di + 1e-12)
        return dx.rolling(period, min_periods=1).mean()


if __name__ == "__main__":
    np.random.seed(42)
    n = 250
    returns = np.random.normal(0.0005, 0.02, n)
    prices = 50000 * np.exp(np.cumsum(returns))
    df = pd.DataFrame({
        "open": prices * (1 + np.random.normal(0, 0.001, n)),
        "high": prices * (1 + np.abs(np.random.normal(0, 0.012, n))),
        "low": prices * (1 - np.abs(np.random.normal(0, 0.012, n))),
        "close": prices,
        "volume": np.random.uniform(500, 3000, n),
    })
    s = CryptoADXPullbackTrendResumeStrategy()
    out = s.generate_signals(df)
    print(f"Generated {len(out)} signals")
