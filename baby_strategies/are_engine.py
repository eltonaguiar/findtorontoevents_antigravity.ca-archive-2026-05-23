from dataclasses import dataclass
from typing import Dict, List, Optional

import pandas as pd


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class ARELongStrategy:
    """ARE_LONG: Accumulation Reclaim Expansion.

    Idea: identify a compression phase, then trigger on reclaim above recent range
    high with trend + volume confirmation.

    Signal requirements:
    - Compression band (last `compression_window` bars, excluding current bar)
      must be <= `compression_max_pct` of current price.
    - Current close must reclaim above prior `range_lookback` high.
    - EMA34 trend must be rising.
    - Volume must exceed `volume_mult` * rolling `volume_window` average.

    TP/SL:
    - TP = entry + ATR(14) * `tp_atr_mult`
    - SL = entry - ATR(14) * `sl_atr_mult`

    Confidence:
    - Base confidence adjusted by volume expansion and compression quality,
      then clamped to [min_conf, max_conf].
    """

    def __init__(self, params: Optional[Dict] = None):
        p = params or {}
        self.range_lookback = int(p.get("range_lookback", 20))
        self.compression_window = int(p.get("compression_window", 10))
        self.compression_max_pct = float(p.get("compression_max_pct", 0.05))
        self.volume_window = int(p.get("volume_window", 20))
        self.volume_mult = float(p.get("volume_mult", 1.15))
        self.tp_atr_mult = float(p.get("tp_atr_mult", 3.0))
        self.sl_atr_mult = float(p.get("sl_atr_mult", 1.5))
        # Confidence model tuning constants.
        self.base_conf = float(p.get("base_conf", 0.56))
        self.volume_conf_mult = float(p.get("volume_conf_mult", 0.18))
        self.compression_conf_mult = float(p.get("compression_conf_mult", 3.0))
        self.max_conf = float(p.get("max_conf", 0.92))
        self.min_conf = float(p.get("min_conf", 0.55))

    @staticmethod
    def _col(df: pd.DataFrame, *names: str) -> pd.Series:
        for n in names:
            if n in df.columns:
                return df[n].astype(float)
        raise KeyError(f"Missing required columns: {names}")

    @staticmethod
    def _atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
        tr = pd.concat(
            [high - low, (high - close.shift()).abs(), (low - close.shift()).abs()],
            axis=1,
        ).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        min_bars = max(self.range_lookback + 3, self.volume_window + 3, 60)
        if not isinstance(data, pd.DataFrame) or len(data) < min_bars:
            return []

        close = self._col(data, "close", "Close")
        high = self._col(data, "high", "High")
        low = self._col(data, "low", "Low")
        volume = self._col(data, "volume", "Volume")

        ema34 = close.ewm(span=34, adjust=False).mean()
        atr = self._atr(high, low, close)
        range_high = high.rolling(self.range_lookback).max()
        range_low = low.rolling(self.range_lookback).min()
        vol_ma = volume.rolling(self.volume_window).mean()

        i = len(close) - 1
        if i < self.range_lookback + 2:
            return []

        prev_range_high = float(range_high.iloc[i - 1])
        current_price = float(close.iloc[i])
        prev_price = float(close.iloc[i - 1])
        current_atr = float(atr.iloc[i])
        current_vol = float(volume.iloc[i])
        current_vol_ma_raw = float(vol_ma.iloc[i])
        current_vol_ma = current_vol_ma_raw if current_vol_ma_raw > 0 else 1.0

        comp_start = max(0, i - self.compression_window)
        # Exclude current bar to avoid look-ahead in compression measurement.
        compression_high = float(high.iloc[comp_start:i].max())
        compression_low = float(low.iloc[comp_start:i].min())
        compression_pct = (compression_high - compression_low) / max(current_price, 1e-9)

        trend_ok = current_price > float(ema34.iloc[i]) and float(ema34.iloc[i]) > float(ema34.iloc[i - 3])
        reclaim_ok = current_price > prev_range_high and prev_price <= prev_range_high
        compression_ok = compression_pct <= self.compression_max_pct
        volume_ok = current_vol >= current_vol_ma * self.volume_mult

        if not (trend_ok and reclaim_ok and compression_ok and volume_ok and current_atr > 0):
            return []

        tp = current_price + current_atr * self.tp_atr_mult
        sl = current_price - current_atr * self.sl_atr_mult
        confidence = min(
            self.base_conf
            + (current_vol / current_vol_ma - 1.0) * self.volume_conf_mult
            + (self.compression_max_pct - compression_pct) * self.compression_conf_mult,
            self.max_conf,
        )

        return [
            Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(max(confidence, self.min_conf), 3),
                entry_price=round(current_price, 8),
                take_profit=round(tp, 8),
                stop_loss=round(sl, 8),
                reason=(
                    f"ARE_LONG reclaim above range high {prev_range_high:.4f}; "
                    f"compression={compression_pct*100:.2f}%, vol={current_vol/current_vol_ma:.2f}x"
                ),
            )
        ]
