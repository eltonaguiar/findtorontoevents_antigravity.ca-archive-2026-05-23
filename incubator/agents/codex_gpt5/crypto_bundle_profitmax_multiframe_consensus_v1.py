"""
Crypto Bundle ProfitMax Multi-Timeframe Consensus - Baby Strat

Reference mindset:
- Minervini-style trend alignment for directional bias
- Crabel-style breakout pressure for timing
- AQR-style multi-signal consensus scoring
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class CryptoBundleProfitMaxMultiTimeframeConsensusStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.ema_fast = self.params.get("ema_fast", 10)
        self.ema_slow = self.params.get("ema_slow", 30)
        self.roc_period = self.params.get("roc_period", 2)
        self.rsi_period = self.params.get("rsi_period", 7)
        self.atr_period = self.params.get("atr_period", 14)
        self.vol_period = self.params.get("vol_period", 24)
        self.breakout_lookback = self.params.get("breakout_lookback", 12)
        self.score_threshold = self.params.get("score_threshold", 0.8)
        self.vol_baseline = self.params.get("vol_baseline", 1.0)
        self.tp_atr_base = self.params.get("tp_atr_base", 1.8)
        self.sl_atr_base = self.params.get("sl_atr_base", 0.8)
        self.min_bars = max(120, self.ema_slow + self.breakout_lookback + 10, self.rsi_period + 20)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < self.min_bars:
            return []

        open_ = data["open"]
        high = data["high"]
        low = data["low"]
        close = data["close"]
        volume = data["volume"]

        atr = self._atr(data, self.atr_period)
        atr_now = float(atr.iloc[-1])
        if atr_now <= 0:
            return []

        ema_fast = close.ewm(span=self.ema_fast, adjust=False).mean()
        ema_slow = close.ewm(span=self.ema_slow, adjust=False).mean()
        roc = close.pct_change(self.roc_period)
        rsi = self._rsi(close, self.rsi_period)
        vol_ma = volume.rolling(self.vol_period, min_periods=1).mean()

        price = float(close.iloc[-1])
        vol_ratio = float(volume.iloc[-1]) / (float(vol_ma.iloc[-1]) + 1e-12)
        recent_high = float(high.iloc[-self.breakout_lookback - 1 : -1].max())
        recent_low = float(low.iloc[-self.breakout_lookback - 1 : -1].min())

        score = 0.0
        score += 1.0 if float(ema_fast.iloc[-1]) > float(ema_slow.iloc[-1]) else -1.0
        score += 0.8 if float(roc.iloc[-1]) > 0.0 else -0.8
        score += 0.5 if float(rsi.iloc[-1]) > 50.0 else -0.5
        score += 0.4 if float(close.iloc[-1]) > float(open_.iloc[-1]) else -0.4
        score += 0.3 if price >= recent_high * 0.999 else (-0.3 if price <= recent_low * 1.001 else 0.0)
        score += 0.2 if vol_ratio >= self.vol_baseline else -0.2

        if abs(score) < self.score_threshold:
            return []

        side = "BUY" if score > 0 else "SELL"
        edge = min(2.5, max(0.8, abs(score)))
        tp_mult = self.tp_atr_base * (0.85 + 0.25 * edge)
        sl_mult = self.sl_atr_base * (1.15 - 0.18 * min(edge, 1.5))
        conf = min(0.96, 0.52 + 0.16 * min(1.6, edge) + max(0.0, min(0.12, (vol_ratio - self.vol_baseline) * 0.10)))

        reason = f"Consensus score={score:.2f}, edge={edge:.2f}, vol={vol_ratio:.2f}"
        return [self._mk(symbol, side, price, atr_now, tp_mult, sl_mult, conf, reason)]

    def _mk(
        self,
        symbol: str,
        side: str,
        px: float,
        atr: float,
        tp_mult: float,
        sl_mult: float,
        conf: float,
        reason: str,
    ) -> Signal:
        if side == "BUY":
            tp = px + tp_mult * atr
            sl = px - sl_mult * atr
        else:
            tp = px - tp_mult * atr
            sl = px + sl_mult * atr
        return Signal(symbol, side, round(conf, 3), round(px, 6), round(tp, 6), round(sl, 6), reason)

    @staticmethod
    def _atr(data: pd.DataFrame, period: int) -> pd.Series:
        high = data["high"]
        low = data["low"]
        close = data["close"]
        tr = pd.concat([(high - low), (high - close.shift()).abs(), (low - close.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()

    @staticmethod
    def _rsi(prices: pd.Series, period: int) -> pd.Series:
        delta = prices.diff()
        up = delta.where(delta > 0, 0.0)
        down = -delta.where(delta < 0, 0.0)
        avg_up = up.rolling(period, min_periods=1).mean()
        avg_down = down.rolling(period, min_periods=1).mean()
        rs = avg_up / (avg_down + 1e-12)
        return 100.0 - (100.0 / (1.0 + rs))


if __name__ == "__main__":
    np.random.seed(2026)
    n = 320
    returns = np.random.normal(0.00035, 0.018, n)
    prices = 25000 * np.exp(np.cumsum(returns))
    ts = pd.date_range("2026-01-01", periods=n, freq="5min")
    df = pd.DataFrame(
        {
            "timestamp": ts,
            "open": prices * (1 + np.random.normal(0, 0.001, n)),
            "high": prices * (1 + np.abs(np.random.normal(0, 0.01, n))),
            "low": prices * (1 - np.abs(np.random.normal(0, 0.01, n))),
            "close": prices,
            "volume": np.random.lognormal(7, 0.55, n),
        }
    )
    s = CryptoBundleProfitMaxMultiTimeframeConsensusStrategy()
    print(len(s.generate_signals(df, "BTCUSDT")))
