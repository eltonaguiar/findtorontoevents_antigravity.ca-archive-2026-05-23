"""
ALPHA_ENGINE -- Variation Strategies (Lessons from Forward Testing)
====================================================================
3 new strategies incorporating lessons:
1. keltner_hma_filter: Keltner squeeze breakout + HMA slope alignment
2. multi_sigma_volume: Multi-sigma reversion + volume expansion confirmation
3. hurst_rsi_extreme: Hurst mean-reversion regime + RSI(2) extremes

Ready for scanner integration and forward testing via forward_validator.py
"""

from typing import Optional
import pandas as pd
import numpy as np
from datetime import datetime, timezone

from config import ALL_SYMBOLS
from indicators import (atr, bollinger_squeeze, hma_slope, keltner_channels, 
                       volume_expansion, zscore, rsi, hurst_exponent)

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def _get_category(symbol: str) -> str:
    return ALL_SYMBOLS.get(symbol, {}).get("cat", "crypto")

def _smart_round(value: float) -> float:
    if value == 0:
        return 0.0
    abs_val = abs(value)
    if abs_val >= 100:
        return round(value, 2)
    elif abs_val >= 1:
        return round(value, 4)
    elif abs_val >= 0.01:
        return round(value, 6)
    else:
        return round(value, 10)

def _atr_tp_sl(close: pd.Series, high: pd.Series, low: pd.Series, tp_mult: float = 2.5, sl_mult: float = 1.5, atr_period: int = 14):
    atr_val = atr(high, low, close, atr_period).iloc[-1]
    price = close.iloc[-1]
    tp_long = price + tp_mult * atr_val
    sl_long = price - sl_mult * atr_val
    return _smart_round(price), _smart_round(tp_long), _smart_round(sl_long)

def keltner_hma_filter(data: dict[str, pd.DataFrame], context: Optional[dict] = None) -> list[dict]:
    """Keltner squeeze breakout aligned with HMA slope (Lesson: trend filter)."""
    signals = []
    for symbol in data:
        df = data[symbol]
        if len(df) < 50:
            continue
        kc = keltner_channels(df['High'], df['Low'], df['Close'])
        bs = bollinger_squeeze(df['Close'], df['High'], df['Low'])
        hs = hma_slope(df['Close'])
        if pd.isna(bs.iloc[-1]) or pd.isna(hs.iloc[-1]):
            continue
        price = df['Close'].iloc[-1]
        if bs.iloc[-1]:
            if price > kc['upper'].iloc[-1] and hs.iloc[-1] > 0:
                entry, tp, sl = _atr_tp_sl(df['Close'], df['High'], df['Low'])
                signals.append({
                    "strategy": "keltner_hma_filter",
                    "symbol": symbol,
                    "category": _get_category(symbol),
                    "signal_type": "BUY",
                    "entry_price": entry,
                    "take_profit": tp,
                    "stop_loss": sl,
                    "confidence": 0.75,
                    "risk_reward": 1.67,
                    "reason": f"Keltner squeeze breakout + HMA uptrend on {symbol}",
                    "timestamp": _now_iso()
                })
            elif price < kc['lower'].iloc[-1] and hs.iloc[-1] < 0:
                entry, _, _ = _atr_tp_sl(df['Close'], df['High'], df['Low'])
                atr_val = atr(df['High'], df['Low'], df['Close']).iloc[-1]
                tp = _smart_round(entry - 2.5 * atr_val)
                sl = _smart_round(entry + 1.5 * atr_val)
                signals.append({
                    "strategy": "keltner_hma_filter",
                    "symbol": symbol,
                    "category": _get_category(symbol),
                    "signal_type": "SELL",
                    "entry_price": entry,
                    "take_profit": tp,
                    "stop_loss": sl,
                    "confidence": 0.75,
                    "risk_reward": 1.67,
                    "reason": f"Keltner squeeze breakdown + HMA downtrend on {symbol}",
                    "timestamp": _now_iso()
                })
    return signals

def multi_sigma_volume(data: dict[str, pd.DataFrame], context: Optional[dict] = None) -> list[dict]:
    """Multi-sigma reversion + volume expansion (Lesson: vol confirm)."""
    signals = []
    for symbol in data:
        df = data[symbol]
        if len(df) < 100:
            continue
        rets = df['Close'].pct_change()
        z = zscore(rets, 100)
        ve = volume_expansion(df['Volume'])
        if pd.isna(z.iloc[-1]) or pd.isna(ve.iloc[-1]):
            continue
        if abs(z.iloc[-1]) > 2.5 and ve.iloc[-1]:
            price = df['Close'].iloc[-1]
            entry, tp_long, sl_long = _atr_tp_sl(df['Close'], df['High'], df['Low'], tp_mult=2.0)
            if z.iloc[-1] > 2.5:
                tp = _smart_round(entry - 2.0 * atr(df['High'], df['Low'], df['Close']).iloc[-1])
                sl = sl_long
                sig_type = "SELL"
            else:
                tp = tp_long
                sl = _smart_round(entry - 1.5 * atr(df['High'], df['Low'], df['Close']).iloc[-1])
                sig_type = "BUY"
            signals.append({
                "strategy": "multi_sigma_volume",
                "symbol": symbol,
                "category": _get_category(symbol),
                "signal_type": sig_type,
                "entry_price": entry,
                "take_profit": tp,
                "stop_loss": sl,
                "confidence": 0.80,
                "risk_reward": 1.33,
                "reason": f"{z.iloc[-1]:.1f}sigma + vol expansion on {symbol}",
                "timestamp": _now_iso()
            })
    return signals

def hurst_rsi_extreme(data: dict[str, pd.DataFrame], context: Optional[dict] = None) -> list[dict]:
    """Hurst mean-reversion regime + RSI(2) extremes (Lesson: regime filter)."""
    signals = []
    for symbol in data:
        df = data[symbol]
        if len(df) < 200:
            continue
        h = hurst_exponent(df['Close'])
        rsi2 = rsi(df['Close'], 2).iloc[-1]
        if h < 0.40:
            price = df['Close'].iloc[-1]
            entry, tp_long, sl_long = _atr_tp_sl(df['Close'], df['High'], df['Low'])
            if rsi2 < 10:
                tp = tp_long
                sl = sl_long
                sig_type = "BUY"
            elif rsi2 > 90:
                tp = _smart_round(entry - 2 * atr(df['High'], df['Low'], df['Close']).iloc[-1])
                sl = _smart_round(entry + 1 * atr(df['High'], df['Low'], df['Close']).iloc[-1])
                sig_type = "SELL"
            else:
                continue
            signals.append({
                "strategy": "hurst_rsi_extreme",
                "symbol": symbol,
                "category": _get_category(symbol),
                "signal_type": sig_type,
                "entry_price": entry,
                "take_profit": tp,
                "stop_loss": sl,
                "confidence": 0.78,
                "risk_reward": 2.0,
                "reason": f"Hurst H={h:.2f} reversion + RSI2={rsi2:.0f} extreme on {symbol}",
                "timestamp": _now_iso()
            })
    return signals