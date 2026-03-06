"""
Crypto Keltner Compression Expansion - Baby Strat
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


class CryptoKeltnerCompressionExpansionStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.ema_period = self.params.get('ema_period', 30)
        self.atr_period = self.params.get('atr_period', 20)
        self.channel_mult = self.params.get('channel_mult', 1.8)
        self.comp_window = self.params.get('comp_window', 80)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.3)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.3)
        self.min_bars = 120

    def _hma(self, series: pd.Series, period: int = 21) -> pd.Series:
        """Hull Moving Average -- lag-reduced trend filter."""
        half = max(1, period // 2)
        sqrt_n = max(1, int(period ** 0.5))
        wma_half = series.ewm(span=half, adjust=False).mean()
        wma_full = series.ewm(span=period, adjust=False).mean()
        raw = 2 * wma_half - wma_full
        return raw.ewm(span=sqrt_n, adjust=False).mean()

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < self.min_bars:
            return []
        close, high, low, volume = data['close'], data['high'], data['low'], data['volume']
        ema = close.ewm(span=self.ema_period, adjust=False).mean()
        atr = self._atr(data, self.atr_period)
        width = self.channel_mult * atr / (ema + 1e-12)
        comp = width.iloc[-2] < width.rolling(self.comp_window).quantile(0.25).iloc[-2]
        upper = ema + self.channel_mult * atr
        lower = ema - self.channel_mult * atr
        edge_buy = max(0.0, (close.iloc[-1] - upper.iloc[-1]) / (atr.iloc[-1] + 1e-12))
        edge_sell = max(0.0, (lower.iloc[-1] - close.iloc[-1]) / (atr.iloc[-1] + 1e-12))
        px = close.iloc[-1]
        a = atr.iloc[-1]
        # HMA trend filter: only trade in direction of trend
        hma_val = self._hma(close, 21)
        hma_rising = hma_val.iloc[-1] > hma_val.iloc[-2]
        signals: List[Signal] = []
        if comp and close.iloc[-1] > upper.iloc[-1] and hma_rising:
            conf = min(0.95, max(0.1, 0.45 + edge_buy * 0.2))
            signals.append(self._mk(symbol, 'BUY', px, a, conf, 'Post-compression upside expansion (HMA trend-aligned)'))
        elif comp and close.iloc[-1] < lower.iloc[-1] and not hma_rising:
            conf = min(0.95, max(0.1, 0.45 + edge_sell * 0.2))
            signals.append(self._mk(symbol, 'SELL', px, a, conf, 'Post-compression downside expansion (HMA trend-aligned)'))
        return signals

    def _mk(self, s: str, d: str, px: float, a: float, conf: float, reason: str) -> Signal:
        tp = px + self.tp_atr_mult * a if d == 'BUY' else px - self.tp_atr_mult * a
        sl = px - self.sl_atr_mult * a if d == 'BUY' else px + self.sl_atr_mult * a
        return Signal(s, d, round(conf, 3), round(px, 2), round(tp, 2), round(sl, 2), reason)

    def _atr(self, data: pd.DataFrame, p: int) -> pd.Series:
        h, l, c = data['high'], data['low'], data['close']
        tr = pd.concat([(h - l), (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(p, min_periods=1).mean()


if __name__ == '__main__':
    np.random.seed(42)
    n = 320
    returns = np.random.normal(0.0003, 0.02, n)
    prices = 50000 * np.exp(np.cumsum(returns))
    test = pd.DataFrame({
        'open': prices * (1 + np.random.normal(0, 0.001, n)),
        'high': prices * (1 + np.abs(np.random.normal(0, 0.011, n))),
        'low': prices * (1 - np.abs(np.random.normal(0, 0.011, n))),
        'close': prices,
        'volume': np.random.lognormal(7, 0.6, n)
    })
    s = CryptoKeltnerCompressionExpansionStrategy()
    total = 0
    for i in range(160, len(test)):
        total += len(s.generate_signals(test.iloc[:i+1], 'BTCUSDT'))
    print(total)
