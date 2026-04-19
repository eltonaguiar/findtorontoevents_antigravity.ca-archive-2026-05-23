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


class SweepShortStrategy:
    """SWEEP_SHORT: liquidity sweep above swing highs then rejection.

    Signal requirements:
    - Current high must sweep above prior `swing_lookback` high by `sweep_buffer`.
    - Rejection confirmation: close back below prior swing high and bearish candle
      (close < open).
    - Trend filter: EMA21 < EMA55 OR close below EMA21.
    - Volume must exceed `volume_mult` * rolling `volume_window` average.

    TP/SL:
    - TP = entry - ATR(14) * `tp_atr_mult`
    - SL = entry + ATR(14) * `sl_atr_mult`
    """

    def __init__(self, params: Optional[Dict] = None):
        p = params or {}
        self.swing_lookback = int(p.get("swing_lookback", 20))
        self.volume_window = int(p.get("volume_window", 20))
        self.volume_mult = float(p.get("volume_mult", 1.1))
        self.sweep_buffer = float(p.get("sweep_buffer", 0.002))
        self.tp_atr_mult = float(p.get("tp_atr_mult", 2.2))
        self.sl_atr_mult = float(p.get("sl_atr_mult", 1.3))
        # Confidence model tuning constants.
        self.base_conf = float(p.get("base_conf", 0.58))
        self.volume_conf_mult = float(p.get("volume_conf_mult", 0.15))
        self.sweep_conf_scale = float(p.get("sweep_conf_scale", 80.0))
        self.sweep_conf_cap = float(p.get("sweep_conf_cap", 0.12))
        self.max_conf = float(p.get("max_conf", 0.93))
        self.min_conf = float(p.get("min_conf", 0.56))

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
        min_bars = max(self.swing_lookback + 3, self.volume_window + 3, 60)
        if not isinstance(data, pd.DataFrame) or len(data) < min_bars:
            return []

        open_ = self._col(data, "open", "Open")
        close = self._col(data, "close", "Close")
        high = self._col(data, "high", "High")
        low = self._col(data, "low", "Low")
        volume = self._col(data, "volume", "Volume")

        ema21 = close.ewm(span=21, adjust=False).mean()
        ema55 = close.ewm(span=55, adjust=False).mean()
        atr = self._atr(high, low, close)
        vol_ma = volume.rolling(self.volume_window).mean()

        i = len(close) - 1
        if i < self.swing_lookback:
            return []
        prev_swing_high = float(high.iloc[max(0, i - self.swing_lookback) : i].max())
        current_high = float(high.iloc[i])
        current_close = float(close.iloc[i])
        current_open = float(open_.iloc[i])
        current_atr = float(atr.iloc[i])
        if current_atr <= 0:
            return []

        sweep_ok = current_high > prev_swing_high * (1 + self.sweep_buffer)
        rejection_ok = current_close < prev_swing_high and current_close < current_open
        trend_ok = float(ema21.iloc[i]) < float(ema55.iloc[i]) or current_close < float(ema21.iloc[i])
        vol_ratio = float(volume.iloc[i]) / max(float(vol_ma.iloc[i]), 1e-9)
        volume_ok = vol_ratio >= self.volume_mult

        if not (sweep_ok and rejection_ok and trend_ok and volume_ok):
            return []

        tp = current_close - current_atr * self.tp_atr_mult
        sl = current_close + current_atr * self.sl_atr_mult
        sweep_strength = min((current_high / prev_swing_high - 1.0) * self.sweep_conf_scale, self.sweep_conf_cap)
        confidence = min(
            self.base_conf + (vol_ratio - 1.0) * self.volume_conf_mult + sweep_strength,
            self.max_conf,
        )

        return [
            Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(max(confidence, self.min_conf), 3),
                entry_price=round(current_close, 8),
                take_profit=round(tp, 8),
                stop_loss=round(sl, 8),
                reason=(
                    f"SWEEP_SHORT swept {prev_swing_high:.4f} then rejected; "
                    f"vol={vol_ratio:.2f}x"
                ),
            )
        ]
