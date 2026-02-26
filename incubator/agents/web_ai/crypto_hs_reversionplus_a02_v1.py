"""
crypto_hs_reversionplus_a02_v1 - High-Sharpe Baby Strat
=======================================

Created by: web_ai
Date: 2026-02-26

Archetype: reversionplus
Logic: Multi-factor composite with trend + mean-reversion + breakout scores,
volatility-regime gating, and ATR-scaled risk controls.
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import List, Optional, Dict


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class CryptoHs018ReversionplusStrategy:
    """High-Sharpe composite signal strategy (reversionplus)."""

    def __init__(self, params: Optional[Dict] = None):
        self.p = params or {}
        self.fast_ema = self.p.get('fast_ema', 16)
        self.slow_ema = self.p.get('slow_ema', 50)
        self.z_window = self.p.get('z_window', 30)
        self.breakout_window = self.p.get('breakout_window', 24)
        self.vol_window = self.p.get('vol_window', 28)
        self.atr_period = self.p.get('atr_period', 14)
        self.vol_gate = self.p.get('vol_gate', 1.10)
        self.atr_gate = self.p.get('atr_gate', 0.995)
        self.trend_weight = self.p.get('trend_weight', 0.1850)
        self.meanrev_weight = self.p.get('meanrev_weight', 0.5975)
        self.breakout_weight = self.p.get('breakout_weight', 0.2175)
        self.long_threshold = self.p.get('long_threshold', 0.400)
        self.short_threshold = self.p.get('short_threshold', 0.400)
        self.tp_atr = self.p.get('tp_atr', 2.50)
        self.sl_atr = self.p.get('sl_atr', 1.60)

    def generate_signals(self, data: pd.DataFrame, symbol: str = 'BTCUSDT') -> List[Signal]:
        req = {'close', 'high', 'low', 'volume'}
        if not req.issubset(set(data.columns)):
            return []

        min_len = max(self.slow_ema, self.z_window, self.breakout_window, self.vol_window, self.atr_period) + 10
        if len(data) < min_len:
            return []

        close = data['close']
        high = data['high']
        low = data['low']
        volume = data['volume']

        ema_fast = close.ewm(span=self.fast_ema, adjust=False).mean()
        ema_slow = close.ewm(span=self.slow_ema, adjust=False).mean()
        atr = self._atr(data, self.atr_period)
        atr_ma = atr.rolling(self.vol_window).mean()

        z_base = (close - close.rolling(self.z_window).mean()) / (close.rolling(self.z_window).std() + 1e-12)
        range_hi = high.rolling(self.breakout_window).max().shift(1)
        range_lo = low.rolling(self.breakout_window).min().shift(1)
        vol_ma = volume.rolling(self.vol_window).mean()

        px = close.iloc[-1]
        a = atr.iloc[-1]
        a_ma = atr_ma.iloc[-1]
        if pd.isna(a) or pd.isna(a_ma) or a_ma <= 0:
            return []

        trend_strength = (ema_fast.iloc[-1] - ema_slow.iloc[-1]) / (a + 1e-12)
        trend_score = float(np.tanh(trend_strength))

        z_now = z_base.iloc[-1]
        mr_score = float(np.clip(-z_now / 3.0, -1.0, 1.0))

        bo_score = 0.0
        vol_ratio = volume.iloc[-1] / (vol_ma.iloc[-1] + 1e-12)
        if px > range_hi.iloc[-1] and vol_ratio > self.vol_gate:
            bo_score = 1.0
        elif px < range_lo.iloc[-1] and vol_ratio > self.vol_gate:
            bo_score = -1.0

        composite = (
            self.trend_weight * trend_score +
            self.meanrev_weight * mr_score +
            self.breakout_weight * bo_score
        )

        atr_expanding = (a / (a_ma + 1e-12)) > self.atr_gate
        if not atr_expanding:
            return []

        signals: List[Signal] = []
        if composite > self.long_threshold:
            conf = min(0.95, max(0.1, 0.5 + (composite - self.long_threshold) * 0.55))
            signals.append(self._mk(symbol, 'BUY', px, a, conf, f'reversionplus composite={composite:.2f}'))
        elif composite < -self.short_threshold:
            conf = min(0.95, max(0.1, 0.5 + ((-composite) - self.short_threshold) * 0.55))
            signals.append(self._mk(symbol, 'SELL', px, a, conf, f'reversionplus composite={composite:.2f}'))

        return signals

    def _mk(self, symbol: str, direction: str, px: float, atr: float, conf: float, reason: str) -> Signal:
        if direction == 'BUY':
            tp = px + self.tp_atr * atr
            sl = px - self.sl_atr * atr
        else:
            tp = px - self.tp_atr * atr
            sl = px + self.sl_atr * atr
        return Signal(
            symbol=symbol,
            direction=direction,
            confidence=float(round(conf, 3)),
            entry_price=float(round(px, 2)),
            take_profit=float(round(tp, 2)),
            stop_loss=float(round(sl, 2)),
            reason=reason,
        )

    @staticmethod
    def _atr(data: pd.DataFrame, period: int) -> pd.Series:
        h, l, c = data['high'], data['low'], data['close']
        tr = pd.concat([(h - l), (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(period).mean()


if __name__ == '__main__':
    np.random.seed(100 + 18)
    n = 320
    returns = np.random.normal(0.0003, 0.02, n)
    prices = 50000 * np.exp(np.cumsum(returns))
    test_data = pd.DataFrame({
        'open': prices * (1 + np.random.normal(0, 0.001, n)),
        'high': prices * (1 + np.abs(np.random.normal(0, 0.01, n))),
        'low': prices * (1 - np.abs(np.random.normal(0, 0.01, n))),
        'close': prices,
        'volume': np.random.lognormal(7, 0.6, n)
    })

    strat = CryptoHs018ReversionplusStrategy()
    total = 0
    for i in range(120, len(test_data)):
        total += len(strat.generate_signals(test_data.iloc[:i+1], 'BTCUSDT'))
    print(total)
